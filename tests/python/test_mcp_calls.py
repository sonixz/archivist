"""The journal of the agents' calls (migration 0021, archivist/mcp/calls.py): what a row holds and never holds, the
pages, the dates, the figures, the limit; and over HTTP on a started engine, a restart included."""
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from archivist import database
from archivist.assistant.llm import FakeChat
from archivist.events import utc_now
from archivist.mcp import calls, server
from archivist.paths import MIGRATIONS_DIR
from tests.python.engine_process import Engine, EngineCase

NOW = "2026-12-22T14:30:00.000Z"


class JournalCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "b.sqlite3"
        database.migrate(self.db)
        self.conn = database.connect(self.db)
        self.addCleanup(self.conn.close)
        # the clock of the journal only: the day the table was made stays before every row
        self.conn.execute("UPDATE schema_migrations SET applied_at = '2026-01-01T00:00:00.000Z' WHERE version = 21")
        self.clock(NOW)

    def clock(self, now: str) -> None:
        patch = mock.patch.object(calls, "utc_now", lambda: now)
        patch.start()
        self.addCleanup(patch.stop)

    def row(self, at: str, client: str = "a", tool: str = "search", outcome: str = "ok", ms: int = 10, size: int = 100):
        self.conn.execute("INSERT INTO mcp_calls (at, client_id, client_name, tool, ms, size, outcome) VALUES (?,?,?,?,?,?,?)",
                          (at, "c-" + client, client, tool, ms, size, outcome))


class RowTests(JournalCase):
    """What the engine writes at each call."""

    def setUp(self):
        super().setUp()
        self.client = server.create_client(self.conn, "Agent", "propose_items")

    def call(self, name, client=None, **args):
        return server.handle(self.conn, client or self.client, {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                                               "params": {"name": name, "arguments": args}}, FakeChat())

    def last(self):
        return calls.listing(self.conn, limit=1)["calls"][0]

    def test_each_way_a_call_ends_has_its_row_and_its_reason(self):
        self.call("overview")
        row = self.last()
        self.assertEqual((row["client"], row["client_id"], row["tool"], row["ok"], row["outcome"], row["reason"]),
                         ("Agent", self.client["id"], "overview", True, "ok", None))
        self.assertGreater(row["size"], 50)
        # not allowed at this level
        answer = self.call("propose_change", action="trash", item="x", reason="y")
        row = self.last()
        self.assertEqual((row["tool"], row["ok"], row["outcome"]), ("propose_change", False, "refused"))
        self.assertEqual(row["reason"], answer["error"]["message"], "the sentence the agent got")
        self.assertIn("not allowed at this client's level", row["reason"])
        # an unknown tool: the caller's own text, cut
        self.call("x" * 5000)
        row = self.last()
        self.assertEqual((row["tool"], row["outcome"]), ("x" * calls.TOOL_CHARS, "refused"))
        self.assertLessEqual(len(row["reason"]), calls.REASON_CHARS)
        # a bad argument
        self.call("list_items", place="nowhere")
        self.assertEqual((self.last()["outcome"], self.last()["reason"]), ("refused", "no place « nowhere »"))
        # a proposal the door refuses
        self.call("propose_item", title="A title", content="")
        self.assertEqual(self.last()["outcome"], "refused")
        self.assertIn("a proposal needs", self.last()["reason"])
        # a tool that breaks
        with mock.patch.dict(server.TOOLS, {"overview": mock.Mock(side_effect=RuntimeError("disk on fire"))}):
            self.assertTrue(self.call("overview")["result"]["isError"])
        self.assertEqual((self.last()["outcome"], self.last()["reason"]), ("failed", "disk on fire"))
        # the client's total counts the same calls
        total = calls.listing(self.conn)["total"]
        self.assertEqual((total, server.get_client(self.conn, self.client["id"])["calls"]), (6, 6))

    def test_the_other_messages_are_not_calls(self):
        for method in ("initialize", "ping", "tools/list"):
            server.handle(self.conn, self.client, {"jsonrpc": "2.0", "id": 1, "method": method})
        self.assertEqual(calls.listing(self.conn)["total"], 0)

    def test_nothing_an_agent_sent_or_received_is_in_the_table(self):
        self.call("propose_item", title="Zanzibar title", content="Zanzibar content", reason="Zanzibar reason",
                  source="https://example.org/zanzibar", suggested_place="Zanzibar place")
        self.call("search", query="Zanzibar")
        self.call("my_proposals")
        rows = [tuple(r) for r in self.conn.execute("SELECT * FROM mcp_calls")]
        self.assertEqual(len(rows), 3)
        self.assertNotIn("zanzibar", repr(rows).lower())
        self.assertNotIn(self.client["token"], repr(rows))


