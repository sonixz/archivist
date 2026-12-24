"""MCP routes (Loop MCP-A): POST /mcp for MCP clients (their own token, localhost only); /mcp/status and
/mcp/clients for the app (the app's token). Since Loop 014 an issuer's token makes an access and revokes its own on
POST /mcp/clients and DELETE /mcp/clients/<id>, and nothing else (archivist.mcp.issuers)."""
from __future__ import annotations

import json
import os
import uuid
from typing import Any, Callable

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field

from archivist import database
from archivist.assistant.llm import make_client
from archivist.brain import meaning
from archivist.mcp import calls, issuers, server
from archivist.paths import Layout
from archivist import keystore as secrets

LOCAL = ("127.0.0.1", "::1", "localhost", "testclient")


class ClientIn(BaseModel):
    name: str = Field(default="AI tool", max_length=60)
    level: str = Field(default="read", max_length=20)


class IssuerIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    level: str = Field(default="propose_items", max_length=20)
    direct: bool = False
    max_live: int = Field(default=issuers.LIMIT, strict=True, ge=1, le=issuers.LIMIT_MAX)


class KeepIn(BaseModel):
    keep_days: int = Field(strict=True, ge=1, le=calls.KEEP_MAX)


class LevelIn(BaseModel):
    level: str = Field(max_length=20)
    direct: bool | None = None


