"""The control panel, driven by the interface library's own test pilot (real key presses on the real application),
against really started engines with the fake model.

The long test walks the whole path a person takes: open, create a project, create a user (its token appears once
and a real MCP call with it succeeds), see a proposal arrive without restarting anything, approve it and read the
receipt, reject another, revoke the user (the same call is refused), stop the Brain. Every screen it saw is kept
and searched at the end for the engines' owner tokens.
"""
import json
import os
import re
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path

import psutil

from archivist.manager.core import Manager
from archivist.manager.panel.app import (BrainScreen, BrainsScreen, Confirm, EnvironmentScreen, NewUser, Panel,
                                         ProposalsScreen, TokenOnce, screen_text)
from archivist.manager.registry import port_is_free
from tests.python.engine_process import Engine
from tests.python.manager_support import mcp, propose, stop_all, test_environ, tool

SIZE = (100, 30)


def squeezed(text: str) -> str:
    """A screen without its spaces and line ends: a token wrapped over two lines is still found."""
    return re.sub(r"\s+", "", text)


def flat(text: str) -> str:
    """A screen as one line with single spaces: a sentence wrapped by the terminal reads whole."""
    return " ".join(re.sub(r"[│▌▐▎▊]", " ", text).split())


class PanelCase(unittest.IsolatedAsyncioTestCase):
    EXTRA_ENV: dict[str, str] = {}

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="archivist-panel-")
        self.home = Path(self._tmp.name) / "home"
        self.manager = Manager(self.home, test_environ(self.home, **self.EXTRA_ENV))
        self.screens: list[str] = []
        self.owner_tokens: set[str] = set()

    async def asyncSetUp(self) -> None:
        import asyncio
        asyncio.get_running_loop().set_debug(False)  # unittest turns it on: it slows the panel several times over

    def tearDown(self) -> None:
        try:
            stop_all(self.manager)
        finally:
            self._tmp.cleanup()

    def panel(self) -> Panel:
        return Panel(self.manager, refresh_s=0.3)

    def look(self, app: Panel) -> str:
        text = screen_text(app)
        self.screens.append(text)
        for p in self.manager.projects():
            token = self.manager.registry.read_token(p.slug)
            if token:
                self.owner_tokens.add(token)
        return text

    async def see(self, app: Panel, pilot, *texts: str, timeout: float = 25.0) -> str:
        """Waits until every text is on the screen; returns the screen."""
        deadline = time.monotonic() + timeout
        shown = ""
        while time.monotonic() < deadline:
            await pilot.pause(0.05)
            shown = self.look(app)
            one_line = flat(shown)  # a sentence the terminal wrapped still counts
            if all(t in shown or t in one_line for t in texts) and self.footer(shown).strip():  # the keys are drawn too
                return shown
        self.fail(f"{texts} not on the screen after {timeout:.0f} s:\n{shown}")

    async def gone(self, app: Panel, pilot, text: str, timeout: float = 25.0) -> str:
        deadline = time.monotonic() + timeout
        shown = ""
        while time.monotonic() < deadline:
            await pilot.pause(0.05)
            shown = self.look(app)
            if text not in shown:
                return shown
        self.fail(f"{text!r} still on the screen after {timeout:.0f} s:\n{shown}")

    async def type(self, pilot, text: str) -> None:
        await pilot.press(*["space" if ch == " " else ch for ch in text])

    async def keys(self, app: Panel, pilot, *present: str, absent: tuple[str, ...] = (), timeout: float = 10.0) -> str:
        """Waits until the line of keys at the bottom offers every `present` key and none of the `absent` ones (the
        footer is redrawn a moment after the screen's state changes)."""
        deadline = time.monotonic() + timeout
        line = ""
        while time.monotonic() < deadline:
            await pilot.pause(0.05)
            line = self.footer(self.look(app))
            if all(k in line for k in present) and not any(k in line for k in absent):
                return line
        self.fail(f"the keys at the bottom are {line.strip()!r}: expected {present}, without {absent}")

    def footer(self, shown: str) -> str:
        return shown.rstrip("\n").splitlines()[-1]

    def no_owner_token_was_shown(self) -> None:
        self.assertTrue(self.owner_tokens, "the test read at least one owner token to look for")
        everything = "\n".join(self.screens)
        tight = squeezed(everything)
        for token in self.owner_tokens:
            self.assertEqual(len(token), 64)
            self.assertNotIn(token, everything)
            self.assertNotIn(token, tight)
            self.assertNotIn(token[:24], tight, "not even the start of it")


