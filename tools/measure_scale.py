#!/usr/bin/env python3
"""Measures a running engine on a data folder: start time, memory, searches, a proposal, size on disk.

    uv run python tools/measure_scale.py /tmp/brain-1000 /tmp/brain-5000 --calls 20

For each folder (made by tools/make_synthetic_brain.py; never point it at a Brain you care about: it adds items):
1. starts the engine as its own process (`python -m archivist`, a free loopback port, the fake model, a token made
   for the run and never printed, no automatic backup) and measures the time from the start of the process until
   GET /health answers 200;
2. waits until the meaning worker has nothing left to do, then reads the resident memory at rest (VmRSS in
   /proc/<pid>/status);
3. times, over `--calls` calls each (20 by default), with the standard library over HTTP like any client:
   - a search by one word over HTTP (GET /brain/search). Over HTTP every search goes by meaning first (the query's
     vector against every vector of the Brain), then by words, so this figure holds both;
   - a search by a sentence over MCP (tool `search`: the same path, by meaning then by words);
   - a proposal over MCP (tool `propose_item` from a trusted client: the checks, the item, the fake archivist's
     filing, the journal);
   - `overview` and `get_item` over MCP, for reference;
   and, after the engine is stopped, the search by words alone (the engine's function `brain.search`, SQLite FTS5,
   called on the database without HTTP: the only way to see the words apart from the vectors);
4. reads the peak resident memory (VmHWM) and the size of the database and of the folder, then stops the engine
   (SIGTERM to its pid) and waits for it.

It prints a Markdown table (one column per folder) and, with `--json`, writes the raw figures. Linux only (/proc).
What it does not measure: a real model (the fake answers in microseconds: the time of a real filing is the time of
the model call, seconds), real vectors (64 numbers here, 1,536 with a real embeddings model), and other clients at
the same moment.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import secrets
import socket
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
START_TIMEOUT_S = 120.0
SETTLE_TIMEOUT_S = 900.0
QUERIES_WORDS = ["vacuum", "rollback", "tomates", "budget", "dérailleur", "histogram", "passeport", "checklist",
                 "compost", "ranking", "token", "citation", "canary", "facture", "semis", "replica", "pager",
                 "mentor", "épices", "freins"]
QUERIES_MEANING = ["how do we roll back a release that fails its health probe",
                   "quand faut-il arroser les tomates et tailler", "why did the query planner stop using the index",
                   "préparer le budget du trimestre et les factures", "what should a newcomer do in the first week",
                   "régler le dérailleur et changer la chaîne", "alert thresholds and the error budget",
                   "itinéraire en train et réservation de l'hébergement", "rotate tokens and audit permissions",
                   "une recette de sauce avec des légumes de saison", "ranking evaluation precision and recall",
                   "notes de lecture sur un essai", "connection pool exhausted under load", "compost et paillis au printemps",
                   "container image registry capacity", "épargne et taux de l'assurance", "trace sampling and cardinality",
                   "valise et passeport avant le départ", "least privilege for session secrets", "cuisson au four et dessert"]


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def proc_kb(pid: int, field: str) -> int:
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith(field + ":"):
            return int(line.split()[1])
    return 0


def folder_bytes(folder: Path) -> int:
    return sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())


def machine() -> dict[str, Any]:
    mem_kb = next((int(line.split()[1]) for line in Path("/proc/meminfo").read_text().splitlines()
                   if line.startswith("MemTotal:")), 0)
    cpu = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                if line.startswith("model name")), "")
    release = platform.release()
    return {"cpus": os.cpu_count(), "cpu": cpu, "ram_gb": round(mem_kb / 1024 / 1024, 1), "python": platform.python_version(),
            "kernel": release, "wsl2": "microsoft" in release.lower() and "wsl2" in release.lower(),
            "sqlite": __import__("sqlite3").sqlite_version}


class Engine:
    def __init__(self, home: Path, extra_env: dict[str, str] | None = None) -> None:
        self.home, self.port, self.token = home, free_port(), secrets.token_hex(32)
        self.extra_env = dict(extra_env or {})
        self.proc: subprocess.Popen | None = None
        self.log = home.parent / (home.name + ".measure.log")

    def http(self, method: str, path: str, body: Any = None, token: str | None = None, timeout: float = 120.0) -> tuple[int, Any]:
        data = None if body is None else json.dumps(body).encode()
        headers = {"Accept": "application/json, text/event-stream"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw, status = resp.read(), resp.status
        except urllib.error.HTTPError as exc:
            raw, status = exc.read(), exc.code
        try:
            return status, json.loads(raw) if raw else None
        except ValueError:
            return status, raw.decode("utf-8", "replace")

    def owner(self, method: str, path: str, body: Any = None) -> Any:
        status, out = self.http(method, path, body, self.token)
        if not 200 <= status < 300:
            raise RuntimeError(f"{method} {path} answered {status}: {str(out)[:300]}")
        return out

    def tool(self, token: str, name: str, **arguments: Any) -> Any:
        status, out = self.http("POST", "/mcp", {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                                 "params": {"name": name, "arguments": arguments}}, token)
        if status != 200 or "result" not in out or out["result"]["isError"]:
            raise RuntimeError(f"tool {name} failed ({status}): {str(out)[:300]}")
        return json.loads(out["result"]["content"][0]["text"])

    def start(self) -> float:
        """Starts the process; returns the seconds until /health answered 200."""
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(self.home.parent), "PYTHONPATH": str(REPO),
               "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1", "ARCHIVIST_HOME": str(self.home),
               "ARCHIVIST_PORT": str(self.port), "ARCHIVIST_API_TOKEN": self.token, "ARCHIVIST_BACKUPS": "off",
               "ARCHIVIST_ASSISTANT_PROVIDER": "fake", **self.extra_env}
        t0 = time.monotonic()
        with open(self.log, "ab") as log:
            self.proc = subprocess.Popen([sys.executable, "-m", "archivist"], cwd=str(self.home.parent), env=env,
                                         stdout=log, stderr=subprocess.STDOUT)
        while time.monotonic() - t0 < START_TIMEOUT_S:
            if self.proc.poll() is not None:
                raise RuntimeError(f"the engine stopped while starting (exit {self.proc.returncode}); see {self.log}")
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=2) as resp:
                    if resp.status == 200:
                        return time.monotonic() - t0
            except OSError:
                time.sleep(0.01)
        self.stop()
        raise RuntimeError(f"the engine did not answer /health within {START_TIMEOUT_S:.0f} s; see {self.log}")

    def stop(self) -> float:
        """SIGTERM to this pid only; returns the seconds until the process ended."""
        if self.proc is None:
            return 0.0
        t0 = time.monotonic()
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(30)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(30)
        self.proc = None
        return time.monotonic() - t0


def timed(calls: int, fn) -> dict[str, float]:
    ms = []
    for i in range(calls):
        t0 = time.perf_counter()
        fn(i)
        ms.append((time.perf_counter() - t0) * 1000)
    return {"median_ms": round(statistics.median(ms), 1), "worst_ms": round(max(ms), 1), "calls": calls}


def words_only(home: Path, calls: int) -> dict[str, float]:
    """The engine's search by words alone (brain.search: SQLite FTS5), on the database, without HTTP: over HTTP every
    search goes by meaning first, so this is the only way to see the words apart."""
    sys.path.insert(0, str(REPO))
    from archivist import brain, database
    from archivist.paths import Layout
    conn = database.connect(Layout(home).database)
    try:
        return timed(calls, lambda i: brain.search(conn, QUERIES_WORDS[i % len(QUERIES_WORDS)], 10))
    finally:
        conn.close()


def measure(home: Path, calls: int) -> dict[str, Any]:
    if not (home / "data" / "second_brain.sqlite3").exists():
        raise SystemExit(f"measure_scale: {home} holds no Brain (make one with tools/make_synthetic_brain.py)")
    out: dict[str, Any] = {"folder": str(home)}
    try:
        out["synthetic"] = json.loads((home / "synthetic.json").read_text())
    except (OSError, ValueError):
        out["synthetic"] = None
    engine = Engine(home)
    out["start_s"] = round(engine.start(), 2)
    pid = engine.proc.pid  # type: ignore[union-attr]
    try:
        out["rss_at_health_mb"] = round(proc_kb(pid, "VmRSS") / 1024, 1)
        # at rest: the meaning worker has embedded what was pending, and two quiet seconds have passed
        t0 = time.monotonic()
        while True:
            st = engine.owner("GET", "/brain/meaning/status")
            if st["pending"] == 0 or time.monotonic() - t0 > SETTLE_TIMEOUT_S:
                break
            time.sleep(1.0)
        out["settle_s"] = round(time.monotonic() - t0, 1)
        out["items"] = st["notes"]
        out["vectors"] = st["embedded"]
        out["pending_vectors"] = st["pending"]
        time.sleep(2.0)
        out["rss_rest_mb"] = round(proc_kb(pid, "VmRSS") / 1024, 1)

        client = engine.owner("POST", "/mcp/clients", {"name": "measure", "level": "propose_items"})
        engine.owner("POST", f"/mcp/clients/{client['id']}/level", {"level": "propose_items", "direct": True})
        token = client["token"]
        out["overview"] = timed(calls, lambda i: engine.tool(token, "overview"))
        out["search_words_http"] = timed(calls, lambda i: engine.owner(
            "GET", "/brain/search?limit=10&q=" + urllib.request.quote(QUERIES_WORDS[i % len(QUERIES_WORDS)])))
        hits: list[str] = []

        def by_meaning(i: int) -> None:
            data = engine.tool(token, "search", query=QUERIES_MEANING[i % len(QUERIES_MEANING)], limit=10)
            hits.extend(h["id"] for h in data["items"][:1])
            out.setdefault("search_matches", {})
            for h in data["items"]:
                out["search_matches"][h["match"]] = out["search_matches"].get(h["match"], 0) + 1
        out["search_mcp"] = timed(calls, by_meaning)
        if hits:
            out["get_item"] = timed(calls, lambda i: engine.tool(token, "get_item", id=hits[i % len(hits)]))
        stamp = f"{int(time.time())}-{os.getpid()}"
        out["proposal"] = timed(calls, lambda i: engine.tool(
            token, "propose_item", title=f"Measure {stamp} proposal {i:03d}",
            content="A note proposed by tools/measure_scale.py to time a proposal: the checks, the item, the filing. "
                    "(Observability)", reason="measure of scale"))
        time.sleep(1.0)
        out["rss_after_mb"] = round(proc_kb(pid, "VmRSS") / 1024, 1)
        out["rss_peak_mb"] = round(proc_kb(pid, "VmHWM") / 1024, 1)
    finally:
        out["stop_s"] = round(engine.stop(), 2)
    out["words_only"] = words_only(home, calls)
    db = home / "data" / "second_brain.sqlite3"
    out["database_mb"] = round(sum(p.stat().st_size for p in db.parent.glob(db.name + "*")) / 1024 / 1024, 1)
    out["folder_mb"] = round(folder_bytes(home) / 1024 / 1024, 1)
    return out


def table(results: list[dict[str, Any]]) -> str:
    def row(label: str, fn) -> str:
        return f"| {label} | " + " | ".join(str(fn(r)) for r in results) + " |"

    def pair(key: str):
        return lambda r: f"{r[key]['median_ms']} / {r[key]['worst_ms']}" if key in r else "not measured"
    lines = [row("", lambda r: f"{r['synthetic']['items']:,} items" if r.get("synthetic") else Path(r["folder"]).name),
             "|---|" + "---:|" * len(results),
             row("Items in the database", lambda r: f"{r['items']:,}"),
             row("Vectors", lambda r: f"{r['vectors']:,}"),
             row("Start: process start until `/health` answers (s)", lambda r: r["start_s"]),
             row("Then, until the meaning worker had no vector left to compute (s)", lambda r: r["settle_s"]),
             row("Resident memory when `/health` first answers (MB)", lambda r: r["rss_at_health_mb"]),
             row("Resident memory at rest, VmRSS (MB)", lambda r: r["rss_rest_mb"]),
             row("Resident memory at the peak, VmHWM (MB)", lambda r: r["rss_peak_mb"]),
             row("Search by words, the engine's function alone: median / worst (ms)", pair("words_only")),
             row("Search by one word over HTTP, `GET /brain/search`: median / worst (ms)", pair("search_words_http")),
             row("Search by a sentence over MCP, tool `search`: median / worst (ms)", pair("search_mcp")),
             row("Proposal over MCP, tool `propose_item`, fake model: median / worst (ms)", pair("proposal")),
             row("`overview` over MCP: median / worst (ms)", pair("overview")),
             row("`get_item` over MCP: median / worst (ms)", pair("get_item")),
             row("Calls per figure", lambda r: r["proposal"]["calls"]),
             row("Database on disk (MB)", lambda r: r["database_mb"]),
             row("Data folder on disk (MB)", lambda r: r["folder_mb"]),
             row("Stop: SIGTERM until the process ended (s)", lambda r: r["stop_s"])]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Measure an engine on one or more data folders.")
    parser.add_argument("folders", type=Path, nargs="+")
    parser.add_argument("--calls", type=int, default=20, help="calls per figure (default 20, the least that is accepted)")
    parser.add_argument("--json", type=Path, help="also write the raw figures to this file")
    args = parser.parse_args(argv)
    if args.calls < 20:
        parser.error("--calls must be at least 20")
    if not Path("/proc/self/status").exists():
        print("measure_scale: this tool reads /proc and runs on Linux only", file=sys.stderr)
        return 2
    info = machine()
    results = []
    for folder in args.folders:
        print(f"measuring {folder} ...", file=sys.stderr, flush=True)
        results.append(measure(folder.resolve(), args.calls))
    print(f"Machine: {info['cpus']} CPUs ({info['cpu']}), {info['ram_gb']} GB of RAM, Python {info['python']}, "
          f"SQLite {info['sqlite']}, kernel {info['kernel']}" + (" (WSL2)" if info["wsl2"] else "") + ".\n")
    print(table(results))
    if args.json:
        args.json.write_text(json.dumps({"machine": info, "results": results}, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
