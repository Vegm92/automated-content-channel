"""
Agent 4 — Post & Schedule
Reads final.mp4, thumbnail.jpg, and production_brief.json from the run directory.
Uploads to YouTube Shorts, TikTok, and Instagram Reels in staggered order.
Logs every upload to Supabase upload_log.
"""

import os
import sys
import json
import time
import datetime
import requests
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lib.config import load_platform_config, run_dir
from lib.supabase_client import insert_upload_log

STAGGER_SECONDS = 30 * 60  # 30 minutes between platforms


# ── YouTube ───────────────────────────────────────────────────────────────────

def _refresh_youtube_token() -> str:
    resp = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": os.getenv("YOUTUBE_CLIENT_ID"),
        "client_secret": os.getenv("YOUTUBE_CLIENT_SECRET"),
        "refresh_token": os.getenv("YOUTUBE_REFRESH_TOKEN"),
        "grant_type": "refresh_token",
    }, timeout=30)
    resp.raise_for_status()
    return resp.json()["access_token"]


def upload_youtube(mp4: Path, thumbnail: Path, brief: dict, plat_cfg: dict) -> str:
    token = _refresh_youtube_token()
    title = brief["title"][:plat_cfg["title_max_chars"]]
    tags = brief["tags"][:plat_cfg["tag_max_count"]]

    metadata = {
        "snippet": {
            "title": title,
            "description": brief["description"],
            "tags": tags,
            "categoryId": plat_cfg.get("category_id", "22"),
        },
        "status": {"privacyStatus": plat_cfg.get("privacy_status", "public")},
    }

    # Resumable upload
    init_resp = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
        },
        json=metadata,
        timeout=30,
    )
    init_resp.raise_for_status()
    upload_url = init_resp.headers["Location"]

    with open(mp4, "rb") as f:
        upload_resp = requests.put(upload_url, data=f, headers={"Content-Type": "video/mp4"}, timeout=300)
    upload_resp.raise_for_status()

    video_id = upload_resp.json()["id"]

    # Set thumbnail
    with open(thumbnail, "rb") as f:
        requests.post(
            f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={video_id}",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "image/jpeg"},
            data=f,
            timeout=60,
        )

    return video_id


# ── TikTok ────────────────────────────────────────────────────────────────────

def upload_tiktok(mp4: Path, brief: dict, plat_cfg: dict) -> str:
    token = os.getenv("TIKTOK_ACCESS_TOKEN")
    if not token:
        raise EnvironmentError("TIKTOK_ACCESS_TOKEN is not set")

    title = brief["title"][:plat_cfg["title_max_chars"]]

    # TikTok Content Posting API v2: init upload
    init_resp = requests.post(
        "https://open.tiktokapis.com/v2/post/publish/video/init/",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
        json={
            "post_info": {
                "title": title,
                "privacy_level": "PUBLIC_TO_EVERYONE",
                "disable_duet": False,
                "disable_comment": False,
                "disable_stitch": False,
            },
            "source_info": {"source": "FILE_UPLOAD"},
        },
        timeout=30,
    )
    init_resp.raise_for_status()
    data = init_resp.json().get("data", {})
    publish_id = data.get("publish_id")
    upload_url = data.get("upload_url")

    with open(mp4, "rb") as f:
        requests.put(upload_url, data=f, headers={"Content-Type": "video/mp4"}, timeout=300).raise_for_status()

    return publish_id


# ── Instagram Reels ───────────────────────────────────────────────────────────

def upload_instagram(mp4: Path, brief: dict, plat_cfg: dict) -> str:
    token = os.getenv("INSTAGRAM_ACCESS_TOKEN")
    account_id = os.getenv("INSTAGRAM_ACCOUNT_ID")
    if not token or not account_id:
        raise EnvironmentError("INSTAGRAM_ACCESS_TOKEN and INSTAGRAM_ACCOUNT_ID must be set")

    caption = brief["description"][:plat_cfg["description_max_chars"]]

    # Step 1: Create media container
    container_resp = requests.post(
        f"https://graph.facebook.com/v19.0/{account_id}/media",
        params={
            "media_type": "REELS",
            "video_url": "",  # Requires publicly accessible URL — upload to temp storage first
            "caption": caption,
            "access_token": token,
        },
        timeout=30,
    )
    container_resp.raise_for_status()
    creation_id = container_resp.json()["id"]

    # Step 2: Publish container
    publish_resp = requests.post(
        f"https://graph.facebook.com/v19.0/{account_id}/media_publish",
        params={"creation_id": creation_id, "access_token": token},
        timeout=30,
    )
    publish_resp.raise_for_status()
    return publish_resp.json()["id"]


# ── Orchestration ─────────────────────────────────────────────────────────────

def main() -> None:
    run = run_dir()
    brief_path = run / "production_brief.json"
    mp4_path = run / "final.mp4"
    thumb_path = run / "thumbnail.jpg"

    for p in (brief_path, mp4_path, thumb_path):
        if not p.exists():
            raise FileNotFoundError(f"Required file not found: {p}")

    with open(brief_path) as f:
        brief = json.load(f)

    platform_cfg = load_platform_config()
    video_id = brief["video_id"]

    upload_order = [
        ("youtube_shorts", upload_youtube),
        ("tiktok", upload_tiktok),
        ("instagram_reels", upload_instagram),
    ]

    results = []
    for i, (platform, upload_fn) in enumerate(upload_order):
        plat_cfg = platform_cfg["platforms"][platform]
        print(f"upload {platform}...")
        try:
            if platform == "youtube_shorts":
                platform_video_id = upload_fn(mp4_path, thumb_path, brief, plat_cfg)
            else:
                platform_video_id = upload_fn(mp4_path, brief, plat_cfg)

            record = {
                "video_id": video_id,
                "platform": platform,
                "platform_video_id": platform_video_id,
                "title": brief["title"],
            }
            insert_upload_log(record)
            results.append({"platform": platform, "platform_video_id": platform_video_id, "status": "ok"})
            print(f"ok. {platform}: {platform_video_id}")
        except Exception as e:
            results.append({"platform": platform, "status": "error", "error": str(e)})
            print(f"err. {platform}: {e}")

        if i < len(upload_order) - 1:
            print(f"wait {STAGGER_SECONDS // 60}m.")
            time.sleep(STAGGER_SECONDS)

    ok = sum(1 for r in results if r.get("status") == "ok")
    print(f"a4 ok. id: {video_id}. uploaded: {ok}/{len(results)}")


if __name__ == "__main__":
    main()
