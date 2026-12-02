"""Capture from the panel (Loop 005), driven by real key presses on really started engines with the stand-in
model: the key « a » on Overview and Library, the dialog (a note, a file, a folder, a web address), the result that
says where the archivist filed the item, Enter that opens it in the Library, the Journal that names the owner.

The web addresses are pages of a server on this computer; the engines accept that one local address and refuse
every other (tools/engine_local_pages.py). Every screen seen is kept and searched for the owner tokens.
"""
import os
import re
import time
import unittest
from pathlib import Path
from unittest import mock

from textual import events
from textual.widgets import Input, TextArea

from archivist.manager import engines
from archivist.manager.core import Manager
from archivist.manager.panel.app import BrainScreen, CaptureAsk, CaptureRun, Keys
from tests.python.manager_support import stub_environ, test_environ, wait_until
from tests.python.test_manager_capture import JAPANESE, MARK, write
from tests.python.test_panel import SIZE, PanelCase, flat
from tools import local_pages, stub_provider
from tools.stub_provider import GOOD_KEY

SMALL = (80, 24)


def inside(shown: str) -> str:
    """The text inside the window drawn over the screen (its widest box), as one line: a sentence the window
    wrapped reads whole, without what the screen underneath shows on the same lines."""
    lines = shown.splitlines()
    best: tuple[int, int, int] | None = None
    for n, line in enumerate(lines):
        top_edge = re.search(r"╭─{50,}╮", line)  # the window's top edge: no card of the screen is that wide
        if top_edge:
            best = (n, top_edge.start(), top_edge.end() - 1)
            break
    if best is None:
        return ""
    top, left, right = best
    kept = []
    for line in lines[top + 1:]:
        if len(line) > left and line[left] == "╰":
            break
        kept.append(line[left + 1:right])
    return " ".join(" ".join(kept).split())


class WindowCase(PanelCase):
    async def see(self, app, pilot, *texts: str, timeout: float = 25.0) -> str:
        """As PanelCase.see, and a sentence wrapped inside a window counts too."""
        deadline = time.monotonic() + timeout
        shown = ""
        while time.monotonic() < deadline:
            await pilot.pause(0.05)
            shown = self.look(app)
            one_line, window = flat(shown), inside(shown)
            if all(t in shown or t in one_line or t in window for t in texts) and self.footer(shown).strip():
                return shown
        self.fail(f"{texts} not on the screen after {timeout:.0f} s:\n{shown}")


class CaptureCase(WindowCase):
    def setUp(self) -> None:
        super().setUp()
        self.pages = local_pages.PageServer().start()
        self.addCleanup(self.pages.stop)
        patch = mock.patch.object(engines, "ENGINE_MODULE", local_pages.ENGINE_MODULE)
        patch.start()
        self.addCleanup(patch.stop)
        self.manager = Manager(self.home, test_environ(self.home, **{local_pages.URL_VARIABLE: self.pages.url, **self.EXTRA_ENV}))
        self.files = Path(self._tmp.name) / "files"

    def items(self, slug: str = "notebook") -> int:
        return self.manager.client(self.manager.project(slug)).overview()["items"]

    async def open_brain(self, app, pilot, name: str = "Notebook") -> None:
        await self.see(app, pilot, name, "● running")
        await pilot.press("enter")
        await self.see(app, pilot, "Overview", "Library")
        self.assertIsInstance(app.screen, BrainScreen)

    async def ask(self, app, pilot, kind: str) -> None:
        """Presses the capture key and chooses one kind in the dialog."""
        await pilot.press("a")
        await self.see(app, pilot, "Give something to", "What is it?")
        self.assertIsInstance(app.screen, CaptureAsk)
        await pilot.press(*["down"] * ["note", "file", "folder", "url"].index(kind), "enter")
        await pilot.pause(0.1)

    async def give(self, app, pilot, kind: str, value: str) -> None:
        """A file, a folder or an address: the choice, the field typed key by key, Enter."""
        await self.ask(app, pilot, kind)
        await self.type(pilot, value)
        await pilot.press("enter")
        await pilot.pause(0.1)
        self.assertIsInstance(app.screen, CaptureRun)

    def fits(self, shown: str, size: tuple[int, int]) -> None:
        lines = shown.rstrip("\n").splitlines()
        self.assertEqual(len(lines), size[1])
        self.assertTrue(all(len(line) <= size[0] for line in lines))


