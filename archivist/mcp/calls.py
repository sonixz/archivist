"""The journal of the agents' calls: one row per `tools/call`, in the Brain's database (migration 0021).

A row says when, who, which tool, how long, the size of the answer, and how it ended: `ok`, `refused` (the engine
said no, and `reason` says why) or `failed` (the tool broke). It never holds the arguments of a call, what it
answered or a token; a reason is the sentence the agent got, which can repeat the name of an item, a place or a tool.

What is not here: the other messages of the protocol (initialize, tools/list, ping), and a caller whose token was
never issued, which must not be able to fill the disk.

The days are UTC days, like the costs'. The journal keeps today and the `keep_days` days before it: what is older is
never shown, and is deleted at the engine's start, at the first call of a new day and when the owner lowers the number.
"""
from __future__ import annotations

import re
import sqlite3
from datetime import date, datetime, timedelta, timezone
from typing import Any

from archivist import database
from archivist.events import utc_now

OUTCOMES = ("ok", "refused", "failed")
KEEP_KEY = "mcp_calls_keep_days"
DELETED_KEY = "mcp_calls_deleted_before"  # the newest day a deletion went up to (nothing before it is complete)
KEEP_DEFAULT = 90
KEEP_MAX = 3650
PAGE = 50
PAGE_MAX = 500
MAX_DAYS = 366
HOURS_MAX_DAYS = 31  # a longer range has too many hours for one answer: `by_hour` is null
TOOL_CHARS = 60      # the name of an unknown tool is the caller's own text
REASON_CHARS = 300
FIGURES = ("calls", "ok", "refused", "failed", "ms", "size")


# ------------------------------------------------------------------ writing
def record(conn: sqlite3.Connection, client: dict[str, Any], tool: str, ms: int, size: int, outcome: str = "ok",
           reason: str = "") -> None:
    now = utc_now()
    conn.execute("INSERT INTO mcp_calls (at, client_id, client_name, tool, ms, size, outcome, reason)"
                 " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                 (now, client["id"], client["name"], tool[:TOOL_CHARS], max(0, int(ms)), size, outcome,
                  " ".join(reason.split())[:REASON_CHARS] or None))
    prune(conn)


# ------------------------------------------------------------------ how long
def keep_days(conn: sqlite3.Connection) -> int:
    value = database.get_setting(conn, KEEP_KEY)
    ok = isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= KEEP_MAX
    return value if ok else KEEP_DEFAULT


def _cutoff(conn: sqlite3.Connection) -> str:
    """The first day kept (today and the `keep_days` days before it)."""
    return (date.fromisoformat(utc_now()[:10]) - timedelta(days=keep_days(conn))).isoformat()


def prune(conn: sqlite3.Connection) -> int:
    """Deletes what is older than the limit; does nothing when this was done up to the same day already."""
    first = _cutoff(conn)
    if first <= str(database.get_setting(conn, DELETED_KEY) or ""):
        return 0
    gone = conn.execute("DELETE FROM mcp_calls WHERE at < ?", (first,)).rowcount
    database.set_setting(conn, DELETED_KEY, first)
    return gone


def keep(conn: sqlite3.Connection) -> dict[str, Any]:
    """The limit, and since when the journal is complete: the day it began in this Brain, or the last deletion."""
    began = conn.execute("SELECT applied_at FROM schema_migrations WHERE version = 21").fetchone()
    day = max(_cutoff(conn), str(database.get_setting(conn, DELETED_KEY) or ""))
    since = max(day + "T00:00:00.000Z", str(began["applied_at"]) if began else "")
    return {"keep_days": keep_days(conn), "complete_since": since}


def set_keep(conn: sqlite3.Connection, days: int) -> dict[str, Any]:
    if not 1 <= days <= KEEP_MAX:
        raise ValueError(f"the journal is kept from 1 to {KEEP_MAX} days")
    database.set_setting(conn, KEEP_KEY, days)
    deleted = prune(conn)
    return {**keep(conn), "deleted": deleted}


# ------------------------------------------------------------------ reading (never writes)
def _instant(text: str, end: bool) -> str:
    """A bound of a range, as the journal writes its instants. A day (YYYY-MM-DD, UTC) is taken whole; an instant
    needs its offset (2026-12-22T14:00:00Z, or -05:00) and, as an end, is not included."""
    text = text.strip()
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            day = date.fromisoformat(text) + timedelta(days=1 if end else 0)
            return day.isoformat() + "T00:00:00.000Z"
        at = datetime.fromisoformat(text.replace(" ", "+"))  # a « + » left as it is in an address arrives as a space
        if at.tzinfo is None:
            raise ValueError
        return at.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    except (ValueError, OverflowError):
        raise ValueError("a date is a UTC day (YYYY-MM-DD) or an instant with its offset (2026-12-22T14:00:00Z)") from None


