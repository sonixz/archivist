"""Issuers (Loop 014): a token that can only make accesses, and revoke the accesses it made.

The owner hands an issuer to a program that starts agents, in place of the owner token. With it the program asks for
an access (an MCP client) for each agent and takes it back, on the two routes that exist for that (POST /mcp/clients,
DELETE /mcp/clients/<id>). The owner fixed its bounds when he made it and they never change: the widest level of an
access it may make, the trust every access it makes takes, and how many of its accesses may be live at once.

It is not a client: its token (`sbiss_…`) opens neither /mcp nor any other route. Only its hash is kept. What it made
is in mcp_issued; mcp_clients, a table of the source, is as it was.
"""
from __future__ import annotations

import secrets
import sqlite3
import uuid
from typing import Any

from archivist.events import utc_now
from archivist.mcp import server

PREFIX = "sbiss_"
LIMIT = 20       # live accesses of one issuer, unless the owner gives another number
LIMIT_MAX = 500
RANK = {level: i for i, level in enumerate(server.LEVELS)}
COLUMNS = "id, name, level, direct, max_live, created_at, last_used, made, refused, last_refusal, revoked_at"
LIVE = ("(SELECT COUNT(*) FROM mcp_issued i JOIN mcp_clients c ON c.id = i.client_id"
        " WHERE i.issuer_id = {id} AND c.revoked_at IS NULL)")


class Refused(Exception):
    """What an issuer asked is outside its bounds. `status` is the HTTP answer; the sentence holds no token."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def create(conn: sqlite3.Connection, name: str, level: str = "propose_items", direct: bool = False,
           max_live: int = LIMIT) -> dict[str, Any]:
    """A new issuer and its token. The token is returned once; only its hash is kept."""
    name = " ".join(str(name or "").split())[:60]
    if not name:
        raise ValueError("an issuer needs a name")
    if level not in server.LEVELS:
        raise ValueError(f"unknown level {str(level)[:20]!r}: one of {', '.join(server.LEVELS)}")
    if isinstance(max_live, bool) or not isinstance(max_live, int) or not 1 <= max_live <= LIMIT_MAX:
        raise ValueError(f"the limit of live accesses is a number from 1 to {LIMIT_MAX}")
    token = PREFIX + secrets.token_urlsafe(32)
    iid = "i" + uuid.uuid4().hex[:10]
    conn.execute("INSERT INTO mcp_issuers (id, name, level, direct, max_live, token_hash, created_at)"
                 " VALUES (?, ?, ?, ?, ?, ?, ?)", (iid, name, level, 1 if direct else 0, max_live, server._hash(token), utc_now()))
    return {**get(conn, iid), "token": token}


def get(conn: sqlite3.Connection, iid: str) -> dict[str, Any] | None:
    r = conn.execute(f"SELECT {COLUMNS}, {LIVE.format(id='mcp_issuers.id')} AS live FROM mcp_issuers WHERE id = ?",
                     (iid,)).fetchone()
    return dict(r) if r else None


def listing(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """The issuers that are not revoked, oldest first, each with how many of its accesses are live. Never a hash."""
    return [dict(r) for r in conn.execute(f"SELECT {COLUMNS}, {LIVE.format(id='mcp_issuers.id')} AS live FROM mcp_issuers"
                                          " WHERE revoked_at IS NULL ORDER BY created_at, id")]


def for_token(conn: sqlite3.Connection, token: str) -> dict[str, Any] | None:
    """The issuer this token is, when the owner has not revoked it."""
    token = (token or "").strip()
    if not token.startswith(PREFIX):
        return None
    r = conn.execute("SELECT id, name, level, direct, max_live FROM mcp_issuers WHERE token_hash = ? AND revoked_at IS NULL",
                     (server._hash(token),)).fetchone()
    return dict(r) if r else None


def issue(conn: sqlite3.Connection, issuer: dict[str, Any], name: str, level: str) -> dict[str, Any]:
    """An access made by this issuer, with its token: at the level asked when it is within the issuer's, with the
    issuer's trust. Counted in the same statement that makes it, so two requests at once cannot pass the limit."""
    if level not in server.LEVELS:
        raise Refused(422, f"unknown level {str(level)[:20]!r}: one of {', '.join(server.LEVELS)}")
    if RANK[level] > RANK[issuer["level"]]:
        raise Refused(403, f"this issuer makes accesses up to the level {issuer['level']}: {level} is wider "
                           "(the owner of this Brain fixed it; a wider one is another issuer)")
    name = " ".join(str(name or "").split())[:60] or "AI tool"
    token = "sbmcp_" + secrets.token_urlsafe(32)
    cid = "c" + uuid.uuid4().hex[:10]
    now = utc_now()
    made = conn.execute(
        "INSERT INTO mcp_clients (id, name, level, direct, token_hash, created_at) SELECT ?, ?, ?, ?, ?, ?"
        f" WHERE {LIVE.format(id='?')} < ? AND EXISTS (SELECT 1 FROM mcp_issuers WHERE id = ? AND revoked_at IS NULL)",
        (cid, name, level, 1 if issuer["direct"] else 0, server._hash(token), now,
         issuer["id"], issuer["max_live"], issuer["id"])).rowcount
    if made != 1:
        now_is = get(conn, issuer["id"])
        if now_is is None or now_is["revoked_at"]:
            raise Refused(401, "this issuer was revoked")
        raise Refused(429, f"this issuer already has {now_is['live']} live accesses, its limit: revoke one it no "
                           "longer uses, or ask the owner of this Brain for a higher limit")
    conn.execute("INSERT INTO mcp_issued (client_id, issuer_id, made_at) VALUES (?, ?, ?)", (cid, issuer["id"], now))
    conn.execute("UPDATE mcp_issuers SET made = made + 1, last_used = ? WHERE id = ?", (now, issuer["id"]))
    return {**server.get_client(conn, cid), "token": token}


