"""
Shared Muapi.ai API client.
All video generation and animation calls go through this module.
Appends every request to logs/generation_log.json for traceability.
"""

import os
import json
import time
import requests
from datetime import datetime, timezone
from pathlib import Path

MUAPI_BASE = "https://api.muapi.ai/api/v1"
LOGS_DIR = Path(os.getenv("LOGS_DIR", "logs"))
GENERATION_LOG = LOGS_DIR / "generation_log.json"


def _headers() -> dict:
    key = os.getenv("MUAPI_API_KEY")
    if not key:
        raise EnvironmentError("MUAPI_API_KEY is not set")
    return {"x-api-key": key, "Content-Type": "application/json"}


def _log_request(request_id: str, output_url: str | None, video_id: str, shot_index: int, status: str) -> None:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log = []
    if GENERATION_LOG.exists():
        with open(GENERATION_LOG) as f:
            try:
                log = json.load(f)
            except json.JSONDecodeError:
                log = []
    log.append({
        "request_id": request_id,
        "output_url": output_url,
        "video_id": video_id,
        "shot_index": shot_index,
        "status": status,
        "logged_at": datetime.now(timezone.utc).isoformat(),
    })
    with open(GENERATION_LOG, "w") as f:
        json.dump(log, f, indent=2)


def generate_image(prompt: str, video_id: str, shot_index: int, model: str = "flux-dev") -> dict:
    """
    POST /api/v1/flux-dev-image  (9:16 portrait for Shorts/Reels)
    Returns: { request_id, output_url }
    Retries once with a simplified prompt on failure.
    """
    payload = {"prompt": prompt, "width": 608, "height": 1080}
    for attempt in range(2):
        resp = requests.post(f"{MUAPI_BASE}/flux-dev-image", json=payload, headers=_headers(), timeout=60)
        if resp.status_code == 200:
            data = resp.json()
            request_id = data.get("request_id", "")
            output_url = data.get("output_url")
            _log_request(request_id, output_url, video_id, shot_index, "image_generated")
            return data
        if attempt == 0:
            prompt = prompt.split(".")[0]
        else:
            raise RuntimeError(
                f"Muapi generate_image failed (shot {shot_index}): "
                f"HTTP {resp.status_code} — {resp.text}"
            )


def generate_animation(image_url: str, camera_preset: str, prompt: str, aspect_ratio: str,
                        resolution: str, duration: int, video_id: str, shot_index: int) -> str:
    """
    POST /api/v1/generate_wan_ai_effects
    resolution: '480p' or '720p' only. duration: 5 or 10 only.
    Returns the request_id to poll.
    """
    # Clamp to API-allowed enums
    resolution = "720p" if resolution not in ("480p", "720p") else resolution
    duration = 5 if duration not in (5, 10) else duration
    payload = {
        "prompt": prompt,
        "image_url": image_url,
        "name": camera_preset,
        "aspect_ratio": aspect_ratio,
        "resolution": resolution,
        "duration": duration,
    }
    resp = requests.post(
        f"{MUAPI_BASE}/generate_wan_ai_effects",
        json=payload,
        headers=_headers(),
        timeout=60,
    )
    if resp.status_code != 200:
        raise RuntimeError(
            f"Muapi generate_animation failed (shot {shot_index}): "
            f"HTTP {resp.status_code} — {resp.text}"
        )
    data = resp.json()
    request_id = data.get("request_id", "")
    _log_request(request_id, None, video_id, shot_index, "animation_queued")
    return request_id


def poll_result(request_id: str, video_id: str, shot_index: int,
                interval_ms: int = 500, timeout_seconds: int = 300) -> str:
    """
    GET /api/v1/predictions/{request_id}/result
    Polls until status == 'completed'. Returns the output URL.
    """
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        resp = requests.get(
            f"{MUAPI_BASE}/predictions/{request_id}/result",
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code != 200:
            raise RuntimeError(
                f"Muapi poll_result error (shot {shot_index}): "
                f"HTTP {resp.status_code} — {resp.text}"
            )
        data = resp.json()
        status = data.get("status")
        if status == "completed":
            output_url = data.get("output_url", "")
            _log_request(request_id, output_url, video_id, shot_index, "animation_completed")
            return output_url
        if status == "failed":
            raise RuntimeError(f"Muapi prediction {request_id} failed for shot {shot_index}")
        time.sleep(interval_ms / 1000)
    raise TimeoutError(f"Muapi prediction {request_id} timed out after {timeout_seconds}s")
