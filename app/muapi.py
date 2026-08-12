import os
import time

import requests

BASE = "https://api.muapi.ai/api/v1"
PENDING = {"processing", "pending", "queued", "starting"}


class MuapiError(RuntimeError):
    pass


def _key() -> str:
    key = os.getenv("MUAPI_API_KEY")
    if not key:
        raise MuapiError("MUAPI_API_KEY is not set. Add it to .env and restart.")
    return key


def _check(resp, what: str):
    if resp.status_code != 200:
        raise MuapiError(f"{what} failed: HTTP {resp.status_code} — {resp.text[:400]}")
    return resp.json()


def _cost(resp, body: dict | None = None) -> float:
    if body and isinstance(body.get("cost"), dict):
        return float(body["cost"].get("amount_usd") or 0.0)
    return float(resp.headers.get("X-Muapi-Cost-Usd") or 0.0)


def submit(endpoint: str, payload: dict) -> dict:
    resp = requests.post(
        f"{BASE}/{endpoint}",
        json=payload,
        headers={"x-api-key": _key(), "Content-Type": "application/json"},
        timeout=90,
    )
    body = _check(resp, f"submit {endpoint}")
    request_id = body.get("request_id") or body.get("id")
    if not request_id:
        raise MuapiError(f"submit {endpoint} returned no request_id: {body}")
    return {"request_id": request_id, "cost": _cost(resp, body)}


def poll(request_id: str, interval: float = 1.0, timeout: int = 900) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        resp = requests.get(
            f"{BASE}/predictions/{request_id}/result",
            headers={"x-api-key": _key()},
            timeout=60,
        )
        body = _check(resp, "poll")
        status = body.get("status")
        if status == "completed":
            outputs = body.get("outputs") or []
            if not outputs:
                raise MuapiError(f"prediction {request_id} completed with no outputs")
            return {"url": outputs[0], "outputs": outputs, "cost": _cost(resp, body), "raw": body}
        if status not in PENDING:
            raise MuapiError(f"prediction {request_id} {status}: {body.get('error') or body}")
        time.sleep(interval)
    raise MuapiError(f"prediction {request_id} timed out after {timeout}s")


def upload(filename: str, data: bytes, content_type: str) -> str:
    resp = requests.post(
        f"{BASE}/upload_file",
        files={"file": (filename, data, content_type)},
        headers={"x-api-key": _key()},
        timeout=120,
    )
    body = _check(resp, "upload_file")
    url = body.get("url")
    if not url:
        raise MuapiError(f"upload_file returned no url: {body}")
    return url


def download(url: str) -> bytes:
    resp = requests.get(url, timeout=300)
    if resp.status_code != 200:
        raise MuapiError(f"download failed: HTTP {resp.status_code}")
    return resp.content


def balance() -> float:
    resp = requests.get(f"{BASE}/account/balance", headers={"x-api-key": _key()}, timeout=30)
    return float(_check(resp, "balance").get("balance") or 0.0)
