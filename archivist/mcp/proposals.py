"""What MCP clients propose (Loop MCP-B1). The archivist is the only door: a client never writes, it proposes.

- `propose_item`: an item to add. Checked here (format, size, a reason, duplicates); once applied it enters as a
  capture and the archivist files it with the user's own instructions and model (the client's suggested place is a
  hint, the archivist decides).
- `propose_change`: move, link, unlink, set fields, trash. Checked against the archivist's rules (existing places
  only, nothing erased, the item not changed since the client read it).

A trusted client's proposals are applied at once; otherwise they wait for the user's approval in the app. Either
way the client gets a receipt. Every applied action is journaled with its author, so Undo works for it too.
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
import uuid
from collections import defaultdict, deque
from typing import Any

from archivist.events import utc_now

ACTIONS = ("move", "link", "unlink", "set_fields", "trash")
PER_MINUTE = 60
PER_DAY = 500
_recent: dict[str, deque] = defaultdict(lambda: deque(maxlen=PER_DAY))


class Refused(ValueError):
    """A proposal that cannot be accepted; the message says why, in words the client can act on."""


def _rate(client_id: str) -> None:
    now = time.time()
    q = _recent[client_id]
    if sum(1 for t in q if now - t < 60) >= PER_MINUTE:
        raise Refused(f"too many proposals: at most {PER_MINUTE} a minute; wait a little")
    if sum(1 for t in q if now - t < 86400) >= PER_DAY:
        raise Refused(f"too many proposals today (at most {PER_DAY})")
    q.append(now)


def _text(v: Any, n: int) -> str:
    return str(v or "").strip()[:n]


def find_duplicate(conn: sqlite3.Connection, title: str) -> dict[str, Any] | None:
    """The live item this title already names: {id, title}, plus `proposed` when the match is the title it was
    proposed under and the archivist has renamed it since.

    The archivist rewrites most titles when it files, so the title a client proposed is rarely the title its item
    carries afterwards: comparing with the items' titles alone let the same item in twice. What the client proposed is
    still in `mcp_proposals.payload`, with the item it became in `note_id`: no new column is needed. An item in the
    trash is no duplicate (it can be proposed again)."""
    key = title.casefold()
    hit = next((r for r in conn.execute("SELECT id, title FROM notes WHERE status != 'archived'")
                if r["title"].casefold() == key), None)
    if hit:
        return {"id": hit["id"], "title": hit["title"]}
    sql = ("SELECT n.id, n.title, {title} AS proposed FROM mcp_proposals p JOIN notes n ON n.id = p.note_id"
           " WHERE p.kind = 'item' AND p.status = 'applied' AND n.status != 'archived'")
    try:  # only the title leaves the payload (the content can be 20,000 characters); compared here, SQLite folds ASCII only
        rows = conn.execute(sql.format(title="json_extract(p.payload, '$.title')")).fetchall()
        proposed = [(r, r["proposed"]) for r in rows]
    except sqlite3.OperationalError:  # an SQLite built without the JSON functions
        proposed = [(r, json.loads(r["proposed"]).get("title")) for r in conn.execute(sql.format(title="p.payload"))]
    hit = next((r for r, was in proposed if str(was or "").casefold() == key), None)
    if hit:
        return {"id": hit["id"], "title": hit["title"], "proposed": title}
    return None


def refuse_duplicate(conn: sqlite3.Connection, title: str) -> None:
    dup = find_duplicate(conn, title)
    if dup and dup.get("proposed"):
        raise Refused(f"already in the Brain: « {dup['title']} » ({dup['id']}), proposed before as « {dup['proposed']} » "
                      "and renamed by the archivist; propose a change to it instead")
    if dup:
        raise Refused(f"already in the Brain: « {dup['title']} » ({dup['id']}); propose a change to it instead")


def check_item(conn: sqlite3.Connection, args: dict[str, Any]) -> dict[str, Any]:
    from archivist.brain import types
    title = _text(args.get("title"), 200)
    content = str(args.get("content") or "").strip()
    reason = _text(args.get("reason"), 500)
    missing = [k for k, v in (("title", title), ("content", content), ("reason", reason)) if not v]
    if missing:
        raise Refused("a proposal needs " + ", ".join(missing) + " (title, content, reason; source and suggested_place are optional)")
    if len(content) > 20_000:
        raise Refused("content too long (20,000 characters at most): propose a summary and give the source")
    source = _text(args.get("source"), 2000)
    if source and not re.match(r"^(https?://|file:|[A-Za-z]:\\|/)", source):
        raise Refused("source must be a web address or a file path")
    refuse_duplicate(conn, title)
    out = {"title": title, "content": content, "reason": reason, "source": source or None,
           "suggested_place": _text(args.get("suggested_place"), 80) or None}
    if args.get("type"):
        t = types.get_type(conn, str(args["type"]))
        if t is None:
            raise Refused(f"unknown type « {args['type']} »: see item_types")
        out["type"] = t["id"]
        out["fields"] = types.clean_props(t, dict(args.get("fields") or {}))
    return out


def check_change(conn: sqlite3.Connection, args: dict[str, Any], llm: Any = None) -> dict[str, Any]:
    from archivist.assistant import actions as act
    from archivist.brain import types
    action = _text(args.get("action"), 20)
    if action not in ACTIONS:
        raise Refused(f"action must be one of {', '.join(ACTIONS)}")
    reason = _text(args.get("reason"), 500)
    if not reason:
        raise Refused("a change needs a reason (one sentence: why)")
    hit = act.resolve_item(conn, _text(args.get("item"), 300), llm)
    if "id" not in hit:
        raise Refused("item not found or ambiguous: pass its id (from search or get_item)")
    n = conn.execute("SELECT id, title, updated_at, source FROM notes WHERE id = ?", (hit["id"],)).fetchone()
    seen = _text(args.get("version"), 40)
    if seen and seen != n["updated_at"]:
        raise Refused(f"« {n['title']} » changed since you read it: read it again (get_item) and propose again")
    out: dict[str, Any] = {"action": action, "item": n["id"], "title": n["title"], "reason": reason, "version": n["updated_at"]}
    if action == "move":
        p = act.resolve_place(conn, _text(args.get("target"), 120))
        if p is None:
            raise Refused("move needs an existing place as target (see list_places); new places are the user's to create")
        if p["kind"] == "archive":
            raise Refused("items are not moved into the archive: propose trash if it should go")
        out["target"], out["target_name"] = p["id"], p["name"]
    elif action in ("link", "unlink"):
        other = act.resolve_item(conn, _text(args.get("target"), 300), llm)
        if "id" not in other or other["id"] == n["id"]:
            raise Refused(f"{action} needs another existing item as target")
        out["target"] = other["id"]
        out["target_name"] = conn.execute("SELECT title FROM notes WHERE id = ?", (other["id"],)).fetchone()["title"]
    elif action == "set_fields":
        current = types.get_props(conn, n["id"])
        type_id = _text(args.get("type"), 40) or (current or {}).get("type") or ""
        t = types.get_type(conn, type_id) if type_id else None
        if t is None:
            raise Refused("set_fields needs the item's type (see item_types)")
        fields = types.clean_props(t, dict(args.get("fields") or {}))
        if not fields:
            raise Refused("no valid field in this change")
        out["type"], out["fields"] = t["id"], fields
    return out


def propose(conn: sqlite3.Connection, client: dict[str, Any], kind: str, args: dict[str, Any], llm: Any = None) -> dict[str, Any]:
    """Checks a proposal; applies it now (direct client) or keeps it for the user's approval. Returns the receipt."""
    _rate(client["id"])
    payload = check_item(conn, args) if kind == "item" else check_change(conn, args, llm)
    # The same proposal sent again (a retry) while the first still waits: one proposal, not two items once approved.
    for row in conn.execute("SELECT id, payload FROM mcp_proposals WHERE client_id = ? AND kind = ? AND status = 'pending'",
                            (client["id"], kind)).fetchall():
        old = json.loads(row["payload"])
        same = (str(old.get("title", "")).casefold() == str(payload.get("title", "")).casefold()) if kind == "item" else old == payload
        if same:
            return {"proposal": row["id"], "status": "pending", "receipt": "already waiting for the user's approval "
                    "(proposal " + row["id"] + "); not proposed twice. Check later with my_proposals"}
    pid = "p" + uuid.uuid4().hex[:10]
    conn.execute("INSERT INTO mcp_proposals (id, client_id, client_name, kind, payload, status, created_at)"
                 " VALUES (?, ?, ?, ?, ?, 'pending', ?)", (pid, client["id"], client["name"], kind,
                                                           json.dumps(payload, ensure_ascii=False), utc_now()))
    direct = conn.execute("SELECT direct FROM mcp_clients WHERE id = ?", (client["id"],)).fetchone()
    if direct and direct["direct"]:
        return apply(conn, pid, llm, checked=True)
    return {"proposal": pid, "status": "pending",
            "receipt": "waiting for the user's approval in the app (proposal " + pid + "); check later with my_proposals"}