class ReadingTests(JournalCase):
    def test_pages_hold_each_call_once_while_new_ones_arrive(self):
        for n in range(120):
            self.row(f"2026-12-22T10:{n // 60:02d}:{n % 60:02d}.000Z")
        ids = {r[0] for r in self.conn.execute("SELECT id FROM mcp_calls")}
        seen, before = [], 0
        while before is not None:
            page = calls.listing(self.conn, before=before, limit=50)
            seen += [c["id"] for c in page["calls"]]
            before = page["next"]
            self.row("2026-12-22T14:00:00.000Z")  # an agent goes on calling
        self.assertEqual(seen, sorted(ids, reverse=True))
        exact = calls.listing(self.conn, limit=123)
        self.assertEqual((len(exact["calls"]), exact["next"], exact["total"]), (123, None, 123), "no empty page after the last")

    def test_dates_and_filters(self):
        self.row("2026-12-20T23:59:59.999Z", "a")
        self.row("2026-12-21T00:00:00.000Z", "a", "overview")
        self.row("2026-12-21T23:59:59.999Z", "b", outcome="refused")
        self.row("2026-12-22T00:00:00.000Z", "b")

        def found(**kw):
            out = calls.listing(self.conn, **kw)
            self.assertEqual((out["total"], out["kept"]), (len(out["calls"]), 4))
            return [c["at"][8:13] for c in out["calls"]]
        self.assertEqual(found(since="2026-12-21", until="2026-12-21"), ["21T23", "21T00"])
        self.assertEqual(found(since="2026-12-21"), ["22T00", "21T23", "21T00"])
        self.assertEqual(found(until="2026-12-20"), ["20T23"])
        # a day of someone at -05:00, whole; the end is not included; a « + » that arrived as a space
        self.assertEqual(found(since="2026-12-20T19:00:00-05:00", until="2026-12-21T19:00:00-05:00"), ["21T23", "21T00"])
        self.assertEqual(found(since="2026-12-22T01:00:00 01:00"), ["22T00"])
        self.assertEqual(found(client="b"), ["22T00", "21T23"])
        self.assertEqual(found(client="c-b", outcome="refused"), ["21T23"])
        self.assertEqual(found(tool="overview"), ["21T00"])
        for bad in ({"since": "yesterday"}, {"until": "2026-13-01"}, {"since": "2026-12-21T10:00:00"}, {"until": "9999-12-31"},
                    {"since": "2026-12-22", "until": "2026-12-20"}, {"outcome": "maybe"}):
            with self.assertRaises(ValueError, msg=bad):
                calls.listing(self.conn, **bad)

    def test_the_figures_agree_and_have_no_gap(self):
        self.row("2026-12-19T23:00:00.000Z", "a")  # the day before the range
        self.row("2026-12-20T09:10:00.000Z", "a", ms=10, size=5)
        self.row("2026-12-20T09:50:00.000Z", "b", "overview", ms=30, size=7)
        self.row("2026-12-22T14:00:00.000Z", "a", outcome="refused", ms=2, size=0)
        self.row("2026-12-22T14:10:00.000Z", "a", outcome="failed", ms=6, size=0)
        out = calls.stats(self.conn, 3)
        self.assertEqual(out["range"], {"first": "2026-12-20", "last": "2026-12-22", "days": 3, "clock": "UTC"})
        self.assertEqual(out["total"], {"calls": 4, "ok": 2, "refused": 1, "failed": 1, "ms": 48, "size": 12, "avg_ms": 12})
        for part in ("by_client", "by_tool", "by_day", "by_hour"):
            for figure in calls.FIGURES:
                self.assertEqual(sum(x[figure] for x in out[part]), out["total"][figure], (part, figure))
        self.assertEqual([(d["day"], d["calls"]) for d in out["by_day"]], [("2026-12-20", 2), ("2026-12-21", 0), ("2026-12-22", 2)])
        self.assertIsNone(out["by_day"][1]["avg_ms"], "no call: no average, not a zero")
        self.assertEqual(len(out["by_hour"]), 24 + 24 + 15, "up to the hour under way, none in the future")
        self.assertEqual((out["by_hour"][9]["hour"], out["by_hour"][9]["calls"]), ("2026-12-20T09:00:00Z", 2))
        self.assertEqual((out["by_hour"][-1]["hour"], out["by_hour"][-1]["calls"]), ("2026-12-22T14:00:00Z", 2))
        self.assertEqual([(c["client"], c["client_id"], c["calls"]) for c in out["by_client"]], [("a", "c-a", 3), ("b", "c-b", 1)])
        self.assertEqual([(t["tool"], t["calls"]) for t in out["by_tool"]], [("search", 3), ("overview", 1)])
        self.assertEqual(calls.stats(self.conn, 1, "2026-12-19")["total"]["calls"], 1)
        long = calls.stats(self.conn, 32)
        self.assertEqual((long["by_hour"], len(long["by_day"]), long["total"]["calls"]), (None, 32, 5))
        for bad in ("yesterday", "0001-01-01", "9999-12-31"):
            with self.assertRaises(ValueError, msg=bad):
                calls.stats(self.conn, 30, bad)


