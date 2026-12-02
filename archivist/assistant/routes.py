"""Assistant HTTP routes (all behind the local token)."""
from __future__ import annotations

from typing import Any, Callable, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from archivist import brain, database
from archivist.assistant import core
from archivist.assistant import llm
from archivist.assistant.llm import LLMError, make_client
from archivist.paths import Layout
from archivist import keystore as secrets


class SettingsIn(BaseModel):
    chat_model: str | None = Field(default=None, max_length=60)
    classify_model: str | None = Field(default=None, max_length=60)
    review_model: str | None = Field(default=None, max_length=60)
    review_effort: Literal["", "low", "medium", "high", "xhigh"] | None = None
    voice: str | None = Field(default=None, max_length=30)
    auto_classify: bool | None = None
    ocr_mode: Literal["local", "ai"] | None = None
    web_access: bool | None = None
    language: Literal["en", "fr"] | None = None  # the FR / EN switch at the top of the app


def make_router(layout: Layout, auth: Callable[..., None]) -> APIRouter:
    r = APIRouter(prefix="/assistant", dependencies=[Depends(auth)])

    def run(fn: Callable[..., Any], *args: Any, needs_client: bool = True) -> Any:
        try:
            with database.session(layout.database) as conn:
                if needs_client:
                    key, _ = secrets.get(layout, "openai")
                    return fn(conn, make_client(key), *args)
                return fn(conn, *args)
        except PermissionError as exc:
            raise HTTPException(status_code=409, detail="The assistant needs your OpenAI key (Voice settings).") from exc
        except LLMError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        except brain.NotFound as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @r.get("/status")
    def status() -> dict[str, Any]:
        info = secrets.info(layout, "openai")
        with database.session(layout.database) as conn:
            s = core.settings(conn)
        fake = llm.is_fake()
        return {"configured": info.configured or fake, "provider": "fake" if fake else "openai", **s}

    @r.get("/usage")
    def usage(day: str = Query("", max_length=10)) -> dict[str, Any]:
        """What the model calls of one day add up to, from the usage events the engine records at each call: the
        number of calls, the tokens, the estimated cost. Read only. `day` is YYYY-MM-DD in UTC (the clock of the
        events); today when empty. The cost is an estimate from a price table in the code, not an invoice; a call
        whose model has no price there counts in `unpriced` and adds nothing to the sum."""
        import json
        import re

        from archivist.events import utc_now

        day = day or utc_now()[:10]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
            raise HTTPException(status_code=422, detail="day is YYYY-MM-DD")
        out: dict[str, Any] = {"day": day, "calls": 0, "prompt_tokens": 0, "completion_tokens": 0,
                               "estimated_cost_usd": 0.0, "unpriced": 0, "by_kind": {}}
        with database.session(layout.database) as conn:
            rows = conn.execute("SELECT stage, details FROM system_events WHERE component = 'assistant'"
                                " AND timestamp >= ? AND timestamp < ?", (day, day + "U")).fetchall()
        for row in rows:
            try:
                details = json.loads(row["details"]) if row["details"] else {}
            except ValueError:
                details = {}
            if "usage" not in details:
                continue
            u = details.get("usage") or {}
            out["calls"] += 1
            out["prompt_tokens"] += int(u.get("prompt_tokens") or 0)
            out["completion_tokens"] += int(u.get("completion_tokens") or 0)
            cost = details.get("estimated_cost_usd")
            if cost is None:
                out["unpriced"] += 1
            else:
                out["estimated_cost_usd"] += float(cost)
            out["by_kind"][row["stage"]] = out["by_kind"].get(row["stage"], 0) + 1
        out["estimated_cost_usd"] = round(out["estimated_cost_usd"], 6)
        return out

    @r.patch("/settings")
    def patch_settings(body: SettingsIn) -> dict[str, Any]:
        with database.session(layout.database) as conn:
            for field, key in (("chat_model", "assistant_chat_model"), ("classify_model", "assistant_classify_model"),
                               ("review_model", "assistant_review_model"), ("review_effort", "assistant_review_effort"),
                               ("voice", "assistant_voice"), ("auto_classify", "assistant_auto_classify"),
                               ("ocr_mode", "ocr_mode"), ("web_access", "web_access"), ("language", "ui_language")):
                v = getattr(body, field)
                if v is not None:
                    database.set_setting(conn, key, v)
            return core.settings(conn)

    @r.post("/classify/{note_id}")
    def post_classify(note_id: str) -> dict[str, Any]:
        from archivist.brain import archivist

        def go(conn, client, nid):
            return archivist.file_item(conn, client, nid, float(core.settings(conn)["assistant_min_confidence"]))
        return run(go, note_id)

    @r.post("/actions/{action_id}/undo")
    def post_undo(action_id: int) -> dict[str, Any]:
        return run(core.undo, action_id, needs_client=False)

    @r.get("/actions")
    def get_actions(limit: int = Query(30, ge=1, le=200)) -> dict[str, Any]:
        with database.session(layout.database) as conn:
            rows = conn.execute("SELECT id, kind, note_id, reason, created_at, undone_at FROM assistant_actions"
                                " ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return {"actions": [dict(x) for x in rows]}

    return r