def _journal_as(author: str):
    from archivist.assistant import core

    def journal(conn: sqlite3.Connection, kind: str, note_id: str | None, before: Any, after: Any, reason: str) -> int:
        aid = core._journal(conn, kind, note_id, before, after, reason)
        conn.execute("UPDATE assistant_actions SET author = ? WHERE id = ?", (author, aid))
        return aid
    return journal


def apply(conn: sqlite3.Connection, pid: str, llm: Any = None, file_now: bool = True, checked: bool = False) -> dict[str, Any]:
    """Applies one proposal through the archivist; its receipt says what happened.
    checked=True: the caller has just run the checks in this same transaction (a trusted client's proposal).
    file_now=False (approvals from the app): the item is created at once and the archivist files it afterwards, in the
    background (one OpenAI call each, the slow part); the result then carries « to_file »."""
    from archivist import brain
    from archivist.assistant import actions as act
    from archivist.brain import archivist, types

    r = conn.execute("SELECT * FROM mcp_proposals WHERE id = ?", (pid,)).fetchone()
    if r is None:
        raise Refused("unknown proposal")
    if r["status"] != "pending":
        return {"proposal": pid, "status": r["status"], "receipt": r["receipt"]}
    p = json.loads(r["payload"])
    author = "mcp:" + r["client_name"]
    journal = _journal_as(author)
    done: list = []
    note_id = None
    to_file = None
    try:
        from archivist.brain import timeline
        if r["kind"] == "item" and not checked:
            # checked when it was proposed, and again when the owner approves: between the two the same title may
            # have been approved from another client, or the item added some other way
            refuse_duplicate(conn, p["title"])
        timeline.ensure_session_point(conn, author)  # a client's first write of a session: a restore point first
        if r["kind"] == "item":
            body = p["content"]
            if p.get("source"):
                body += f"\n\nSource: {p['source']}"
            from archivist.assistant.core import ui_language
            en = ui_language(conn) == "en"  # these two lines are read in the item: in the app's language
            body += (f"\n\n(Proposed by {r['client_name']}: {p['reason']})" if en
                     else f"\n\n(Proposé par {r['client_name']} : {p['reason']})")
            if p.get("suggested_place"):
                body += (f"\n(Suggested place: {p['suggested_place']})" if en
                         else f"\n(Lieu suggéré : {p['suggested_place']})")
            note = brain.create_note(conn, p["title"], body, None, kind="note", source="agent")
            note_id = note["id"]
            journal(conn, "create_note", note_id, None, {"title": note["title"]}, f"proposée par {r['client_name']}")
            # where it came from, as the owner's routes show it: an agent, and the address it gave (the text of the
            # item says both too; without this line the item's card said « typed »)
            archivist.save_meta(conn, note_id, origin="agent", origin_uri=p.get("source"))
            if p.get("type"):
                types.set_props(conn, note_id, p["type"], p.get("fields") or {}, merge=False)
            if llm is not None and not file_now:
                receipt = "added to the Inbox; the archivist is filing it"
                to_file = note_id
            elif llm is not None:
                filed = archivist.file_item(conn, llm, note_id)
                receipt = str(filed.get("receipt") or "added to the Inbox; the archivist will file it")
            else:
                receipt = "added to the Inbox (no OpenAI key: the archivist files it once one is set)"
        else:
            cur = conn.execute("SELECT updated_at FROM notes WHERE id = ?", (p["item"],)).fetchone()
            if cur is None:
                raise Refused("the item no longer exists")
            if cur["updated_at"] != p["version"]:
                raise Refused(f"« {p['title']} » changed after the proposal: propose again")
            note_id = p["item"]
            a = p["action"]
            # a receipt says what happened: when the Brain was already as asked, it says that nothing changed
            # (nothing is journaled then), instead of « moved » or « linked »
            if a == "move":
                out = act.move_items(conn, llm, journal, done, [p["item"]], p["target_name"])
                receipt = (f"moved « {p['title']} » to {out.get('place', p['target_name'])}" if out.get("changed") else
                           f"« {p['title']} » was already in {out.get('place', p['target_name'])}: nothing changed")
            elif a == "link":
                out = act.link_items(conn, llm, journal, done, p["item"], p["target"])
                receipt = (f"linked « {p['title']} » and « {p['target_name']} »" if out.get("changed") else
                           f"« {p['title']} » and « {p['target_name']} » were already linked: nothing changed")
            elif a == "unlink":
                out = act.unlink_items(conn, llm, journal, done, p["item"], p["target"])
                receipt = (f"unlinked « {p['title']} » and « {p['target_name']} »" if out.get("changed") else
                           f"« {p['title']} » and « {p['target_name']} » were not linked: nothing changed")
            elif a == "set_fields":
                before = types.get_props(conn, p["item"])
                types.set_props(conn, p["item"], p["type"], p["fields"], merge=True, rewrite_body=True)
                journal(conn, "set_fields", p["item"], before, types.get_props(conn, p["item"]), "champs modifiés")
                receipt = f"updated « {p['title']} »: " + ", ".join(p["fields"])
            else:
                act.trash_items(conn, llm, journal, done, [p["item"]])
                receipt = f"« {p['title']} » went to the trash (the user can undo it)"
        status = "applied"
    except Refused as exc:
        status, receipt = "failed", str(exc)
    conn.execute("UPDATE mcp_proposals SET status = ?, receipt = ?, note_id = ?, decided_at = ? WHERE id = ?",
                 (status, receipt, note_id, utc_now(), pid))
    out = {"proposal": pid, "status": status, "receipt": receipt, "item": note_id}
    if to_file and status == "applied":
        out["to_file"] = to_file
    return out


