"""The archivist's rules, tried on purpose against a really started engine (Loop 002).

Each test is one trial a user of the engine can make with an MCP client: the same knowledge proposed twice, a
correction and its undo, two items that contradict each other, where the source and the author of an item are
kept, and every refusal with what it tells the client to do instead.

The engine of the first class runs the fake model with ARCHIVIST_FAKE_TITLES=rename: like a real model (nine titles
of twelve in a first measure), the archivist then gives each item it files another title than the one proposed.
"""
import time
import unittest

from tests.python.engine_process import EngineCase
from tests.python.test_http_mcp import wait_for_filing

RENAMED = "Fiche : "  # archivist.assistant.llm.FakeChat.RENAMED, seen here from outside the process


class _Trial(EngineCase):
    def direct(self, name: str, level: str = "propose_changes") -> dict:
        return self.engine.new_client(name, level, direct=True)

    def propose(self, client: dict, title: str, content: str = "Some content.", reason: str = "a trial", **more) -> dict:
        return self.engine.tool(client["token"], "propose_item", title=title, content=content, reason=reason, **more)

    def applied(self, client: dict, title: str, content: str = "Some content.", **more) -> str:
        out = self.propose(client, title, content, **more)
        self.assertFalse(out.get("isError", True), out)
        self.assertEqual(out["data"]["status"], "applied", out)
        return out["data"]["item"]

    def titled(self, title: str) -> list[dict]:
        """The live items (not in the trash) that carry exactly this title."""
        return [n for n in self.engine.owner("GET", "/brain/notes?limit=1000")["notes"] if n["title"] == title]

    def embedded(self, timeout_s: float = 20.0) -> None:
        """Waits, bounded, until the meaning worker has a vector for every item."""
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            if self.engine.owner("GET", "/brain/meaning/status")["pending"] == 0:
                return
            time.sleep(0.1)
        raise AssertionError(f"items were still without a vector after {timeout_s:.0f} s")

    def actions(self, author: str) -> list[dict]:
        entries = self.engine.owner("GET", "/brain/timeline", None)["entries"]
        return [e for e in entries if e["type"] == "action" and e["author"] == author]