class CapturePanelTests(CaptureCase):
    async def test_a_note_typed_in_the_dialog_is_filed_and_enter_opens_it_in_the_library(self):
        m = self.manager
        m.create("Notebook")
        app = self.panel()
        async with app.run_test(size=SIZE, notifications=True) as pilot:
            await self.open_brain(app, pilot)
            # ---- a new Brain says the owner can give it something, and with which key
            await self.see(app, pilot, "Notebook is a new Brain", "Or give it something yourself · press a: a note, a file, a folder, a web address")
            await self.keys(app, pilot, "a Capture")
            await pilot.press("a")
            shown = await self.see(app, pilot, "Give something to Notebook", "What is it? The archivist files it at once: your own capture needs no approval.",
                                   "note    a note typed here", "file    a file of this computer, by its path",
                                   "folder  a folder: every file it holds that the engine can read",
                                   "url     a web address: the engine fetches the page", "↑ ↓ choose · Enter confirm · Esc close")
            await pilot.press("enter")
            await self.see(app, pilot, "A note: its title (it may stay empty: the first line is used), Enter, then its text.",
                           "Enter next field · Ctrl+S give it to the archivist · Esc back")
            await self.keys(app, pilot, "^s Give the note to the archivist")
            # ---- nothing typed: said in the dialog, nothing sent
            await pilot.press("ctrl+s")
            await self.see(app, pilot, "A note needs some text: type it in the large field, then Ctrl+S.")
            self.assertIsInstance(app.screen, CaptureAsk)
            # ---- the title, Enter, the text: typed, with a line end, then pasted (not Latin, and what a terminal adds)
            app.screen.set_focus(app.screen.query_one("#capture-title"))
            await self.type(pilot, "Garden compost")
            await pilot.press("enter")
            await pilot.pause(0.1)
            area = app.screen.query_one(TextArea)
            self.assertIs(app.screen.focused, area)
            await self.type(pilot, "Compost needs air.")
            await pilot.press("enter")
            await self.type(pilot, "Turn it.")
            typed = await self.see(app, pilot, "Garden compost", "Compost needs air.", "Turn it.")
            self.assertNotIn("A note needs some text", typed, "what was said is gone once something is typed")
            # a paste, as the terminal hands it to the application: line ends of its own, a colour sequence, a bell
            app.post_message(events.Paste(f"\r\n{JAPANESE}\r\n\x1b[1m{MARK}\x1b[0m\x07 pasted"))
            await pilot.pause(0.3)
            self.assertEqual(area.text.count(MARK), 1)
            self.assertIn(JAPANESE[:6], await self.see(app, pilot, "Garden compost", MARK))
            await pilot.press("ctrl+s")
            # ---- the result: where it went, in the archivist's words, and who the journal names
            shown = await self.see(app, pilot, "Capture · Notebook", "A note: Garden compost", "Filed in Resources › Garden (a new place)",
                                   "« Garden compost »", "Themes", "garden", "The archivist says", "created by you (owner) · filed by the archivist",
                                   "Enter open it in the Library · Esc close")
            self.assertIsInstance(app.screen, CaptureRun)
            self.assertNotIn(MARK, shown, "the result does not repeat the text")
            await self.keys(app, pilot, "? Keys", "⏎ Open it in the Library", "esc Close")
            await pilot.press("question_mark")
            listed = flat(await self.see(app, pilot, "Keys · Capture · Notebook"))
            self.assertIsInstance(app.screen, Keys)
            self.assertRegex(listed, r"⏎\s+Open it in the Library")
            self.assertRegex(listed, r"esc\s+Close")
            await pilot.press("escape")
            await pilot.pause(0.2)
            # ---- Enter: the item, in the Library, with its text as it was typed and pasted
            await pilot.press("enter")
            shown = await self.see(app, pilot, "Library › Resources › Garden › Garden compost", "Captured by", "you, the owner",
                                   "Compost needs air.", "Turn it.", MARK + " pasted")
            self.assertIsInstance(app.screen, BrainScreen)
            self.assertNotIn("Proposed by", shown)
            item = app.screen.lib["item"]
            text = m.item("notebook", item)["text"]
            self.assertTrue(text.startswith(f"Compost needs air.\nTurn it.\n{JAPANESE}\n{MARK} pasted"), text[:200])
            self.assertNotIn("\x1b", text)
            # ---- Escape goes back to the places, where its place now is; the capture key is there too
            await pilot.press("escape")
            await self.see(app, pilot, "1 item in 2 places and the Inbox", "Garden")
            await self.keys(app, pilot, "a Capture")
            # ---- the Journal names the owner, then the archivist
            await pilot.press("5")
            shown = await self.see(app, pilot, "authors: assistant, owner", "« owner » is you (what you captured)", "created", "filed")
            rows = [line for line in shown.splitlines() if "Garden compost" in line]
            self.assertEqual([("owner" in r, "created" in r) for r in rows if "owner" in r], [(True, True)])
            self.assertEqual(len([r for r in rows if "assistant" in r and "filed" in r]), 1)
            # ---- the capture key is on Overview and Library only
            await self.keys(app, pilot, absent=("Capture",))
            await pilot.press("a")
            await pilot.pause(0.3)
            self.assertIsInstance(app.screen, BrainScreen)
            await pilot.press("1")
            await self.see(app, pilot, "Latest items", "Garden compost")
            await self.keys(app, pilot, "a Capture")
        self.no_owner_token_was_shown()

    async def test_a_file_a_web_address_and_what_is_refused(self):
        m = self.manager
        m.create("Notebook")
        path = write(self.files / "sourdough.md", f"# Sourdough\n\nFive hundred grams of flour and ten of salt. {MARK}\n")
        app = self.panel()
        async with app.run_test(size=SIZE, notifications=True) as pilot:
            await self.open_brain(app, pilot)
            # ---- a path that does not exist: one line, nothing added, and Enter opens nothing
            await self.ask(app, pilot, "file")
            await self.see(app, pilot, "A file of this computer: its path, then Enter.", "The engine reads: .csv .docx", ".md", "15 MB at most.",
                           "Enter confirm · Esc back to the choice")
            await pilot.press("enter")
            await self.see(app, pilot, "A path is needed.")
            await self.type(pilot, str(self.files / "nowhere.md"))
            await pilot.press("enter")
            shown = await self.see(app, pilot, "Not taken.", "nowhere.md was not taken: no file at this path: check it.", "Nothing was added.", "Esc close")
            await self.keys(app, pilot, "esc Close", absent=("Open it",))
            await pilot.press("enter")
            await pilot.pause(0.2)
            self.assertIsInstance(app.screen, CaptureRun)
            await pilot.press("escape")
            await self.see(app, pilot, "is a new Brain")
            self.assertEqual(self.items(), 0)
            # ---- a type the engine does not read
            await self.give(app, pilot, "file", str(write(self.files / "drawing.xyz", "x" * 60)))
            await self.see(app, pilot, "Not taken.", "drawing.xyz was not taken: unsupported file type .xyz; supported:")
            await pilot.press("escape")
            # ---- the file: filed, and where its original is kept
            await self.give(app, pilot, "file", str(path))
            shown = await self.see(app, pilot, f"A file: {path}", "Filed in Resources › Articles (a new place)", "« sourdough »",
                                   "Original kept in", "created by you (owner) · filed by the archivist")
            # the original is looked for on the disk, not read back from the screen: its long path wraps there, and
            # one CI run read it in pieces
            kept = list((Path(m.project("notebook").folder) / "originals").glob("*/*.md"))
            self.assertEqual([k.read_bytes() for k in kept], [path.read_bytes()])
            self.assertIn("originals/", re.sub(r"\s+", "", shown.replace("│", "")))
            self.assertNotIn(MARK, shown)
            await pilot.press("enter")
            shown = await self.see(app, pilot, "Library › Resources › Articles › sourdough", "Captured by", f"file  {path}", "Original kept in")
            # ---- its own text is a summary; the words of the file itself are found by the search, which says where
            await pilot.press("escape")
            await self.see(app, pilot, "1 item in 2 places and the Inbox", "read only")
            await pilot.press("slash")
            await self.see(app, pilot, "Search this Brain")
            await self.type(pilot, "grams flour")
            await pilot.press("enter")
            await self.see(app, pilot, "Library › Search « grams flour »", "sourdough", "document", "Resources › Articles · # Sourdough")
            await pilot.press("escape")
            await self.see(app, pilot, "read only")
            # ---- from the Library: the same file again is said to be there already
            await self.keys(app, pilot, "a Capture")
            await self.give(app, pilot, "file", str(path))
            await self.see(app, pilot, "Already in this Brain: nothing was added.", "« sourdough »", "It is in", "Resources › Articles",
                           "the engine has read the same text before")
            self.assertEqual(self.items(), 1)
            await pilot.press("escape")
            # ---- a web address of the local server
            await self.ask(app, pilot, "url")
            await self.see(app, pilot, "A web address, then Enter. The engine fetches the page: the one call that leaves this computer.",
                           "Local and private addresses are refused.")
            await self.type(pilot, self.pages.url + "/pruning")
            await pilot.press("enter")
            await self.see(app, pilot, f"A web address: {self.pages.url}/pruning", "Filed in Resources › Articles",
                           f"« {local_pages.PRUNING_TITLE} »", "Original kept in")
            await pilot.press("enter")
            await self.see(app, pilot, f"Library › Resources › Articles › {local_pages.PRUNING_TITLE}", f"url  {self.pages.url}/pruning")
            # ---- addresses that give nothing
            for address, said in ((self.pages.url + "/gone", "the address did not answer (HTTP Error 404"),
                                  ("example.org/page", "A web address starts with http:// or https://"),
                                  (f"http://127.0.0.1:{m.project('notebook').port}/health", "the engine fetches public addresses only")):
                await self.give(app, pilot, "url", address)
                await self.see(app, pilot, "Not taken.", said, "Nothing was added.")
                await pilot.press("escape")
                await pilot.pause(0.2)
            self.assertEqual(self.items(), 2)
            # ---- Escape in a field goes back to the choice; Escape again closes and nothing is given
            await self.ask(app, pilot, "folder")
            await self.see(app, pilot, "A folder of this computer: its path, then Enter. It is counted first")
            await self.type(pilot, "/tmp")
            await pilot.press("escape")
            await self.see(app, pilot, "What is it?")
            self.assertIsInstance(app.screen, CaptureAsk)
            await pilot.press("escape")
            await pilot.pause(0.2)
            self.assertIsInstance(app.screen, BrainScreen)
        self.no_owner_token_was_shown()

    def make_folder(self, name: str = "committee") -> Path:
        root = self.files / name
        write(root / "01-bins.md", "# Compost bins\n\nThe bins move to the north fence before the frost.\n")
        write(root / "02-seeds.txt", "Seeds to order before the end of February: broad beans and chard.\n")
        write(root / "03-empty.txt", "hi")
        write(root / "minutes" / "04-march.md", "Minutes of March: the water butt is to be mended by the Hendersons.\n")
        write(root / "plan.xyz", MARK)
        return root

    async def test_a_folder_is_counted_first_taken_after_a_yes_and_names_what_it_refused(self):
        m = self.manager
        m.create("Notebook")
        root = self.make_folder()
        app = self.panel()
        async with app.run_test(size=SIZE, notifications=True) as pilot:
            await self.open_brain(app, pilot)
            await pilot.press("6")
            await self.see(app, pilot, "Library")
            # ---- the count, and no: nothing is taken
            await self.give(app, pilot, "folder", str(root))
            shown = await self.see(app, pilot, f"A folder: {root}", "4 files would be taken from", "1 would not.",
                                   "not taken: plan.xyz: a type the engine does not read (.xyz)",
                                   "Each file is two model calls with this Brain's model", "Take 4 files into Notebook?",
                                   "y yes, take them · n or Esc take nothing")
            await self.keys(app, pilot, "y Yes, take them", "n No")
            self.assertEqual(self.items(), 0, "counted, not taken")
            await pilot.press("n")
            await pilot.pause(0.3)
            self.assertIsInstance(app.screen, BrainScreen)
            self.assertEqual(self.items(), 0)
            # ---- yes: every file, one line each, then what was refused by name
            await self.give(app, pilot, "folder", str(root))
            await self.see(app, pilot, "Take 4 files into Notebook?")
            await pilot.press("y")
            shown = await self.see(app, pilot, "3 of 4 files taken (3 filed, 0 in the Inbox) · 2 refused.",
                                   "not taken: 03-empty.txt: no readable text in it", "not taken: plan.xyz: a type the engine does not read (.xyz)",
                                   "01-bins.md", "filed in Resources › Articles", "minutes/04-march.md",
                                   "Enter open its item in the Library · Esc close")
            self.assertEqual(self.items(), 3)
            self.assertNotIn(MARK, shown)
            # ---- Enter opens the item of the selected file
            await self.keys(app, pilot, "⏎ Open it in the Library")
            await pilot.press("down", "enter")
            await self.see(app, pilot, "Library › Resources › Articles › 02-seeds", "Captured by")
            # ---- the folder again: everything is already there
            await self.give(app, pilot, "folder", str(root))
            await self.see(app, pilot, "Take 4 files into Notebook?")
            await pilot.press("y")
            await self.see(app, pilot, "0 of 4 files taken (0 filed, 0 in the Inbox) · 3 already there · 2 refused.", "already there")
            await pilot.press("escape")
            # ---- a folder that is not there, and one with nothing to take
            await self.give(app, pilot, "folder", str(self.files / "nowhere"))
            await self.see(app, pilot, "Not taken.", "No folder at", "Nothing was added.")
            await pilot.press("escape")
            await self.give(app, pilot, "folder", str(write(self.files / "hollow" / "x.xyz", "x").parent))
            await self.see(app, pilot, "Nothing to take in", "Nothing was taken.")
            await self.keys(app, pilot, absent=("Yes, take them",))
            await pilot.press("escape")
            self.assertEqual(self.items(), 3)
        self.no_owner_token_was_shown()


