"""Key routes: the model provider's API key (bring your own key): status, save, test, remove.

These were the key routes of `voice/routes.py` in Second Brain GD, under `/voice`; the speech routes stayed there."""
from __future__ import annotations

import urllib.error
import urllib.request
from typing import Any, Callable

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from archivist import database
from archivist.events import utc_now
from archivist.paths import Layout
from archivist import keystore as secrets
from archivist.assistant import core as assistant

MODELS_URL = "https://api.openai.com/v1/models/"


class KeyIn(BaseModel):
    api_key: str = Field(min_length=20, max_length=400)


def verify_key(api_key: str, model: str) -> dict[str, Any]:
    """Free check: can this key see this model? (GET /v1/models/{model})"""
    req = urllib.request.Request(MODELS_URL + model, headers={"Authorization": f"Bearer {api_key}"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return {"ok": True, "status": resp.status, "message": f"Key accepted, {model} available."}
    except urllib.error.HTTPError as exc:
        messages = {401: "OpenAI rejected this key (401). Check that it was copied entirely.",
                    403: "This key has no access to the API (403). Check the project's permissions.",
                    404: f"The key works, but the model {model} is not available to this account (404).",
                    429: "OpenAI says the quota or rate limit is exceeded (429). Check billing."}
        return {"ok": False, "status": exc.code, "message": messages.get(exc.code, f"OpenAI answered HTTP {exc.code}.")}
    except OSError as exc:
        return {"ok": False, "status": 0, "message": f"Cannot reach OpenAI: {exc.__class__.__name__}. Check the connection."}


def make_router(layout: Layout, auth: Callable[..., None], on_key_saved: Callable[[], None] | None = None) -> APIRouter:
    r = APIRouter(prefix="/keys")

    def check_model() -> str:
        """The model the key is checked against: the one the archivist files with."""
        with database.session(layout.database) as conn:
            return str(assistant.settings(conn)["assistant_classify_model"])

    def record(stage: str, status: str, message: str, **details: Any) -> None:
        with database.session(layout.database) as conn:
            database.record_event(conn, {"timestamp": utc_now(), "component": "keys", "stage": stage,
                                         "status": status, "message": message, "details": details or None})

    def status_payload() -> dict[str, Any]:
        info = secrets.info(layout, "openai")
        return {"configured": info.configured, "source": info.source, "backend": info.backend, "hint": info.hint,
                "model": check_model(), "provider": "openai", "brain_only": secrets.brain_only()}

    @r.get("/openai", dependencies=[Depends(auth)])
    def get_status() -> dict[str, Any]:
        return status_payload()

    @r.put("/openai", dependencies=[Depends(auth)])
    def put_key(body: KeyIn) -> dict[str, Any]:
        key = body.api_key.strip()
        if not key.isascii() or not key.isprintable() or " " in key or not key:
            # before it goes in a header: the library's own error would repeat it, and the engine's log with it
            raise HTTPException(status_code=422, detail="This is not a key: it holds a space, a line break or a "
                                                        "character no key has. Copy it again.")
        check = verify_key(key, check_model())
        if not check["ok"] and check["status"] in (401, 403):
            record("key", "error", "OpenAI key rejected", http_status=check["status"])
            raise HTTPException(status_code=422, detail=check["message"])
        where = secrets.store(layout, "openai", key)
        record("key", "ok" if check["ok"] else "warning",
               f"OpenAI key saved ({where})" + ("" if check["ok"] else f"; check: {check['message']}"))
        if on_key_saved is not None:
            on_key_saved()  # what waited in the Inbox for a model is filed now, in the background
        return {**status_payload(), "check": check}

    @r.post("/openai/test", dependencies=[Depends(auth)])
    def test_key() -> dict[str, Any]:
        key, _ = secrets.get(layout, "openai")
        if not key:
            raise HTTPException(status_code=404, detail="No OpenAI key configured.")
        return verify_key(key, check_model())

    @r.delete("/openai", dependencies=[Depends(auth)])
    def delete_key() -> dict[str, Any]:
        secrets.delete(layout, "openai")
        record("key", "ok", "OpenAI key removed")
        return status_payload()

    return r
