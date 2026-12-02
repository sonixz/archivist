"""The panel inside one Brain since Loop 004, driven by real key presses on really started engines: the model key
(typed in a masked field, refused or accepted by a provider that is a stub on this computer), the Library (places,
items, one item, Inbox, search; reading only), the Data tab (a backup made, verified, restored after one question),
and the small faults of the first panel (every key reachable at 80 columns, the new-user dialog, the theme kept).

Every screen seen is kept and searched at the end: for the owner tokens, and for the keys that were typed.
"""
import json
import os
import re
import unittest
from pathlib import Path
from unittest import mock

from archivist.manager import engines
from archivist.manager.core import Manager
from archivist.manager.panel.app import AskKey, BrainScreen, BrainsScreen, Confirm, Keys, NewUser, Panel, TokenOnce
from tests.python.manager_support import ITEMS, UNFILED, fill, propose, stub_environ, wait_until
from tests.python.test_panel import SIZE, PanelCase, flat, squeezed
from tools import stub_provider
from tools.stub_provider import GOOD_KEY, OTHER_GOOD_KEY, WRONG_KEY

SMALL = (80, 24)


def one_line(shown: str, *parts: str) -> bool:
    """Whether one line of the terminal holds every part: a question and its answers, not wrapped."""
    return any(all(part in line for part in parts) for line in shown.splitlines())


