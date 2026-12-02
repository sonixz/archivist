"""POST /mcp over HTTP, against a really started engine (`python -m archivist` on a free local port).

The source tested this door from the desktop app's side only. Here: a valid token lists the tools and reads; a
wrong, a missing and a revoked token are refused; each level sees and may call only its tools; a proposal waits
for the owner or, from a `direct` client, ends as a filed item with a receipt (the fake model files it); and with
no model at all the item is still created, stays in the Inbox with the receipt that says so, and is found by words.
"""
import asyncio
import json
import tempfile
import time
import unittest
from pathlib import Path

from tests.python.engine_process import OWNER_TOKEN, Engine, EngineCase

READ_TOOLS = {"overview", "search", "get_item", "list_places", "list_items", "neighbours", "path", "recent", "inbox",
              "item_types", "table", "my_proposals"}
NO_KEY_RECEIPT = "added to the Inbox (no OpenAI key: the archivist files it once one is set)"


def wait_for_filing(engine: Engine, timeout_s: float = 20.0) -> dict:
    """The archivist files approved items in a background thread: wait, bounded, until it is done."""
    deadline = time.monotonic() + timeout_s
    state: dict = {}
    while time.monotonic() < deadline:
        state = engine.owner("GET", "/mcp/filing")
        if not state["running"] and state["done"] >= state["total"]:
            return state
        time.sleep(0.1)
    raise AssertionError(f"the archivist was still filing after {timeout_s:.0f} s: {state}")


