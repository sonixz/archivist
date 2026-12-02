"""Source routes: add files and links, list, delete, search (all behind the local token)."""
from __future__ import annotations

from typing import Any, Callable

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field

from archivist import brain, database
from archivist.assistant.llm import LLMError, make_client
from archivist.paths import Layout
from archivist.sources import core, extract
from archivist.sources.core import embeddings_model, search_any, should_try_embeddings
from archivist import keystore as secrets


class FileIn(BaseModel):
    path: str = Field(min_length=1, max_length=2000)
    space_id: str | None = None
    job: str | None = Field(default=None, max_length=64)  # poll GET /sources/progress/{job} meanwhile
    capture: bool = False  # the owner's own capture: journaled as created by « owner » (the manager sets it)


class UrlIn(BaseModel):
    url: str = Field(min_length=8, max_length=2000)
    space_id: str | None = None
    job: str | None = Field(default=None, max_length=64)
    capture: bool = False


def make_router(layout: Layout, auth: Callable[..., None]) -> APIRouter:
    r = APIRouter(prefix="/sources", dependencies=[Depends(auth)])

    def client_or_none():
        key, _ = secrets.get(layout, "openai")
        try:
            return make_client(key)
        except PermissionError:
            return None

    def add(fn: Callable[..., Any], *args: Any, job: str | None = None, capture: str = "") -> dict[str, Any]:
        from archivist.sources import progress

        token = progress.start(job)
        try:
            return _add(fn, *args, capture=capture)
        finally:
            progress.finish(token)

    def _add(fn: Callable[..., Any], *args: Any, capture: str = "") -> dict[str, Any]:
        from archivist.sources import progress

        client = client_or_none()
        try:
            with database.session(layout.database) as conn:
                src = fn(conn, client, *args)
                if capture and not src.get("duplicate") and src.get("note_id"):
                    from archivist.mcp import proposals  # the owner's capture has its line in the journal
                    proposals.journal_capture(conn, src["note_id"], str(src.get("title") or ""), capture)
            if client is not None and not src.get("duplicate"):
                with database.session(layout.database) as conn:
                    if should_try_embeddings(conn):
                        progress.report("indexing")
                        src["embeddings"] = core.embed_pending(conn, client, embeddings_model(conn))
        except extract.ExtractError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except LLMError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        except brain.NotFound as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return src

    @r.post("/file", status_code=201)
    def post_file(body: FileIn) -> dict[str, Any]:
        return add(core.ingest_file, body.path, body.space_id, job=body.job, capture="file" if body.capture else "")

    @r.post("/url", status_code=201)
    def post_url(body: UrlIn) -> dict[str, Any]:
        return add(core.ingest_url, body.url, body.space_id, job=body.job, capture="web address" if body.capture else "")

    @r.get("")
    def get_sources() -> dict[str, Any]:
        with database.session(layout.database) as conn:
            return {"sources": core.list_sources(conn),
                    "embeddings": database.get_setting(conn, "embeddings_status") or {"available": None},
                    "supported": sorted(extract.SUPPORTED)}

    @r.delete("/{source_id}", status_code=204, response_class=Response)
    def del_source(source_id: str) -> Response:
        with database.session(layout.database) as conn:
            try:
                core.delete_source(conn, source_id)
            except brain.NotFound as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc
        return Response(status_code=204)

    @r.get("/progress/{job}")
    def get_progress(job: str) -> dict[str, Any]:
        from archivist.sources import progress

        state = progress.get(job)
        if state is None:
            raise HTTPException(status_code=404, detail="unknown job")
        return state

    @r.post("/{source_id}/reread")
    def post_reread(source_id: str, job: str | None = Query(None, max_length=64)) -> dict[str, Any]:
        """« Relire avec l'IA »: a scanned PDF read again by the vision model (needs the OpenAI key)."""
        if client_or_none() is None:
            raise HTTPException(status_code=409, detail="Re-reading with AI needs your OpenAI key.")
        return add(core.reread_with_ai, source_id, job=job)

    @r.get("/ocr")
    def get_ocr() -> dict[str, Any]:
        """Which local OCR this machine has, and the current mode."""
        from archivist.sources import ocr

        with database.session(layout.database) as conn:
            return {"local": ocr.engine_name(), "mode": core.ocr_mode(conn)}

    @r.get("/search")
    def search(q: str = Query(min_length=1, max_length=300), limit: int = Query(8, ge=1, le=30)) -> dict[str, Any]:
        with database.session(layout.database) as conn:
            return {"results": search_any(conn, client_or_none(), q, limit)}

    @r.post("/embeddings/retry")
    def retry_embeddings() -> dict[str, Any]:
        client = client_or_none()
        if client is None:
            raise HTTPException(status_code=409, detail="No OpenAI key configured.")
        with database.session(layout.database) as conn:
            database.set_setting(conn, "embeddings_status", {"available": True, "checked_at": ""})
            return core.embed_pending(conn, client, embeddings_model(conn), batch=256)

    return r