# ---------------------------------------------------------------- filing in the background
# After approvals, and for what was left in the Inbox when no model was there (or when the engine stopped before the
# archivist got to it): see file_inbox.
FILING: dict[str, Any] = {"total": 0, "done": 0, "running": False, "last": ""}
INBOX_PER_START = 25   # how many waiting items file_inbox takes each time it runs: one model call each, so bounded
_filing_lock = threading.Lock()
_in_flight: set[str] = set()   # items a filing thread of this engine already has: never given to a second one

# An applied proposal whose item the archivist never looked at: still in the Inbox, with no receipt and no question
# of the archivist's. An item the archivist chose to leave in the Inbox has its question; a filing the owner undid
# keeps its receipt: neither is taken again.
_WAITING = ("SELECT p.id AS pid, n.id AS note_id FROM mcp_proposals p JOIN notes n ON n.id = p.note_id"
            " JOIN spaces s ON s.id = n.space_id LEFT JOIN item_meta m ON m.note_id = n.id"
            " WHERE p.kind = 'item' AND p.status = 'applied' AND s.kind = 'inbox' AND n.status != 'archived'"
            " AND (m.note_id IS NULL OR (m.filed = 0 AND m.receipt IS NULL AND m.question IS NULL))")


# The owner's own captures (a note, a file, a web address given with the owner token and `capture`): journaled as
# created by « owner », they wait for the archivist the same way when no model was there, without a proposal.
OWNER = "owner"
_WAITING_CAPTURES = ("SELECT n.id AS note_id FROM notes n JOIN spaces s ON s.id = n.space_id"
                     " LEFT JOIN item_meta m ON m.note_id = n.id"
                     " WHERE s.kind = 'inbox' AND n.status != 'archived'"
                     " AND EXISTS (SELECT 1 FROM assistant_actions a WHERE a.note_id = n.id AND a.kind = 'create_note'"
                     " AND a.author = 'owner' AND a.undone_at IS NULL)"
                     " AND (m.note_id IS NULL OR (m.filed = 0 AND m.receipt IS NULL AND m.question IS NULL))")