class FiledOnceTests(_Trial, unittest.TestCase):
    """What you learn is filed once, whatever title the archivist gave it."""

    EXTRA_ENV = {"ARCHIVIST_FAKE_TITLES": "rename"}

    def test_the_fake_renames_like_a_real_model(self):
        c = self.direct("renamed")
        item = self.applied(c, "Vacuum settings for large tables")
        got = self.engine.tool(c["token"], "get_item", id=item)["data"]
        self.assertEqual(got["title"], RENAMED + "Vacuum settings for large tables")

    def test_the_same_item_under_its_first_title_is_refused_and_the_receipt_names_the_item(self):
        c = self.direct("first title")
        item = self.applied(c, "Postgres connection pooling", "Twenty connections per worker.")
        again = self.propose(c, "Postgres connection pooling", "Twenty connections per worker.")
        self.assertTrue(again["isError"], again)
        refused = again["data"]["refused"]
        self.assertIn("already in the Brain", refused)
        self.assertIn(item, refused)                                        # the existing item's id
        self.assertIn(RENAMED + "Postgres connection pooling", refused)     # and the title it carries today
        self.assertIn("propose a change to it instead", refused)
        # another client, another case, spaces around: still the same item
        other = self.direct("first title, another client")
        again = self.propose(other, "  postgres CONNECTION pooling ", "Twenty connections per worker.")
        self.assertTrue(again["isError"], again)
        self.assertIn(item, again["data"]["refused"])
        self.assertEqual(len(self.titled(RENAMED + "Postgres connection pooling")), 1)
        self.assertEqual(self.titled("Postgres connection pooling"), [])

    def test_the_same_item_under_the_title_the_archivist_gave_it_is_refused(self):
        c = self.direct("given title")
        item = self.applied(c, "Index bloat after bulk deletes")
        again = self.propose(c, RENAMED + "Index bloat after bulk deletes")
        self.assertTrue(again["isError"], again)
        self.assertIn("already in the Brain", again["data"]["refused"])
        self.assertIn(item, again["data"]["refused"])
        self.assertEqual(len(self.titled(RENAMED + "Index bloat after bulk deletes")), 1)

    def test_an_item_sent_to_the_trash_can_be_proposed_again(self):
        c = self.direct("trash then again")
        item = self.applied(c, "A note that will be thrown away")
        out = self.engine.tool(c["token"], "propose_change", action="trash", item=item, reason="wrong")
        self.assertEqual(out["data"]["status"], "applied", out)
        second = self.applied(c, "A note that will be thrown away")
        self.assertNotEqual(second, item)

    def test_two_clients_waiting_with_the_same_title_end_as_one_item(self):
        """The duplicate check also runs when the owner approves: the first approval wins, the second is failed with
        a receipt that names the item. (Approvals are filed in the background, so the title then changes too.)"""
        a = self.engine.new_client("waiting a", "propose_items")
        b = self.engine.new_client("waiting b", "propose_items")
        pa = self.propose(a, "Backups are tested every month")["data"]
        pb = self.propose(b, "Backups are tested every month")["data"]
        self.assertEqual((pa["status"], pb["status"]), ("pending", "pending"))
        first = self.engine.owner("POST", f"/mcp/proposals/{pa['proposal']}/approve")["results"][0]
        self.assertEqual(first["status"], "applied")
        wait_for_filing(self.engine)
        second = self.engine.owner("POST", f"/mcp/proposals/{pb['proposal']}/approve")["results"][0]
        self.assertEqual(second["status"], "failed", second)
        self.assertIn("already in the Brain", second["receipt"])
        self.assertIn(first["item"], second["receipt"])
        mine = self.engine.tool(b["token"], "my_proposals")["data"]["proposals"]
        self.assertEqual((mine[0]["status"], mine[0]["receipt"]), ("failed", second["receipt"]))
        self.assertEqual(len(self.titled(RENAMED + "Backups are tested every month")), 1)
        self.assertEqual(self.titled("Backups are tested every month"), [])

    def test_approve_all_with_the_same_title_twice_makes_one_item(self):
        a = self.engine.new_client("all a", "propose_items")
        b = self.engine.new_client("all b", "propose_items")
        self.propose(a, "Deploys happen on Tuesdays")
        self.propose(b, "Deploys happen on Tuesdays")
        results = self.engine.owner("POST", "/mcp/proposals/all/approve")["results"]
        ours = [r for r in results if r["status"] in ("applied", "failed")]
        self.assertEqual(sorted(r["status"] for r in ours), ["applied", "failed"], results)
        wait_for_filing(self.engine)
        live = self.titled(RENAMED + "Deploys happen on Tuesdays") + self.titled("Deploys happen on Tuesdays")
        self.assertEqual(len(live), 1)

    def test_the_same_content_under_another_title_is_two_items_today(self):
        """As found, and kept: nothing compares contents. The second item is filed like any other; the archivist is
        given up to six candidates found by meaning and by words, and may link the two; nothing makes it."""
        c = self.direct("same content")
        content = "Rotate the signing keys every ninety days and keep the two last ones valid."
        first = self.applied(c, "Signing keys rotation", content)
        second = self.applied(c, "How often keys are changed", content)
        self.assertNotEqual(first, second)
        for item in (first, second):
            got = self.engine.tool(c["token"], "get_item", id=item)["data"]
            self.assertIn(content, got["text"])
            self.assertTrue(self.engine.owner("GET", f"/brain/items/{item}")["filed"])
        self.assertEqual(len(self.titled(RENAMED + "Signing keys rotation") + self.titled(RENAMED + "How often keys are changed")), 2)

    def test_two_items_that_contradict_each_other_are_both_filed(self):
        """As found: the archivist collects and files, it does not judge. Both stay, and a search finds both."""
        c = self.direct("contradiction")
        yes = self.applied(c, "Cache invalidation is done by version", "Every cache key carries the schema version.")
        no = self.applied(c, "Cache invalidation is never by version", "No cache key may carry the schema version.")
        hits = [h["id"] for h in self.engine.tool(c["token"], "search", query="cache schema version")["data"]["items"]]
        self.assertIn(yes, hits)
        self.assertIn(no, hits)
        for item in (yes, no):
            meta = self.engine.owner("GET", f"/brain/items/{item}")
            self.assertTrue(meta["filed"])
            self.assertIsNone(meta["question"])


class FoundByMeaningTests(_Trial, unittest.TestCase):
    def test_a_proposed_item_is_found_by_meaning_within_seconds(self):
        """As found, only the owner's routes woke the meaning worker: an item proposed over MCP waited for the
        worker's next tick (thirty seconds) before a search by meaning could find it."""
        c = self.direct("meaning")
        item = self.applied(c, "Thermal paste replacement", "Replace the thermal paste of the build server every two years.")
        deadline = time.monotonic() + 10
        match = None
        while time.monotonic() < deadline and match != "meaning":
            hits = self.engine.tool(c["token"], "search", query="thermal paste build server")["data"]["items"]
            match = next((h["match"] for h in hits if h["id"] == item), None)
            time.sleep(0.2)
        self.assertEqual(match, "meaning")


