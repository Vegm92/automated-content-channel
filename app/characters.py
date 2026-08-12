from datetime import datetime, timezone

from . import muapi, store

ENDPOINT = "gemini-omni-character"


def _extract_id(raw: dict) -> str | None:
    for key in ("character_id", "characterId", "id"):
        value = raw.get(key)
        if isinstance(value, str) and value:
            return value
    outputs = raw.get("outputs") or []
    for item in outputs:
        if isinstance(item, str) and not item.startswith("http"):
            return item
        if isinstance(item, dict):
            for key in ("character_id", "id"):
                if item.get(key):
                    return str(item[key])
    return None


def register(name: str, description: str, image_urls: list[str]) -> dict:
    submitted = muapi.submit(
        ENDPOINT,
        {"descriptions": description, "images_list": image_urls, "character_name": name},
    )
    result = muapi.poll(submitted["request_id"])
    raw = result["raw"]
    character_id = _extract_id(raw) or submitted["request_id"]

    entry = {
        "name": name,
        "character_id": character_id,
        "description": description,
        "image_urls": image_urls,
        "request_id": submitted["request_id"],
        "cost": round(result["cost"] or submitted["cost"], 4),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "raw": raw,
    }
    store.save_character(entry)
    return entry


def listing() -> list[dict]:
    return [
        {k: v for k, v in c.items() if k != "raw"}
        for c in store.load_characters()
    ]