def journal_capture(conn: sqlite3.Connection, note_id: str, title: str, how: str) -> int:
    """The journal entry of an owner's capture: « created », by « owner ». `how`: note, file or web address."""
    return _journal_as(OWNER)(conn, "create_note", note_id, None, {"title": title}, f"captured by the owner ({how})")


def waiting_in_inbox(conn: sqlite3.Connection, limit: int = INBOX_PER_START) -> list[tuple[str | None, str]]:
    """(proposal id, item id) of the proposed items that still wait for the archivist, in the order they were proposed
    (the order of insertion: the clock of a machine can step back, a row id cannot), then (None, item id) of the
    owner's captures that wait, oldest first."""
    jobs: list[tuple[str | None, str]] = [(r["pid"], r["note_id"]) for r in
                                          conn.execute(_WAITING + " ORDER BY p.rowid LIMIT ?", (limit,))]
    if len(jobs) < limit:
        jobs += [(None, r["note_id"]) for r in
                 conn.execute(_WAITING_CAPTURES + " ORDER BY n.rowid LIMIT ?", (limit - len(jobs),))]
    return jobs


def _still_waiting(conn: sqlite3.Connection, note_id: str) -> bool:
    return conn.execute(_WAITING + " AND n.id = ? LIMIT 1", (note_id,)).fetchone() is not None or \
        conn.execute(_WAITING_CAPTURES + " AND n.id = ? LIMIT 1", (note_id,)).fetchone() is not None