class SlowBrainTests(CaptureCase):
    EXTRA_ENV = {"ARCHIVIST_FAKE_DELAY_MS": "1200"}  # every model call of the stand-in takes this long

    async def test_a_capture_under_way_says_busy_and_counts_the_seconds_and_a_folder_can_be_stopped(self):
        m = self.manager
        m.create("Notebook")
        root = self.files / "long"
        for n in range(5):
            write(root / f"note-{n}.txt", f"Note number {n} of a folder that takes its time, one model call after the other.\n")
        app = self.panel()
        async with app.run_test(size=SIZE, notifications=True) as pilot:
            await self.open_brain(app, pilot)
            # ---- one note: the window says what the Brain is doing and the seconds pass
            await self.ask(app, pilot, "note")
            await pilot.press("enter")
            await self.type(pilot, "Garden compost needs air.")
            await pilot.press("ctrl+s")
            await self.see(app, pilot, "The Brain receives the note, then the archivist files it… 0 s", "Busy, not frozen")
            await self.see(app, pilot, "the archivist files it… 1 s", "Esc close this window (the capture goes on in the Brain)")
            await self.see(app, pilot, "Filed in Resources › Garden")
            await pilot.press("escape")
            await pilot.pause(0.2)
            # ---- a folder: stopped after its first file; what was taken stays, nothing more is taken
            await self.give(app, pilot, "folder", str(root))
            await self.see(app, pilot, "Take 5 files into Notebook?")
            await pilot.press("y")
            await self.see(app, pilot, "Taking the folder, one file after the other…", "x stop after the file under way")
            await self.keys(app, pilot, "x Stop")
            await self.see(app, pilot, "1 of 5 · note-0.txt: filed in Resources › Articles", timeout=40)
            await pilot.press("x")
            # (the line « Stopping… » shows only until the file under way ends: on a slow machine it can be gone
            # before it is read, so the test waits for what the stop leaves, not for that line)
            shown = inside(await self.see(app, pilot, "stopped:", "not tried, what was taken stays.", timeout=40))
            taken = int(re.search(r"(\d) of 5 files taken", shown).group(1))
            self.assertIn(taken, (1, 2))
            self.assertIn(f"stopped: {5 - taken} files not tried", shown)
            await pilot.press("escape")
            await pilot.pause(0.5)
            self.assertEqual(self.items(), 1 + taken)
            await pilot.pause(3.0)
            self.assertEqual(self.items(), 1 + taken, "nothing more came after the stop")
        self.no_owner_token_was_shown()