class KeyPanelTests(PanelCase):
    def setUp(self) -> None:
        super().setUp()
        self.stub = stub_provider.StubProvider().start()
        self.addCleanup(self.stub.stop)
        patch = mock.patch.object(engines, "ENGINE_MODULE", stub_provider.ENGINE_MODULE)
        patch.start()
        self.addCleanup(patch.stop)
        self.manager = Manager(self.home, stub_environ(self.home, self.stub.url))

    def no_key_was_shown(self, *pictures: str) -> None:
        everything = "\n".join(self.screens + list(pictures))
        tight = squeezed(everything)
        for key in (GOOD_KEY, OTHER_GOOD_KEY, WRONG_KEY):
            self.assertNotIn(key, tight)
            self.assertNotIn(key[:14], tight, "not even the start of it")
            self.assertNotIn(key[-10:], tight, "nor its end")
            held = [str(p.relative_to(self.home)) for p in self.home.rglob("*")
                    if p.is_file() and p.parent.name != "secrets" and key.encode() in p.read_bytes()]
            self.assertEqual(held, [], "in no file but the engine's own key file, which nothing here opens")

    async def test_a_brain_gets_its_key_from_the_panel_and_what_waited_is_filed(self):
        m = self.manager
        p = m.create("Keyed")
        user = m.add_user("keyed", "Writer", "propose_items", trusted=True)
        pictures: list[str] = []
        app = self.panel()
        async with app.run_test(size=SIZE, notifications=True) as pilot:
            shown = await self.see(app, pilot, "Keyed", "● running", "cannot file", "no model key: ⏎ 2 k")
            await pilot.press("enter")
            # ---- a new Brain says what it is, what it lacks and which key to press
            shown = await self.see(app, pilot, "Keyed is a new Brain: it holds nothing yet.", "Give it a model key · press 2, then k",
                                   "2. done · 1 user created", "3. Connect the agent to", f"http://127.0.0.1:{p.port}/mcp")
            self.assertNotIn("Latest items", shown)
            receipt = propose(p.mcp_url, user["token"], "Tide tables for March", content="High water at 07:12 on the third.")
            self.assertIn("added to the Inbox", receipt["receipt"])
            await self.see(app, pilot, "1 items", "1 in the Inbox", "Latest items")  # no longer new: the tables are back
            await self.gone(app, pilot, "is a new Brain")

            # ---- the Archivist tab: it cannot file, and offers the key
            await pilot.press("2")
            shown = await self.see(app, pilot, "cannot file: no model. Press k to give this Brain a model key.",
                                   "no key: what agents propose is created and waits in the Inbox", "1 item in the Inbox")
            await self.keys(app, pilot, "k Model key", absent=("c Test key", "d Remove key"))

            # ---- search with no model: by words, and it says so
            await pilot.press("6")
            await self.see(app, pilot, "Library", "Inbox")
            await pilot.press("slash")
            await self.see(app, pilot, "Search this Brain")
            await self.type(pilot, "tide")
            await pilot.press("enter")
            shown = await self.see(app, pilot, "Library › Search « tide » · 1 item found", "Tide tables for March",
                                   "Search by meaning is off (this Brain has no model): searching by words")
            await pilot.press("escape")
            await self.see(app, pilot, "read only")
            await pilot.press("2")
            await self.see(app, pilot, "cannot file")

            # ---- a wrong key: masked while typed, refused with the provider's reason in one line, nothing saved
            await pilot.press("k")
            shown = await self.see(app, pilot, "A model key for Keyed", "it shows as dots", "never shown again")
            self.assertIsInstance(app.screen, AskKey)
            await self.keys(app, pilot, "Check with the provider and save", "esc Cancel")
            await self.type(pilot, WRONG_KEY)
            await pilot.pause(0.2)
            shown = self.look(app)
            self.assertIn("•" * len(WRONG_KEY), shown, "one dot for each character, and nothing else")
            pictures.append(app.export_screenshot())
            await pilot.press("enter")
            shown = await self.see(app, pilot, "Refused, nothing saved: OpenAI rejected this key (401).")
            self.assertTrue(one_line(shown, "Refused, nothing saved: OpenAI rejected this key (401). Check that it was copied entirely."))
            self.assertIsInstance(app.screen, BrainScreen)
            await self.see(app, pilot, "cannot file: no model", "1 item in the Inbox")
            self.assertEqual(m.key_status("keyed")["source"], "none")
            self.assertFalse((Path(p.folder) / "secrets" / "openai.key").exists())

            # ---- Escape in the dialog saves nothing
            await pilot.press("k")
            await self.see(app, pilot, "it shows as dots")
            await self.type(pilot, GOOD_KEY[:10])
            await pilot.press("escape")
            await self.see(app, pilot, "cannot file: no model")
            asked = len(self.stub.checks)

            # ---- the right key: accepted, saved in this Brain, and what waited is filed without a restart
            pid = m.project("keyed").pid
            await pilot.press("k")
            await self.see(app, pilot, "it shows as dots")
            await self.type(pilot, GOOD_KEY)
            await pilot.press("enter")
            shown = await self.see(app, pilot, "The provider accepted the key. It is saved in this Brain and will not be shown again.",
                                   "can file what agents propose", "a key saved in this Brain; it is never shown again",
                                   "Kept in", "a file only you can read; the manager never opens it")
            self.assertEqual(len(self.stub.checks), asked + 1, "the Escape before asked the provider nothing")
            self.assertIn(str(Path(p.folder) / "secrets")[:50], shown)
            shown = await self.see(app, pilot, "0 items in the Inbox", "1 model call")
            self.assertEqual(m.project("keyed").pid, pid, "the same engine: no restart")
            await self.see(app, pilot, "classé dans")  # the receipt of the filing, in the list below
            await self.keys(app, pilot, "k Model key", "c Test key", "d Remove key", "m Model")
            pictures.append(app.export_screenshot())

            # ---- test it; replace it by a wrong one: refused, and the one that works stays
            await pilot.press("c")
            shown = await self.see(app, pilot, "The provider accepts the key: Key accepted")
            await pilot.press("k")
            await self.see(app, pilot, "Replace the model key for Keyed")
            await self.type(pilot, WRONG_KEY)
            await pilot.press("enter")
            await self.see(app, pilot, "Refused, nothing saved: OpenAI rejected this key (401).", "can file what agents propose")
            self.assertTrue(m.test_key("keyed")["ok"])

            # ---- the model that files
            await pilot.press("m")
            await self.see(app, pilot, "The model that files", "gpt-4o-mini", "gpt-6-sol")
            await pilot.press("escape")
            await self.see(app, pilot, "gpt-6-sol  (m to change)")

            # ---- remove asks once, in one line; n keeps the key; y removes it
            await pilot.press("d")
            shown = await self.see(app, pilot, "Remove the key saved in Keyed? The archivist stops filing; proposals wait.")
            self.assertIsInstance(app.screen, Confirm)
            self.assertTrue(one_line(shown, "Remove the key saved in Keyed?", "y yes · n no"))
            await pilot.press("n")
            await self.see(app, pilot, "can file what agents propose")
            self.no_key_was_shown(*pictures)  # while the key is still saved: every file of the home is searched too
            await pilot.press("d")
            await self.see(app, pilot, "Remove the key saved in Keyed?")
            await pilot.press("y")
            await self.see(app, pilot, "The key saved in this Brain is removed.", "cannot file: no model")
            await self.keys(app, pilot, "k Model key", absent=("d Remove key",))
            self.assertEqual(m.key_status("keyed")["source"], "none")
            pictures.append(app.export_screenshot())
        notified = " ".join(str(n.message) for n in app._notifications)
        self.no_key_was_shown(*pictures, notified)
        self.assertEqual(sorted(p.name for p in (self.home / "manager").iterdir()), [".lock", "logs", "projects.json", "tokens"])
        self.no_owner_token_was_shown()


