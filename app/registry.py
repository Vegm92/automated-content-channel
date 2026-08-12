SLOTS = ["start", "character", "style", "final"]

SLOT_LABELS = {
    "start": "Start frame",
    "character": "Character",
    "style": "Style",
    "final": "Final frame",
}

_ASPECT_FULL = ["1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"]
_ASPECT_BANANA2 = _ASPECT_FULL + ["1:4", "1:8", "4:1", "8:1", "Auto"]
_ASPECT_SEEDANCE = ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9", "9:21"]
_ASPECT_VEO = ["16:9", "9:16"]
_RES_KLM = ["1k", "2k", "4k"]
_RES_VIDEO = ["720p", "1080p", "4k"]


def _select(choices, default):
    return {"type": "select", "choices": choices, "default": default}


def _number(lo, hi, default):
    return {"type": "number", "min": lo, "max": hi, "default": default}


def _bool(default):
    return {"type": "bool", "default": default}


IMAGE_MODELS = {
    "nano-banana-2-lite": {
        "label": "Nano Banana 2 Lite (Gemini 3.1 Flash Lite)",
        "family": "gemini",
        "note": "cheapest",
        "params": {"aspect_ratio": _select(_ASPECT_FULL, "9:16")},
    },
    "nano-banana-2": {
        "label": "Nano Banana 2 (Gemini 3.1 Flash)",
        "family": "gemini",
        "params": {
            "aspect_ratio": _select(_ASPECT_BANANA2, "9:16"),
            "resolution": _select(_RES_KLM, "2k"),
            "output_format": _select(["jpg", "png"], "jpg"),
        },
    },
    "nano-banana-pro": {
        "label": "Nano Banana Pro (Gemini 3 Pro Image)",
        "family": "gemini",
        "params": {
            "aspect_ratio": _select(_ASPECT_FULL, "9:16"),
            "resolution": _select(_RES_KLM, "2k"),
        },
    },
    "gpt-image-1.5": {
        "label": "GPT Image 1.5",
        "family": "gpt",
        "params": {
            "aspect_ratio": _select(["1:1", "2:3", "3:2"], "2:3"),
            "quality": _select(["low", "medium", "high"], "medium"),
        },
    },
    "gpt-image-2-text-to-image": {
        "label": "GPT Image 2",
        "family": "gpt",
        "params": {
            "aspect_ratio": _select(["auto", "1:1", "16:9", "9:16", "4:3", "3:4"], "9:16"),
            "resolution": _select(["1K", "2K", "4K"], "2K"),
            "quality": _select(["low", "medium", "high"], "medium"),
        },
    },
}


VIDEO_MODELS = {
    "veo3.1-image-to-video": {
        "label": "Veo 3.1 — image to video",
        "family": "gemini",
        "slots": ["start", "final"],
        "slot_map": {"start": "image_url", "final": "last_image"},
        "params": {
            "aspect_ratio": _select(_ASPECT_VEO, "9:16"),
            "resolution": _select(_RES_VIDEO, "720p"),
            "duration": _select([8], 8),
        },
    },
    "veo3.1-reference-to-video": {
        "label": "Veo 3.1 — reference to video",
        "family": "gemini",
        "slots": ["style"],
        "slot_map": {"style": "images_list[]"},
        "params": {
            "resolution": _select(_RES_VIDEO, "720p"),
            "duration": _select([8], 8),
            "generate_audio": _bool(True),
        },
    },
    "veo3.1-text-to-video": {
        "label": "Veo 3.1 — text to video",
        "family": "gemini",
        "slots": [],
        "slot_map": {},
        "params": {
            "aspect_ratio": _select(_ASPECT_VEO, "9:16"),
            "resolution": _select(_RES_VIDEO, "720p"),
            "duration": _select([8], 8),
        },
    },
    "gemini-omni-image-to-video": {
        "label": "Gemini Omni — image to video",
        "family": "gemini",
        "slots": ["start", "character"],
        "slot_map": {"start": "image_urls[]", "character": "character_ids[]"},
        "params": {
            "aspect_ratio": _select(_ASPECT_VEO, "9:16"),
            "resolution": _select(_RES_VIDEO, "720p"),
            "duration": _select([4, 6, 8, 10], 8),
        },
    },
    "gemini-omni-text-to-video": {
        "label": "Gemini Omni — text to video",
        "family": "gemini",
        "slots": ["character"],
        "slot_map": {"character": "character_ids[]"},
        "params": {
            "aspect_ratio": _select(_ASPECT_VEO, "9:16"),
            "resolution": _select(_RES_VIDEO, "720p"),
            "duration": _select([4, 6, 8, 10], 8),
        },
    },
    "seedance-2.5-first-last-frame": {
        "label": "Seedance 2.5 — first / last frame",
        "family": "seedance",
        "slots": ["start", "final"],
        "slot_map": {"start": "images_list[0]", "final": "images_list[1]"},
        "params": {
            "aspect_ratio": _select(_ASPECT_SEEDANCE, "9:16"),
            "duration": _number(4, 30, 5),
        },
    },
    "seedance-2.5-omni-reference": {
        "label": "Seedance 2.5 — omni reference",
        "family": "seedance",
        "slots": ["character", "style"],
        "slot_map": {"character": "images_list[]", "style": "images_list[]"},
        "params": {
            "aspect_ratio": _select(_ASPECT_SEEDANCE, "9:16"),
            "duration": _number(4, 30, 5),
        },
    },
    "seedance-2.5-image-to-video": {
        "label": "Seedance 2.5 — image to video",
        "family": "seedance",
        "slots": ["start"],
        "slot_map": {"start": "image_url"},
        "params": {
            "aspect_ratio": _select(_ASPECT_SEEDANCE, "9:16"),
            "duration": _number(4, 30, 5),
        },
    },
    "seedance-2.5-text-to-video": {
        "label": "Seedance 2.5 — text to video",
        "family": "seedance",
        "slots": [],
        "slot_map": {},
        "params": {
            "aspect_ratio": _select(_ASPECT_SEEDANCE, "9:16"),
            "duration": _number(4, 30, 5),
        },
    },
}

