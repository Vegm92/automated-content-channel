import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import muapi

BASE = Path(__file__).resolve().parents[1]
GENERATIONS = BASE / "generations"
REFS = GENERATIONS / "refs"
CHARACTERS_FILE = GENERATIONS / "characters.json"

_EXT = {"jpg": ".jpg", "jpeg": ".jpg", "png": ".png", "webp": ".webp", "mp4": ".mp4", "mov": ".mov"}


def ensure_dirs() -> None:
    REFS.mkdir(parents=True, exist_ok=True)


def _slug(text: str, limit: int = 40) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (s[:limit].rstrip("-")) or "untitled"


def _ext_from_url(url: str, kind: str) -> str:
    tail = url.split("?")[0].rsplit(".", 1)
    if len(tail) == 2 and tail[1].lower() in _EXT:
        return _EXT[tail[1].lower()]
    return ".mp4" if kind == "video" else ".jpg"


def save_generation(kind: str, url: str, prompt: str, meta: dict) -> dict:
    ensure_dirs()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    name = f"{stamp}-{_slug(prompt)}{_ext_from_url(url, kind)}"
    path = GENERATIONS / name
    path.write_bytes(muapi.download(url))

    sidecar = {
        "id": name,
        "kind": kind,
        "file": name,
        "prompt": prompt,
        "source_url": url,
        "created_at": datetime.now(timezone.utc).isoformat(),
        **meta,
    }
    path.with_suffix(path.suffix + ".json").write_text(
        json.dumps(sidecar, indent=2), encoding="utf-8"
    )
    return sidecar


def list_generations() -> list[dict]:
    ensure_dirs()
    items = []
    for sidecar in GENERATIONS.glob("*.json"):
        if sidecar.name == CHARACTERS_FILE.name:
            continue
        try:
            items.append(json.loads(sidecar.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            continue
    items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return items


def get_generation(gen_id: str) -> dict | None:
    for item in list_generations():
        if item.get("id") == gen_id:
            return item
    return None


def save_ref(filename: str, data: bytes) -> dict:
    ensure_dirs()
    suffix = Path(filename).suffix.lower() or ".png"
    name = f"{uuid.uuid4().hex[:8]}-{_slug(Path(filename).stem, 24)}{suffix}"
    (REFS / name).write_bytes(data)
    return {"name": name, "path": f"refs/{name}"}


def list_refs() -> list[dict]:
    ensure_dirs()
    files = [p for p in REFS.iterdir() if p.is_file() and p.suffix.lower() != ".json"]
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return [{"name": p.name, "path": f"refs/{p.name}"} for p in files]


def read_ref(path: str) -> tuple[str, bytes]:
    name = Path(path).name
    target = REFS / name
    if not target.is_file():
        raise FileNotFoundError(f"reference not found: {name}")
    return name, target.read_bytes()


def load_characters() -> list[dict]:
    ensure_dirs()
    if not CHARACTERS_FILE.exists():
        return []
    try:
        return json.loads(CHARACTERS_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []


def save_character(entry: dict) -> dict:
    characters = load_characters()
    characters.append(entry)
    CHARACTERS_FILE.write_text(json.dumps(characters, indent=2), encoding="utf-8")
    return entry