class ProvenanceTests(_Trial, unittest.TestCase):
    """Who proposed an item and where it came from, and where each is kept."""

    def test_the_source_and_the_author_are_kept_and_visible(self):
        c = self.direct("field agent")
        reader = self.engine.new_client("another reader", "read")
        item = self.applied(c, "Runbook for a failed migration", "Stop the workers, restore, replay the queue.",
                            reason="written after the incident", source="https://example.com/runbooks/migration")
        # 1. the read tools: the item's text ends with the source and with who proposed it and why
        got = self.engine.tool(reader["token"], "get_item", id=item)["data"]
        self.assertIn("Source: https://example.com/runbooks/migration", got["text"])
        self.assertIn("(Proposed by field agent: written after the incident)", got["text"])
        # 2. the timeline: the creation is journaled under mcp:<client>; the filing under the archivist
        mine = self.actions("mcp:field agent")
        self.assertEqual([(e["kind"], e["note_id"]) for e in mine], [("create_note", item)])
        filed = [e for e in self.actions("assistant") if e["note_id"] == item]
        self.assertEqual([e["kind"] for e in filed], ["classify"])
        self.assertIn("mcp:field agent", self.engine.owner("GET", "/brain/timeline")["authors"])
        # 3. the proposal itself, as it was sent: who, what, the source, the reason, the item it became
        mine = [p for p in self.engine.owner("GET", "/mcp/proposals?status=all")["proposals"] if p["note_id"] == item]
        self.assertEqual(len(mine), 1)
        self.assertEqual(mine[0]["client_name"], "field agent")
        self.assertEqual(mine[0]["payload"]["source"], "https://example.com/runbooks/migration")
        self.assertEqual(mine[0]["payload"]["reason"], "written after the incident")
        # 4. the item as the owner's routes show it: it came from an agent, with the address it gave
        meta = self.engine.owner("GET", f"/brain/items/{item}")
        self.assertEqual((meta["origin"], meta["origin_uri"]), ("agent", "https://example.com/runbooks/migration"))
        # the client's token is nowhere in what a reader gets
        self.assertNotIn(c["token"], str(got))