def make_router(layout: Layout, auth: Callable[..., None]) -> APIRouter:
    r = APIRouter()

    def backups_after_commit() -> None:
        """A client's new writing session: a full backup, once its first changes are committed (in the background)."""
        from archivist.brain import timeline
        if timeline.take_pending_backups():
            import threading

            from archivist import backups

            def go() -> None:
                try:
                    backups.backup(layout, "auto")
                except Exception:
                    pass
            threading.Thread(target=go, daemon=True).start()

    def maker(request: Request) -> dict[str, Any] | None:
        """Who may make or revoke an access: the owner (None) or an issuer, from this computer (its row). Any other
        token gets the owner routes' own refusal."""
        scheme, _, given = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() == "bearer" and given.strip().startswith(issuers.PREFIX):
            with database.session(layout.database) as conn:
                who = issuers.for_token(conn, given)
            if who is not None:
                if (request.client.host if request.client else "") not in LOCAL:
                    raise HTTPException(status_code=403, detail="the Brain answers this computer only")
                return who
        auth(request)
        return None

    def as_issuer(who: dict[str, Any], act: Callable[[Any], Any]) -> Any:
        """One request of an issuer. A refusal is counted on the issuer's row before it is answered."""
        refused: issuers.Refused | None = None
        out = None
        with database.session(layout.database) as conn:
            try:
                out = act(conn)
            except issuers.Refused as exc:
                issuers.note_refusal(conn, who["id"], str(exc))
                refused = exc
        if refused is not None:
            raise HTTPException(status_code=refused.status, detail=str(refused))
        return out

    def llm_or_none():
        key, _ = secrets.get(layout, "openai")
        try:
            return make_client(key)
        except PermissionError:
            return None

    @r.post("/mcp")
    async def post_mcp(request: Request) -> Response:
        host = request.client.host if request.client else ""
        if host not in LOCAL:
            raise HTTPException(status_code=403, detail="the Brain answers this computer only")
        scheme, _, given = request.headers.get("authorization", "").partition(" ")
        try:
            body = json.loads((await request.body()) or b"null")
        except ValueError:
            return Response(json.dumps(server._error(None, -32700, "parse error")), media_type="application/json", status_code=400)
        with database.session(layout.database) as conn:
            client = server.client_for_token(conn, given) if scheme.lower() == "bearer" else None
            if client is None:
                revoked = server.revoked_client(conn, given) if scheme.lower() == "bearer" else None
                asked = next((m for m in (body if isinstance(body, list) else [body])
                              if isinstance(m, dict) and m.get("method") == "tools/call"), None)
                if revoked and asked is not None:  # one row per request, however many calls it holds
                    params = asked.get("params")
                    tool = str(params.get("name") or "") if isinstance(params, dict) else ""
                    calls.record(conn, revoked, tool, 0, 0, "refused", "the client's token is revoked")
                return Response(json.dumps({"error": "unknown or revoked token: ask the owner of this Brain for a new "
                                                    "one (a client is created with POST /mcp/clients)"}),
                                media_type="application/json", status_code=401)
            server.ACTIVITY.touch(client["name"])
            llm = llm_or_none()
            msgs = body if isinstance(body, list) else [body]
            out = [x for x in (server.handle(conn, client, m, llm) for m in msgs) if x is not None]
        backups_after_commit()
        if any(isinstance(m, dict) and m.get("method") == "tools/call"
               and str((m.get("params") or {}).get("name", "")).startswith("propose_") for m in msgs):
            meaning.poke()  # what a client just proposed is found by meaning within seconds, not at the next tick
        headers = {}
        if any(isinstance(m, dict) and m.get("method") == "initialize" for m in msgs):
            headers["Mcp-Session-Id"] = uuid.uuid4().hex
        if not out:
            return Response(status_code=202, headers=headers)
        payload = out if isinstance(body, list) else out[0]
        return Response(json.dumps(payload, ensure_ascii=False), media_type="application/json", headers=headers)

    @r.get("/mcp")
    def get_mcp() -> Response:  # no server-sent stream: plain request / response only
        return Response(status_code=405, headers={"Allow": "POST"})

    @r.delete("/mcp")
    def delete_mcp() -> Response:
        return Response(status_code=204)

    @r.get("/mcp/status", dependencies=[Depends(auth)])
    def get_status() -> dict[str, Any]:
        with database.session(layout.database) as conn:
            clients = server.list_clients(conn)
            pending = conn.execute("SELECT COUNT(*) FROM mcp_proposals WHERE status = 'pending'").fetchone()[0]
        return {**server.ACTIVITY.status(), "clients": clients, "pending": pending}

    @r.get("/mcp/calls", dependencies=[Depends(auth)])
    def get_calls(before: int = Query(0, ge=0, le=2**63 - 1), limit: int = Query(calls.PAGE, ge=1, le=calls.PAGE_MAX),
                  since: str = Query("", max_length=40), until: str = Query("", max_length=40),
                  client: str = Query("", max_length=80), tool: str = Query("", max_length=80),
                  outcome: str = Query("", max_length=10)) -> dict[str, Any]:
        """The journal of the clients' calls, newest first, one page: who, which tool, when, how long, how it ended
        and why. `since` and `until` are UTC days or instants; `next` is the `before` of the following page. With it,
        the calls under way (`active`). Read only."""
        try:
            with database.session(layout.database) as conn:
                out = calls.listing(conn, before, limit, since, until, client, tool, outcome)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {**out, "active": server.ACTIVITY.under_way()}

    @r.get("/mcp/calls/stats", dependencies=[Depends(auth)])
    def get_call_stats(days: int = Query(30, ge=1, le=calls.MAX_DAYS), until: str = Query("", max_length=10)) -> dict[str, Any]:
        """The figures of a range of UTC days: the total, by client, by tool, every day and every hour. Read only."""
        try:
            with database.session(layout.database) as conn:
                return calls.stats(conn, days, until)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @r.get("/mcp/calls/keep", dependencies=[Depends(auth)])
    def get_keep() -> dict[str, Any]:
        with database.session(layout.database) as conn:
            return calls.keep(conn)

    @r.put("/mcp/calls/keep", dependencies=[Depends(auth)])
    def put_keep(body: KeepIn) -> dict[str, Any]:
        """How many days of calls this Brain keeps before today. Lowering it deletes at once what is older."""
        with database.session(layout.database) as conn:
            return calls.set_keep(conn, body.keep_days)

    @r.get("/mcp/clients", dependencies=[Depends(auth)])
    def get_clients() -> dict[str, Any]:
        """The clients that are not revoked. `issuer_id` and `issuer` say which issuer made one (null: the owner)."""
        nobody = {"issuer_id": None, "issuer": None}
        with database.session(layout.database) as conn:
            made = issuers.made_by(conn)
            return {"clients": [{**c, **made.get(c["id"], nobody)} for c in server.list_clients(conn)]}

    @r.post("/mcp/clients")
    def post_client(body: ClientIn, who: dict[str, Any] | None = Depends(maker)) -> dict[str, Any]:
        """A new client: its token is in this answer, and in a file of the data folder for the stdio relay (readable
        by the user only); the database keeps only its hash. Asked by an issuer: within its bounds, with its trust,
        and the token is in the answer only (no file)."""
        if who is not None:
            return as_issuer(who, lambda conn: issuers.issue(conn, who, body.name, body.level))
        with database.session(layout.database) as conn:
            c = server.create_client(conn, body.name, body.level)
        token_file = layout.root / "mcp" / f"{c['id']}.token"
        token_file.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(token_file.parent, 0o700)
        fd = os.open(token_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # for the relay; a secret: user only
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(c["token"])
        return {**c, "token_file": str(token_file)}

    @r.post("/mcp/clients/{cid}/level", dependencies=[Depends(auth)])
    def post_level(cid: str, body: LevelIn) -> dict[str, Any]:
        """The client's level (read, propose items, propose changes) and whether its proposals wait for approval."""
        with database.session(layout.database) as conn:
            try:
                if body.direct is not None:
                    conn.execute("UPDATE mcp_clients SET direct = ? WHERE id = ?", (1 if body.direct else 0, cid))
                return server.set_level(conn, cid, body.level)
            except server.McpError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc

    @r.get("/mcp/proposals", dependencies=[Depends(auth)])
    def get_proposals(status: str = "pending") -> dict[str, Any]:
        from archivist.mcp import proposals
        with database.session(layout.database) as conn:
            rows = proposals.listing(conn, status if status != "all" else "")
        return {"proposals": [{**p, "summary": proposals.summary(p)} for p in rows]}

    @r.post("/mcp/proposals/{pid}/{choice}", dependencies=[Depends(auth)])
    def post_proposal(pid: str, choice: str) -> dict[str, Any]:
        """approve / reject one proposal; pid « all » approves (or rejects) every pending one."""
        from archivist.mcp import proposals
        if choice not in ("approve", "reject"):
            raise HTTPException(status_code=422, detail="approve or reject")
        llm = llm_or_none()
        with database.session(layout.database) as conn:
            ids = [p["id"] for p in proposals.listing(conn, "pending", None, 500)] if pid == "all" else [pid]
            try:
                # approving is instant (the items are created now); the archivist files them afterwards, in the
                # background, so the app never waits on one OpenAI call per item
                out = [proposals.apply(conn, i, llm, file_now=False) if choice == "approve" else proposals.reject(conn, i) for i in ids]
            except proposals.Refused as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc
        backups_after_commit()
        meaning.poke()
        jobs = [(o["proposal"], o["to_file"]) for o in out if o.get("to_file")]
        proposals.file_later(layout.database, llm, jobs, database.connect)
        return {"results": out, "filing": len(jobs)}

    @r.get("/mcp/filing", dependencies=[Depends(auth)])
    def get_filing() -> dict[str, Any]:
        """The archivist filing approved items in the background: how many, how far."""
        from archivist.mcp import proposals
        return dict(proposals.FILING)

    @r.delete("/mcp/clients/{cid}")
    def delete_client(cid: str, who: dict[str, Any] | None = Depends(maker)) -> dict[str, Any]:
        """Revokes a client. Asked by an issuer: one it made, else 404 whether a client has this id or not."""
        if who is not None:
            as_issuer(who, lambda conn: issuers.revoke_own(conn, who, cid))
            return {"revoked": cid}
        with database.session(layout.database) as conn:
            server.revoke(conn, cid)
        (layout.root / "mcp" / f"{cid}.token").unlink(missing_ok=True)
        return {"revoked": cid}

    @r.get("/mcp/issuers", dependencies=[Depends(auth)])
    def get_issuers() -> dict[str, Any]:
        """The issuers that are not revoked: their bounds, how many accesses each made and has live, how many of its
        requests were refused and the last sentence. Never a token."""
        with database.session(layout.database) as conn:
            return {"issuers": issuers.listing(conn)}

    @r.post("/mcp/issuers", dependencies=[Depends(auth)])
    def post_issuer(body: IssuerIn) -> dict[str, Any]:
        """A new issuer: a token that can only make accesses up to `level`, each with the trust `direct`, at most
        `max_live` live at once, and revoke those it made. Its token is in this answer only."""
        with database.session(layout.database) as conn:
            try:
                return issuers.create(conn, body.name, body.level, body.direct, body.max_live)
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc

    @r.delete("/mcp/issuers/{iid}", dependencies=[Depends(auth)])
    def delete_issuer(iid: str, accesses: str = Query("revoke", pattern="^(revoke|keep)$")) -> dict[str, Any]:
        """Revokes an issuer: its token is refused at once, and its live accesses with it unless `accesses=keep`."""
        with database.session(layout.database) as conn:
            out = issuers.revoke(conn, iid, keep=accesses == "keep")
        if out is None:
            raise HTTPException(status_code=404, detail="no issuer has this id")
        return out

    return r