class LibraryPanelTests(PanelCase):
    async def test_walking_the_library_places_items_one_item_inbox_search_and_back(self):
        m = self.manager
        p = m.create("Shelf")
        filled = fill(m, "shelf", more=27)
        c = m.client(p, 15.0)
        wait_until(lambda: (c.meaning_status().get("embeddings") or {}).get("available"), 30, what="the items read by the model")
        before = (c.overview()["items"], c.overview()["links"], len(c.timeline(1000)["entries"]))
        total = len(ITEMS) + 1 + 27
        app = self.panel()
        async with app.run_test(size=SIZE, notifications=True) as pilot:
            await self.see(app, pilot, "Shelf", "● running")
            await pilot.press("enter")
            await self.see(app, pilot, "Latest items")
            # ---- level 1: the places by kind, with their counts
            await pilot.press("6")
            shown = await self.see(app, pilot, f"{total} items in", "read only", "Projects (1)", "Garden shed", "Areas (1)", "Health",
                                   "Resources (", "Recipes", "Archives (1)", "Old flat")
            self.assertEqual(shown.splitlines()[4].strip(), "Library", "the path, at the top of the tab")
            self.assertRegex(shown, r"Projects \(1\)\s+Garden shed\s+2\b")
            self.assertRegex(shown, r"Recipes\s+28\b")
            self.assertRegex(shown, r"Inbox\s+Inbox\s+1\s+not filed yet")
            for key in ("⏎ Open", "/ Search", "i Inbox", "esc Back"):
                await self.keys(app, pilot, key)
            await self.keys(app, pilot, absent=("→ Next page", "n New user", "k Model key"))

            # ---- level 2: Enter on a place lists its items, a page at a time
            table = app.screen.query_one("#lib-places")
            recipes = next(pl for g in m.places("shelf")["groups"] for pl in g["places"] if pl["name"] == "Recipes")
            table.move_cursor(row=[r.value for r in table.rows].index(recipes["id"]))
            await pilot.press("enter")
            shown = await self.see(app, pilot, "Library › Resources › Recipes · 28 items · page 1 of 2", "Recipes: soup number 26",
                                   "← → change the page")
            self.assertEqual(app.screen.query_one("#lib-items").row_count, 25, "one page, not the whole place")
            await self.keys(app, pilot, "→ Next page", absent=("← Previous page",))
            await pilot.press("right")
            shown = await self.see(app, pilot, "page 2 of 2", "Recipes: overnight sourdough")
            self.assertEqual(app.screen.query_one("#lib-items").row_count, 3)
            await self.keys(app, pilot, "← Previous page", absent=("→ Next page",))

            # ---- level 3: Enter on an item shows it in full
            table = app.screen.query_one("#lib-items")
            table.move_cursor(row=[r.value for r in table.rows].index(filled["ids"]["Recipes: overnight sourdough"]))
            await pilot.press("enter")
            shown = await self.see(app, pilot, "› Recipes › Recipes: overnight sourdough", "Place", "Type", "Themes", "Origin",
                                   "Proposed by", "Filler ·", "Created", "Receipt", "classé dans", "its text",
                                   "500 g flour, 375 g water, 10 g salt. Proof in the fridge overnight.",
                                   "Linked and related items (Enter opens one)")
            self.assertTrue(shown.splitlines()[4].strip().startswith("Library › "), "the path is still at the top")
            self.assertRegex(shown, r"(this item links to it|it links to this item|related \(0\.\d\d\))")
            # a linked item opens from there, and Escape still goes back to the list it came from
            await pilot.press("tab")
            await self.keys(app, pilot, "⏎ Open")
            await pilot.press("enter")
            await self.gone(app, pilot, "› Recipes: overnight sourdough")
            shown = await self.see(app, pilot, "Library › ", "its text", "Proposed by")
            await pilot.press("escape")
            await self.see(app, pilot, "Library › Resources › Recipes · 28 items · page 2 of 2")
            await pilot.press("escape")
            await self.see(app, pilot, "read only", "Projects (1)")
            self.assertIsInstance(app.screen, BrainScreen)

            # ---- the Inbox, with the archivist's question for what waits
            await pilot.press("i")
            shown = await self.see(app, pilot, "Library › Inbox · 1 item · page 1 of 1", UNFILED[0], "The archivist asks",
                                   "C'est pour quel projet?", "Waiting for the archivist")
            await pilot.press("enter")
            await self.see(app, pilot, "(not filed by the archivist)", "The archivist asks", "Nobody said which project")
            await pilot.press("escape")
            await self.see(app, pilot, "Library › Inbox · 1 item")
            await pilot.press("escape")
            await self.see(app, pilot, "read only")

            # ---- search: a word of a text; the title's brackets are shown as they are
            await pilot.press("slash")
            await self.see(app, pilot, "Search this Brain", "Words to look for")
            await self.type(pilot, "linseed")
            await pilot.press("enter")
            shown = await self.see(app, pilot, "Library › Search « linseed »", "Garden shed: paint", "words",
                                   "Search by meaning is on", "Two coats of [linsee")
            table = app.screen.query_one("#lib-items")
            table.move_cursor(row=[r.value for r in table.rows].index(filled["ids"]["Garden shed: paint"]))
            await pilot.press("enter")
            await self.see(app, pilot, "Library › Search « linseed » › Garden shed: paint", "Two coats of linseed paint")
            await pilot.press("escape")
            await self.see(app, pilot, "Library › Search « linseed »")
            await pilot.press("escape")
            await self.see(app, pilot, "read only", "Projects (1)")
            # ---- one more Escape leaves the Brain: never more than three levels
            await pilot.press("escape")
            await self.see(app, pilot, "Waiting for you")
            self.assertIsInstance(app.screen, BrainsScreen)
        after = (c.overview()["items"], c.overview()["links"], len(c.timeline(1000)["entries"]))
        self.assertEqual(before, after, "walking the Library changed nothing in the Brain")
        self.no_owner_token_was_shown()

    async def test_a_brain_that_holds_nothing_shows_the_next_steps_in_the_library_too(self):
        m = self.manager
        p = m.create("Blank")
        app = self.panel()
        async with app.run_test(size=SIZE) as pilot:
            await self.see(app, pilot, "Blank", "● running")
            await pilot.press("enter")
            shown = await self.see(app, pilot, "Blank is a new Brain: it holds nothing yet.", "Three steps, in this order:",
                                   "1. done · the stand-in model is on (no key needed)",
                                   "2. Create a user for your agent · press 4, then n",
                                   f"3. Connect the agent to http://127.0.0.1:{p.port}/mcp · with that user's token")
            self.assertNotIn("Latest items", shown)
            await pilot.press("6")
            shown = await self.see(app, pilot, "Library", "Blank is a new Brain: it holds nothing yet.", "press 4, then n")
            self.assertNotIn("In the area", shown, "no empty table")
            # following the steps: the user created with « trusted » at creation, and the step is ticked
            await pilot.press("4")
            await self.see(app, pilot, "No user yet: press n")
            await pilot.press("n")
            shown = await self.see(app, pilot, "New user", "What it may do", "What happens to its proposals")
            self.assertIsInstance(app.screen, NewUser)
            await self.keys(app, pilot, "esc Cancel", "⏎ Next, then create")
            await self.type(pilot, "Field agent")
            await pilot.press("enter", "enter", "down", "enter")
            shown = await self.see(app, pilot, "User « Field agent » created", "are filed at once, without your approval (trusted)")
            self.assertIsInstance(app.screen, TokenOnce)
            await pilot.press("enter")
            await self.see(app, pilot, "1 user", "Field agent")
            users = m.users("blank")
            self.assertEqual([(u["name"], u["level"], u["trusted"]) for u in users], [("Field agent", "propose_items", True)])
            await pilot.press("1")
            await self.see(app, pilot, "2. done · 1 user created", "3. Connect the agent to")
        self.no_owner_token_was_shown()


