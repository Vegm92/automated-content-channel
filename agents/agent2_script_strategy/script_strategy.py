"""
Agent 2 — Script & Strategy
Reads top_brief.json from the current run directory.
Calls Claude Sonnet 4.6 to produce a full production brief JSON.
Self-checks three quality gates before writing output.
"""

import os
import sys
import json
from pathlib import Path

import anthropic

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lib.config import load_skill, load_winning_patterns, run_dir

MODEL = "claude-sonnet-4-6"


def _build_system_prompt(patterns: dict, skill_content: str) -> str:
    top_hooks = patterns.get("top_hooks", [])
    hooks_context = ""
    if top_hooks:
        hooks_context = "\n\nTop-performing hook examples (use as style reference, do not copy verbatim):\n"
        hooks_context += "\n".join(f"- {h}" for h in top_hooks[:3])

    return f"""You are a short-form video scriptwriter and director.
Your output is always a single raw JSON object. No markdown, no prose, no code fences — pure JSON only.

Use the prompt engineering guide below to inform camera presets, hook structure, lighting, and image prompts.

--- SKILL GUIDE ---
{skill_content}
--- END SKILL GUIDE ---

Output rules:
- The hook must open with a visual or a provocative statement. Never start with "In this video".
- Script structure: hook → tension/conflict → payoff → CTA.
- Voiceover must be under 45 seconds for Shorts/Reels (roughly 110 words), up to 90 seconds for YouTube (roughly 220 words).
- Shot list: 3–6 shots. Each shot must have: subject, camera_preset, duration_seconds (3–8), image_prompt.
- image_prompt must include: subject + action + lighting quality + camera style + mood adjective.
- Title: under 60 characters, core keyword in first 4 words.
- Exactly one CTA at the end of the script (subscribe or comment prompt).
- Output 10 tags.{hooks_context}"""


def _build_user_prompt(brief: dict, platform: str = "youtube_shorts") -> str:
    return f"""Produce a complete production brief for this topic brief:

{json.dumps(brief, indent=2)}

Target platform: {platform}

Output a single JSON object with this exact shape:
{{
  "video_id": "<YYYY-MM-DD-<slug>>",
  "hook": "<2-second hook line>",
  "voiceover_script": "<full script>",
  "shot_list": [
    {{
      "index": 1,
      "subject": "...",
      "camera_preset": "...",
      "duration_seconds": 5,
      "image_prompt": "..."
    }}
  ],
  "title": "...",
  "description": "...",
  "tags": ["...", "..."],
  "target_emotion": "...",
  "platform": "{platform}"
}}"""


def _quality_gates(brief: dict) -> list[str]:
    """Returns a list of gate failure messages. Empty list = all passed."""
    failures = []

    hook = brief.get("hook", "")
    if not hook or hook.lower().startswith("in this video"):
        failures.append("Hook must not start with 'In this video'")
    if len(hook) < 10:
        failures.append("Hook is too short to create an open loop")

    script = brief.get("voiceover_script", "")
    cta_markers = ["subscribe", "comment", "follow", "like and"]
    if not any(m in script.lower() for m in cta_markers):
        failures.append("No CTA found in voiceover script")

    for shot in brief.get("shot_list", []):
        if not shot.get("image_prompt", "").strip():
            failures.append(f"Shot {shot.get('index')}: image_prompt is empty")

    if len(brief.get("tags", [])) != 10:
        failures.append(f"Expected 10 tags, got {len(brief.get('tags', []))}")

    title = brief.get("title", "")
    if len(title) > 60:
        failures.append(f"Title exceeds 60 chars ({len(title)})")

    return failures


def main() -> None:
    run = run_dir()
    top_brief_path = run / "top_brief.json"
    if not top_brief_path.exists():
        raise FileNotFoundError(f"top_brief.json not found in {run}")

    with open(top_brief_path) as f:
        top_brief = json.load(f)

    patterns = load_winning_patterns()
    skill_content = load_skill(top_brief["skill_name"])

    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

    system_prompt = _build_system_prompt(patterns, skill_content)
    user_prompt = _build_user_prompt(top_brief)

    message = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )

    raw = message.content[0].text.strip()

    try:
        production_brief = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"Agent 2 produced invalid JSON: {e}\nRaw output:\n{raw}") from e

    failures = _quality_gates(production_brief)
    if failures:
        raise ValueError("Quality gate failures:\n" + "\n".join(f"  - {f}" for f in failures))

    out_path = run / "production_brief.json"
    with open(out_path, "w") as f:
        json.dump(production_brief, f, indent=2)

    print(f"a2 ok. id: {production_brief.get('video_id')}. shots: {len(production_brief.get('shot_list', []))}")


if __name__ == "__main__":
    main()