class CorrectionTests(_Trial, unittest.TestCase):
    """A correction by propose_change is journaled under its author and undone by a rewind for that author only."""

    def test_every_kind_of_change_is_journaled_under_its_author_then_rewound_for_that_author_only(self):
        a = self.direct("corrector")
        b = self.direct("bystander")
        ta, tb = a["token"], b["token"]
        # the bystander's own work, before and after: a rewind of the corrector must leave it alone
        theirs = self.applied(b, "Bystander note on Cuisine")
        recipe = self.applied(a, "Chili of the corrector", "Beef, beans, cumin.", type="recipe", fields={"servings": 4})
        note = self.applied(a, "Corrector note on Garage")
        self.engine.owner("POST", "/brain/spaces", {"name": "Corrections", "kind": "resource"})

        def change(action: str, item: str, **more) -> dict:
            version = self.engine.tool(ta, "get_item", id=item)["data"]["updated"]
            out = self.engine.tool(ta, "propose_change", action=action, item=item, version=version,
                                   reason=f"trial of {action}", **more)
            self.assertFalse(out.get("isError", True), out)
            self.assertEqual(out["data"]["status"], "applied", out)
            return out["data"]

        # the archivist may have linked the two when it filed them: start from a known state, no link between them
        self.embedded()
        change("unlink", note, target=recipe)
        base = max(e["id"] for e in self.actions("mcp:corrector"))
        before = self.engine.tool(ta, "get_item", id=note)["data"]
        self.assertIn("updated «", change("set_fields", recipe, fields={"servings": 6})["receipt"])
        self.assertEqual(self.engine.tool(ta, "get_item", id=recipe)["data"]["fields"]["servings"], 6)
        self.assertIn("moved «", change("move", note, target="Corrections")["receipt"])
        self.assertEqual(self.engine.tool(ta, "get_item", id=note)["data"]["place"], "Corrections")
        self.assertIn("linked «", change("link", note, target=recipe)["receipt"])
        self.assertIn(recipe, [x["id"] for x in self.engine.tool(ta, "get_item", id=note)["data"]["links_out"]])
        self.assertIn("unlinked «", change("unlink", note, target=recipe)["receipt"])
        self.assertNotIn(recipe, [x["id"] for x in self.engine.tool(ta, "get_item", id=note)["data"]["links_out"]])
        self.assertIn("went to the trash", change("trash", note)["receipt"])
        after_theirs = self.applied(b, "Bystander second note on Cuisine")
        moved = self.engine.tool(tb, "propose_change", action="move", item=theirs, target="Corrections", reason="mine")
        self.assertIn("moved «", moved["data"]["receipt"])

        # journaled under its author: two creations, then the five changes, nothing under another name
        # by id, the order they were journaled in (the timeline sorts by time, and a machine's clock can step back)
        mine = sorted(self.actions("mcp:corrector"), key=lambda e: e["id"])
        self.assertEqual([e["kind"] for e in mine][:2], ["create_note", "create_note"])
        self.assertEqual([e["kind"] for e in mine if e["id"] > base], ["set_fields", "update_note", "link", "unlink", "update_note"])
        self.assertEqual(len([p for p in self.engine.tool(ta, "my_proposals")["data"]["proposals"]
                              if p["kind"] == "change" and p["status"] == "applied"]), 6)

        # the rewind: back to before the corrector's five changes, for the corrector only
        first_change = base + 1
        out = self.engine.owner("POST", "/brain/timeline/rewind", {"action_id": base, "author": "mcp:corrector"})
        self.assertEqual((out["undone"], out["conflicts"]), (5, []), out)
        self.assertEqual(self.engine.tool(ta, "get_item", id=recipe)["data"]["fields"]["servings"], 4)
        back = self.engine.tool(ta, "get_item", id=note)["data"]
        self.assertEqual((back["place"], back["links_out"]), (before["place"], before["links_out"]))
        self.assertTrue(self.titled("Corrector note on Garage"), "out of the trash")
        self.assertTrue(all(e["undone"] for e in self.actions("mcp:corrector") if e["id"] >= first_change))
        # the bystander's work is as it was: its items, its move, nothing undone
        self.assertTrue(self.titled("Bystander note on Cuisine") and self.titled("Bystander second note on Cuisine"))
        self.assertTrue(after_theirs)
        self.assertEqual(self.engine.tool(tb, "get_item", id=theirs)["data"]["place"], "Corrections")
        self.assertFalse(any(e["undone"] for e in self.actions("mcp:bystander")))

        # and a rewind to the point made before the corrector's first write takes its items out too (to the trash)
        point = next(e for e in self.engine.owner("GET", "/brain/timeline")["entries"]
                     if e["type"] == "point" and e["author"] == "mcp:corrector")
        self.assertTrue(point["auto"])
        out = self.engine.owner("POST", "/brain/timeline/rewind", {"point_id": point["id"], "author": "mcp:corrector"})
        self.assertEqual(out["conflicts"], [], out)
        self.assertEqual(self.titled("Corrector note on Garage") + self.titled("Chili of the corrector"), [])
        self.assertTrue(self.titled("Bystander note on Cuisine"))


    def test_a_change_that_changes_nothing_says_so_and_is_not_journaled(self):
        """As found, the receipt said « linked » or « moved » when the Brain was already that way."""
        c = self.direct("nothing to do")
        one = self.applied(c, "First of a pair")
        two = self.applied(c, "Second of a pair")
        place = self.engine.tool(c["token"], "get_item", id=one)["data"]["place"]
        token = c["token"]
        self.embedded()  # an unlink also dismisses a suggestion by meaning: let the vectors be there first
        self.engine.tool(token, "propose_change", action="unlink", item=one, target=two, reason="start clean")
        n = len(self.actions("mcp:nothing to do"))
        out = self.engine.tool(token, "propose_change", action="unlink", item=one, target=two, reason="again")["data"]
        self.assertIn("were not linked: nothing changed", out["receipt"])
        self.assertIn("linked «", self.engine.tool(token, "propose_change", action="link", item=one, target=two,
                                                   reason="they go together")["data"]["receipt"])
        out = self.engine.tool(token, "propose_change", action="link", item=two, target=one, reason="again")["data"]
        self.assertIn("were already linked: nothing changed", out["receipt"])
        out = self.engine.tool(token, "propose_change", action="move", item=one, target=place, reason="again")["data"]
        self.assertIn("was already in ", out["receipt"])
        self.assertIn(f"{place}: nothing changed", out["receipt"])
        self.assertEqual(len(self.actions("mcp:nothing to do")), n + 1, "only the link was journaled")


