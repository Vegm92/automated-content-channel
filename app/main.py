import json
import threading
import uuid
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import characters, muapi, registry, store

BASE = Path(__file__).resolve().parents[1]
load_dotenv(BASE / ".env")

app = FastAPI(title="Muapi Studio")
store.ensure_dirs()

JOBS: dict[str, dict] = {}
_lock = threading.Lock()


def _set(job_id: str, **fields) -> None:
    with _lock:
        JOBS[job_id].update(fields)


def _start(target, *args) -> str:
    job_id = uuid.uuid4().hex[:12]
    JOBS[job_id] = {"id": job_id, "status": "running", "result": None, "error": None}

    def wrapper():
        try:
            _set(job_id, status="done", result=target(*args))
        except Exception as exc:
            _set(job_id, status="error", error=str(exc))

    threading.Thread(target=wrapper, daemon=True).start()
    return job_id


def _run_generation(kind: str, endpoint: str, payload: dict, meta: dict) -> dict:
    submitted = muapi.submit(endpoint, payload)
    result = muapi.poll(submitted["request_id"])
    return store.save_generation(
        kind,
        result["url"],
        payload.get("prompt", ""),
        {
            **meta,
            "endpoint": endpoint,
            "params": {k: v for k, v in payload.items() if k != "prompt"},
            "request_id": submitted["request_id"],
            "cost": round(result["cost"] or submitted["cost"], 4),
        },
    )


def _run_upscale(source: dict) -> dict:
    submitted = muapi.submit(registry.UPSCALE_ENDPOINT, {"request_id": source["request_id"]})
    result = muapi.poll(submitted["request_id"])
    return store.save_generation(
        "video",
        result["url"],
        source.get("prompt", ""),
        {
            "endpoint": registry.UPSCALE_ENDPOINT,
            "family": source.get("family"),
            "params": {"resolution": "4k"},
            "request_id": submitted["request_id"],
            "cost": round(result["cost"] or submitted["cost"], 4),
            "upscaled_from": source["id"],
        },
    )


@app.get("/api/models")
def models():
    return {
        "image": registry.IMAGE_MODELS,
        "video": registry.VIDEO_MODELS,
        "families": registry.FAMILIES,
        "slots": registry.SLOTS,
        "slot_labels": registry.SLOT_LABELS,
    }


@app.get("/api/video/resolve")
def resolve(family: str, filled: str = ""):
    if family not in registry.FAMILIES:
        raise HTTPException(400, f"unknown family: {family}")
    chosen = {s for s in filled.split(",") if s in registry.SLOTS}
    return registry.resolve(family, chosen)


@app.get("/api/balance")
def balance():
    try:
        return {"balance": muapi.balance()}
    except muapi.MuapiError as exc:
        raise HTTPException(502, str(exc))


@app.post("/api/generate/image")
async def generate_image(payload: dict):
    model = payload.get("model")
    if model not in registry.IMAGE_MODELS:
        raise HTTPException(400, f"unknown image model: {model}")
    prompt = (payload.get("prompt") or "").strip()
    if not prompt:
        raise HTTPException(400, "prompt is required")

    spec = registry.IMAGE_MODELS[model]
    body = {"prompt": prompt}
    for key, param in spec["params"].items():
        value = (payload.get("params") or {}).get(key)
        if value not in (None, ""):
            body[key] = value

    job = _start(_run_generation, "image", model, body, {"model": model, "family": spec["family"]})
    return {"job_id": job}


@app.post("/api/generate/video")
async def generate_video(payload: dict):
    family = payload.get("family")
    if family not in registry.FAMILIES:
        raise HTTPException(400, f"unknown family: {family}")
    prompt = (payload.get("prompt") or "").strip()
    if not prompt:
        raise HTTPException(400, "prompt is required")

    refs = {k: v for k, v in (payload.get("refs") or {}).items() if v}
    resolved = registry.resolve(family, set(refs))
    unsupported = set(refs) - set(resolved["slots"])
    if unsupported:
        raise HTTPException(400, f"{resolved['slug']} does not accept: {', '.join(sorted(unsupported))}")

    hosted = {}
    for slot, value in refs.items():
        if slot == "character":
            hosted[slot] = value
            continue
        name, data = store.read_ref(value)
        hosted[slot] = muapi.upload(name, data, "image/png")

    body = registry.build_video_payload(resolved["slug"], prompt, hosted, payload.get("params") or {})
    job = _start(
        _run_generation,
        "video",
        resolved["slug"],
        body,
        {"model": resolved["slug"], "family": family, "refs": refs},
    )
    return {"job_id": job, "endpoint": resolved["slug"]}


@app.post("/api/upscale/{gen_id}")
async def upscale(gen_id: str):
    source = store.get_generation(gen_id)
    if not source:
        raise HTTPException(404, "generation not found")
    if not str(source.get("endpoint", "")).startswith(registry.UPSCALABLE_PREFIX):
        raise HTTPException(400, "only Veo 3.1 generations can be upscaled")
    if not source.get("request_id"):
        raise HTTPException(400, "generation has no request_id")
    return {"job_id": _start(_run_upscale, source)}


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(404, "unknown job")
    return job


@app.post("/api/refs")
async def upload_ref(file: UploadFile):
    return store.save_ref(file.filename or "ref.png", await file.read())


@app.get("/api/refs")
def refs():
    return store.list_refs()


@app.get("/api/characters")
def get_characters():
    return characters.listing()


@app.post("/api/characters")
async def create_character(payload: dict):
    name = (payload.get("name") or "").strip()
    description = (payload.get("description") or "").strip()
    paths = payload.get("images") or []
    if not name or not description or not paths:
        raise HTTPException(400, "name, description and at least one image are required")

    urls = []
    for path in paths:
        filename, data = store.read_ref(path)
        urls.append(muapi.upload(filename, data, "image/png"))
    return {"job_id": _start(characters.register, name, description, urls)}


@app.get("/api/generations")
def generations():
    return store.list_generations()


@app.get("/")
def index():
    return FileResponse(BASE / "app" / "static" / "index.html")


@app.exception_handler(muapi.MuapiError)
async def muapi_error(request, exc):
    return JSONResponse(status_code=502, content={"detail": str(exc)})


app.mount("/generations", StaticFiles(directory=store.GENERATIONS), name="generations")
app.mount("/static", StaticFiles(directory=BASE / "app" / "static"), name="static")
