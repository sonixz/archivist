"""An item left in the Inbox because no model was available is filed when one is (Loop 002).

Against a really started engine: items proposed while the engine has no model stay in the Inbox with the receipt
that says so; the same data folder started again with the fake model files them without anyone asking, a bounded
number per start, each once. In process: the same thing when a key is saved through the key route, what the
archivist itself left in the Inbox is not taken again, and two filings asked at once file each item once.
"""
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from archivist import database
from archivist.assistant.llm import FakeChat
from archivist.brain.seed import seed_all
from archivist.mcp import proposals, server
from archivist.paths import Layout
from tests.python.engine_process import Engine

NO_KEY_RECEIPT = "added to the Inbox (no OpenAI key: the archivist files it once one is set)"


def wait_until(check, timeout_s: float = 30.0, what: str = "the condition"):
    deadline = time.monotonic() + timeout_s
    last = None
    while time.monotonic() < deadline:
        last = check()
        if last:
            return last
        time.sleep(0.1)
    raise AssertionError(f"{what} did not happen within {timeout_s:.0f} s (last: {last!r})")


def inbox_titles(engine: Engine, token: str) -> list[str]:
    out, page = [], 1
    while True:
        data = engine.tool(token, "inbox", page=page)["data"]
        out += [i["title"] for i in data["items"]]
        if page >= data["pages"]:
            return out
        page += 1


def filings(engine: Engine) -> dict[str, int]:
    """How many times each item was filed, from the journal."""
    counts: dict[str, int] = {}
    for e in engine.owner("GET", "/brain/timeline?limit=1000")["entries"]:
        if e["type"] == "action" and e["kind"] == "classify":
            counts[e["note_id"]] = counts.get(e["note_id"], 0) + 1
    return counts


class FiledAtTheNextStartTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="archivist-test-")
        self.engine = Engine(Path(self.tmp.name) / "brain", fake_model=False).start()

    def tearDown(self):
        try:
            self.engine.stop()
        finally:
            self.tmp.cleanup()

    def restart(self, fake_model: bool) -> None:
        self.assertEqual(self.engine.stop(), 0)
        self.engine.fake_model = fake_model
        self.engine.start()

    def test_three_items_proposed_without_a_model_are_filed_after_a_restart_with_one(self):
        direct = self.engine.new_client("no model yet", "propose_items", direct=True)
        careful = self.engine.new_client("no model yet, approved", "propose_items")
        token = direct["token"]
        titles = ["Jardin des tomates", "Budget du trimestre", "Voyage à Lisbonne"]
        items = []
        for title in titles[:2]:
            out = self.engine.tool(token, "propose_item", title=title, content=f"Notes sur {title}.", reason="essai")["data"]
            self.assertEqual((out["status"], out["receipt"]), ("applied", NO_KEY_RECEIPT))
            items.append(out["item"])
        pending = self.engine.tool(careful["token"], "propose_item", title=titles[2], content="Notes.", reason="essai")["data"]
        approved = self.engine.owner("POST", f"/mcp/proposals/{pending['proposal']}/approve")["results"][0]
        self.assertEqual((approved["status"], approved["receipt"]), ("applied", NO_KEY_RECEIPT))
        items.append(approved["item"])
        self.assertEqual(sorted(inbox_titles(self.engine, token)), sorted(titles))

        # started again without a model: they stay where they are, nothing is tried
        self.restart(fake_model=False)
        time.sleep(1.0)
        self.assertEqual(sorted(inbox_titles(self.engine, token)), sorted(titles))
        self.assertEqual(filings(self.engine), {})

        # started again with a model: filed without anyone asking
        self.restart(fake_model=True)
        wait_until(lambda: not inbox_titles(self.engine, token), what="the Inbox emptying")
        wait_until(lambda: not self.engine.owner("GET", "/mcp/filing")["running"], what="the end of the filing")
        self.assertEqual(filings(self.engine), {i: 1 for i in items}, "journaled like any filing, each once")
        for item in items:
            meta = self.engine.owner("GET", f"/brain/items/{item}")
            self.assertTrue(meta["filed"])
            self.assertNotIn("Inbox", meta["place"])
        mine = (self.engine.tool(token, "my_proposals")["data"]["proposals"]
                + self.engine.tool(careful["token"], "my_proposals")["data"]["proposals"])
        self.assertEqual(len(mine), 3)
        for p in mine:  # each receipt now says where the item went
            self.assertEqual(p["status"], "applied")
            self.assertNotEqual(p["receipt"], NO_KEY_RECEIPT)
            self.assertIn("classé dans", p["receipt"])
        events = [e for e in self.engine.owner("GET", "/system/events?limit=100")["events"] if e["component"] == "archivist"]
        self.assertEqual(len(events), 1)
        self.assertIn("Filing 3 item(s) left in the Inbox (start)", events[0]["message"])
        health = self.engine.request("GET", "/health")[1]
        self.assertEqual(health["status"], "ok")

        # and once more: nothing waits, nothing is filed a second time
        self.restart(fake_model=True)
        time.sleep(1.0)
        self.assertEqual(filings(self.engine), {i: 1 for i in items})

    def test_a_start_files_at_most_twenty_five_items_and_the_next_start_takes_the_rest(self):
        self.assertEqual(proposals.INBOX_PER_START, 25)
        c = self.engine.new_client("backlog", "propose_items", direct=True)
        token = c["token"]
        order = []
        for i in range(27):
            out = self.engine.tool(token, "propose_item", title=f"Élément en attente {i:02d}", content="x", reason="essai")
            order.append(out["data"]["item"])
        self.assertEqual(len(inbox_titles(self.engine, token)), 27)
        self.restart(fake_model=True)
        wait_until(lambda: (lambda f: f["total"] == 25 and not f["running"])(self.engine.owner("GET", "/mcp/filing")),
                   what="the filing of the first twenty-five")
        time.sleep(0.5)
        self.assertEqual(sorted(inbox_titles(self.engine, token)), ["Élément en attente 25", "Élément en attente 26"],
                         "the oldest first; the two over the bound wait")
        self.assertEqual(filings(self.engine), {i: 1 for i in order[:25]})
        event = next(e for e in self.engine.owner("GET", "/system/events?limit=100")["events"] if e["component"] == "archivist")
        self.assertIn("Filing 25 item(s)", event["message"])
        self.assertIn("2 more wait for the next start", event["message"])
        self.restart(fake_model=True)
        wait_until(lambda: not inbox_titles(self.engine, token), what="the Inbox emptying")
        wait_until(lambda: not self.engine.owner("GET", "/mcp/filing")["running"], what="the end of the filing")
        self.assertEqual(filings(self.engine), {i: 1 for i in order})


class SlowChat(FakeChat):
    """The fake, slowed down: long enough for a second filing to be asked while the first is at work."""

    def complete(self, *args, **kwargs):
        time.sleep(0.15)
        return super().complete(*args, **kwargs)


