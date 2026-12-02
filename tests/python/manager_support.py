"""Helpers of the manager's tests: a manager on a throwaway home, and an MCP client made of plain HTTP."""
from __future__ import annotations

import json
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from archivist.manager.core import Manager
from tests.python.engine_process import base_env


def test_environ(home: Path, **more: str) -> dict[str, str]:
    """What the engines of a test inherit: no model key, the fake model, no automatic backup."""
    env = base_env(home.parent)
    env.update({"ARCHIVIST_ASSISTANT_PROVIDER": "fake", "ARCHIVIST_BACKUPS": "off"})
    env.update(more)
    return env


class ManagerCase:
    """Mixin: one manager on a temporary home for the class; every engine it started is stopped at the end."""

    EXTRA_ENV: dict[str, str] = {}
    manager: Manager
    home: Path
    _tmp: tempfile.TemporaryDirectory

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory(prefix="archivist-manager-")
        cls.home = Path(cls._tmp.name) / "home"
        cls.manager = Manager(cls.home, test_environ(cls.home, **cls.EXTRA_ENV))

    @classmethod
    def tearDownClass(cls) -> None:
        try:
            stop_all(cls.manager)
        finally:
            cls._tmp.cleanup()


class StubKeyCase:
    """Mixin: a manager whose engines have NO model until a key is saved, and whose provider is a stub on this
    computer (tools/stub_provider.py, tools/engine_stub_provider.py). The keys are made-up strings."""

    manager: Manager
    home: Path

    @classmethod
    def setUpClass(cls) -> None:
        from unittest import mock

        from archivist.manager import engines
        from tools import stub_provider

        cls.stub = stub_provider.StubProvider().start()
        cls._module = mock.patch.object(engines, "ENGINE_MODULE", stub_provider.ENGINE_MODULE)
        cls._module.start()
        cls._tmp = tempfile.TemporaryDirectory(prefix="archivist-key-")
        cls.home = Path(cls._tmp.name) / "home"
        cls.manager = Manager(cls.home, stub_environ(cls.home, cls.stub.url))

    @classmethod
    def tearDownClass(cls) -> None:
        try:
            stop_all(cls.manager)
        finally:
            cls._module.stop()
            cls.stub.stop()
            cls._tmp.cleanup()


class PagesCase:
    """Mixin: a manager with the stand-in model whose engines may fetch the pages of a test server on this
    computer (tools/local_pages.py, tools/engine_local_pages.py) and refuse every other local address, as the
    engine does. No test fetches an address outside."""

    manager: Manager
    home: Path

    @classmethod
    def setUpClass(cls) -> None:
        from unittest import mock

        from archivist.manager import engines
        from tools import local_pages

        cls.pages = local_pages.PageServer().start()
        cls._module = mock.patch.object(engines, "ENGINE_MODULE", local_pages.ENGINE_MODULE)
        cls._module.start()
        cls._tmp = tempfile.TemporaryDirectory(prefix="archivist-capture-")
        cls.home = Path(cls._tmp.name) / "home"
        cls.manager = Manager(cls.home, test_environ(cls.home, **{local_pages.URL_VARIABLE: cls.pages.url}))

    @classmethod
    def tearDownClass(cls) -> None:
        try:
            stop_all(cls.manager)
        finally:
            cls._module.stop()
            cls.pages.stop()
            cls._tmp.cleanup()


class PricedCase:
    """Mixin: a manager whose engines price the stand-in model as the provider's models are priced
    (tools/engine_priced.py), so that an estimate is not zero, and may fetch the pages of a test server on this
    computer. No key, no call outside."""

    manager: Manager
    home: Path

    @classmethod
    def setUpClass(cls) -> None:
        from unittest import mock

        from archivist.manager import engines
        from tools import engine_priced, local_pages

        cls.pages = local_pages.PageServer().start()
        cls._module = mock.patch.object(engines, "ENGINE_MODULE", engine_priced.ENGINE_MODULE)
        cls._module.start()
        cls._tmp = tempfile.TemporaryDirectory(prefix="archivist-costs-")
        cls.home = Path(cls._tmp.name) / "home"
        cls.manager = Manager(cls.home, test_environ(cls.home, **{local_pages.URL_VARIABLE: cls.pages.url}))

    @classmethod
    def tearDownClass(cls) -> None:
        try:
            stop_all(cls.manager)
        finally:
            cls._module.stop()
            cls.pages.stop()
            cls._tmp.cleanup()


