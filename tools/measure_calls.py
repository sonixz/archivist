#!/usr/bin/env python3
"""Measure the journal of the agents' calls at size: what a row takes, adds to a call, and costs to read.

    python tools/measure_calls.py [--calls 100000]

A throwaway database gets that many made-up calls, spread over the last 90 days (six clients, twelve tools); the
engine's own functions then write and read it, 20 times each. Standard library and this checkout only; no engine is
started, no network, no model. Prints a Markdown table.
"""
from __future__ import annotations

import argparse
import random
import statistics
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from archivist import database  # noqa: E402
from archivist.mcp import calls, server  # noqa: E402

TIMES = 20


def timed(work) -> str:
    ms = []
    for _ in range(TIMES):
        started = time.perf_counter()
        work()
        ms.append((time.perf_counter() - started) * 1000)
    return f"{statistics.median(ms):.1f} / {max(ms):.1f}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--calls", type=int, default=100_000)
    n = parser.parse_args().calls
    rnd = random.Random(1)
    tools = list(server.TOOLS) + ["propose_item"]
    now = datetime.now(timezone.utc)
    ages = sorted((rnd.uniform(0, 90 * 86400) for _ in range(n)), reverse=True)
    with tempfile.TemporaryDirectory(prefix="archivist-calls-") as tmp:
        db = Path(tmp) / "b.sqlite3"
        database.migrate(db)
        with database.session(db) as conn:
            client = server.create_client(conn, "Agent")
        conn = database.connect(db)
        conn.execute("VACUUM")
        empty = db.stat().st_size
        conn.executemany(
            "INSERT INTO mcp_calls (at, client_id, client_name, tool, ms, size, outcome, reason) VALUES (?,?,?,?,?,?,?,?)",
            (((now - timedelta(seconds=age)).isoformat(timespec="milliseconds").replace("+00:00", "Z"), f"c{k:010d}", f"Agent {k}",
              rnd.choice(tools), rnd.randrange(400), rnd.randrange(12_000), "refused" if refused else "ok",
              "already in the Brain: « A title of some length » (0123456789abcdef); propose a change to it instead" if refused else None)
             for age in ages for k, refused in [(rnd.randrange(6), rnd.random() < 0.05)]))
        conn.commit()
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        size = db.stat().st_size - empty

        def write() -> None:
            calls.record(conn, client, "search", 12, 3400)
            conn.commit()

        middle = conn.execute("SELECT id FROM mcp_calls ORDER BY id LIMIT 1 OFFSET ?", (n // 2,)).fetchone()[0]
        month = (now - timedelta(days=29)).date().isoformat()
        print(f"| {n:,} calls over 90 days | |\n|---|---:|")
        for what, value in (
                ("Size on disk (MB)", f"{size / 1e6:.1f}"),
                ("Bytes for one call", f"{size / n:.0f}"),
                ("Write one row, with its commit: median / worst (ms)", timed(write)),
                ("A page of 50, the newest: median / worst (ms)", timed(lambda: calls.listing(conn))),
                ("A page of 50, from the middle (ms)", timed(lambda: calls.listing(conn, before=middle))),
                ("A page of 50 of one client over 30 days (ms)", timed(lambda: calls.listing(conn, since=month, client="Agent 3"))),
                ("The figures of 30 days (ms)", timed(lambda: calls.stats(conn, 30))),
                ("The figures of 90 days (ms)", timed(lambda: calls.stats(conn, 90)))):
            print(f"| {what} | {value} |")
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
