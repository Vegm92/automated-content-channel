"""
Agent 3 — Visual Production (image + animation loop)
Reads production_brief.json. For each shot:
  1. Generates an image via Muapi /api/v1/generate
  2. Animates it via Muapi /api/v1/generate_wan_ai_effects
  3. Polls until completed
Writes clips_manifest.json listing all output clip URLs + local paths.
"""

import os
import sys
import json
import requests
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lib.config import load_platform_config, run_dir
from lib.muapi_client import generate_image, generate_animation, poll_result


def download_clip(url: str, dest: Path) -> Path:
    resp = requests.get(url, timeout=120, stream=True)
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

    platform_cfg = load_platform_config()
    muapi_cfg = platform_cfg.get("muapi", {})
    platform = brief.get("platform", "youtube_shorts")
    plat_cfg = platform_cfg["platforms"].get(platform, platform_cfg["platforms"]["youtube_shorts"])

    aspect_ratio = plat_cfg["aspect_ratio"]
    image_model = muapi_cfg.get("image_model", "flux-dev")
    poll_interval = muapi_cfg.get("poll_interval_ms", 500)
    poll_timeout = muapi_cfg.get("poll_timeout_seconds", 300)

    video_id = brief["video_id"]
    clips_dir = run / "clips"
    clips_dir.mkdir(exist_ok=True)

    clips_manifest = []

    for shot in brief["shot_list"]:
        index = shot["index"]
        prompt = shot["image_prompt"]
        camera_preset = shot["camera_preset"]
        duration = shot["duration_seconds"]

        print(f"s{index} img...")
        img_result = generate_image(prompt, video_id, index, model=image_model)
        image_url = img_result.get("output_url") or img_result.get("image_url")
        if not image_url:
            raise RuntimeError(f"No image URL returned for shot {index}: {img_result}")

        print(f"s{index} anim: {camera_preset}")
        request_id = generate_animation(
            image_url=image_url,
            camera_preset=camera_preset,
            prompt=prompt,
            aspect_ratio=aspect_ratio,
            resolution="720p",
            duration=min(10, max(5, round(duration / 5) * 5)),
            video_id=video_id,
            shot_index=index,
        )

        print(f"s{index} poll...")
        clip_url = poll_result(
            request_id=request_id,
            video_id=video_id,
            shot_index=index,
            interval_ms=poll_interval,
            timeout_seconds=poll_timeout,
        )

        clip_path = clips_dir / f"shot_{index:02d}.mp4"
        print(f"s{index} dl ok.")
        download_clip(clip_url, clip_path)

        clips_manifest.append({
            "index": index,
            "clip_url": clip_url,
            "clip_path": str(clip_path),
            "duration_seconds": duration,
            "camera_preset": camera_preset,
        })

    manifest_path = run / "clips_manifest.json"
    with open(manifest_path, "w") as f:
        json.dump(clips_manifest, f, indent=2)

    print(f"a3 visuals ok. id: {video_id}. clips: {len(clips_manifest)}")


if __name__ == "__main__":
    main()