class DataPanelTests(PanelCase):
    async def test_the_data_a_backup_verified_and_a_restore_after_one_question(self):
        m = self.manager
        p = m.create("Vault")
        filled = fill(m, "vault")
        held = len(ITEMS) + 1
        c = m.client(p, 15.0)
        app = self.panel()
        async with app.run_test(size=SIZE, notifications=True) as pilot:
            await self.see(app, pilot, "Vault", "● running")
            await pilot.press("enter")
            await self.see(app, pilot, "Latest items")
            await pilot.press("7")
            shown = await self.see(app, pilot, "Data folder", "Database", "second_brain.sqlite3", "schema version",
                                   f"{held} items (1 in the Inbox)", "places", "links", "0 original files", "Backups in",
                                   "r restores: what this Brain holds is replaced")
            self.assertIn(str(Path(p.folder))[:40], shown)
            self.assertRegex(shown, r"\d+ KB · schema version \d+ · [\d.]+ [GM]B free on this disk")
            await self.keys(app, pilot, "b Back up now")
            for b in m.backups("vault")["backups"]:  # what the engine made by itself is not this test's subject
                self.assertNotEqual(b["kind"], "manual")

            # ---- make a backup: the list shows it as verified
            await pilot.press("b")
            shown = await self.see(app, pilot, "manual", "verified at", "it reads back")
            self.assertTrue(one_line(shown, "manual", "verified at"), shown)
            made = next(b for b in m.backups("vault")["backups"] if b["kind"] == "manual")
            self.assertTrue(m.verify_backup("vault", made["id"])["verified"])
            for key in ("b Back up now", "c Check", "r Restore"):
                await self.keys(app, pilot, key)

            # ---- something arrives after the backup
            added = propose(p.mcp_url, filled["user"]["token"], "Recipes: written after the backup")
            await self.see(app, pilot, f"{held + 1} items (1 in the Inbox)")

            # ---- restore asks once, in one line that says what is replaced; n changes nothing
            table = app.screen.query_one("#backups")
            table.move_cursor(row=[r.value for r in table.rows].index(made["id"]))
            await pilot.press("r")
            question = f"It replaces Vault's {held + 1} items; a safety copy is kept."
            shown = await self.see(app, pilot, "Restore backup", question)
            self.assertIsInstance(app.screen, Confirm)
            self.assertTrue(one_line(shown, "Restore backup", question, "y yes · n no"), shown)
            await pilot.press("n")
            await self.see(app, pilot, f"{held + 1} items (1 in the Inbox)")
            self.assertEqual(c.overview()["items"], held + 1)
            self.assertEqual(m.item("vault", added["item"])["title"], "Recipes: written after the backup")

            # ---- y restores: the Brain holds what the backup held, and a safety copy is listed
            await pilot.press("r")
            await self.see(app, pilot, question)
            await pilot.press("y")
            shown = await self.see(app, pilot, f"{held} items (1 in the Inbox)", "before-restore", timeout=40)
            self.assertEqual(c.overview()["items"], held)
            with self.assertRaises(Exception):
                m.item("vault", added["item"])
            self.assertEqual(m.item("vault", filled["ids"]["Garden shed: paint"])["title"], "Garden shed: paint")
            self.assertEqual(m.state(m.project("vault"))["state"], "running")
            # ---- c checks the selected backup again
            await pilot.press("c")
            await self.see(app, pilot, "verified at")
        self.no_owner_token_was_shown()