class NarrowTests(CaptureCase):
    async def test_at_80_columns_the_dialog_and_the_result_are_whole_and_list_their_keys(self):
        m = self.manager
        m.create("Narrow")
        path = write(self.files / "a-rather-long-folder-name-for-notes" / "sourdough-with-a-long-name.md",
                     "# Sourdough\n\nFive hundred grams of flour, 375 g of water and ten of salt.\n")
        app = self.panel()
        async with app.run_test(size=SMALL, notifications=True) as pilot:
            await self.open_brain(app, pilot, "Narrow")
            await pilot.press("question_mark")
            listed = flat(await self.see(app, pilot, "Keys · Narrow"))
            self.assertRegex(listed, r"a\s+Capture")
            await pilot.press("escape")
            await pilot.pause(0.2)
            # ---- the choice
            await pilot.press("a")
            shown = await self.see(app, pilot, "Give something to Narrow", "What is it?", "note    a note typed here",
                                   "url     a web address: the engine fetches the page", "↑ ↓ choose · Enter confirm · Esc close")
            self.fits(shown, SMALL)
            await self.keys(app, pilot, "esc Back, or close")
            # ---- the note: its two fields, its hint and its keys, all on the screen at once
            await pilot.press("enter")
            shown = await self.see(app, pilot, "A note: its title", "title (optional)",
                                   "Enter next field · Ctrl+S give it to the archivist · Esc back")
            self.fits(shown, SMALL)
            await self.keys(app, pilot, "esc Back, or close", "^s Give the note to the archivist")
            await pilot.press("escape")
            # ---- the file: what the engine reads, on the screen
            await pilot.press("down", "enter")
            shown = await self.see(app, pilot, "A file of this computer", "The engine reads:", ".webp", "15 MB at most.",
                                   "Enter confirm · Esc back to the choice")
            self.fits(shown, SMALL)
            await self.type(pilot, str(path))
            await pilot.press("enter")
            # ---- the result: every line of it, the long paths wrapped, and its keys
            shown = await self.see(app, pilot, "Capture · Narrow", "Filed in Resources › Articles (a new place)", "« sourdough-with-a-long-name »",
                                   "Themes", "The archivist says", "Original kept in", "created by you (owner) · filed by the archivist",
                                   "Enter open it in the Library · Esc close")
            self.fits(shown, SMALL)
            self.assertIn("sourdough-with-a-long-name.md", re.sub(r"\s+", "", shown.replace("│", "")), "the path is whole, wrapped")
            await self.keys(app, pilot, "? Keys", "⏎ Open it in the Library")
            await pilot.press("question_mark")
            listed = flat(await self.see(app, pilot, "Keys · Capture · Narrow"))
            self.assertRegex(listed, r"⏎\s+Open it in the Library")
            self.assertRegex(listed, r"esc\s+Close")
            await pilot.press("escape")
            await pilot.pause(0.2)
            await pilot.press("enter")
            await self.see(app, pilot, "Library ›", "sourdough-with-a-long-name")
            # ---- a folder's question and its result at 80 columns
            await self.give(app, pilot, "folder", str(path.parent))
            shown = await self.see(app, pilot, "1 file would be taken from", "Take 1 file into Narrow?", "y yes, take them · n or Esc take nothing")
            self.fits(shown, SMALL)
            await pilot.press("y")
            shown = await self.see(app, pilot, "0 of 1 file taken", "1 already there", "already there", "Esc close")
            self.fits(shown, SMALL)
        self.no_owner_token_was_shown()


