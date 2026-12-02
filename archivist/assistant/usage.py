"""What the model calls of a Brain add up to: sums of the usage events the engine records at each call.

Every figure here is an estimate: the tokens the provider's answers reported, priced with a table in the code
(`archivist.assistant.llm`). It is not an invoice. Reading never writes; the only thing kept is the monthly
ceiling, in the engine's settings table (no new table, no migration).

The days are UTC days, the clock of the events. One query reads the events of a whole range (grouped by day, kind
and model); nothing is asked once per day.
"""
from __future__ import annotations

import math
import sqlite3
from datetime import date, timedelta
from typing import Any

from archivist import database
from archivist.assistant import llm
from archivist.events import utc_now

# The stage a usage event is recorded with (`core._usage_event`) and the word a person reads for it.
KINDS = {"classify": "filing", "summarise_source": "summary", "describe_image": "picture",
         "read_scanned_page": "scanned page", "embed": "vectors", "ask": "conversation"}
KIND_ORDER = ("classify", "ask", "summarise_source", "describe_image", "read_scanned_page", "embed")
MAX_DAYS = 366
CEILING_KEY = "costs_monthly_ceiling_usd"
CEILING_MAX = 100_000.0
WARN_AT = 80  # percent of the ceiling at which a warning starts; at 100 it says the ceiling is passed
NOTE = ("An estimate, not an invoice: the tokens the provider's answers reported, priced with a table kept in the "
        "code. It leaves out the calls that failed before an answer, the calls whose model has no price in the "
        "table (counted apart), and what only the provider knows: its rounding, cached or discounted tokens, taxes.")
BY_USER = ("A usage event holds the kind of call, the model and the tokens: not who caused the call, so there is "
           "no sum by user.")
FIGURES = ("calls", "prompt_tokens", "completion_tokens", "unpriced")


def _empty() -> dict[str, Any]:
    return {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "unpriced": 0, "micro": 0}


def _add(into: dict[str, Any], row: sqlite3.Row) -> None:
    into["calls"] += int(row["calls"] or 0)
    into["prompt_tokens"] += int(row["prompt_tokens"] or 0)
    into["completion_tokens"] += int(row["completion_tokens"] or 0)
    into["unpriced"] += int(row["unpriced"] or 0)
    into["micro"] += int(row["micro"] or 0)


def _out(figures: dict[str, Any], **first: Any) -> dict[str, Any]:
    """Millionths of a dollar are summed as whole numbers, so that the parts always add up to the total."""
    return {**first, **{k: figures[k] for k in FIGURES}, "estimated_cost_usd": figures["micro"] / 1_000_000}


def parse_day(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValueError("a day is YYYY-MM-DD") from None


def ceiling(conn: sqlite3.Connection) -> float | None:
    value = database.get_setting(conn, CEILING_KEY)
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else None


def set_ceiling(conn: sqlite3.Connection, amount: float | None) -> float | None:
    """A positive amount in dollars for one calendar month, or None for no ceiling. A warning only: nothing in the
    engine reads it to refuse a call."""
    if amount is None:
        database.set_setting(conn, CEILING_KEY, None)
        return None
    if isinstance(amount, bool) or not isinstance(amount, (int, float)) or not math.isfinite(amount) \
            or not 0 < amount <= CEILING_MAX:
        raise ValueError(f"a ceiling is an amount above 0, at most {CEILING_MAX:.0f}, or none")
    database.set_setting(conn, CEILING_KEY, round(float(amount), 2) if amount >= 0.01 else float(amount))
    return ceiling(conn)


def ceiling_state(amount: float | None, month_micro: int) -> dict[str, Any]:
    if amount is None:
        return {"monthly_usd": None, "percent": None, "level": "none", "warn_at": WARN_AT}
    percent = month_micro / 1_000_000 / amount * 100
    level = "over" if percent >= 100 else ("warning" if percent >= WARN_AT else "ok")
    return {"monthly_usd": amount, "percent": round(percent, 1), "level": level, "warn_at": WARN_AT}


def costs(conn: sqlite3.Connection, days: int = 30, until: str = "") -> dict[str, Any]:
    """The usage of `days` days ending on `until` (today when empty): every day of the range, a day with no call
    as zeros; by kind; by model; the items filed in the range; and the calendar month under way with the ceiling.
    The total, the days, the kinds and the models are four sums of the same rows: they agree."""
    today = parse_day(utc_now()[:10])
    last = parse_day(until) if until else today
    days = max(1, min(int(days), MAX_DAYS))
    first = last - timedelta(days=days - 1)
    month_first = today.replace(day=1)
    lo, hi = min(first, month_first), max(last, today)
    rows = conn.execute(
        "SELECT substr(timestamp, 1, 10) AS day, stage, COALESCE(json_extract(details, '$.model'), '') AS model,"
        " COUNT(*) AS calls,"
        " SUM(COALESCE(json_extract(details, '$.usage.prompt_tokens'), 0)) AS prompt_tokens,"
        " SUM(COALESCE(json_extract(details, '$.usage.completion_tokens'), 0)) AS completion_tokens,"
        " SUM(json_extract(details, '$.estimated_cost_usd') IS NULL) AS unpriced,"
        " SUM(CAST(ROUND(COALESCE(json_extract(details, '$.estimated_cost_usd'), 0) * 1000000) AS INTEGER)) AS micro"
        " FROM system_events WHERE component = 'assistant' AND timestamp >= ? AND timestamp < ?"
        " AND json_valid(details) AND json_type(details, '$.usage') IS NOT NULL"
        " GROUP BY day, stage, model",
        (lo.isoformat(), (hi + timedelta(days=1)).isoformat())).fetchall()
    total, month = _empty(), _empty()
    by_day = {(first + timedelta(days=n)).isoformat(): _empty() for n in range(days)}
    by_kind: dict[str, dict[str, Any]] = {}
    by_model: dict[str, dict[str, Any]] = {}
    for row in rows:
        day = parse_day(row["day"])
        if month_first <= day <= today:
            _add(month, row)
        if not first <= day <= last:
            continue
        _add(total, row)
        _add(by_day[row["day"]], row)
        _add(by_kind.setdefault(row["stage"], _empty()), row)
        _add(by_model.setdefault(row["model"], _empty()), row)
    filed = conn.execute(
        "SELECT COUNT(DISTINCT note_id) FROM assistant_actions WHERE kind IN ('classify', 'to_checklist')"
        " AND created_at >= ? AND created_at < ?", (first.isoformat(), (last + timedelta(days=1)).isoformat())).fetchone()[0]
    stages = [s for s in KIND_ORDER if s in by_kind] + sorted(s for s in by_kind if s not in KIND_ORDER)
    return {
        "estimate": True, "note": NOTE, "by_user": BY_USER,
        "range": {"first": first.isoformat(), "last": last.isoformat(), "days": days, "clock": "UTC"},
        "total": _out(total),
        "by_day": [_out(f, day=d) for d, f in by_day.items()],
        "by_kind": [_out(by_kind[s], kind=KINDS.get(s, s), stage=s) for s in stages],
        "by_model": [_out(f, model=m or "(not named)", priced=llm.price_of(m) is not None)
                     for m, f in sorted(by_model.items(), key=lambda kv: (-kv[1]["micro"], -kv[1]["calls"], kv[0]))],
        "items_filed": int(filed),
        "per_item_usd": (total["micro"] / 1_000_000 / filed) if filed else None,
        "month": _out(month, month=today.isoformat()[:7], first=month_first.isoformat(), last=today.isoformat()),
        "ceiling": ceiling_state(ceiling(conn), month["micro"]),
        "prices": llm.price_table(),
    }
