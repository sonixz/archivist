#!/usr/bin/env python3
"""Runs the quality cases of the filing against a running engine, through MCP, and prints a scored table.

THIS SPENDS REAL MODEL CREDIT: one model call per case for the filing (plus the vectors), on the owner's own key.
It is not a test: it is never part of the default test command (`unittest discover -s tests/python`), nothing
imports it, and it refuses an engine that runs the fake model unless `--allow-fake` is given (a smoke test of the
runner itself: the fake's filing says nothing about quality).

    export ARCHIVIST_API_TOKEN=<the owner's token of the engine>      # never an argument
    uv run python quality/run.py --url http://127.0.0.1:8765 --json quality/results/<date>-<model>.json

Use a NEW, empty Brain (a temporary ARCHIVIST_HOME): the cases build on each other (a later case should be filed
next to an earlier one and linked to it), and places that already exist change what the archivist decides. The
runner says how many items the Brain held before it started, and refuses a Brain that is not empty unless
`--allow-existing` is given.

What it does: creates one trusted MCP client (level propose_items, direct), proposes each case of
`quality/cases.jsonl` in order with the tool `propose_item` (a pause keeps it under the limit of 60 proposals a
minute), then reads what happened to each item and scores it:

- kind: the item was filed in a place of an expected kind (project, area or resource);
- place: the name of the place holds one of the case's acceptable words (case and accents ignored);
- links: every earlier case the item should be linked to is linked (in either direction);
- inbox: the item stayed in the Inbox exactly when the case expects it (too vague to file);
- type: a typed item kept its type;
- title: whether the archivist rewrote the title (shown, not scored);
- tokens and estimated cost: from the engine's own usage events (`GET /system/events`, component assistant,
  stage classify). The cost is the engine's estimate from its price table, not the provider's invoice, and the
  vectors are not in it.

Cases are written for this repository: no real person, no real organisation, nothing private.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
DEFAULT_CASES = HERE / "cases.jsonl"
PAUSE_S = 1.1  # under 60 proposals a minute


def fold(text: str) -> str:
    """Lower case, no accents: « Opérations » and "operations" compare equal."""
    return "".join(c for c in unicodedata.normalize("NFKD", str(text).casefold()) if not unicodedata.combining(c))


class Api:
    def __init__(self, url: str, owner_token: str) -> None:
        self.url, self.owner_token = url.rstrip("/"), owner_token

    def http(self, method: str, path: str, body: Any = None, token: str | None = None) -> tuple[int, Any]:
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Accept": "application/json, text/event-stream"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(self.url + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                status, raw = resp.status, resp.read()
        except urllib.error.HTTPError as exc:
            status, raw = exc.code, exc.read()
        try:
            return status, json.loads(raw) if raw else None
        except ValueError:
            return status, raw.decode("utf-8", "replace")

    def owner(self, method: str, path: str, body: Any = None) -> Any:
        status, out = self.http(method, path, body, self.owner_token)
        if not 200 <= status < 300:
            raise SystemExit(f"quality/run.py: {method} {path} answered {status}: {str(out)[:300]}")
        return out

    def tool(self, token: str, name: str, **arguments: Any) -> tuple[bool, Any]:
        status, out = self.http("POST", "/mcp", {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                                 "params": {"name": name, "arguments": arguments}}, token)
        if status != 200 or "result" not in (out or {}):
            raise SystemExit(f"quality/run.py: tool {name} failed ({status}): {str(out)[:300]}")
        text = out["result"]["content"][0]["text"]
        try:
            return bool(out["result"]["isError"]), json.loads(text)
        except ValueError:
            return bool(out["result"]["isError"]), text


def load_cases(path: Path) -> list[dict[str, Any]]:
    cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    seen: list[str] = []
    for c in cases:
        missing = [k for k in ("id", "title", "content", "reason", "expect") if k not in c]
        if missing:
            raise SystemExit(f"quality/run.py: case {c.get('id', '?')} lacks {', '.join(missing)}")
        later = [x for x in c["expect"].get("links_to", []) if x not in seen]
        if later:
            raise SystemExit(f"quality/run.py: case {c['id']} links to {later}, which do not come before it")
        seen.append(c["id"])
    return cases


def usage_events(api: Api) -> list[dict[str, Any]]:
    events = api.owner("GET", "/system/events?limit=500")["events"]
    return [e for e in events if e["component"] == "assistant" and e["stage"] == "classify"]


def score(case: dict[str, Any], row: dict[str, Any]) -> dict[str, Any]:
    """Each check is True, False or None (not applicable to this case)."""
    exp = case["expect"]
    want_inbox = bool(exp.get("stays_in_inbox"))
    checks: dict[str, bool | None] = {"inbox": row["in_inbox"] == want_inbox}
    if want_inbox or row["refused"]:
        checks.update(kind=None, place=None, links=None)
    else:
        checks["kind"] = row["place_kind"] in exp.get("place_kinds", [])
        words = [fold(w) for w in exp.get("place_keywords", [])]
        checks["place"] = any(w in fold(row["place_name"]) for w in words) if words else None
        wanted = exp.get("links_to", [])
        checks["links"] = all(w in row["linked_cases"] for w in wanted) if wanted else None
    checks["type"] = (row["type"] == exp["type"]) if exp.get("type") else None
    return checks


def run(api: Api, cases: list[dict[str, Any]], pause_s: float) -> dict[str, Any]:
    status = api.owner("GET", "/assistant/status")
    before = len(usage_events(api))
    last_event = max([e["id"] for e in usage_events(api)], default=0)
    client = api.owner("POST", "/mcp/clients", {"name": f"quality run {time.strftime('%Y-%m-%d %H:%M')}",
                                                "level": "propose_items"})
    api.owner("POST", f"/mcp/clients/{client['id']}/level", {"level": "propose_items", "direct": True})
    token = client["token"]
    item_of: dict[str, str] = {}
    rows: list[dict[str, Any]] = []
    try:
        for n, case in enumerate(cases):
            if n:
                time.sleep(pause_s)
            args = {k: case[k] for k in ("title", "content", "reason", "source", "type", "fields") if case.get(k)}
            t0 = time.monotonic()
            is_error, out = api.tool(token, "propose_item", **args)
            seconds = round(time.monotonic() - t0, 2)
            row: dict[str, Any] = {"id": case["id"], "language": case.get("language"), "proposed_title": case["title"],
                                   "seconds": seconds, "refused": None, "in_inbox": False, "place_kind": None,
                                   "place_name": "", "title": None, "retitled": None, "type": None, "linked_cases": [],
                                   "receipt": None, "question": None}
            if is_error or not out.get("item"):
                row["refused"] = out.get("refused") if isinstance(out, dict) else str(out)
                row["receipt"] = out.get("receipt") if isinstance(out, dict) else None
                rows.append(row)
                print(f"  {case['id']}  refused: {row['refused'] or row['receipt']}", file=sys.stderr, flush=True)
                continue
            item_of[case["id"]] = out["item"]
            row["item"] = out["item"]
            row["receipt"] = out["receipt"]
            rows.append(row)
            print(f"  {case['id']}  {seconds:5.1f} s  {out['receipt']}", file=sys.stderr, flush=True)

        # read everything once all the cases are in: a link can be made from the later item to the earlier one
        spaces = {s["id"]: s for s in api.owner("GET", "/brain/spaces")["spaces"]}
        case_of = {v: k for k, v in item_of.items()}
        for row in rows:
            if "item" not in row:
                continue
            meta = api.owner("GET", f"/brain/items/{row['item']}")
            space = spaces.get(meta["space_id"], {})
            _, got = api.tool(token, "get_item", id=row["item"])
            linked = {x["id"] for x in got["links_out"] + got["links_in"]}
            row.update(title=meta["title"], retitled=meta["title"] != row["proposed_title"],
                       in_inbox=space.get("kind") == "inbox", place_kind=space.get("kind"), place_name=space.get("name", ""),
                       type=meta.get("item_type"), question=meta.get("question"),
                       linked_cases=sorted(case_of[i] for i in linked if i in case_of))
        for case, row in zip(cases, rows):
            row["checks"] = score(case, row)
    finally:
        api.owner("DELETE", f"/mcp/clients/{client['id']}")  # the run's token dies with the run

    events = [e for e in usage_events(api) if e["id"] > last_event]
    usage = {"calls": len(events),
             "prompt_tokens": sum((e["details"] or {}).get("usage", {}).get("prompt_tokens", 0) for e in events),
             "completion_tokens": sum((e["details"] or {}).get("usage", {}).get("completion_tokens", 0) for e in events),
             "estimated_cost_usd": round(sum((e["details"] or {}).get("estimated_cost_usd") or 0 for e in events), 6),
             "models": sorted({(e["details"] or {}).get("model", "?") for e in events}),
             "more_events_than_the_route_returns": before + len(events) >= 500}
    totals: dict[str, dict[str, int]] = {}
    for row in rows:
        for name, ok in row["checks"].items():
            if ok is not None:
                t = totals.setdefault(name, {"right": 0, "of": 0})
                t["right"] += 1 if ok else 0
                t["of"] += 1
    return {"date": time.strftime("%Y-%m-%d %H:%M:%S %z"), "url": api.url, "provider": status["provider"],
            "classify_model": status.get("assistant_classify_model"), "cases": len(cases), "rows": rows, "totals": totals,
            "retitled": sum(1 for r in rows if r["retitled"]), "refused": sum(1 for r in rows if r["refused"]),
            "usage": usage}


def table(result: dict[str, Any]) -> str:
    def mark(v: bool | None) -> str:
        return "–" if v is None else ("yes" if v else "NO")
    lines = ["| Case | Lang | Filed in | Kind | Place | Links | Inbox | Type | Title rewritten | Seconds |",
             "|---|---|---|---|---|---|---|---|---|---:|"]
    for r in result["rows"]:
        c = r["checks"]
        where = "refused" if r["refused"] else ("Inbox" if r["in_inbox"] else f"{r['place_kind']} › {r['place_name']}")
        lines.append(f"| {r['id']} | {r['language'] or ''} | {where} | {mark(c.get('kind'))} | {mark(c.get('place'))} | "
                     f"{mark(c.get('links'))} | {mark(c.get('inbox'))} | {mark(c.get('type'))} | "
                     f"{'–' if r['retitled'] is None else ('yes' if r['retitled'] else 'no')} | {r['seconds']} |")
    t = result["totals"]

    def total(name: str) -> str:
        return f"{t[name]['right']}/{t[name]['of']}" if name in t else "–"
    lines.append(f"| **Right** | | | {total('kind')} | {total('place')} | {total('links')} | {total('inbox')} | "
                 f"{total('type')} | {result['retitled']} of {result['cases']} | |")
    u = result["usage"]
    lines += ["", f"Run of {result['date']} against {result['url']}: provider {result['provider']}, model "
                  f"{', '.join(u['models']) or result['classify_model']}; {result['cases']} cases, {result['refused']} refused.",
              f"Usage, from the engine's events: {u['calls']} model calls, {u['prompt_tokens']:,} tokens in, "
              f"{u['completion_tokens']:,} tokens out, estimated cost {u['estimated_cost_usd']:.4f} USD "
              "(the engine's price table, not an invoice; vectors not counted)."]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the quality cases against a running engine. Spends real model credit.")
    parser.add_argument("--url", default="http://127.0.0.1:8765", help="the engine's address (loopback)")
    parser.add_argument("--owner-token-env", default="ARCHIVIST_API_TOKEN",
                        help="the environment variable that holds the owner's token (default ARCHIVIST_API_TOKEN)")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--json", type=Path, help="also write the full result to this file")
    parser.add_argument("--allow-fake", action="store_true",
                        help="run against the fake model: a smoke test of this runner only, its scores mean nothing")
    parser.add_argument("--allow-existing", action="store_true", help="run against a Brain that already holds items")
    parser.add_argument("--pause", type=float, default=PAUSE_S, help=f"seconds between two proposals (default {PAUSE_S})")
    args = parser.parse_args(argv)

    owner_token = os.environ.get(args.owner_token_env, "").strip()
    if not owner_token:
        print(f"quality/run.py: {args.owner_token_env} is not set: export the owner's token of the engine in it",
              file=sys.stderr)
        return 2
    cases = load_cases(args.cases)
    api = Api(args.url, owner_token)
    status = api.owner("GET", "/assistant/status")
    if status["provider"] == "fake" and not args.allow_fake:
        print("quality/run.py: this engine runs the fake model (ARCHIVIST_ASSISTANT_PROVIDER=fake): its filing says "
              "nothing about quality. Start the engine with a real model key, or pass --allow-fake to smoke-test the "
              "runner.", file=sys.stderr)
        return 2
    if not status["configured"]:
        print("quality/run.py: this engine has no model key: every case would stay in the Inbox. Nothing was run.",
              file=sys.stderr)
        return 2
    overview = api.owner("GET", "/brain/notes?limit=1000")["notes"]
    existing = [n for n in overview if n.get("source") != "seed"]
    if existing and not args.allow_existing:
        print(f"quality/run.py: this Brain already holds {len(existing)} item(s): the cases are written for a new, "
              "empty Brain (start the engine on a temporary ARCHIVIST_HOME), or pass --allow-existing.", file=sys.stderr)
        return 2
    if status["provider"] != "fake":
        print(f"quality/run.py: {len(cases)} cases, one real model call each, on the key of the engine at {args.url}.",
              file=sys.stderr)
    result = run(api, cases, max(0.0, args.pause))
    result["items_before"] = len(existing)
    print(table(result))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