class WholePathTests(PanelCase):
    async def test_open_create_a_project_a_user_approve_reject_revoke_stop(self):
        m = self.manager
        app = self.panel()
        async with app.run_test(size=SIZE, notifications=True) as pilot:
            # ---- an empty panel offers to create a project, and says where things are
            shown = await self.see(app, pilot, "No project yet", "Press n to create your first one")
            self.assertIsInstance(app.screen, BrainsScreen)
            self.assertIn("local only · 127.0.0.1", shown.splitlines()[0])
            await self.keys(app, pilot, "n New project")
            await self.keys(app, pilot, "q Quit")
            await self.keys(app, pilot, absent=("Stop",))
            self.assertFalse(self.home.exists(), "looking at an empty panel creates nothing")

            await pilot.press("e")
            shown = await self.see(app, pilot, "Virtual environment", "Model key", "List of projects")
            self.assertIsInstance(app.screen, EnvironmentScreen)
            env = m.environment(with_size=False)
            self.assertIn(env["python"], shown)
            self.assertIn("Archivist", shown)
            self.assertIn(str(self.home)[:40], shown)
            self.assertIn("not needed: the stand-in model is on", shown)
            await self.keys(app, pilot, "esc Back")
            await pilot.press("escape")
            await self.see(app, pilot, "No project yet")

            # ---- Escape leaves the dialog and creates nothing
            await pilot.press("n")
            await self.see(app, pilot, "New project", "Its name:")
            await self.type(pilot, "Nope")
            await pilot.press("escape")
            await self.see(app, pilot, "No project yet")
            self.assertEqual(m.projects(), [])

            # ---- create a project: a name, nothing else
            await pilot.press("n")
            await self.see(app, pilot, "Its name:")
            await self.type(pilot, "Work notes")
            await pilot.press("enter")
            shown = await self.see(app, pilot, "Work notes", "● running", "1 of 1 Brain up", "nothing waits")
            project = m.project("work-notes")
            self.assertEqual(Path(project.folder), self.home / "brains" / "work-notes")
            self.assertIn(f"127.0.0.1:{project.port}", shown)
            self.assertIn(str(project.port), shown.split("Ports")[1][:200])
            self.assertIn("can file", shown)
            for key in ("⏎ Open", "x Stop", "r Remove from list", "e Environment"):
                await self.keys(app, pilot, key)
            await self.keys(app, pilot, absent=("p Proposals",))

            # ---- inside the Brain: the tabs, each with its keys at the bottom; a new Brain says what to do next
            await pilot.press("enter")
            shown = await self.see(app, pilot, "Overview", "Archivist", "MCP", "Access", "Journal", "Library", "Data", "0 items",
                                   "Work notes is a new Brain: it holds nothing yet.")
            self.assertNotIn("Latest items", shown, "no empty table on a Brain that holds nothing (Loop 004)")
            self.assertIsInstance(app.screen, BrainScreen)
            await self.keys(app, pilot, "esc Back")
            await self.keys(app, pilot, "1-7 Tabs")
            await pilot.press("3")
            shown = await self.see(app, pilot, "Address for an agent", f"http://127.0.0.1:{project.port}/mcp",
                                   "keeps the last fifty calls in memory only")
            await pilot.press("2")
            shown = await self.see(app, pilot, "Model", "stand-in model", "estimated cost $0.0000", "not an invoice")
            await pilot.press("5")
            await self.see(app, pilot, "authors:")

            # ---- a user: its name, its level, and the token once
            await pilot.press("4")
            shown = await self.see(app, pilot, "0 users", "No user yet: press n")
            await self.keys(app, pilot, "n New user")
            await self.keys(app, pilot, absent=("v Revoke",))
            await pilot.press("n")
            await self.see(app, pilot, "New user", "What it may do")
            self.assertIsInstance(app.screen, NewUser)
            await self.type(pilot, "Test agent")
            await pilot.press("enter")   # the name; the focus goes to the levels
            await pilot.press("enter")   # the level offered first: proposes items
            await pilot.press("enter")   # what happens to its proposals, offered first: they wait (Loop 004)
            shown = await self.see(app, pilot, "User « Test agent » created", "shown once", "mcpServers")
            self.assertIsInstance(app.screen, TokenOnce)
            token = app.screen.user["token"]
            self.assertTrue(token.startswith("sbmcp_"))
            self.assertIn(token, squeezed(shown), "the token is on the screen, in the block to copy")
            self.assertIn(f'"Authorization": "Bearer {token}"', shown, "on one line at 100 columns: it can be selected whole")
            self.assertIn(f'"url":"http://127.0.0.1:{project.port}/mcp"', squeezed(shown))
            self.assertIn("claudemcpadd--transporthttparchivist-work-notes", squeezed(shown), "the line for Claude Code")
            self.assertIn("codexmcpaddarchivist-work-notes--url", squeezed(shown), "the lines for Codex")
            await self.keys(app, pilot, "Done, I copied it")
            block = json.loads(app.screen.user["configuration"])
            self.assertEqual(block["mcpServers"]["archivist-work-notes"]["headers"], {"Authorization": f"Bearer {token}"})
            # a real MCP call with the token shown: it works
            status, listed = mcp(project.mcp_url, token, "tools/list")
            self.assertEqual(status, 200)
            self.assertIn("propose_item", [t["name"] for t in listed["result"]["tools"]])
            # Escape asks before losing what cannot be shown again; n keeps the window
            await pilot.press("escape")
            await self.see(app, pilot, "Close this window? The token cannot be shown again.")
            await pilot.press("n")
            await self.see(app, pilot, "User « Test agent » created")
            await pilot.press("enter")
            shown = await self.see(app, pilot, "1 user", "Test agent", "reads, proposes items")
            self.assertNotIn("sbmcp_", shown, "once closed, the token is nowhere")
            for key in ("n New user", "t Trusted", "l Level", "v Revoke"):
                await self.keys(app, pilot, key)
            written = [str(p) for p in self.home.rglob("*") if p.is_file() and "manager" in p.parts
                       and token.encode() in p.read_bytes()]
            self.assertEqual(written, [], "the manager wrote the user's token nowhere")

            # ---- a proposal arrives while the panel is open: it shows by itself
            first = propose(project.mcp_url, token, "Quarterly review notes", reason="asked for in the standup")
            second = propose(project.mcp_url, token, "A draft nobody asked for", reason="just in case")
            self.assertEqual((first["status"], second["status"]), ("pending", "pending"))
            shown = await self.see(app, pilot, "p Proposals")
            await pilot.press("escape")
            shown = await self.see(app, pilot, "2 proposals wait", "p to see them")
            await self.keys(app, pilot, "p Proposals")
            await pilot.press("p")
            shown = await self.see(app, pilot, "2 proposals wait for your approval", "Quarterly review notes",
                                   "A draft nobody asked for", "Test agent")
            self.assertIsInstance(app.screen, ProposalsScreen)
            for key in ("esc Back", "a Approve", "r Reject"):
                await self.keys(app, pilot, key)
            self.assertIn("Why:", shown)

            # ---- approve with one key: the receipt is shown, the item exists
            table = app.screen.query_one("#waiting")
            rows = [r.value for r in table.rows]
            table.move_cursor(row=rows.index(first["proposal"]))
            await self.see(app, pilot, "asked for in the standup")
            await pilot.press("a")
            shown = await self.see(app, pilot, "applied:", "Receipt:", "1 proposal waits")
            self.assertNotIn("Quarterly review notes", shown.split("Why")[1].split("applied:")[0],
                             "the approved one left the waiting list")
            shown = await self.see(app, pilot, "classé dans")  # the archivist filed it: the receipt says where
            self.assertEqual(m.client(project).overview()["items"], 1)

            # ---- reject asks once, in one line; n changes nothing; y rejects, and no item is made
            await pilot.press("r")
            shown = await self.see(app, pilot, "Reject this proposal from Test agent? Nothing is created", "y yes · n no")
            self.assertEqual(len([ln for ln in shown.splitlines() if "Reject this proposal" in ln and "y yes · n no" in ln]), 1,
                             "the question and its two answers are on one line of the terminal")
            self.assertIsInstance(app.screen, Confirm)
            await self.keys(app, pilot, "y Yes, do it", "n No", "esc Cancel")
            await pilot.press("n")
            await self.see(app, pilot, "1 proposal waits")
            self.assertEqual(len(m.proposals("work-notes")), 1)
            await pilot.press("r")
            await self.see(app, pilot, "Nothing is created")
            await pilot.press("y")
            shown = await self.see(app, pilot, "rejected:", "rejected by the user", "Nothing waits.")
            await self.keys(app, pilot, absent=("a Approve",))
            over = m.client(project).overview()
            self.assertEqual((over["items"], [i["title"] for i in over["recent"]]), (1, ["Quarterly review notes"]))

            # ---- back with Escape, screen by screen; the Brain shows what was filed
            await pilot.press("escape")
            shown = await self.see(app, pilot, "nothing waits", "1 of 1 Brain up")
            self.assertIsInstance(app.screen, BrainsScreen)
            await self.keys(app, pilot, absent=("p Proposals",))
            await pilot.press("enter")
            shown = await self.see(app, pilot, "1 items", "Quarterly review notes")
            self.assertIsInstance(app.screen, BrainScreen)
            await pilot.press("2")
            await self.see(app, pilot, "Latest filings", "rejected by the user", "1 model call")
            await pilot.press("3")
            await self.see(app, pilot, "propose_item", "Test agent", "Kept")
            await pilot.press("5")
            await self.see(app, pilot, "mcp:Test agent")

            # ---- revoke asks once; Escape cancels; y revokes, and the same call is refused at once
            await pilot.press("4")
            await self.see(app, pilot, "Test agent", "v Revoke")
            await pilot.press("v")
            shown = await self.see(app, pilot, "Revoke Test agent? Its token is refused at once, for good.")
            self.assertTrue(any("Revoke Test agent?" in ln and "y yes · n no" in ln for ln in shown.splitlines()), "one line")
            await pilot.press("escape")
            await self.see(app, pilot, "1 user")
            self.assertEqual(mcp(project.mcp_url, token, "tools/list")[0], 200, "Escape revoked nothing")
            await pilot.press("v")
            await self.see(app, pilot, "Revoke Test agent?")
            await pilot.press("y")
            await self.see(app, pilot, "0 users")
            self.assertEqual(mcp(project.mcp_url, token, "tools/list")[0], 401)

            # ---- stop asks once and says what will happen; then the process is gone and the port free
            pid = project.pid
            await pilot.press("x")
            shown = await self.see(app, pilot, "Stop Work notes? Agents lose access until you start it again; its data stays.")
            self.assertTrue(any("Stop Work notes?" in ln and "y yes · n no" in ln for ln in shown.splitlines()), "one line")
            await pilot.press("escape")
            await pilot.pause(0.5)
            self.assertTrue(psutil.pid_exists(pid), "Escape stopped nothing")
            await pilot.press("x")
            await self.see(app, pilot, "Stop Work notes?")
            await pilot.press("y")
            shown = await self.see(app, pilot, "○ stopped", "Stopped: agents cannot reach this Brain. Press s to start it.")
            await self.keys(app, pilot, "s Start")
            self.assertFalse(psutil.pid_exists(pid) and psutil.Process(pid).status() != psutil.STATUS_ZOMBIE)
            self.assertTrue(port_is_free(project.port))
            await pilot.press("escape")
            shown = await self.see(app, pilot, "0 of 1 Brain up", "○ stopped", "none listening")
            await self.keys(app, pilot, "s Start")

            # ---- start again: the same port, the same data
            await pilot.press("s")
            shown = await self.see(app, pilot, "● running", "1 of 1 Brain up")
            again = m.project("work-notes")
            self.assertEqual(again.port, project.port)
            self.assertNotEqual(again.pid, pid)
            self.assertEqual(m.client(again).overview()["items"], 1)
            # ---- remove is refused while it runs, and says the data is kept
            await pilot.press("r")
            await self.see(app, pilot, "Take Work notes off this list? Its data folder is kept, untouched.")
            await pilot.press("y")
            await self.see(app, pilot, "running: stop it first")
            self.assertEqual([p.slug for p in m.projects()], ["work-notes"])
            svg = app.export_screenshot()
            self.screens.append(svg)
        self.no_owner_token_was_shown()

    async def test_engines_outlive_the_panel_and_are_found_again(self):
        m = self.manager
        app = self.panel()
        async with app.run_test(size=SIZE) as pilot:
            await self.see(app, pilot, "No project yet")
            for name in ("First", "Second"):
                await pilot.press("n")
                await self.see(app, pilot, "Its name:")
                await self.type(pilot, name)
                await pilot.press("enter")
                await self.see(app, pilot, name, "● running")
            shown = await self.see(app, pilot, "2 of 2 Brains up")
            for _ in range(200):  # both listening, not only started
                if shown.count("● running") == 2:
                    break
                await pilot.pause(0.1)
                shown = self.look(app)
            self.assertEqual(shown.count("● running"), 2, shown)
            await pilot.press("q")
        first, second = m.project("first"), m.project("second")
        self.assertNotEqual(first.port, second.port)
        self.assertIn(f"{first.port}, {second.port}", shown)
        for p in (first, second):  # the panel is closed: both engines still answer
            with urllib.request.urlopen(p.url + "/health", timeout=5) as resp:
                self.assertEqual(json.loads(resp.read())["instance_id"], p.instance_id)
        again = Panel(Manager(self.home, test_environ(self.home)), refresh_s=0.3)
        async with again.run_test(size=SIZE) as pilot:
            shown = await self.see(again, pilot, "2 of 2 Brains up", f"127.0.0.1:{first.port}", f"127.0.0.1:{second.port}")
            self.assertEqual(shown.count("● running"), 2)
            self.assertEqual((m.project("first").pid, m.project("second").pid), (first.pid, second.pid))
            # 80 x 24, the smallest terminal the command accepts: the keys are still at the bottom
        small = self.panel()
        async with small.run_test(size=(80, 24)) as pilot:
            shown = await self.see(small, pilot, "First", "Second", "● running")
            await self.keys(small, pilot, "n New project")
            self.assertEqual(len(shown.rstrip("\n").splitlines()), 24)
        self.no_owner_token_was_shown()

    async def test_the_light_theme_is_one_key_away_and_uses_no_fixed_colour(self):
        from archivist.manager.panel import app as panel_module
        self.assertNotRegex(panel_module.CSS, r"#[0-9a-fA-F]{3,8}\b", "the stylesheet names theme variables only")
        self.assertNotRegex(panel_module.CSS, r"\b(red|green|blue|yellow|white|black|orange)\b")
        app = self.panel()
        async with app.run_test(size=SIZE) as pilot:
            await self.see(app, pilot, "No project yet")
            dark = app.export_screenshot()
            self.assertEqual(app.theme, "textual-dark")
            await pilot.press("ctrl+t")
            await pilot.pause(0.2)
            self.assertEqual(app.theme, "textual-light")
            light = app.export_screenshot()
            self.assertIn("No", light)
            self.assertNotEqual(re.findall(r"fill: (#\w+)", dark)[:3], re.findall(r"fill: (#\w+)", light)[:3])
            await self.keys(app, pilot, "^t Theme")