class LimitTests(JournalCase):
    CLIENT = {"id": "c1", "name": "Agent"}

    def days(self):
        return [r[0][:10] for r in self.conn.execute("SELECT at FROM mcp_calls ORDER BY at")]

    def test_what_is_older_is_hidden_then_deleted(self):
        self.assertEqual(calls.keep_days(self.conn), 90)
        for day in ("2026-09-22", "2026-09-23", "2026-12-22"):  # 91 and 90 days before, and today
            self.row(day + "T12:00:00.000Z")
        self.assertEqual((calls.listing(self.conn)["total"], calls.stats(self.conn, 120)["total"]["calls"]), (2, 2))
        self.assertEqual(len(self.days()), 3, "reading deletes nothing")
        calls.record(self.conn, self.CLIENT, "search", 1, 1)
        self.assertEqual(self.days(), ["2026-09-23", "2026-12-22", "2026-12-22"])
        self.clock("2026-12-23T00:00:01.000Z")
        calls.record(self.conn, self.CLIENT, "search", 1, 1)
        self.assertEqual(self.days(), ["2026-12-22", "2026-12-22", "2026-12-23"], "the first call of a new day")

    def test_the_owner_changes_it(self):
        self.row("2026-12-01T12:00:00.000Z")
        self.row("2026-12-21T12:00:00.000Z")
        self.assertEqual(calls.set_keep(self.conn, 7), {"keep_days": 7, "complete_since": "2026-12-15T00:00:00.000Z", "deleted": 1})
        self.assertEqual(self.days(), ["2026-12-21"])
        # a longer limit brings nothing back, and the journal says so
        self.assertEqual(calls.set_keep(self.conn, 365), {"keep_days": 365, "complete_since": "2026-12-15T00:00:00.000Z", "deleted": 0})
        for bad in (0, -1, calls.KEEP_MAX + 1):
            with self.assertRaises(ValueError):
                calls.set_keep(self.conn, bad)
        self.assertEqual(calls.keep_days(self.conn), 365)


class OlderBrainTests(unittest.TestCase):
    def test_a_brain_made_before_gets_the_table_and_loses_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = Path(tmp) / "migrations"
            old.mkdir()
            for p in MIGRATIONS_DIR.glob("*.sql"):
                if p.name < "0021":
                    (old / p.name).write_bytes(p.read_bytes())
            db = Path(tmp) / "b.sqlite3"
            self.assertEqual(database.migrate(db, old)["schema_version"], 20)
            with database.session(db) as conn:
                client = server.create_client(conn, "Agent", "read")
                conn.execute("UPDATE mcp_clients SET calls = 12")
            self.assertEqual(database.migrate(db)["applied"], ["0021_mcp_calls", "0022_mcp_issuers"])
            with database.session(db) as conn:
                self.assertEqual(server.client_for_token(conn, client["token"])["id"], client["id"])
                self.assertEqual(server.get_client(conn, client["id"])["calls"], 12)
                out = calls.listing(conn)
                self.assertEqual((out["calls"], out["kept"], out["complete_since"][:10]), ([], 0, utc_now()[:10]),
                                 "the journal says it began today")