def file_inbox(db_path: Any, llm: Any, connect: Any, limit: int = INBOX_PER_START) -> int:
    """Files what was proposed (or captured by the owner) while no model was available, or approved just before the engine stopped: at most
    `limit` items, oldest first, in the background (file_later). Called when the engine starts and when a model key
    is saved; what is over the limit waits for the next time. Returns how many items were handed to the archivist."""
    conn = connect(db_path)
    try:
        jobs = waiting_in_inbox(conn, limit)
    finally:
        conn.close()
    return file_later(db_path, llm, jobs, connect)


def file_later(db_path: Any, llm: Any, jobs: list[tuple[str | None, str]], connect: Any) -> int:
    """The archivist files items one by one, each in its own transaction; the proposal's receipt then says where it
    went. jobs: (proposal id, item id). Runs in a thread; FILING is what the app shows. An item another filing
    thread already has is left to it, and an item that no longer waits when its turn comes is skipped: nothing is
    filed twice. Returns how many jobs were taken."""
    from archivist.brain import archivist

    with _filing_lock:
        jobs = [(pid, note_id) for pid, note_id in jobs if note_id not in _in_flight]
        if not jobs:
            return 0
        _in_flight.update(note_id for _, note_id in jobs)
        if not FILING["running"]:
            FILING.update(total=0, done=0)
        FILING["total"] += len(jobs)
        FILING["running"] = True

    def run() -> None:
        for pid, note_id in jobs:
            try:
                conn = connect(db_path)
                try:
                    if _still_waiting(conn, note_id):
                        filed = archivist.file_item(conn, llm, note_id)
                        receipt = str(filed.get("receipt") or "added to the Inbox; the archivist will file it")
                        if pid is not None:  # an owner's capture has no proposal: its receipt is the item's own
                            conn.execute("UPDATE mcp_proposals SET receipt = ? WHERE id = ?", (receipt, pid))
                        conn.commit()
                        FILING["last"] = receipt
                finally:
                    conn.close()
            except Exception as exc:  # the item stays in the Inbox, never lost
                FILING["last"] = f"left in the Inbox ({str(exc)[:80]})"
            with _filing_lock:
                _in_flight.discard(note_id)
                FILING["done"] += 1
                FILING["running"] = FILING["done"] < FILING["total"]
        from archivist.brain import meaning
        meaning.poke()  # the filed items changed (title, tags): their vectors are refreshed now

    threading.Thread(target=run, daemon=True, name="archivist-filing").start()
    return len(jobs)


def reject(conn: sqlite3.Connection, pid: str, why: str = "") -> dict[str, Any]:
    receipt = "rejected by the user" + (f": {why}" if why else "")
    conn.execute("UPDATE mcp_proposals SET status = 'rejected', receipt = ?, decided_at = ? WHERE id = ? AND status = 'pending'",
                 (receipt, utc_now(), pid))
    return {"proposal": pid, "status": "rejected", "receipt": receipt}


def listing(conn: sqlite3.Connection, status: str = "pending", client_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
    sql = "SELECT * FROM mcp_proposals WHERE 1 = 1"
    args: list[Any] = []
    if status:
        sql += " AND status = ?"
        args.append(status)
    if client_id:
        sql += " AND client_id = ?"
        args.append(client_id)
    sql += " ORDER BY created_at DESC LIMIT ?"
    args.append(limit)
    out = []
    for r in conn.execute(sql, args):
        d = dict(r)
        d["payload"] = json.loads(d["payload"])
        out.append(d)
    return out


def summary(p: dict[str, Any]) -> str:
    """One line for the approval card."""
    x = p["payload"]
    if p["kind"] == "item":
        return f"+ « {x['title']} »" + (f" → {x['suggested_place']}" if x.get("suggested_place") else "")
    a = x["action"]
    return {"move": f"« {x['title']} » → {x.get('target_name', '')}", "link": f"« {x['title']} » ↔ « {x.get('target_name', '')} »",
            "unlink": f"« {x['title']} » ✕ « {x.get('target_name', '')} »",
            "set_fields": f"« {x['title']} » : " + ", ".join(f"{k} = {v}" for k, v in (x.get("fields") or {}).items())[:120],
            "trash": f"« {x['title']} » → corbeille"}.get(a, a)