class BusyTests(PanelCase):
    """While the engine files a trusted user's proposal it answers nobody: the panel says busy, and keeps answering."""

    EXTRA_ENV = {"ARCHIVIST_FAKE_DELAY_MS": "12000"}

    async def test_a_brain_that_files_is_busy_not_stopped_and_the_panel_answers_keys(self):
        m = self.manager
        p = m.create("Slow")
        user = m.add_user("slow", "Trusted", "propose_items", trusted=True)
        app = self.panel()
        got: dict = {}
        async with app.run_test(size=SIZE) as pilot:
            await self.see(app, pilot, "Slow", "● running", "1 of 1 Brain up")
            sender = threading.Thread(target=lambda: got.update(propose(p.mcp_url, user["token"], "Filed slowly", timeout=60)))
            sender.start()
            try:
                shown = await self.see(app, pilot, "◐ busy", "1 up · 1 busy", timeout=6.0)
                self.assertNotIn("○ stopped", shown)
                self.assertIn(f"127.0.0.1:{p.port}", shown)
                self.assertIn("not answering in time", shown)
                await self.keys(app, pilot, "x Stop")
                await self.keys(app, pilot, absent=("s Start",))
                # the panel answers keys at once while the engine does not answer at all
                asked = time.monotonic()
                await pilot.press("e")
                await self.see(app, pilot, "Virtual environment", timeout=2.0)
                await pilot.press("escape")
                await self.see(app, pilot, "Waiting for you", timeout=2.0)
                await pilot.press("enter")
                shown = await self.see(app, pilot, "Busy: this Brain is alive but does not answer in time", timeout=3.0)
                self.assertLess(time.monotonic() - asked, 6.0)
                self.assertIn("It is not stopped", flat(shown))
                self.assertIn("◐ busy", shown.splitlines()[0])
                self.assertTrue(sender.is_alive(), "all of this happened while the engine was still filing")
                self.assertTrue(all("○ stopped" not in s for s in self.screens))
            finally:
                sender.join(60)
            self.assertEqual(got.get("status"), "applied", got)
            await self.see(app, pilot, "● running", "1 items", "Filed slowly")