class RefusalTests(_Trial, unittest.TestCase):
    """Each refusal says why in one sentence and what to do instead."""

    def test_a_level_too_low_names_the_level_and_who_can_change_it(self):
        reader = self.engine.new_client("refused reader", "read")
        out = self.propose(reader, "Not allowed")
        self.assertEqual(out["error"]["code"], -32602)
        self.assertIn("not allowed at this client's level: propose_item", out["error"]["message"])
        self.assertIn("this client's level is read", out["error"]["message"])
        self.assertIn("ask the owner", out["error"]["message"])
        items = self.engine.new_client("refused items", "propose_items")
        out = self.engine.tool(items["token"], "propose_change", action="trash", item="x", reason="r")
        self.assertIn("this client's level is propose_items", out["error"]["message"])
        self.assertIn("propose_changes", out["error"]["message"])

    def test_content_over_twenty_thousand_characters_is_refused_with_what_to_do(self):
        c = self.direct("too long")
        self.assertEqual(self.propose(c, "Exactly at the limit", "x" * 20_000)["data"]["status"], "applied")
        out = self.propose(c, "One character too many", "x" * 20_001)
        self.assertTrue(out["isError"])
        self.assertEqual(out["data"]["refused"], "content too long (20,000 characters at most): propose a summary and give the source")
        self.assertEqual(self.titled("One character too many"), [])

    def test_a_missing_reason_is_refused_for_an_item_and_for_a_change(self):
        c = self.direct("no reason")
        out = self.engine.tool(c["token"], "propose_item", title="No reason given", content="x")
        self.assertTrue(out["isError"])
        self.assertIn("a proposal needs reason", out["data"]["refused"])
        self.assertIn("title, content, reason", out["data"]["refused"])
        item = self.applied(c, "With a reason")
        out = self.engine.tool(c["token"], "propose_change", action="trash", item=item)
        self.assertTrue(out["isError"])
        self.assertEqual(out["data"]["refused"], "a change needs a reason (one sentence: why)")
        self.assertTrue(self.titled("With a reason"), "nothing was changed")

    def test_the_sixty_first_proposal_of_a_minute_is_refused(self):
        c = self.engine.new_client("in a hurry", "propose_items")
        for i in range(60):
            out = self.propose(c, f"Hurry {i}")
            self.assertFalse(out["isError"], (i, out))
        out = self.propose(c, "Hurry 60")
        self.assertTrue(out["isError"])
        self.assertEqual(out["data"]["refused"], "too many proposals: at most 60 a minute; wait a little")
        # reading is not limited, and another client is not slowed down
        self.assertFalse(self.engine.tool(c["token"], "my_proposals")["isError"])
        other = self.engine.new_client("not in a hurry", "propose_items")
        self.assertFalse(self.propose(other, "Calm proposal")["isError"])
        self.engine.owner("POST", "/mcp/proposals/all/reject")

    def test_a_token_revoked_in_the_middle_of_a_session_is_refused_at_the_next_call(self):
        c = self.direct("mid session")
        status, body, headers = self.engine.rpc(c["token"], "initialize", {
            "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "trial", "version": "0"}})
        self.assertEqual(status, 200)
        session = {"Mcp-Session-Id": {k.lower(): v for k, v in headers.items()}["mcp-session-id"]}
        item = self.applied(c, "Written before the revocation")
        self.engine.owner("DELETE", f"/mcp/clients/{c['id']}")
        for method, params in (("tools/call", {"name": "propose_item", "arguments": {
                "title": "Written after the revocation", "content": "x", "reason": "r"}}),
                               ("tools/call", {"name": "overview", "arguments": {}}), ("tools/list", None), ("ping", None)):
            msg = {"jsonrpc": "2.0", "id": 5, "method": method, **({"params": params} if params else {})}
            status, body, _ = self.engine.request("POST", "/mcp", msg, token=c["token"], headers=session)
            self.assertEqual(status, 401, (method, body))
            self.assertIn("unknown or revoked token", body["error"])
            self.assertIn("ask the owner", body["error"])
            self.assertNotIn("the app", body["error"])
        self.assertEqual(self.titled("Written after the revocation"), [])
        # what it wrote before stays, under its name
        self.assertTrue(self.titled("Written before the revocation"))
        self.assertIn(item, [e["note_id"] for e in self.actions("mcp:mid session")])


if __name__ == "__main__":
    unittest.main()