class WorkingFolderTests(CaptureCase):
    """The dialog says which folder the panel is in, and a path that is not whole is taken from there: the engine
    is another process, in another folder, and must be sent the whole path."""

    def setUp(self) -> None:
        super().setUp()
        here = os.getcwd()
        self.addCleanup(os.chdir, here)

    async def test_a_relative_path_is_taken_from_the_folder_the_panel_is_in(self):
        m = self.manager
        m.create("Notebook")
        desk = Path(os.path.realpath(self.files)) / "desk"
        text = "# Walks\n\nForty minutes before breakfast, whatever the weather.\n"
        write(desk / "walks.md", text)
        write(desk / "pile" / "one.md", "# One\n\nThe first sheet of the pile, about the north fence.\n")
        write(desk / "pile" / "two.txt", "The second sheet of the pile, about the water butt.\n")
        os.chdir(desk)
        app = self.panel()
        async with app.run_test(size=SIZE, notifications=True) as pilot:
            await self.open_brain(app, pilot)
            # ---- a file: the dialog says where a relative path starts
            await self.ask(app, pilot, "file")
            shown = await self.see(app, pilot, f"You are in: {desk}",
                                   "A path that is not whole is taken from there; ~ is your home folder.")
            self.assertIn("A file of this computer: its path, then Enter.", inside(shown))
            await self.type(pilot, "walks.md")
            await pilot.press("enter")
            await pilot.pause(0.1)
            self.assertIsInstance(app.screen, CaptureRun)
            self.assertEqual(app.screen.given["path"], str(desk / "walks.md"), "made whole before it leaves the dialog")
            shown = await self.see(app, pilot, "Filed in", "Original kept in")
            self.assertIn(f"A file: {desk / 'walks.md'}", inside(shown))
            item = app.screen.result["item"]
            self.assertEqual(Path(app.screen.result["original"]).read_text(encoding="utf-8"), text, "the right file reached the engine")
            self.assertEqual(m.item("notebook", item)["origin_address"], str(desk / "walks.md"))
            await pilot.press("escape")
            # ---- a folder: the same line, and the count is of the folder next to the panel
            await self.see(app, pilot, "Overview", "Library")
            await self.ask(app, pilot, "folder")
            await self.see(app, pilot, f"You are in: {desk}")
            await self.type(pilot, "pile")
            await pilot.press("enter")
            await self.see(app, pilot, f"2 files would be taken from {desk / 'pile'}", "Take 2 files into Notebook?")
            await pilot.press("n")
            # ---- a path that is whole is left as it is; a web address shows no folder
            await self.see(app, pilot, "Overview", "Library")
            await self.ask(app, pilot, "url")
            shown = await self.see(app, pilot, "A web address, then Enter.")
            self.assertNotIn("You are in", shown)
            await pilot.press("escape", "escape")
            await self.see(app, pilot, "Overview", "Library")
            await self.ask(app, pilot, "file")
            await self.type(pilot, str(desk / "pile" / "one.md"))
            await pilot.press("enter")
            await pilot.pause(0.1)
            self.assertEqual(app.screen.given["path"], str(desk / "pile" / "one.md"))
            await self.see(app, pilot, "Filed in")
        self.assertTrue(self.owner_tokens)
        for token in self.owner_tokens:
            self.assertNotIn(token, "".join(self.screens))

    async def test_at_80_columns_a_long_folder_is_shortened_in_the_middle_and_keeps_its_end(self):
        self.manager.create("Notebook")
        deep = Path(os.path.realpath(self.files)) / "a-rather-long-folder-name-for-this-test" / "and-another-one-inside-it" / "the-desk"
        write(deep / "walks.md", "# Walks\n\nForty minutes before breakfast, whatever the weather.\n")
        os.chdir(deep)
        self.assertGreater(len(str(deep)), 70)
        app = self.panel()
        async with app.run_test(size=SMALL, notifications=True) as pilot:
            await self.open_brain(app, pilot)
            await self.ask(app, pilot, "file")
            shown = await self.see(app, pilot, "You are in: ", "A path that is not whole is taken from there; ~ is your home folder.")
            self.fits(shown, SMALL)
            line = next(x for x in shown.splitlines() if "You are in: " in x)
            where = line.split("You are in: ", 1)[1].split("│")[0].rstrip()
            self.assertIn("…", where)
            self.assertTrue(where.endswith("and-another-one-inside-it/the-desk"), where)
            self.assertTrue(where.startswith(str(deep)[:5]), where)
            self.assertLessEqual(len("You are in: " + where), 70, "one line of the window")
            for whole in ("A file of this computer: its path, then Enter.", "Enter confirm · Esc back to the choice", "15 MB at most."):
                self.assertIn(whole, inside(shown))
            await self.type(pilot, "walks.md")
            await pilot.press("enter")
            await pilot.pause(0.1)
            self.assertEqual(app.screen.given["path"], str(deep / "walks.md"), "the whole path is sent, whatever the line showed")
            shown = await self.see(app, pilot, "Filed in")
            self.fits(shown, SMALL)