class FilingInProcessTests(unittest.TestCase):
    def setUp(self):
        proposals._recent.clear()
        proposals.FILING.update(total=0, done=0, running=False, last="")
        self.tmp = tempfile.TemporaryDirectory()
        self.layout = Layout(Path(self.tmp.name) / "brain")
        for d in self.layout.directories():
            d.mkdir(parents=True, exist_ok=True)
        self.db = self.layout.database
        database.migrate(self.db)
        self.conn = database.connect(self.db)
        seed_all(self.conn)
        self.client = server.create_client(self.conn, "Agent", "propose_items")
        self.conn.execute("UPDATE mcp_clients SET direct = 1 WHERE id = ?", (self.client["id"],))
        self.conn.commit()

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def propose(self, title: str, llm=None) -> dict:
        out = proposals.propose(self.conn, self.client, "item", {"title": title, "content": "x", "reason": "r"}, llm)
        self.conn.commit()
        return out

    def wait(self) -> None:
        wait_until(lambda: not proposals.FILING["running"], 20, "the end of the filing")

    def classify_counts(self) -> dict[str, int]:
        return {r[0]: r[1] for r in self.conn.execute(
            "SELECT note_id, COUNT(*) FROM assistant_actions WHERE kind = 'classify' GROUP BY note_id")}

    def test_only_what_the_archivist_never_saw_is_waiting(self):
        left = self.propose("Laissé sans modèle")
        vague = self.propose("Une note vague ???", FakeChat())   # the fake archivist asks a question and leaves it
        filed = self.propose("Classé tout de suite", FakeChat())
        undone = self.propose("Classement annulé", FakeChat())
        from archivist.assistant import core
        aid = self.conn.execute("SELECT id FROM assistant_actions WHERE kind = 'classify' AND note_id = ?", (undone["item"],)).fetchone()[0]
        core.undo(self.conn, aid)  # the owner undid the filing: back in the Inbox, on purpose
        trashed = self.propose("Jeté avant d'être classé")
        self.conn.execute("UPDATE notes SET status = 'archived' WHERE id = ?", (trashed["item"],))
        self.conn.commit()
        self.assertIn("Inbox", vague["receipt"])
        self.assertTrue(filed["receipt"])
        self.assertEqual(proposals.waiting_in_inbox(self.conn), [(left["proposal"], left["item"])])

    def test_two_filings_asked_at_once_file_each_item_once(self):
        made = [self.propose(f"En double {i}") for i in range(4)]
        ids = [m["item"] for m in made]
        first = proposals.file_inbox(self.db, SlowChat(), database.connect)
        second = proposals.file_inbox(self.db, SlowChat(), database.connect)   # while the first is at work
        jobs = [(m["proposal"], m["item"]) for m in made]
        third = proposals.file_later(self.db, SlowChat(), jobs, database.connect)
        self.assertEqual((first, second, third), (4, 0, 0))
        self.wait()
        self.assertEqual(self.classify_counts(), {i: 1 for i in ids})
        # and afterwards, with nothing in flight: the items no longer wait, so they are skipped
        self.assertEqual(proposals.file_later(self.db, SlowChat(), jobs, database.connect), 4)
        self.wait()
        self.assertEqual(self.classify_counts(), {i: 1 for i in ids})
        self.assertEqual(proposals.file_inbox(self.db, SlowChat(), database.connect), 0)

    def test_a_filing_that_fails_leaves_the_item_waiting_for_the_next_time(self):
        class Broken(FakeChat):
            def complete(self, *args, **kwargs):
                raise RuntimeError("the model did not answer")
        made = self.propose("Le modèle tombe")
        self.assertEqual(proposals.file_inbox(self.db, Broken(), database.connect), 1)
        self.wait()
        self.assertIn("left in the Inbox", proposals.FILING["last"])
        self.assertEqual(proposals.waiting_in_inbox(self.conn), [(made["proposal"], made["item"])])
        self.assertEqual(proposals.file_inbox(self.db, FakeChat(), database.connect), 1)
        self.wait()
        self.assertEqual(self.classify_counts(), {made["item"]: 1})

    def test_saving_a_key_files_what_waited(self):
        """PUT /keys/openai, called as a function: the check with the provider is replaced (no network in the tests),
        the key is a made-up string kept in this test's own folder, and the model is the fake."""
        from archivist.api import key_routes
        from archivist.api.app import create_app

        made = [self.propose(f"En attente d'une clé {i}") for i in range(3)]
        self.assertEqual(len(proposals.waiting_in_inbox(self.conn)), 3)
        started = threading.Event()
        with mock.patch.dict(os.environ, {"ARCHIVIST_ASSISTANT_PROVIDER": "fake", "ARCHIVIST_BACKUPS": "off"}), \
                mock.patch.object(key_routes, "verify_key", return_value={"ok": True, "status": 200, "message": "ok"}):
            app = create_app(self.layout, "owner-token-0123456789abcdef", "test", 0, on_started=started.set)
            put = next(r.endpoint for r in app.routes if getattr(r, "path", "") == "/keys/openai" and "PUT" in r.methods)
            out = put(key_routes.KeyIn(api_key="not-a-real-key-0123456789abcdef"))
            self.assertTrue(out["configured"])
            wait_until(lambda: not proposals.waiting_in_inbox(self.conn), 20, "the Inbox emptying")
            self.wait()
        self.assertEqual(self.classify_counts(), {m["item"]: 1 for m in made})
        event = wait_until(lambda: self.conn.execute(
            "SELECT message FROM system_events WHERE component = 'archivist'").fetchone(), 10, "the event")
        self.assertIn("Filing 3 item(s) left in the Inbox (key saved)", event[0])


if __name__ == "__main__":
    unittest.main()
