#!/usr/bin/env python3
"""Stops an engine with SIGTERM while the archivist is filing, starts it again, and reports every proposal and item.

    uv run python tools/stop_during_filing.py            # a temporary folder, removed at the end
    uv run python tools/stop_during_filing.py --keep /tmp/stop-trial

The engine runs the fake model, slowed down (ARCHIVIST_FAKE_DELAY_MS, 400 ms by default) so that a filing takes
long enough to be interrupted. The trial:

1. a client that waits for approval proposes `--approved` items (8 by default); the owner approves them all: the
   items exist at once and the archivist files them one by one in a background thread;
2. at the same time a trusted client proposes `--direct` items (4 by default) one after the other: each of these
   is filed inside its own request, before the receipt comes back;
3. after `--after` seconds (1.0 by default) the engine receives SIGTERM, in the middle of both;
4. the engine is started again on the same folder (no delay this time) and left to settle;
5. every proposal is read back, before and after the restart: its status, its receipt, its item, where the item
   is, how many times the journal says it was created and filed.

The verdict, printed last and returned as the exit code (0 when all hold):
- none lost: every proposal the client got a receipt for has its item, and every approved proposal has its item;
- none applied twice: one item per title, created once and filed at most once in the journal;
- none stuck: after the restart no item of the trial is left in the Inbox and no receipt still says « is filing ».
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from measure_scale import Engine  # noqa: E402  (the same process launcher as the measures)


def snapshot(engine: Engine) -> dict[str, Any]:
    proposals = engine.owner("GET", "/mcp/proposals?status=all")["proposals"]
    notes = {n["id"]: n for n in engine.owner("GET", "/brain/notes?limit=1000")["notes"]}
    spaces = {s["id"]: s for s in engine.owner("GET", "/brain/spaces")["spaces"]}
    journal: dict[str, dict[str, int]] = {}
    for e in engine.owner("GET", "/brain/timeline?limit=1000")["entries"]:
        if e["type"] == "action" and e["note_id"]:
            kinds = journal.setdefault(e["note_id"], {})
            kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
    rows = []
    for p in sorted(proposals, key=lambda p: p["payload"]["title"]):
        note = notes.get(p["note_id"] or "")
        space = spaces.get(note["space_id"]) if note else None
        rows.append({"title": p["payload"]["title"], "proposal": p["id"], "client": p["client_name"], "status": p["status"],
                     "receipt": p["receipt"], "item": p["note_id"], "item_title": note["title"] if note else None,
                     "place": (space or {}).get("name"), "in_inbox": (space or {}).get("kind") == "inbox",
                     "created": journal.get(p["note_id"] or "", {}).get("create_note", 0),
                     "filed": journal.get(p["note_id"] or "", {}).get("classify", 0)})
    titles: dict[str, int] = {}
    for n in notes.values():
        if n.get("source") != "seed":
            titles[n["title"]] = titles.get(n["title"], 0) + 1
    return {"rows": rows, "titles": titles}


def trial(home: Path, approved: int, direct: int, after_s: float, delay_ms: int) -> dict[str, Any]:
    engine = Engine(home, {"ARCHIVIST_FAKE_DELAY_MS": str(delay_ms)})
    engine.start()
    sent: list[dict[str, Any]] = []
    try:
        careful = engine.owner("POST", "/mcp/clients", {"name": "careful", "level": "propose_items"})
        trusted = engine.owner("POST", "/mcp/clients", {"name": "trusted", "level": "propose_items"})
        engine.owner("POST", f"/mcp/clients/{trusted['id']}/level", {"level": "propose_items", "direct": True})
        for i in range(approved):
            engine.tool(careful["token"], "propose_item", title=f"Approved item {i:02d}", content="Approved, then filed "
                        "in the background.", reason="trial of a stop")
        out = engine.owner("POST", "/mcp/proposals/all/approve")
        assert out["filing"] == approved, out

        def propose_direct() -> None:
            for i in range(direct):
                entry: dict[str, Any] = {"title": f"Direct item {i:02d}", "answer": None, "error": None}
                sent.append(entry)
                try:
                    entry["answer"] = engine.tool(trusted["token"], "propose_item", title=entry["title"],
                                                  content="Filed inside its own request.", reason="trial of a stop")
                except Exception as exc:  # the engine is going away: a client sees a refused or a cut connection
                    entry["error"] = f"{exc.__class__.__name__}: {str(exc)[:120]}"
        thread = threading.Thread(target=propose_direct, daemon=True)
        health: dict[str, Any] = {}

        def probe_health() -> None:   # does the engine answer anyone while a proposal is being filed in a request?
            time.sleep(min(0.15, after_s / 2))
            t = time.monotonic()
            try:
                health["status"] = engine.http("GET", "/health", timeout=60)[0]
            except Exception as exc:
                health["status"] = exc.__class__.__name__
            health["ms"] = round((time.monotonic() - t) * 1000)
        prober = threading.Thread(target=probe_health, daemon=True)
        t0 = time.monotonic()
        thread.start()
        prober.start()
        time.sleep(after_s)
        stopped_after = round(time.monotonic() - t0, 2)
        stop_s = engine.stop()   # SIGTERM to the engine's pid, then wait for the process (nothing is asked of it first)
        thread.join(60)
        prober.join(60)
    finally:
        engine.stop()

    # what the stop left, read from the database by an engine WITHOUT a model: nothing can be filed by this one
    reader = Engine(home, {"ARCHIVIST_ASSISTANT_PROVIDER": ""})
    reader.start()
    try:
        left = snapshot(reader)
    finally:
        reader.stop()

    again = Engine(home)
    start_s = again.start()
    try:
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            filing = again.owner("GET", "/mcp/filing")
            snap = snapshot(again)
            if not filing["running"] and not any(r["in_inbox"] for r in snap["rows"] if r["status"] == "applied"):
                break
            time.sleep(0.2)
        events = [e["message"] for e in again.owner("GET", "/system/events?limit=200")["events"]
                  if e["component"] == "archivist"]
    finally:
        again.stop()

    before = {r["title"]: r for r in left["rows"]}
    rows = []
    for r in snap["rows"]:
        b = before.get(r["title"])
        rows.append({**r, "at_stop": ("no proposal" if b is None else
                                      f"{b['status']}, " + ("in the Inbox" if b["in_inbox"] else f"filed in {b['place']}")
                                      if b["item"] else b["status"]),
                     "filed_before_stop": bool(b and b["filed"])})
    acknowledged = [s for s in sent if s["answer"] is not None]
    by_title = {r["title"]: r for r in rows}
    lost = [s["title"] for s in acknowledged if not (by_title.get(s["title"]) or {}).get("item_title")]
    lost += [r["title"] for r in rows if r["client"] == "careful" and not r["item_title"]]
    twice = [t for t, n in snap["titles"].items() if n > 1]
    twice += [r["title"] for r in rows if r["created"] > 1 or r["filed"] > 1]
    stuck = [r["title"] for r in rows if r["status"] == "applied" and (r["in_inbox"] or "is filing" in (r["receipt"] or ""))]
    stuck += [r["title"] for r in rows if r["status"] == "pending"]
    return {"approved": approved, "direct": direct, "delay_ms": delay_ms, "stopped_after_s": stopped_after,
            "health_during_a_proposal": health, "stop_s": round(stop_s, 2), "restart_s": round(start_s, 2),
            "sent_direct": sent, "rows": rows, "events_after_restart": events,
            "interrupted": sum(1 for r in rows if r["item"] and not r["filed_before_stop"]),
            "lost": lost, "twice": twice, "stuck": stuck}


def report(result: dict[str, Any]) -> str:
    h = result["health_during_a_proposal"]
    lines = [f"SIGTERM sent {result['stopped_after_s']} s after the approvals (fake model, {result['delay_ms']} ms per "
             f"answer). The process ended {result['stop_s']} s after SIGTERM; the restart answered /health after "
             f"{result['restart_s']} s.",
             f"While a trusted client's proposal was being filed, GET /health answered {h.get('status')} after "
             f"{h.get('ms')} ms.", "",
             "| Proposal | Client | When the engine stopped | After the restart | Created | Filed | Receipt after the restart |",
             "|---|---|---|---|---:|---:|---|"]
    for r in result["rows"]:
        now = (f"{r['status']}, " + ("in the Inbox" if r["in_inbox"] else f"filed in {r['place']}")) if r["item"] else r["status"]
        lines.append(f"| {r['title']} | {r['client']} | {r['at_stop']} | {now} | {r['created']} | {r['filed']} | {r['receipt']} |")
    lines.append("")
    for s in result["sent_direct"]:
        got = (f"receipt « {s['answer']['receipt']} »" if s["answer"] else f"no answer ({s['error']})")
        row = next((r for r in result["rows"] if r["title"] == s["title"]), None)
        lines.append(f"- {s['title']}: the client got {got}; in the database: "
                     + ("no proposal and no item" if row is None else f"proposal {row['status']}, item "
                        + ("present" if row["item_title"] else "absent")) + ".")
    lines += [""] + [f"- event after the restart: {m}" for m in result["events_after_restart"]]
    lines += ["", f"Interrupted (an item that existed without being filed when the engine stopped): {result['interrupted']}.",
              f"Lost: {len(result['lost'])} {result['lost'] or ''}".rstrip(),
              f"Applied twice: {len(result['twice'])} {result['twice'] or ''}".rstrip(),
              f"Stuck after the restart: {len(result['stuck'])} {result['stuck'] or ''}".rstrip()]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stop an engine in the middle of a filing, restart it, report.")
    parser.add_argument("--keep", type=Path, help="a NEW folder to work in and keep (default: a temporary one, removed)")
    parser.add_argument("--approved", type=int, default=8)
    parser.add_argument("--direct", type=int, default=4)
    parser.add_argument("--after", type=float, default=1.0, help="seconds between the approvals and SIGTERM")
    parser.add_argument("--delay-ms", type=int, default=400, help="how long the fake model takes for each answer")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    if args.keep is not None:
        if args.keep.exists() and any(args.keep.iterdir()):
            parser.error(f"{args.keep} is not empty: give a new folder")
        args.keep.mkdir(parents=True, exist_ok=True)
        work = args.keep.resolve()
    else:
        work = Path(tempfile.mkdtemp(prefix="archivist-stop-"))
    try:
        result = trial(work / "brain", args.approved, args.direct, args.after, args.delay_ms)
    finally:
        if args.keep is None:
            shutil.rmtree(work, ignore_errors=True)   # the folder made a few lines above, nothing else
    print(report(result))
    if args.json:
        args.json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if not (result["lost"] or result["twice"] or result["stuck"]) else 1


if __name__ == "__main__":
    sys.exit(main())