def revoke_own(conn: sqlite3.Connection, issuer: dict[str, Any], cid: str) -> None:
    """Revokes an access this issuer made. Any other id gets one answer, whether an access has it or not."""
    own = conn.execute("SELECT 1 FROM mcp_issued WHERE client_id = ? AND issuer_id = ?", (cid, issuer["id"])).fetchone()
    if own is None:
        raise Refused(404, "no access made by this issuer has this id")
    server.revoke(conn, cid)
    conn.execute("UPDATE mcp_issuers SET last_used = ? WHERE id = ?", (utc_now(), issuer["id"]))


def note_refusal(conn: sqlite3.Connection, iid: str, sentence: str) -> None:
    """The owner sees that a program asked for more than its issuer allows: how many times, and the last sentence."""
    conn.execute("UPDATE mcp_issuers SET refused = refused + 1, last_refusal = ?, last_used = ? WHERE id = ?",
                 (sentence[:300], utc_now(), iid))


def revoke(conn: sqlite3.Connection, iid: str, keep: bool = False) -> dict[str, Any] | None:
    """Revokes an issuer: its token is refused from now on. Its live accesses are revoked with it, unless `keep`.
    None when no issuer has this id. Asked again without `keep`, the accesses kept the first time are revoked."""
    if get(conn, iid) is None:
        return None
    now = utc_now()
    conn.execute("UPDATE mcp_issuers SET revoked_at = ? WHERE id = ? AND revoked_at IS NULL", (now, iid))
    live = [r[0] for r in conn.execute("SELECT c.id FROM mcp_clients c JOIN mcp_issued i ON i.client_id = c.id"
                                       " WHERE i.issuer_id = ? AND c.revoked_at IS NULL ORDER BY c.created_at", (iid,))]
    if keep:
        return {"revoked": iid, "accesses_revoked": [], "accesses_kept": live}
    for cid in live:
        server.revoke(conn, cid)
    return {"revoked": iid, "accesses_revoked": live, "accesses_kept": []}


def made_by(conn: sqlite3.Connection) -> dict[str, dict[str, str]]:
    """For each access an issuer made: which one (its id and its name, revoked or not)."""
    return {r["client_id"]: {"issuer_id": r["issuer_id"], "issuer": r["name"]} for r in conn.execute(
        "SELECT i.client_id, i.issuer_id, s.name FROM mcp_issued i JOIN mcp_issuers s ON s.id = i.issuer_id")}
