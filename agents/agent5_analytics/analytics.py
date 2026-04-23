"""
Agent 5 — Analytics Feedback
Runs weekly (or on-demand when any video crosses 1000 views).
Pulls per-video metrics from platform APIs, flags top performers,
updates winning_patterns.json and Agent 2's hook context,
then writes a weekly summary to Supabase.
"""

import os
import sys
import json
import datetime
import requests
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lib.config import load_winning_patterns, save_winning_patterns
from lib.supabase_client import (
    get_all_tracked_videos,
    get_metrics_for_video,
    insert_video_metrics,
    upsert_weekly_summary,
)

TOP_PERFORMER_WATCH_PCT = 60.0
TOP_PERFORMER_CTR = 6.0


# ── Platform metric fetchers ──────────────────────────────────────────────────

def fetch_youtube_metrics(platform_video_id: str) -> dict:
    token = _refresh_youtube_token()
    resp = requests.get(
        "https://www.googleapis.com/youtube/v3/videos",
        params={
            "part": "statistics",
            "id": platform_video_id,
            "access_token": token,
        },
        timeout=30,
    )
    resp.raise_for_status()
    items = resp.json().get("items", [])
    if not items:
        return {}
    stats = items[0]["statistics"]
    return {
        "views": int(stats.get("viewCount", 0)),
        "comments": int(stats.get("commentCount", 0)),
        "shares": 0,  # YouTube API does not expose shares
        "ctr": None,
        "watch_time_pct": None,
        "revenue": None,
    }


def fetch_tiktok_metrics(platform_video_id: str) -> dict:
    token = os.getenv("TIKTOK_ACCESS_TOKEN", "")
    resp = requests.post(
        "https://open.tiktokapis.com/v2/video/query/",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json={
            "filters": {"video_ids": [platform_video_id]},
            "fields": ["view_count", "comment_count", "share_count", "average_time_watched", "reach"],
        },
        timeout=30,
    )
    resp.raise_for_status()
    videos = resp.json().get("data", {}).get("videos", [])
    if not videos:
        return {}
    v = videos[0]
    duration = v.get("duration", 1)
    avg_watch = v.get("average_time_watched", 0)
    return {
        "views": v.get("view_count", 0),
        "comments": v.get("comment_count", 0),
        "shares": v.get("share_count", 0),
        "ctr": None,
        "watch_time_pct": round((avg_watch / duration) * 100, 2) if duration else None,
        "revenue": None,
    }


def fetch_instagram_metrics(platform_video_id: str) -> dict:
    token = os.getenv("INSTAGRAM_ACCESS_TOKEN", "")
    resp = requests.get(
        f"https://graph.facebook.com/v19.0/{platform_video_id}/insights",
        params={
            "metric": "plays,comments,shares,ig_reels_avg_watch_time,reach",
            "access_token": token,
        },
        timeout=30,
    )
    resp.raise_for_status()
    data = {d["name"]: d["values"][0]["value"] for d in resp.json().get("data", [])}
    plays = data.get("plays", 0)
    avg_watch = data.get("ig_reels_avg_watch_time", 0)
    return {
        "views": plays,
        "comments": data.get("comments", 0),
        "shares": data.get("shares", 0),
        "ctr": None,
        "watch_time_pct": round((avg_watch / 1000) * 100, 2) if avg_watch else None,
        "revenue": None,
    }


def _refresh_youtube_token() -> str:
    resp = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": os.getenv("YOUTUBE_CLIENT_ID"),
        "client_secret": os.getenv("YOUTUBE_CLIENT_SECRET"),
        "refresh_token": os.getenv("YOUTUBE_REFRESH_TOKEN"),
        "grant_type": "refresh_token",
    }, timeout=30)
    resp.raise_for_status()
    return resp.json()["access_token"]


FETCHERS = {
    "youtube_shorts": fetch_youtube_metrics,
    "tiktok": fetch_tiktok_metrics,
    "instagram_reels": fetch_instagram_metrics,
}


# ── Pattern extraction ────────────────────────────────────────────────────────

def extract_pattern(video_id: str, runs_root: Path) -> dict | None:
    """Read the production_brief for this video_id to extract creative signals."""
    date_str = "-".join(video_id.split("-")[:3])
    brief_path = runs_root / date_str / "production_brief.json"
    if not brief_path.exists():
        return None
    with open(brief_path) as f:
        brief = json.load(f)
    first_shot = brief.get("shot_list", [{}])[0]
    return {
        "video_id": video_id,
        "topic": brief.get("shot_list", [{}])[0].get("subject", ""),
        "camera_preset": first_shot.get("camera_preset"),
        "target_emotion": brief.get("target_emotion"),
        "hook": brief.get("hook"),
    }


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    runs_root = Path(os.getenv("RUNS_DIR", "runs"))
    tracked = get_all_tracked_videos()
    patterns = load_winning_patterns()

    all_metrics = []
    top_performers = []
    total_views = 0

    for entry in tracked:
        video_id = entry["video_id"]
        platform = entry["platform"]
        platform_video_id = entry.get("platform_video_id")
        if not platform_video_id:
            continue

        fetcher = FETCHERS.get(platform)
        if not fetcher:
            continue

        try:
            metrics = fetcher(platform_video_id)
        except Exception as e:
            print(f"err. {video_id}/{platform}: {e}")
            continue

        record = {
            "video_id": video_id,
            "platform": platform,
            **metrics,
        }
        insert_video_metrics(record)
        all_metrics.append(record)
        total_views += metrics.get("views", 0)

        watch_pct = metrics.get("watch_time_pct") or 0
        ctr = metrics.get("ctr") or 0
        if watch_pct >= TOP_PERFORMER_WATCH_PCT and ctr >= TOP_PERFORMER_CTR:
            top_performers.append(record)

    # Update winning_patterns with top performers
    for perf in top_performers:
        pattern = extract_pattern(perf["video_id"], runs_root)
        if pattern:
            existing_ids = {p["video_id"] for p in patterns.get("patterns", [])}
            if pattern["video_id"] not in existing_ids:
                patterns.setdefault("patterns", []).append(pattern)

    # Update top_hooks (top 3 hooks from top performers)
    top_hooks = [
        extract_pattern(p["video_id"], runs_root)["hook"]
        for p in top_performers
        if extract_pattern(p["video_id"], runs_root)
    ]
    patterns["top_hooks"] = [h for h in top_hooks if h][:3]
    save_winning_patterns(patterns)

    # Weekly summary
    week_start = (datetime.date.today() - datetime.timedelta(days=datetime.date.today().weekday())).isoformat()
    top_video_id = max(all_metrics, key=lambda m: m.get("views", 0), default={}).get("video_id")
    summary = {
        "week_start": week_start,
        "videos_posted": len({m["video_id"] for m in all_metrics}),
        "total_views": total_views,
        "top_video_id": top_video_id,
        "revenue_est": sum(m.get("revenue") or 0 for m in all_metrics),
        "recommendations": (
            f"{len(top_performers)} top performer(s) this week. "
            f"Patterns updated. Hook library has {len(patterns['top_hooks'])} references."
        ),
    }
    upsert_weekly_summary(summary)

    print(f"a5 ok. week: {week_start}. views: {total_views}. top: {len(top_performers)}")


if __name__ == "__main__":
    main()