def stub_environ(home: Path, stub_url: str) -> dict[str, str]:
    """What an engine of the key tests inherits: no key, no fake provider (so no model at all), the stub's address."""
    env = test_environ(home)
    del env["ARCHIVIST_ASSISTANT_PROVIDER"]
    env["STUB_PROVIDER_URL"] = stub_url
    return env


PLACES = (("Garden shed", "project"), ("Health", "area"), ("Recipes", "resource"), ("Old flat", "archive"))
ITEMS = (("Garden shed: the roof", "Felt, battens and forty nails. The gutter goes on the north side."),
         ("Garden shed: paint", "Two coats of linseed paint, the second after a dry week."),
         ("Recipes: overnight sourdough", "500 g flour, 375 g water, 10 g salt. Proof in the fridge overnight."),
         ("Health: winter walks", "Forty minutes before breakfast, whatever the weather."),
         ("Old flat: the meter readings", "Electricity 48211, water 0932, taken on the last day."))
UNFILED = ("A note with no home ???", "Nobody said which project this belongs to.")


def fill(manager: Manager, slug: str, more: int = 0) -> dict[str, Any]:
    """Puts something to read in a Brain, through the doors a Brain has: the places with the owner's routes (the
    stand-in model only invents resources), the items as a trusted user's proposals, filed by the archivist. One
    item is left in the Inbox with the archivist's question. Returns the user and the items by title."""
    project = manager.project(slug)
    c = manager.client(project, 15.0)
    for name, kind in PLACES:
        c.call("POST", "/brain/spaces", {"name": name, "kind": kind})
    user = manager.add_user(slug, "Filler", "propose_items", trusted=True)
    extra = tuple((f"Recipes: soup number {i:02d}", f"Soup {i:02d}: leeks, potatoes and stock.") for i in range(more))
    ids = {}
    for title, content in ITEMS + (UNFILED,) + extra:
        made = propose(project.mcp_url, user["token"], title, content=content)
        ids[title] = made["item"]
        time.sleep(0.12)  # under the engine's rate limit for one client
    wait_until(lambda: not c.filing().get("running"), 60, what="the filing to end")
    return {"user": user, "ids": ids}


def stop_all(manager: Manager) -> None:
    for p in manager.projects():
        manager.stop(p.slug)  # by the pid the registry holds, checked against the process's start time


def mcp(url: str, token: str, method: str, params: dict[str, Any] | None = None, timeout: float = 30.0) -> tuple[int, Any]:
    """One JSON-RPC message to POST /mcp with a client's token: (HTTP status, parsed answer)."""
    msg: dict[str, Any] = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        msg["params"] = params
    req = urllib.request.Request(url, data=json.dumps(msg).encode(), method="POST", headers={
        "Content-Type": "application/json", "Accept": "application/json, text/event-stream",
        "Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read() or b"null")
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            return exc.code, json.loads(raw or b"null")
        except ValueError:
            return exc.code, raw.decode("utf-8", "replace")


def tool(url: str, token: str, name: str, timeout: float = 30.0, **arguments: Any) -> dict[str, Any]:
    """Calls an MCP tool and returns its JSON text, parsed (a refusal or an HTTP error fails the caller)."""
    status, body = mcp(url, token, "tools/call", {"name": name, "arguments": arguments}, timeout)
    if status != 200 or "result" not in body:
        raise AssertionError(f"tools/call {name} answered {status}: {body}")
    return json.loads(body["result"]["content"][0]["text"])


def propose(url: str, token: str, title: str, **more: Any) -> dict[str, Any]:
    return tool(url, token, "propose_item", title=title,
                content=more.pop("content", f"{title}: a note sent by a test client."),
                reason=more.pop("reason", "the tests need something to file"), **more)


def wait_until(check, timeout_s: float = 20.0, every_s: float = 0.1, what: str = "the condition"):
    deadline = time.monotonic() + timeout_s
    last = None
    while time.monotonic() < deadline:
        last = check()
        if last:
            return last
        time.sleep(every_s)
    raise AssertionError(f"{what} was not true after {timeout_s:.0f} s (last: {last!r})")