class NoModelPanelTests(WindowCase):
    """A Brain with no model: the dialog says so, the capture waits in the Inbox with the reason, and it is filed
    when a key is saved, with no restart. The provider is the stub of Loop 004; the key is a made-up string."""

    def setUp(self) -> None:
        super().setUp()
        self.stub = stub_provider.StubProvider().start()
        self.addCleanup(self.stub.stop)
        patch = mock.patch.object(engines, "ENGINE_MODULE", stub_provider.ENGINE_MODULE)
        patch.start()
        self.addCleanup(patch.stop)
        self.manager = Manager(self.home, stub_environ(self.home, self.stub.url))

    async def test_with_no_model_a_capture_waits_in_the_inbox_and_says_why_then_a_key_files_it(self):
        m = self.manager
        p = m.create("Bare")
        app = self.panel()
        async with app.run_test(size=SIZE, notifications=True) as pilot:
            await self.see(app, pilot, "Bare", "● running")
            await pilot.press("enter")
            await self.see(app, pilot, "Bare is a new Brain")
            await pilot.press("a")
            await self.see(app, pilot, "What is it? This Brain has no model: what you give waits in the Inbox and is filed when a key is saved (tab 2, then k).")
            await pilot.press("enter")
            await self.type(pilot, "Garden compost")
            await pilot.press("enter")
            await self.type(pilot, "Compost needs air and water.")
            await pilot.press("ctrl+s")
            await self.see(app, pilot, "Kept in the Inbox, not filed yet", "« Garden compost »",
                           "this Brain has no model: it waits in the Inbox and is filed as soon as a key is saved",
                           "To file it", "give this Brain a model key: tab 2, then k", "created by you (owner)")
            await pilot.press("escape")
            await self.see(app, pilot, "1 in the Inbox", "Inbox: 1 item not filed yet")
            pid = m.state(p)["pid"]
            m.set_key("bare", GOOD_KEY)
            wait_until(lambda: m.client(p).overview()["inbox"] == 0, 30, what="the capture to be filed")
            await self.see(app, pilot, "0 in the Inbox", "Inbox: empty, everything is filed", "Garden compost")
            self.assertEqual(m.places("bare")["groups"][2]["places"][0]["name"], "Garden")
            self.assertEqual(m.state(p)["pid"], pid, "the same engine: no restart")
        self.no_owner_token_was_shown()
        held = [str(f) for f in self.home.rglob("*") if f.is_file() and f.parent.name != "secrets" and GOOD_KEY.encode() in f.read_bytes()]
        self.assertEqual(held, [])


