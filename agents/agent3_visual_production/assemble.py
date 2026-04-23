"""
Agent 3 — Assembly step
1. Runs VibeVoice CLI to generate voiceover.wav from the script
2. Concatenates all clips with ffmpeg (0.3s fade transitions)
3. Mixes voiceover + background music onto the video
Outputs: final.mp4 in the run directory.
"""

import os
import sys
import json
import subprocess
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lib.config import load_platform_config, run_dir

VIBEVOICE_SCRIPT = os.getenv("VIBEVOICE_DEMO_SCRIPT", "demo/realtime_model_inference_from_file.py")
VIBEVOICE_MODEL = os.getenv("VIBEVOICE_MODEL_PATH", "microsoft/VibeVoice-Realtime-0.5B")
VIBEVOICE_SPEAKER = os.getenv("VIBEVOICE_SPEAKER", "Emma")
BG_MUSIC = os.getenv("BACKGROUND_MUSIC_PATH", "assets/background.mp3")


def generate_voiceover(script: str, output_path: Path) -> Path:
    """Write script to a temp file, invoke VibeVoice CLI, return path to .wav."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write(script)
        script_file = f.name

    result = subprocess.run(
        [
            "python", VIBEVOICE_SCRIPT,
            "--model_path", VIBEVOICE_MODEL,
            "--txt_path", script_file,
            "--speaker_name", VIBEVOICE_SPEAKER,
            "--output_dir", str(output_path.parent),
            "--device", "cuda",
        ],
        capture_output=True,
        text=True,
    )
    Path(script_file).unlink(missing_ok=True)

    if result.returncode != 0:
        raise RuntimeError(f"VibeVoice failed:\n{result.stderr}")

    # VibeVoice writes output.wav to output_dir by default
    wav = output_path.parent / "output.wav"
    if not wav.exists():
        raise FileNotFoundError(f"VibeVoice did not produce output.wav in {output_path.parent}")
    wav.rename(output_path)
    return output_path


def build_concat_filter(clips: list[dict], fade: float) -> tuple[str, str]:
    """
    Build ffmpeg filter_complex for xfade transitions between clips.
    Returns (filter_complex_str, final_output_label).
    """
    if len(clips) == 1:
        return "", "[0:v]"

    parts = []
    prev_label = "[0:v]"
    offset = 0.0

    for i in range(1, len(clips)):
        duration_prev = clips[i - 1]["duration_seconds"]
        offset += duration_prev - fade
        out_label = f"[v{i}]"
        parts.append(
            f"{prev_label}[{i}:v]xfade=transition=fade:duration={fade}:offset={offset}{out_label}"
        )
        prev_label = out_label

    return ";".join(parts), prev_label


def assemble(run: Path, brief: dict, clips: list[dict], assembly_cfg: dict) -> Path:
    fade = assembly_cfg.get("fade_duration_seconds", 0.3)
    vcodec = assembly_cfg.get("video_codec", "libx264")
    acodec = assembly_cfg.get("audio_codec", "aac")
    music_vol = assembly_cfg.get("music_volume", 0.15)
    voice_vol = assembly_cfg.get("voiceover_volume", 1.0)

    voiceover_path = run / "voiceover.wav"
    script_text = brief.get("voiceover_script", "")
    print("voiceover...")
    generate_voiceover(script_text, voiceover_path)

    silent_video = run / "silent_concat.mp4"
    final_mp4 = run / "final.mp4"

    # ── Step 1: Concatenate clips with xfade ─────────────────────────────────
    inputs = []
    for c in clips:
        inputs += ["-i", c["clip_path"]]

    filter_str, final_v_label = build_concat_filter(clips, fade)

    if filter_str:
        concat_cmd = (
            ["ffmpeg", "-y"]
            + inputs
            + ["-filter_complex", filter_str, "-map", final_v_label,
               "-c:v", vcodec, "-preset", "fast", str(silent_video)]
        )
    else:
        concat_cmd = (
            ["ffmpeg", "-y"]
            + inputs
            + ["-c:v", vcodec, "-preset", "fast", str(silent_video)]
        )

    result = subprocess.run(concat_cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg concat failed:\n{result.stderr}")

    # ── Step 2: Mix voiceover + music onto video ──────────────────────────────
    bg_music_path = Path(BG_MUSIC)
    if bg_music_path.exists():
        audio_filter = (
            f"[1:a]volume={voice_vol}[voice];"
            f"[2:a]volume={music_vol}[music];"
            f"[voice][music]amix=inputs=2:duration=first[aout]"
        )
        mix_cmd = [
            "ffmpeg", "-y",
            "-i", str(silent_video),
            "-i", str(voiceover_path),
            "-i", str(bg_music_path),
            "-filter_complex", audio_filter,
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", acodec,
            "-shortest", str(final_mp4),
        ]
    else:
        # No background music file — just attach voiceover
        mix_cmd = [
            "ffmpeg", "-y",
            "-i", str(silent_video),
            "-i", str(voiceover_path),
            "-map", "0:v", "-map", "1:a",
            "-c:v", "copy", "-c:a", acodec,
            "-shortest", str(final_mp4),
        ]

    result = subprocess.run(mix_cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg audio mix failed:\n{result.stderr}")

    silent_video.unlink(missing_ok=True)
    return final_mp4


def main() -> None:
    run = run_dir()

    brief_path = run / "production_brief.json"
    manifest_path = run / "clips_manifest.json"

    for p in (brief_path, manifest_path):
        if not p.exists():
            raise FileNotFoundError(f"Required file not found: {p}")

    with open(brief_path) as f:
        brief = json.load(f)
    with open(manifest_path) as f:
        clips = json.load(f)

    platform_cfg = load_platform_config()
    assembly_cfg = platform_cfg.get("assembly", {})

    final_mp4 = assemble(run, brief, clips, assembly_cfg)

    print(f"a3 assemble ok. id: {brief.get('video_id')}. out: {final_mp4.name}")


if __name__ == "__main__":
    main()
