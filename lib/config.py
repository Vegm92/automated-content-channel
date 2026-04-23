"""
Shared config helpers.
Reads platform_config.json, winning_patterns.json, and Higgsfield skill files.
All agents use these — never hardcode platform rules inline.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

_SKILLS_DIR = Path.home() / ".claude" / "skills"

_BASE = Path(__file__).resolve().parents[1]
_CONFIG_DIR = _BASE / os.getenv("CONFIG_DIR", "config")
_RUNS_DIR = _BASE / os.getenv("RUNS_DIR", "runs")


def load_platform_config() -> dict:
    path = _CONFIG_DIR / "platform_config.json"
    with open(path) as f:
        return json.load(f)


def load_winning_patterns() -> dict:
    path = _CONFIG_DIR / "winning_patterns.json"
    with open(path) as f:
        return json.load(f)


def save_winning_patterns(data: dict) -> None:
    path = _CONFIG_DIR / "winning_patterns.json"
    data["updated_at"] = datetime.now(timezone.utc).isoformat()
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def load_skill(skill_name: str) -> str:
    """Return the full text of a Higgsfield SKILL.md file by skill directory name."""
    path = _SKILLS_DIR / skill_name / "SKILL.md"
    if not path.exists():
        raise FileNotFoundError(
            f"Skill '{skill_name}' not found at {path}. "
            "Run the Higgsfield installer to install skills."
        )
    return path.read_text(encoding="utf-8")


def run_dir(date_str: str | None = None) -> Path:
    """Return (and create) the dated run folder, e.g. runs/2026-04-10/"""
    if not date_str:
        date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    d = _RUNS_DIR / date_str
    d.mkdir(parents=True, exist_ok=True)
    return d