class GuardTests(unittest.TestCase):
    def test_what_was_typed_is_not_kept_by_the_dialogs(self):
        import inspect

        from archivist.manager.panel import app

        ask = inspect.getsource(app.CaptureAsk)
        self.assertIn('area.text = ""', ask, "the field is emptied when the note leaves")
        self.assertNotIn("notify", ask)
        run = inspect.getsource(app.CaptureRun)
        self.assertIn('if k != "text"', run, "the text is dropped once it was sent")
        self.assertEqual(os.path.basename(app.__file__), "app.py")
        self.assertTrue(issubclass(Input, object))

    def test_a_path_is_shortened_in_the_middle_and_keeps_its_end(self):
        from archivist.manager.panel.app import shortened

        path = "/srv/shared/work/a-long-folder/and-a-deeper-one/the-desk"
        self.assertEqual(shortened(path, len(path)), path)
        self.assertEqual(shortened(path, 200), path)
        short = shortened(path, 30)
        self.assertEqual((len(short), short[:7], short[7], short[-22:]), (30, "/srv/sh", "…", "-a-deeper-one/the-desk"))
        for room in (1, 2, 7, 8, 9, 20, 55):
            self.assertLessEqual(len(shortened(path, room)), room)
            self.assertIn("…", shortened(path, room))
        self.assertTrue(shortened(path, 20).endswith("the-desk"))


if __name__ == "__main__":
    unittest.main()