class SmallFaultsTests(PanelCase):
    """What the owner met at once in the first panel: keys cut at 80 columns, a dialog whose footer said only
    Escape, the theme forgotten."""

    async def all_keys_reachable(self, app: Panel, pilot, name: str) -> None:
        """At 80 columns the bottom line offers « ? Keys », and that window lists every key the screen answers."""
        await pilot.pause(0.3)
        screen = app.screen
        offered = [(a.binding.key_display or app.get_key_display(a.binding), a.binding.description)
                   for a in screen.active_bindings.values() if a.binding.show and a.binding.action != "keys"]
        self.assertGreaterEqual(len(offered), 2, name)
        shown = self.look(app)
        self.assertEqual(len(shown.rstrip("\n").splitlines()), SMALL[1], name)
        self.assertIn("? Keys", self.footer(shown), f"{name}: the first key of the bottom line")
        await pilot.press("question_mark")
        listed = await self.see(app, pilot, "Keys · ")
        self.assertIsInstance(app.screen, Keys)
        one = flat(listed)
        for key, what in offered:
            self.assertRegex(one, rf"{re.escape(key)}\s+{re.escape(what)}", f"{name}: {key} {what} is in the window of keys")
        await pilot.press("escape")
        await pilot.pause(0.2)
        self.assertIs(app.screen, screen)

    async def test_at_80_columns_every_screen_lists_all_its_keys(self):
        m = self.manager
        p = m.create("Narrow")
        filled = fill(m, "narrow")
        m.create_backup("narrow")
        scout = m.add_user("narrow", "Scout", "propose_items")
        propose(p.mcp_url, scout["token"], "Something to approve")
        m.create("Second", start=False)
        app = self.panel()
        async with app.run_test(size=SMALL) as pilot:
            # « Open » is waited for too: the bottom line follows the selected row a moment after the table shows
            shown = await self.see(app, pilot, "Narrow", "● running", "1 proposal", "Open")
            self.assertNotIn("q Quit", self.footer(shown), "at 80 columns the bottom line cannot hold every key…")
            await self.all_keys_reachable(app, pilot, "Brains")
            await pilot.press("e")
            await self.see(app, pilot, "Virtual environment")
            await self.all_keys_reachable(app, pilot, "Environment")
            await pilot.press("escape")
            await self.see(app, pilot, "Waiting for you")
            await pilot.press("p")
            await self.see(app, pilot, "waits for your approval")
            await self.all_keys_reachable(app, pilot, "Proposals")
            await pilot.press("escape")
            await self.see(app, pilot, "Waiting for you")
            await pilot.press("enter")
            await self.see(app, pilot, "Latest items")
            for key, tab, text in (("1", "Overview", "Latest items"), ("2", "Archivist", "Model from"), ("3", "MCP", "Address for an agent"),
                                   ("4", "Access", "Scout"), ("5", "Journal", "authors:"), ("6", "Library", "read only"),
                                   ("7", "Data", "Backups in")):
                await pilot.press(key)
                shown = await self.see(app, pilot, text)
                self.assertIn("Library  Data", shown.splitlines()[1], "the seven tabs fit in 80 columns")
                await self.all_keys_reachable(app, pilot, tab)
            # the Library's deeper levels too
            await pilot.press("6")
            await self.see(app, pilot, "read only")
            await pilot.press("i")
            await self.see(app, pilot, "Library › Inbox")
            await self.all_keys_reachable(app, pilot, "Library, items")
            await pilot.press("enter")
            await self.see(app, pilot, "its text")
            await self.all_keys_reachable(app, pilot, "Library, one item")
        self.assertTrue(filled["ids"])
        self.no_owner_token_was_shown()

    async def test_the_theme_is_remembered_from_one_opening_to_the_next(self):
        m = self.manager
        first = self.panel()
        async with first.run_test(size=SIZE) as pilot:
            await self.see(first, pilot, "No project yet")
            self.assertEqual(first.theme, "textual-dark")
            self.assertFalse(self.home.exists(), "opening the panel wrote nothing")
            await pilot.press("ctrl+t")
            await pilot.pause(0.2)
            self.assertEqual(first.theme, "textual-light")
        kept = self.home / "manager" / "panel.json"
        self.assertEqual(json.loads(kept.read_text()), {"theme": "textual-light"})
        self.assertEqual(os.stat(kept).st_mode & 0o777, 0o600)
        again = Panel(Manager(self.home, m.environ), refresh_s=0.3)
        async with again.run_test(size=SIZE) as pilot:
            await self.see(again, pilot, "No project yet")
            self.assertEqual(again.theme, "textual-light", "the theme chosen the last time")
            await pilot.press("ctrl+t")
            await pilot.pause(0.2)
        third = Panel(Manager(self.home, m.environ), refresh_s=0.3)
        async with third.run_test(size=SIZE) as pilot:
            await self.see(third, pilot, "No project yet")
            self.assertEqual(third.theme, "textual-dark")
        forced = Panel(Manager(self.home, m.environ), refresh_s=0.3, light=True)  # the pictures ask for a theme
        async with forced.run_test(size=SIZE) as pilot:
            await self.see(forced, pilot, "No project yet")
            self.assertEqual(forced.theme, "textual-light")


if __name__ == "__main__":
    unittest.main()