class AdoptionTests(PanelCase):
    async def test_an_existing_brain_is_offered_and_adopted_where_it_is(self):
        old = Engine(self.home).start()  # a single Brain from before the manager, in the home itself
        try:
            writer = old.new_client("writer", "propose_items", direct=True)
            old.tool(writer["token"], "propose_item", title="From before", content="An old item.", reason="a test")
        finally:
            old.stop()
        database = self.home / "data" / "second_brain.sqlite3"
        before = (database.stat().st_size, database.stat().st_mtime_ns)
        app = self.panel()
        async with app.run_test(size=SIZE) as pilot:
            await self.see(app, pilot, "No project yet", "An existing Brain was found in", "Press a to adopt it")
            await self.keys(app, pilot, "a Adopt")
            self.assertEqual((database.stat().st_size, database.stat().st_mtime_ns), before)
            await pilot.press("a")
            await self.see(app, pilot, "Adopt the existing Brain", "nothing is moved, copied or opened")
            await pilot.press("enter")
            await self.see(app, pilot, "My Brain", "○ stopped", "adopted where it was")
            await self.keys(app, pilot, absent=("a Adopt",))
            self.assertEqual((database.stat().st_size, database.stat().st_mtime_ns), before, "adopting touched nothing")
            self.assertEqual(self.manager.project("my-brain").folder, str(self.home))
            await pilot.press("s")
            await self.see(app, pilot, "● running")
            await pilot.press("enter")
            await self.see(app, pilot, "1 items", "From before")
        self.assertTrue(database.is_file())
        self.assertEqual(tool(self.manager.project("my-brain").mcp_url, writer["token"], "recent")["items"][0]["title"],
                         "From before", "the old user's token still works: it is the same Brain")
        self.no_owner_token_was_shown()


class FailureOnScreenTests(PanelCase):
    async def test_a_start_that_fails_shows_its_reason(self):
        m = self.manager
        p = m.create("Fragile", start=False)
        (Path(p.folder) / "data").write_text("a file where the engine wants a folder")
        app = Panel(m, refresh_s=0.3)
        async with app.run_test(size=SIZE, notifications=True) as pilot:
            await self.see(app, pilot, "Fragile", "○ stopped", "Press s to start it.")
            await pilot.press("s")
            shown = await self.see(app, pilot, "✕ failed", "Failed: the engine stopped while starting", "cannot open the data folder")
            self.assertIn("0 up · 1 failed", shown)
            await self.keys(app, pilot, "s Start")
            self.assertTrue(os.path.exists(p.folder))


if __name__ == "__main__":
    unittest.main()
