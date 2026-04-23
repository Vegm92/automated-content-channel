"""
Agent 3 — Thumbnail generation
Calls Ideogram v2 to generate a thumbnail with the video title embedded.
Exports thumbnail.jpg at 1280×720.
"""

import os
import sys
import json
import requests
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lib.config import run_dir

IDEOGRAM_BASE = "https://api.ideogram.ai"


def _headers() -> dict:
    key = os.getenv("IDEOGRAM_API_KEY")
    if not key:
        raise EnvironmentError("IDEOGRAM_API_KEY is not set")
    return {"Api-Key": key, "Content-Type": "application/json"}


def generate_thumbnail(title: str, topic: str, emotion: str) -> str:
    """
    POST /generate to Ideogram v2.
    Returns the URL of the generated image.
    """
    prompt = (
        f'Cinematic thumbnail image for a short-form video titled "{title}". '
        f"Topic: {topic}. Mood: {emotion}. "
        f"Bold text overlay with the title. High contrast, eye-catching, "
        f"professional photography style, dramatic lighting."
    )
    payload = {
        "image_request": {
            "prompt": prompt,
            "model": "V_2",
            "aspect_ratio": "ASPECT_16_9",
            "style_type": "REALISTIC",
            "negative_prompt": "blurry, low quality, amateur, text errors",
        }
    }
    resp = requests.post(f"{IDEOGRAM_BASE}/generate", json=payload, headers=_headers(), timeout=60)
    if resp.status_code != 200:
        raise RuntimeError(f"Ideogram generate failed: HTTP {resp.status_code} — {resp.text}")

    data = resp.json()
    images = data.get("data", [])
    if not images:
        raise RuntimeError("Ideogram returned no images")
    return images[0]["url"]


def download_thumbnail(url: str, dest: Path) -> Path:
    resp = requests.get(url, timeout=60, stream=True)
    resp.raise_for_status()
    with open(dest, "wb") as f:
        for chunk in resp.iter_content(chunk_size=8192):
            f.write(chunk)
    return dest


def main() -> None:
    run = run_dir()
    brief_path = run / "production_brief.json"
    if not brief_path.exists():
        raise FileNotFoundError(f"production_brief.json not found in {run}")

    with open(brief_path) as f:
        brief = json.load(f)

    title = brief.get("title", "")
    topic = brief.get("shot_list", [{}])[0].get("subject", "")
    emotion = brief.get("target_emotion", "curiosity")

    print("thumb...")
    img_url = generate_thumbnail(title, topic, emotion)

    thumb_path = run / "thumbnail.jpg"
    download_thumbnail(img_url, thumb_path)

    print(f"a3 thumb ok. id: {brief.get('video_id')}")


if __name__ == "__main__":
    main()
