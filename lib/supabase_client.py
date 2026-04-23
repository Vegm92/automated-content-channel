"""
Shared Supabase client.
Wraps supabase-py for all DB operations used across agents.
"""

import os
from functools import lru_cache
from supabase import create_client, Client


@lru_cache(maxsize=1)
def get_client() -> Client:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        raise EnvironmentError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set")
    return create_client(url, key)


def insert_generation_log(record: dict) -> None:
    get_client().table("generation_log").insert(record).execute()


def insert_upload_log(record: dict) -> None:
    get_client().table("upload_log").insert(record).execute()


def insert_video_metrics(record: dict) -> None:
    get_client().table("video_metrics").insert(record).execute()


def get_upload_log(video_id: str) -> list[dict]:
    resp = get_client().table("upload_log").select("*").eq("video_id", video_id).execute()
    return resp.data


def get_all_tracked_videos() -> list[dict]:
    resp = get_client().table("upload_log").select("video_id, platform, platform_video_id, upload_timestamp").execute()
    return resp.data


def get_metrics_for_video(video_id: str) -> list[dict]:
    resp = get_client().table("video_metrics").select("*").eq("video_id", video_id).execute()
    return resp.data


def upsert_weekly_summary(record: dict) -> None:
    get_client().table("weekly_summaries").upsert(record).execute()