class OverHttpTests(EngineCase, unittest.TestCase):
    def get(self, path):
        return self.engine.owner("GET", path)

    def test_the_routes(self):
        agent = self.engine.new_client("Journal agent", "read")
        self.engine.tool(agent["token"], "overview")
        self.engine.tool(agent["token"], "propose_item", title="t", content="c", reason="r")
        out = self.get(f"/mcp/calls?client={agent['id']}")
        self.assertGreaterEqual(set(out), {"kept", "calls", "active", "total", "next", "keep_days", "complete_since"})
        self.assertEqual([(c["tool"], c["outcome"]) for c in out["calls"]], [("propose_item", "refused"), ("overview", "ok")])
        self.assertGreaterEqual(set(out["calls"][0]), {"at", "client", "tool", "ms", "ok", "size"}, "what callers read before")
        one = self.get(f"/mcp/calls?client={agent['id']}&limit=1")
        self.assertEqual(len(one["calls"]), 1)
        two = self.get(f"/mcp/calls?client={agent['id']}&limit=1&before={one['next']}")
        self.assertEqual((two["calls"][0]["tool"], two["next"]), ("overview", None))
        today = utc_now()[:10]
        yesterday = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
        self.assertEqual(self.get(f"/mcp/calls?until={yesterday}")["calls"], [])
        stats = self.get("/mcp/calls/stats?days=2")
        mine = next(c for c in stats["by_client"] if c["client_id"] == agent["id"])
        self.assertEqual((mine["calls"], mine["ok"], mine["refused"]), (2, 1, 1))
        self.assertEqual(self.get("/mcp/calls/keep")["keep_days"], 90)
        self.assertEqual(self.engine.owner("PUT", "/mcp/calls/keep", {"keep_days": 30})["keep_days"], 30)
        self.assertEqual(self.get("/mcp/calls")["keep_days"], 30)
        for method, path, body in (("GET", "/mcp/calls?since=yesterday", None), ("GET", "/mcp/calls?limit=501", None),
                                   ("GET", "/mcp/calls/stats?days=0", None), ("GET", "/mcp/calls/stats?until=x", None),
                                   ("PUT", "/mcp/calls/keep", {"keep_days": 0}), ("PUT", "/mcp/calls/keep", {"keep_days": True})):
            status, answer, _ = self.engine.request(method, path, body, token=self.engine.token)
            self.assertEqual(status, 422, (path, body, answer))
        for token in (None, agent["token"]):
            for method, path in (("GET", "/mcp/calls"), ("GET", "/mcp/calls/stats"), ("GET", "/mcp/calls/keep"), ("PUT", "/mcp/calls/keep")):
                self.assertEqual(self.engine.request(method, path, {"keep_days": 1} if method == "PUT" else None, token=token)[0], 401)

    def test_a_revoked_agent_leaves_a_refused_row_and_a_stranger_none(self):
        agent = self.engine.new_client("Leaving agent", "read")
        self.engine.tool(agent["token"], "overview")
        self.engine.owner("DELETE", f"/mcp/clients/{agent['id']}")
        kept = self.get("/mcp/calls")["kept"]
        ask = {"name": "overview", "arguments": {}}
        self.assertEqual(self.engine.rpc(agent["token"], "tools/call", ask)[0], 401)
        self.assertEqual(self.engine.rpc(agent["token"], "tools/list")[0], 401)
        self.assertEqual(self.engine.rpc("sbmcp_this-token-was-never-issued", "tools/call", ask)[0], 401)
        for odd in ({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": [1]}, [1, None, "x"]):
            self.assertEqual(self.engine.request("POST", "/mcp", odd, token=agent["token"])[0], 401)
        out = self.get(f"/mcp/calls?client={agent['id']}&outcome=refused")
        self.assertEqual(self.get("/mcp/calls")["kept"], kept + 2, "the two calls, not the list, not the stranger")
        self.assertEqual([(c["tool"], c["reason"]) for c in out["calls"]],
                         [("", "the client's token is revoked"), ("overview", "the client's token is revoked")])


class RestartTests(unittest.TestCase):
    def test_the_journal_survives_a_restart(self):
        with tempfile.TemporaryDirectory(prefix="archivist-calls-") as tmp:
            engine = Engine(Path(tmp) / "brain")
            try:
                engine.start()
                agent = engine.new_client("Agent", "read")
                for _ in range(60):
                    engine.tool(agent["token"], "list_places")
                before = engine.owner("GET", "/mcp/calls?limit=500")
                self.assertEqual((before["kept"], len(before["calls"])), (60, 60), "more than fifty")
                engine.stop()
                engine.start()
                after = engine.owner("GET", "/mcp/calls?limit=500")
                self.assertEqual(json.dumps(after["calls"]), json.dumps(before["calls"]))
                self.assertEqual(engine.owner("GET", "/mcp/calls/stats?days=2")["total"]["calls"], 60)
            finally:
                engine.stop()


if __name__ == "__main__":
    unittest.main()