FAMILIES = {"gemini": "Gemini / Veo", "seedance": "Seedance"}

UPSCALE_ENDPOINT = "veo3.1-4k-video"
UPSCALABLE_PREFIX = "veo3.1-"


def route(family: str, filled: set[str]) -> str:
    filled = set(filled)
    if family == "gemini":
        if "character" in filled:
            return "gemini-omni-image-to-video" if "start" in filled else "gemini-omni-text-to-video"
        if "style" in filled:
            return "veo3.1-reference-to-video"
        if "start" in filled:
            return "veo3.1-image-to-video"
        return "veo3.1-text-to-video"
    if "character" in filled or "style" in filled:
        return "seedance-2.5-omni-reference"
    if "start" in filled and "final" in filled:
        return "seedance-2.5-first-last-frame"
    if "start" in filled:
        return "seedance-2.5-image-to-video"
    return "seedance-2.5-text-to-video"


def _supports(family: str, wanted: set[str]) -> bool:
    model = VIDEO_MODELS[route(family, wanted)]
    return wanted <= set(model["slots"])


def _reason(family: str, slot: str, filled: set[str]) -> str:
    blockers = sorted(s for s in filled if not _supports(family, {slot, s}))
    if blockers:
        names = " and ".join(SLOT_LABELS[b].lower() for b in blockers)
        return f"not available together with {names} on {FAMILIES[family]}"
    if slot == "final":
        return "needs a start frame"
    return f"not supported on {FAMILIES[family]}"


def slot_availability(family: str, filled: set[str]) -> dict:
    filled = set(filled)
    out = {}
    for slot in SLOTS:
        if slot in filled:
            out[slot] = {"enabled": True, "reason": None}
            continue
        if _supports(family, filled | {slot}):
            out[slot] = {"enabled": True, "reason": None}
        else:
            out[slot] = {"enabled": False, "reason": _reason(family, slot, filled)}
    return out


def resolve(family: str, filled: set[str]) -> dict:
    slug = route(family, filled)
    model = VIDEO_MODELS[slug]
    return {
        "slug": slug,
        "label": model["label"],
        "slots": model["slots"],
        "params": model["params"],
        "availability": slot_availability(family, filled),
    }


def build_video_payload(slug: str, prompt: str, refs: dict, params: dict) -> dict:
    model = VIDEO_MODELS[slug]
    payload = {"prompt": prompt}
    for key, spec in model["params"].items():
        if key in params and params[key] not in (None, ""):
            value = params[key]
            if spec["type"] == "number":
                value = int(value)
            elif spec["type"] == "bool":
                value = bool(value)
            elif spec["choices"] and isinstance(spec["choices"][0], int):
                value = int(value)
            payload[key] = value

    positional = {}
    for slot, target in model["slot_map"].items():
        value = refs.get(slot)
        if not value:
            continue
        values = value if isinstance(value, list) else [value]
        if target.endswith("[]"):
            payload.setdefault(target[:-2], []).extend(values)
        elif target.endswith("]"):
            name, idx = target[:-1].split("[")
            positional.setdefault(name, {})[int(idx)] = values[0]
        else:
            payload[target] = values[0]

    for name, byindex in positional.items():
        payload[name] = [byindex[i] for i in sorted(byindex)]

    return payload