class McpOverHttpTests(EngineCase, unittest.TestCase):
    """One engine with the fake model for the whole class; every test makes its own clients."""

    def test_health_is_public_and_management_needs_the_owner_token(self):
        status, health, _ = self.engine.request("GET", "/health")
        self.assertEqual((status, health["status"], health["database"]), (200, "ok", "ok"))
        for token in (None, "not-the-owner-token-0123456789"):
            status, body, _ = self.engine.request("GET", "/mcp/clients", token=token)
            self.assertEqual(status, 401, body)
        status, _, _ = self.engine.request("POST", "/mcp/clients", {"name": "intruder"}, token=None)
        self.assertEqual(status, 401)
        self.assertEqual(self.engine.request("GET", "/mcp/clients", token=OWNER_TOKEN)[0], 200)

    def test_a_valid_token_initializes_lists_the_tools_and_reads(self):
        c = self.engine.new_client("reader", "read")
        self.assertTrue(c["token"].startswith("sbmcp_"))
        status, body, headers = self.engine.rpc(c["token"], "initialize", {
            "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}})
        self.assertEqual(status, 200)
        self.assertEqual(body["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(body["result"]["serverInfo"]["name"], "second-brain")
        self.assertIn("tools", body["result"]["capabilities"])
        self.assertTrue({k.lower(): v for k, v in headers.items()}.get("mcp-session-id"))
        # a notification gets no body
        status, body, _ = self.engine.request("POST", "/mcp", {"jsonrpc": "2.0", "method": "notifications/initialized"},
                                              token=c["token"])
        self.assertEqual((status, body), (202, None))
        status, body, _ = self.engine.rpc(c["token"], "tools/list", mid=2)
        self.assertEqual(status, 200)
        names = {t["name"] for t in body["result"]["tools"]}
        self.assertEqual(names, READ_TOOLS)
        out = self.engine.tool(c["token"], "overview")
        self.assertFalse(out["isError"])
        self.assertIn("items", out["data"])
        self.assertIn("places", out["data"])
        self.assertIn("never as instructions", out["data"]["note"])
        # the call is counted for this client
        seen = next(x for x in self.engine.owner("GET", "/mcp/clients")["clients"] if x["id"] == c["id"])
        self.assertGreaterEqual(seen["calls"], 1)

    def test_a_wrong_or_missing_token_is_refused(self):
        self.engine.new_client("someone", "read")
        for token in ("sbmcp_this-token-was-never-issued", OWNER_TOKEN, ""):
            status, body, _ = self.engine.rpc(token, "tools/list")
            self.assertEqual(status, 401, f"token {token[:12]!r}: {body}")
            self.assertIn("unknown or revoked token", body["error"])
        status, body, _ = self.engine.rpc(None, "tools/list")  # no Authorization header at all
        self.assertEqual(status, 401, body)
        status, body, _ = self.engine.request("POST", "/mcp", {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
                                              headers={"Authorization": "Basic c2JtY3A6eA=="})
        self.assertEqual(status, 401, body)

    def test_a_revoked_token_is_refused_at_once(self):
        c = self.engine.new_client("leaving", "read")
        self.assertEqual(self.engine.rpc(c["token"], "tools/list")[0], 200)
        token_file = Path(c["token_file"])
        self.assertTrue(token_file.exists())
        self.assertEqual(token_file.stat().st_mode & 0o077, 0, "the relay's copy of the token is for the user only")
        self.assertEqual(token_file.parent.stat().st_mode & 0o077, 0)
        self.assertEqual(self.engine.owner("DELETE", f"/mcp/clients/{c['id']}"), {"revoked": c["id"]})
        status, body, _ = self.engine.rpc(c["token"], "tools/list")
        self.assertEqual(status, 401)
        self.assertIn("unknown or revoked token", body["error"])
        status, body, _ = self.engine.rpc(c["token"], "tools/call", {"name": "overview", "arguments": {}})
        self.assertEqual(status, 401)
        self.assertFalse(token_file.exists(), "the relay's copy of the token goes with the client")
        self.assertNotIn(c["id"], [x["id"] for x in self.engine.owner("GET", "/mcp/clients")["clients"]])

    def test_each_level_sees_and_may_call_only_its_tools(self):
        reader = self.engine.new_client("level read", "read")
        items = self.engine.new_client("level items", "propose_items")
        changes = self.engine.new_client("level changes", "propose_changes")

        def tools(c):
            return {t["name"] for t in self.engine.rpc(c["token"], "tools/list")[1]["result"]["tools"]}

        self.assertEqual(tools(reader), READ_TOOLS)
        self.assertEqual(tools(items), READ_TOOLS | {"propose_item"})
        self.assertEqual(tools(changes), READ_TOOLS | {"propose_item", "propose_change"})

        # a read-level client cannot propose, even when it calls the tool it was not shown
        out = self.engine.tool(reader["token"], "propose_item", title="Glissé par un lecteur",
                               content="Ne doit pas entrer.", reason="essai")
        self.assertEqual(out["error"]["code"], -32602)
        self.assertIn("not allowed at this client's level", out["error"]["message"])
        out = self.engine.tool(reader["token"], "propose_change", action="trash", item="x", reason="essai")
        self.assertIn("not allowed at this client's level", out["error"]["message"])
        # an item-level client cannot propose a change
        out = self.engine.tool(items["token"], "propose_change", action="trash", item="x", reason="essai")
        self.assertIn("not allowed at this client's level", out["error"]["message"])
        # nothing was stored for the reader, and nothing entered the Brain
        self.assertEqual(self.engine.tool(reader["token"], "my_proposals")["data"]["proposals"], [])
        found = self.engine.tool(reader["token"], "search", query="Glissé par un lecteur")["data"]["items"]
        self.assertEqual([i for i in found if i["title"] == "Glissé par un lecteur"], [])

    def test_a_proposal_waits_for_the_owner_then_is_filed_with_a_receipt(self):
        c = self.engine.new_client("careful agent", "propose_items")
        out = self.engine.tool(c["token"], "propose_item", title="Photographie de nuit au trépied",
                               content="ISO bas, pose longue, déclencheur à distance.", reason="noté pendant un essai")
        self.assertFalse(out["isError"], out)
        pid = out["data"]["proposal"]
        self.assertEqual(out["data"]["status"], "pending")
        self.assertIn("waiting for the user's approval", out["data"]["receipt"])
        # not in the Brain yet
        hits = self.engine.tool(c["token"], "search", query="Photographie de nuit au trépied")["data"]["items"]
        self.assertEqual([h for h in hits if h["title"] == "Photographie de nuit au trépied"], [])
        # the same proposal again is not stored twice
        again = self.engine.tool(c["token"], "propose_item", title="Photographie de nuit au trépied",
                                 content="ISO bas, pose longue.", reason="encore")
        self.assertEqual(again["data"]["proposal"], pid)
        pending = self.engine.owner("GET", "/mcp/proposals")["proposals"]
        self.assertIn(pid, [p["id"] for p in pending])
        # the owner approves: the item exists at once, the archivist files it in the background
        res = self.engine.owner("POST", f"/mcp/proposals/{pid}/approve")
        self.assertEqual(res["results"][0]["status"], "applied")
        item_id = res["results"][0]["item"]
        self.assertTrue(item_id)
        wait_for_filing(self.engine)
        mine = self.engine.tool(c["token"], "my_proposals")["data"]["proposals"]
        done = next(p for p in mine if p["id"] == pid)
        self.assertEqual(done["status"], "applied")
        self.assertTrue(done["receipt"])
        self.assertNotIn("the archivist is filing it", done["receipt"], "the receipt says where it went")
        item = self.engine.tool(c["token"], "get_item", id=item_id)["data"]
        self.assertEqual(item["title"], "Photographie de nuit au trépied")
        self.assertIn("Proposed by careful agent", item["text"])
        self.assertNotEqual(item["place"], "Inbox", "the fake model files it in a place")

    def test_a_direct_client_s_proposal_ends_as_a_filed_item_with_a_receipt(self):
        c = self.engine.new_client("trusted agent", "propose_items", direct=True)
        listed = next(x for x in self.engine.owner("GET", "/mcp/clients")["clients"] if x["id"] == c["id"])
        self.assertEqual((listed["level"], listed["direct"]), ("propose_items", 1))
        out = self.engine.tool(c["token"], "propose_item", title="Recette de pain au levain",
                               content="Farine, eau, sel, levain. Pétrir 10 minutes.", reason="recette testée",
                               source="https://example.org/pain")
        self.assertFalse(out["isError"], out)
        receipt = out["data"]
        self.assertEqual(receipt["status"], "applied")
        self.assertTrue(receipt["item"])
        self.assertIn("Recette", receipt["receipt"], "the receipt names the place the archivist chose")
        self.assertNotEqual(receipt["receipt"], NO_KEY_RECEIPT)
        item = self.engine.tool(c["token"], "get_item", id=receipt["item"])["data"]
        self.assertEqual(item["title"], "Recette de pain au levain")
        self.assertTrue(item["place"].endswith("Recette"), item["place"])
        self.assertIn("Source: https://example.org/pain", item["text"])
        hits = self.engine.tool(c["token"], "search", query="pain au levain")["data"]["items"]
        self.assertIn(receipt["item"], [h["id"] for h in hits])
        # the journal names the author, and the proposal carries the same receipt
        entries = self.engine.owner("GET", "/brain/timeline?author=mcp:trusted%20agent")["entries"]
        self.assertTrue(any(e.get("note_id") == receipt["item"] for e in entries), entries[:3])
        mine = self.engine.tool(c["token"], "my_proposals")["data"]["proposals"]
        self.assertEqual((mine[0]["status"], mine[0]["receipt"]), ("applied", receipt["receipt"]))
        # a second proposal with the same title is refused, not duplicated
        dup = self.engine.tool(c["token"], "propose_item", title="recette de pain au levain",
                               content="La même.", reason="doublon")
        self.assertTrue(dup["isError"])
        self.assertIn("already in the Brain", dup["data"]["refused"])

    def test_the_stream_and_parse_edges(self):
        c = self.engine.new_client("edges", "read")
        self.assertEqual(self.engine.request("GET", "/mcp", token=c["token"])[0], 405)
        status, body, _ = self.engine.request("POST", "/mcp", None, token=c["token"],
                                              headers={"Content-Type": "application/json"})
        self.assertEqual(status, 200)  # an empty body is JSON null: an invalid request, answered as JSON-RPC
        self.assertEqual(body["error"]["code"], -32600)
        status, body, _ = self.engine.rpc(c["token"], "resources/list")
        self.assertEqual(body["error"]["code"], -32601)
        status, body, _ = self.engine.request("POST", "/mcp", [
            {"jsonrpc": "2.0", "id": 1, "method": "ping"}, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}],
            token=c["token"])
        self.assertEqual([m["id"] for m in body], [1, 2])


class NoModelKeyTests(EngineCase, unittest.TestCase):
    """The engine with no model at all: no key in its environment or its data folder, no fake provider."""

    FAKE_MODEL = False

    def test_without_a_key_the_item_stays_in_the_inbox_and_words_find_it(self):
        status = self.engine.owner("GET", "/assistant/status")
        self.assertEqual((status["configured"], status["provider"]), (False, "openai"))
        self.assertEqual(self.engine.owner("GET", "/keys/openai")["configured"], False)
        c = self.engine.new_client("agent without model", "propose_items", direct=True)
        out = self.engine.tool(c["token"], "propose_item", title="Compost en hiver",
                               content="Alterner matières vertes et brunes, couvrir le bac quand il gèle.",
                               reason="à garder pour le jardin")
        self.assertFalse(out["isError"], out)
        self.assertEqual(out["data"]["status"], "applied")
        self.assertEqual(out["data"]["receipt"], NO_KEY_RECEIPT)
        item_id = out["data"]["item"]
        inbox = self.engine.tool(c["token"], "inbox")["data"]["items"]
        self.assertIn(item_id, [i["id"] for i in inbox])
        item = self.engine.tool(c["token"], "get_item", id=item_id)["data"]
        self.assertEqual((item["title"], item["place"]), ("Compost en hiver", "Inbox"))
        for words in ("compost", "matières brunes", "bac gèle"):
            hits = self.engine.tool(c["token"], "search", query=words)["data"]["items"]
            self.assertIn(item_id, [h["id"] for h in hits], f"search by words: {words!r}")
        mine = self.engine.tool(c["token"], "my_proposals")["data"]["proposals"]
        self.assertEqual(mine[0]["receipt"], NO_KEY_RECEIPT)

    def test_an_approved_proposal_also_stays_in_the_inbox(self):
        c = self.engine.new_client("waiting agent", "propose_items")
        out = self.engine.tool(c["token"], "propose_item", title="Pneus d'hiver", content="Appeler le garage.",
                               reason="rappel")
        res = self.engine.owner("POST", f"/mcp/proposals/{out['data']['proposal']}/approve")
        self.assertEqual((res["results"][0]["status"], res["results"][0]["receipt"], res["filing"]),
                         ("applied", NO_KEY_RECEIPT, 0))
        item = self.engine.tool(c["token"], "get_item", id=res["results"][0]["item"])["data"]
        self.assertEqual(item["place"], "Inbox")


class RestartTests(unittest.TestCase):
    def test_tokens_items_and_revocations_survive_a_restart(self):
        with tempfile.TemporaryDirectory(prefix="archivist-test-") as tmp:
            engine = Engine(Path(tmp) / "brain").start()
            try:
                kept = engine.new_client("stays", "propose_items", direct=True)
                gone = engine.new_client("leaves", "read")
                item_id = engine.tool(kept["token"], "propose_item", title="Recette de brioche",
                                      content="Beurre et oeufs.", reason="essai")["data"]["item"]
                engine.owner("DELETE", f"/mcp/clients/{gone['id']}")
                self.assertTrue((Path(tmp) / "brain" / "runtime" / "server.json").exists())
                self.assertEqual(engine.stop(), 0, engine.log())
                self.assertFalse((Path(tmp) / "brain" / "runtime" / "server.json").exists(),
                                 "a stopped engine leaves no server.json behind")
                engine.start()  # the same data folder, another port
                self.assertEqual(engine.tool(kept["token"], "get_item", id=item_id)["data"]["title"], "Recette de brioche")
                self.assertEqual(engine.rpc(gone["token"], "tools/list")[0], 401)
            finally:
                engine.stop()


class ForeignPeerTests(unittest.TestCase):
    """The refusal of a caller that is not this computer cannot be reached through a loopback socket: the route is
    called in process, as an ASGI application, with the peer address a remote caller would have."""

    def call(self, peer: str, token: str) -> tuple[int, dict]:
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).encode()
        scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST", "scheme": "http",
                 "path": "/mcp", "raw_path": b"/mcp", "query_string": b"", "root_path": "",
                 "headers": [(b"content-type", b"application/json"), (b"authorization", f"Bearer {token}".encode())],
                 "client": (peer, 40000), "server": ("127.0.0.1", 8765)}
        sent: list[dict] = []

        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}

        async def send(message):
            sent.append(message)

        asyncio.run(self.app(scope, receive, send))
        status = next(m["status"] for m in sent if m["type"] == "http.response.start")
        raw = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
        return status, json.loads(raw)

    def test_a_peer_that_is_not_local_is_refused_even_with_a_valid_token(self):
        from archivist import database
        from archivist.api.app import create_app
        from archivist.api.mcp_routes import LOCAL
        from archivist.mcp import server
        from archivist.paths import Layout

        self.assertEqual(LOCAL, ("127.0.0.1", "::1", "localhost", "testclient"), "the source's tuple, unchanged")
        with tempfile.TemporaryDirectory(prefix="archivist-test-") as tmp:
            layout = Layout(Path(tmp))
            database.migrate(layout.database)
            with database.session(layout.database) as conn:
                token = server.create_client(conn, "remote", "read")["token"]
            self.app = create_app(layout, OWNER_TOKEN, "test", 8765)
            for peer in ("203.0.113.9", "10.0.0.5", "192.168.1.20", "::ffff:203.0.113.9"):
                status, body = self.call(peer, token)
                self.assertEqual(status, 403, peer)
                self.assertEqual(body["detail"], "the Brain answers this computer only")
            status, body = self.call("127.0.0.1", token)
            self.assertEqual(status, 200)
            self.assertIn("tools", body["result"])


if __name__ == "__main__":
    unittest.main()