def listing(conn: sqlite3.Connection, before: int = 0, limit: int = PAGE, since: str = "", until: str = "",
            client: str = "", tool: str = "", outcome: str = "") -> dict[str, Any]:
    """One page, newest first. `next` is what to pass as `before` for the page after it (null on the last one): new
    calls that arrive meanwhile never shift the pages. `total` counts what the filters match, `kept` the journal."""
    if outcome and outcome not in OUTCOMES:
        raise ValueError("an outcome is ok, refused or failed")
    first = _cutoff(conn) + "T00:00:00.000Z"
    where, params = ["at >= ?"], [max(first, _instant(since, False)) if since else first]
    if until:
        end = _instant(until, True)
        if since and end <= _instant(since, False):
            raise ValueError("the range ends before it starts")
        where.append("at < ?")
        params.append(end)
    if client:
        where.append("(client_id = ? OR client_name = ?)")
        params += [client, client]
    for column, value in (("tool", tool), ("outcome", outcome)):
        if value:
            where.append(f"{column} = ?")
            params.append(value)
    match = " AND ".join(where)
    limit = max(1, min(int(limit), PAGE_MAX))
    rows = conn.execute(f"SELECT * FROM mcp_calls WHERE {match}" + (" AND id < ?" if before else "")
                        + " ORDER BY id DESC LIMIT ?", (*params, *([before] if before else []), limit + 1)).fetchall()
    kept = conn.execute("SELECT COUNT(*) FROM mcp_calls WHERE at >= ?", (first,)).fetchone()[0]
    total = conn.execute(f"SELECT COUNT(*) FROM mcp_calls WHERE {match}", params).fetchone()[0] if len(where) > 1 or since else kept
    page = rows[:limit]
    return {"kept": kept, "total": total, "next": page[-1]["id"] if len(rows) > limit else None, **keep(conn),
            "calls": [{"id": r["id"], "at": r["at"], "client": r["client_name"], "client_id": r["client_id"],
                       "tool": r["tool"], "ms": r["ms"], "size": r["size"], "ok": r["outcome"] == "ok",
                       "outcome": r["outcome"], "reason": r["reason"]} for r in page]}


def _empty() -> dict[str, int]:
    return dict.fromkeys(FIGURES, 0)


def _out(figures: dict[str, int], **first: Any) -> dict[str, Any]:
    return {**first, **figures, "avg_ms": round(figures["ms"] / figures["calls"]) if figures["calls"] else None}


def stats(conn: sqlite3.Connection, days: int = 30, until: str = "") -> dict[str, Any]:
    """The figures of `days` UTC days ending on `until` (today when empty): the total, by client, by tool, every day,
    and every hour up to the one under way (a range of at most 31 days). A day or an hour with no call is zeros.
    They are sums of the same rows, read by one query: they agree."""
    now = utc_now()
    try:
        last = date.fromisoformat(until or now[:10])
        days = max(1, min(int(days), MAX_DAYS))
        first = last - timedelta(days=days - 1)
        end = last + timedelta(days=1)
    except (ValueError, OverflowError):
        raise ValueError("a day is YYYY-MM-DD") from None
    rows = conn.execute(
        "SELECT substr(at, 1, 13) AS hour, client_id, client_name, tool, COUNT(*) AS calls,"
        " SUM(outcome = 'ok') AS ok, SUM(outcome = 'refused') AS refused, SUM(outcome = 'failed') AS failed,"
        " SUM(ms) AS ms, SUM(size) AS size FROM mcp_calls WHERE at >= ? AND at < ?"
        " GROUP BY hour, client_id, client_name, tool",
        (max(first.isoformat(), _cutoff(conn)), end.isoformat())).fetchall()
    total = _empty()
    by_day = {(first + timedelta(days=n)).isoformat(): _empty() for n in range(days)}
    by_hour = {f"{d}T{h:02d}": _empty() for d in by_day for h in range(24) if f"{d}T{h:02d}" <= now[:13]} \
        if days <= HOURS_MAX_DAYS else None
    by_client: dict[tuple[str, str], dict[str, int]] = {}
    by_tool: dict[str, dict[str, int]] = {}
    for row in rows:
        into = [total, by_day[row["hour"][:10]], by_tool.setdefault(row["tool"], _empty()),
                by_client.setdefault((row["client_id"], row["client_name"]), _empty())]
        if by_hour is not None:
            into.append(by_hour.setdefault(row["hour"], _empty()))
        for figures in into:
            for k in FIGURES:
                figures[k] += int(row[k])
    return {
        "range": {"first": first.isoformat(), "last": last.isoformat(), "days": days, "clock": "UTC"},
        **keep(conn),
        "total": _out(total),
        "by_client": [_out(f, client_id=c, client=n) for (c, n), f in sorted(by_client.items(), key=lambda x: (-x[1]["calls"], x[0]))],
        "by_tool": [_out(f, tool=t) for t, f in sorted(by_tool.items(), key=lambda x: (-x[1]["calls"], x[0]))],
        "by_day": [_out(f, day=d) for d, f in by_day.items()],
        "by_hour": None if by_hour is None else [_out(f, hour=h + ":00:00Z") for h, f in sorted(by_hour.items())],
    }
