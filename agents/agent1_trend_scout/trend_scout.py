"""
Agent 1 — Trend Scout
Runs daily (cron). Discovers 3–5 trending topics and outputs ranked JSON briefs.
Passes the top-ranked brief to the next stage; archives the rest.
"""

import sys
import json
import re
import requests
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lib.config import load_winning_patterns, run_dir

VALID_EMOTIONS = {"curiosity", "surprise", "satisfaction", "nostalgia", "humor"}

_SKILL_KEYWORDS: list[tuple[list[str], str]] = [
    (["food", "recipe", "cook", "eat", "meal", "drink", "beverage"], "14-food-beverage"),
    (["fashion", "outfit", "style", "wear", "clothes", "lookbook"], "13-fashion-lookbook"),
    (["music", "song", "beat", "audio", "sound", "track"], "10-music-video"),
    (["anime", "manga", "otaku", "shonen", "mecha"], "08-anime-action"),
    (["cartoon", "animation", "animated", "cel"], "03-cartoon"),
    (["comic", "webtoon", "storyboard"], "04-comic-to-video"),
    (["fight", "action", "martial", "combat", "battle", "hero"], "05-fight-scenes"),
    (["real estate", "home", "house", "property", "interior", "room"], "15-real-estate"),
    (["tech", "app", "software", "saas", "launch", "feature", "tool"], "06-motion-design-ad"),
    (["product", "buy", "shop", "ecommerce", "sale", "deal", "unbox"], "07-ecommerce-ad"),
    (["brand", "company", "story", "origin", "founder", "mission"], "12-brand-story"),
    (["3d", "cgi", "render", "unreal", "pixar"], "02-3d-cgi"),
    (["cinematic", "film", "movie", "cinema", "noir"], "01-cinematic"),
    (["360", "turntable", "product shot", "rotate"], "09-product-360"),
]
_DEFAULT_SKILL = "11-social-hook"


def pick_skill(hashtag: str) -> str:
    """Map a hashtag to the most relevant Higgsfield skill directory name."""
    tag = hashtag.lower()
    for keywords, skill in _SKILL_KEYWORDS:
        if any(kw in tag for kw in keywords):
            return skill
    return _DEFAULT_SKILL


_TRENDS_RSS = "https://trends.google.com/trending/rss?geo=US"
_TRAFFIC_RE = re.compile(r"([\d,]+)\+?")


def fetch_trending_topics() -> list[dict]:
    """Pull daily trending searches from the Google Trends RSS feed (no auth required)."""
    resp = requests.get(_TRENDS_RSS, timeout=15)
    if resp.status_code != 200:
        raise RuntimeError(f"Google Trends RSS failed: HTTP {resp.status_code}")

    root = ET.fromstring(resp.text)
    ns = {"ht": "https://trends.google.com/trending/rss"}
    topics = []

    for item in root.findall(".//item"):
        title_el = item.find("title")
        traffic_el = item.find("ht:approx_traffic", ns)
        pubdate_el = item.find("pubDate")

        term = title_el.text.strip() if title_el is not None else ""
        if not term:
            continue

        # Parse approx_traffic ("2000+") into an integer
        traffic_raw = traffic_el.text if traffic_el is not None else "0"
        m = _TRAFFIC_RE.search(traffic_raw)
        video_count = int(m.group(1).replace(",", "")) if m else 0

        # Parse pubDate into a UTC timestamp
        try:
            pub_ts = parsedate_to_datetime(pubdate_el.text).timestamp() if pubdate_el is not None else 0
        except Exception:
            pub_ts = 0

        topics.append({
            "hashtag": term,
            "publish_time": pub_ts,
            "video_count": video_count,
            "videos_today": 0,
            "top_videos": [],
        })

    return topics


def score_topic(topic: dict, patterns: dict, existing_today: int) -> float:
    """
    Score a topic on three signals:
      - volume:   normalized view count (0–1)
      - recency:  1.0 if < 48h, 0.5 if < 96h, 0.0 otherwise
      - gap:      0.0 if existing_today >= 10, else 1.0
    Applies pattern_match_boost from winning_patterns if applicable.
    """
    weights = patterns.get("scoring_weights", {})
    volume_boost = float(weights.get("volume_boost", 1.0))
    recency_boost = float(weights.get("recency_boost", 1.0))
    gap_penalty = float(weights.get("gap_penalty", 1.0))
    pattern_match_boost = float(weights.get("pattern_match_boost", 1.2))

    publish_time = topic.get("publish_time", 0)
    now_ts = datetime.now(timezone.utc).timestamp()
    age_hours = (now_ts - publish_time) / 3600 if publish_time else 999

    volume_score = min(topic.get("video_count", 0) / 1_000_000, 1.0) * volume_boost
    recency_score = (1.0 if age_hours < 48 else 0.5 if age_hours < 96 else 0.0) * recency_boost
    gap_score = (0.0 if existing_today >= 10 else 1.0) * gap_penalty

    score = volume_score + recency_score + gap_score

    # Boost if topic matches a winning pattern keyword
    winning = [p.get("topic", "").lower() for p in patterns.get("patterns", [])]
    if any(w in topic.get("hashtag", "").lower() for w in winning if w):
        score *= pattern_match_boost

    return round(score, 4)


def infer_emotion(topic: dict) -> str:
    """Heuristic: map hashtag sentiment to a valid target_emotion."""
    tag = topic.get("hashtag", "").lower()
    if any(w in tag for w in ["wow", "shock", "unbeliev", "crazy"]):
        return "surprise"
    if any(w in tag for w in ["satisf", "clean", "asmr", "perfect"]):
        return "satisfaction"
    if any(w in tag for w in ["nostalgic", "throwback", "retro", "old"]):
        return "nostalgia"
    if any(w in tag for w in ["funny", "lol", "meme", "humor"]):
        return "humor"
    return "curiosity"


def build_brief(topic: dict, score: float) -> dict:
    hashtag = topic.get("hashtag", "")
    return {
        "topic": hashtag,
        "angle": f"Explore why #{hashtag} is trending right now",
        "target_emotion": infer_emotion(topic),
        "skill_name": pick_skill(hashtag),
        "reference_videos": topic.get("top_videos", [])[:3],
        "score": score,
    }


def main() -> None:
    run = run_dir()
    patterns = load_winning_patterns()

    raw_topics = fetch_trending_topics()
    if not raw_topics:
        raise RuntimeError("No trending topics returned from RapidAPI")

    scored = []
    for t in raw_topics[:20]:
        existing_today = t.get("videos_today", 0)
        score = score_topic(t, patterns, existing_today)
        scored.append((score, t))

    scored.sort(key=lambda x: x[0], reverse=True)
    briefs = [build_brief(t, s) for s, t in scored[:5]]

    # Archive all briefs
    archive_path = run / "trend_briefs.json"
    with open(archive_path, "w") as f:
        json.dump(briefs, f, indent=2)

    # Surface top brief
    top_brief = briefs[0]
    top_path = run / "top_brief.json"
    with open(top_path, "w") as f:
        json.dump(top_brief, f, indent=2)

    print(f"a1 ok. topic: {top_brief['topic']}. score: {top_brief['score']}")


if __name__ == "__main__":
    main()
