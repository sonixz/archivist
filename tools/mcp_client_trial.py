#!/usr/bin/env python3
"""Drives a running Archivist through the official MCP Python SDK (the `mcp` package), over Streamable HTTP.

What it does, in order: initialize, tools/list, three read tools (overview, search, recent), then, when the
client's level allows it, propose_item, my_proposals, get_item on the new item and propose_change (the trial item
goes to the trash, so the Brain is left as it was found; `--keep-item` skips that step). Each step prints one line;
the exit code is 0 only when every step that ran succeeded.

    export ARCHIVIST_MCP_TOKEN=<token>           # the client's token, from POST /mcp/clients (never an argument)
    uv run python tools/mcp_client_trial.py --url http://127.0.0.1:8765/mcp

A client that can only start a command reaches the engine through the stdio relay; `--relay <client id>` tries
that path instead (the SDK starts `python -m archivist.mcp.relay --client <id>`, which reads the port and the
client's token from the data folder named by ARCHIVIST_HOME; no token variable is needed):

    ARCHIVIST_HOME=<data folder> uv run python tools/mcp_client_trial.py --relay <client id>

The SDK is a development dependency (group `mcp-sdk` in pyproject.toml), not a dependency of the engine.
Exit codes: 0 every step passed, 1 a step failed, 2 the script could not start (no token, no SDK).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from typing import Any

DEFAULT_URL = "http://127.0.0.1:8765/mcp"
DEFAULT_TOKEN_ENV = "ARCHIVIST_MCP_TOKEN"


class Trial:
    """The steps and their outcome. A step is a name, ok or not, and one line of detail."""

    def __init__(self, quiet: bool = False) -> None:
        self.steps: list[dict[str, Any]] = []
        self.quiet = quiet

    def record(self, name: str, ok: bool, detail: str, **data: Any) -> None:
        self.steps.append({"step": name, "ok": ok, "detail": detail, **data})
        if not self.quiet:
            print(f"{'ok  ' if ok else 'FAIL'}  {name:<16} {detail}", flush=True)

    def skip(self, name: str, why: str) -> None:
        self.steps.append({"step": name, "ok": True, "skipped": True, "detail": why})
        if not self.quiet:
            print(f"skip  {name:<16} {why}", flush=True)

    @property
    def failed(self) -> list[str]:
        return [s["step"] for s in self.steps if not s["ok"]]


def tool_json(result: Any) -> tuple[bool, Any]:
    """(is_error, the tool's JSON text parsed) from a CallToolResult of the SDK."""
    text = ""
    for part in getattr(result, "content", None) or []:
        if getattr(part, "type", "") == "text":
            text = part.text
            break
    try:
        data = json.loads(text)
    except ValueError:
        data = text
    return bool(getattr(result, "is_error", getattr(result, "isError", False))), data


async def run(url: str, token: str, mode: str, title: str, keep_item: bool, trial: Trial, relay: str = "") -> None:
    from contextlib import AsyncExitStack

    from mcp import Client, StdioServerParameters
    from mcp.client.streamable_http import streamable_http_client
    from mcp.shared._httpx_utils import create_mcp_http_client

    async with AsyncExitStack() as stack:
        if relay:  # the relay as a subprocess of the SDK, with this process's environment (ARCHIVIST_HOME)
            server: Any = StdioServerParameters(command=sys.executable, args=["-m", "archivist.mcp.relay", "--client", relay],
                                                env=dict(os.environ))
        else:
            http = await stack.enter_async_context(create_mcp_http_client(headers={"Authorization": f"Bearer {token}"}))
            server = streamable_http_client(url, http_client=http)
        async with Client(server, mode=mode) as client:
            info = client.server_info
            trial.record("initialize", True, f"protocol {client.protocol_version}, server "
                         f"{info.name if info else '?'} {info.version if info else ''}".rstrip(),
                         protocol=client.protocol_version, server=info.name if info else None)

            listed = await client.list_tools()
            names = [t.name for t in listed.tools]
            trial.record("tools/list", bool(names), f"{len(names)} tools: {', '.join(names)}", tools=names)

            async def call(step: str, name: str, args: dict[str, Any], say) -> Any:
                """One tool call as one step; `say(data)` makes the line. Returns the data, or None when refused."""
                try:
                    is_error, data = tool_json(await client.call_tool(name, args))
                except Exception as exc:  # a protocol error (level, unknown tool): the step fails, the trial goes on
                    trial.record(step, False, f"{exc.__class__.__name__}: {exc}")
                    return None
                if is_error:
                    refused = data.get("refused") if isinstance(data, dict) else data
                    trial.record(step, False, f"refused: {refused}", refused=str(refused))
                    return None
                trial.record(step, True, say(data))
                return data

            await call("overview", "overview", {}, lambda d: f"{d['items']} items, {d['inbox']} in the Inbox, "
                                                               f"{len(d['places'])} places")
            await call("search", "search", {"query": "archivist", "limit": 5},
                       lambda d: f"{len(d['items'])} hits for « archivist »")
            await call("recent", "recent", {}, lambda d: f"{d['total']} items, page {d['page']} of {d['pages']}")

            if "propose_item" not in names:
                trial.skip("propose_item", "this client's level is read: nothing proposed")
                await call("my_proposals", "my_proposals", {}, lambda d: f"{len(d['proposals'])} proposals")
                return
            proposal = await call("propose_item", "propose_item", {
                "title": title,
                "content": "A note written by tools/mcp_client_trial.py to check that a client of the official MCP "
                           "SDK can propose an item and read its receipt. It holds nothing else.",
                "reason": "trial of the MCP door with the official SDK",
                "source": "file:tools/mcp_client_trial.py"},
                lambda d: f"{d['status']}: {d['receipt']}")
            mine = await call("my_proposals", "my_proposals", {}, lambda d: f"{len(d['proposals'])} proposals, the last: "
                              + (f"{d['proposals'][0]['status']} {d['proposals'][0]['what']}" if d["proposals"] else "none"))
            if proposal is not None and mine is not None and proposal["proposal"] not in [p["id"] for p in mine["proposals"]]:
                trial.record("my_proposals", False, f"proposal {proposal['proposal']} is not in my_proposals")
            item_id = (proposal or {}).get("item")
            if not item_id:
                trial.skip("get_item", "no item yet: the proposal waits for the owner's approval"
                           if proposal is not None else "the proposal was refused")
                trial.skip("propose_change", "no item to change")
                return
            item = await call("get_item", "get_item", {"id": item_id},
                              lambda d: f"« {d['title']} » in {d['place'] or '?'}, {d['text_length']} characters")
            if "propose_change" not in names:
                trial.skip("propose_change", "this client's level does not allow changes")
            elif keep_item:
                trial.skip("propose_change", "--keep-item: the trial item stays in the Brain")
            elif item is not None:
                await call("propose_change", "propose_change", {
                    "action": "trash", "item": item_id, "version": item["updated"],
                    "reason": "the trial is over: its item leaves the Brain (the owner can undo it)"},
                    lambda d: f"{d['status']}: {d['receipt']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Try a running Archivist with the official MCP Python SDK.")
    parser.add_argument("--url", default=DEFAULT_URL, help=f"the engine's MCP address (default {DEFAULT_URL})")
    parser.add_argument("--token-env", default=DEFAULT_TOKEN_ENV,
                        help=f"the environment variable that holds the client's token (default {DEFAULT_TOKEN_ENV})")
    parser.add_argument("--mode", default="auto", choices=("auto", "legacy"),
                        help="how the SDK negotiates the protocol: auto (its default: server/discover first, then "
                             "the initialize handshake) or legacy (the initialize handshake only)")
    parser.add_argument("--relay", default="", metavar="CLIENT_ID",
                        help="go through the stdio relay for this client id instead of HTTP (needs ARCHIVIST_HOME, "
                             "no token variable)")
    parser.add_argument("--title", default="", help="the title of the trial item (default: a unique one)")
    parser.add_argument("--keep-item", action="store_true", help="do not send the trial item to the trash at the end")
    parser.add_argument("--json", action="store_true", help="print the steps as one JSON document instead of lines")
    args = parser.parse_args(argv)

    token = os.environ.get(args.token_env, "").strip()
    if not token and not args.relay:
        print(f"mcp_client_trial: {args.token_env} is not set: export the client's token in it "
              "(the token is never taken from the command line)", file=sys.stderr)
        return 2
    try:
        import mcp  # noqa: F401
    except ImportError as exc:
        print(f"mcp_client_trial: the MCP SDK is not installed ({exc}); run `uv sync --locked` "
              "(dependency group mcp-sdk)", file=sys.stderr)
        return 2

    trial = Trial(quiet=args.json)
    title = args.title or f"MCP SDK trial {time.strftime('%Y-%m-%d %H:%M:%S')} {os.getpid()}"
    try:
        asyncio.run(run(args.url, token, args.mode, title, args.keep_item, trial, args.relay))
    except BaseException as exc:  # the SDK reports a failed connection as an exception group
        if isinstance(exc, KeyboardInterrupt):
            raise
        trial.record("connection", False, describe(exc).replace(token or "<token>", "<token>"))
    if args.json:
        print(json.dumps({"url": "stdio relay" if args.relay else args.url, "mode": args.mode, "steps": trial.steps, "failed": trial.failed},
                         ensure_ascii=False, indent=2))
    elif trial.failed:
        print(f"\n{len(trial.failed)} step(s) failed: {', '.join(trial.failed)}")
    else:
        print(f"\nall {len(trial.steps)} steps passed")
    return 1 if trial.failed else 0


def describe(exc: BaseException) -> str:
    """One line for an exception, the first leaf of a group when it is one."""
    while isinstance(exc, BaseExceptionGroup) and exc.exceptions:
        exc = exc.exceptions[0]
    return f"{exc.__class__.__name__}: {exc}"


if __name__ == "__main__":
    sys.exit(main())
