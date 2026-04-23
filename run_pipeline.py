"""
Main pipeline runner — invoked by n8n Execute Command nodes, or manually.
Usage:
  python run_pipeline.py daily      # Run agents 1→2→3→4
  python run_pipeline.py analytics  # Run agent 5 (weekly)
  python run_pipeline.py agent1     # Run a single agent (for testing)
  python run_pipeline.py agent2
  python run_pipeline.py agent3
  python run_pipeline.py agent4
  python run_pipeline.py agent5
"""

import sys
import subprocess
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE = Path(__file__).resolve().parent

AGENTS = {
    "agent1": BASE / "agents/agent1_trend_scout/trend_scout.py",
    "agent2": BASE / "agents/agent2_script_strategy/script_strategy.py",
    "agent3_visuals": BASE / "agents/agent3_visual_production/visual_production.py",
    "agent3_assemble": BASE / "agents/agent3_visual_production/assemble.py",
    "agent3_thumbnail": BASE / "agents/agent3_visual_production/thumbnail.py",
    "agent4": BASE / "agents/agent4_post_schedule/post_schedule.py",
    "agent5": BASE / "agents/agent5_analytics/analytics.py",
}


def run(script: Path) -> None:
    print(f"run: {script.name}")
    result = subprocess.run(["python", str(script)], check=True)
    if result.returncode != 0:
        raise SystemExit(f"{script.name} exited with code {result.returncode}")


def daily() -> None:
    run(AGENTS["agent1"])
    run(AGENTS["agent2"])
    run(AGENTS["agent3_visuals"])
    run(AGENTS["agent3_assemble"])
    run(AGENTS["agent3_thumbnail"])
    run(AGENTS["agent4"])


def analytics() -> None:
    run(AGENTS["agent5"])


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "daily"

    if cmd == "daily":
        daily()
    elif cmd == "analytics":
        analytics()
    elif cmd in AGENTS:
        run(AGENTS[cmd])
    else:
        print(f"Unknown command: {cmd}")
        print(__doc__)
        sys.exit(1)
