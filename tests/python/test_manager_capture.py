"""Capture: what the owner gives a Brain from the manager (Loop 005): a note, a file, a folder, a web address.
Real engines, real HTTP, the stand-in model; the manager never opens a database.

The web addresses are pages of a server on this computer (tools/local_pages.py); the engines of these tests accept
that one local address and refuse every other, as the engine does (tools/engine_local_pages.py). No test fetches
an address outside. The tests without a model use the provider stub of Loop 004: no real key anywhere.
"""
import json
import os
import unittest
from pathlib import Path

from archivist.manager import core
from archivist.manager.registry import ManagerError
from tests.python.manager_support import ManagerCase, PagesCase, StubKeyCase, propose, wait_until
from tools import local_pages
from tools.stub_provider import GOOD_KEY

MARK = "zanzibar-quince-4471"  # a word only the captured content holds: looked for where content must not be
JAPANESE = "お茶の淹れ方：お湯を七十度まで冷まし、茶葉を急須に入れて一分待ちます。"
ARABIC = "ملاحظة عن الحديقة: الري في الصباح الباكر أفضل من المساء."


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


class GuardTests(unittest.TestCase):
    def test_the_bounds_of_a_note_and_of_a_file_are_the_engine_s(self):
        from archivist.api.brain_routes import NoteIn
        from archivist.sources import extract

        def limit(field: str) -> int:
            return next(m.max_length for m in NoteIn.model_fields[field].metadata if hasattr(m, "max_length"))
        self.assertEqual((limit("body"), limit("title")), (core.NOTE_MAX, core.TITLE_MAX))
        self.assertEqual(extract.MAX_BYTES, core.FILE_MAX_BYTES)

    def test_typed_or_pasted_text_loses_what_a_terminal_adds_and_nothing_else(self):
        pasted = "Line one\r\nLine two\rLine three\x1b[31m red\x1b[0m\x07 bell\x00 nul\ttab \x9b csi"
        self.assertEqual(core.clean_text(pasted), "Line one\nLine two\nLine three red bell nul\ttab  csi")
        for text in (JAPANESE, ARABIC, "Ünïcödé — « guillemets » €", "emoji 🌱 and a hard space"):
            self.assertEqual(core.clean_text(text), text)

    def test_a_note_without_a_title_takes_its_first_line(self):
        self.assertEqual(core.first_line("\n\n  Compost   needs air \nand water"), "Compost needs air")
        self.assertEqual(len(core.first_line("word " * 100)), 80)
        self.assertTrue(core.first_line("word " * 100).endswith("…"))

    def test_a_folder_is_walked_in_order_without_hidden_files_and_links(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in ("b.md", "a.md", "sub/c.txt", ".hidden.md", ".git/config.txt"):
                write(root / rel, "x")
            os.symlink(root / "a.md", root / "link.md")
            os.symlink(root / "sub", root / "linked-folder")
            self.assertEqual([os.path.relpath(f, root) for f in core.walk_folder(str(root))], ["a.md", "b.md", "sub/c.txt"])


class CaptureTests(PagesCase, unittest.TestCase):
    said: list[str] = []

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.p = cls.manager.create("Notebook")
        cls.files = Path(cls._tmp.name) / "files"
        cls.files.mkdir()
        cls.said = []

    def keep(self, value):
        """Everything the manager returned or raised in these tests, searched at the end."""
        self.said.append(value if isinstance(value, str) else json.dumps(value, default=str, ensure_ascii=False))
        return value

    def refused(self, fn, *args) -> str:
        with self.assertRaises(ManagerError) as caught:
            fn(*args)
        said = self.keep(str(caught.exception))
        self.assertNotIn("\n", said, "a refusal is one line")
        return said

    def count(self) -> int:
        return self.manager.client(self.p).overview()["items"]

    # ------------------------------------------------------------------ a note
    def test_01_a_note_is_filed_by_the_archivist_and_the_journal_names_the_owner(self):
        m = self.manager
        r = self.keep(m.capture_note("notebook", f"Compost needs air and water. {MARK}", title="Garden compost"))
        self.assertEqual((r["kind"], r["outcome"], r["filed"], r["duplicate"]), ("note", "filed", True, False))
        self.assertEqual((r["title"], r["place"], r["new_place"], r["themes"]), ("Garden compost", "Resources › Garden", True, ["garden"]))
        self.assertIn("Filed: « Garden compost » in Resources › Garden (a new place) · themes: garden", r["words"])
        self.assertTrue(r["receipt"])
        self.assertEqual([(e["author"], e["what"]) for e in r["journal"]], [("owner", "created"), ("assistant", "filed")])
        self.assertNotIn(MARK, json.dumps(r), "the result never holds the content")
        # the Library shows it there, with its text
        listed = m.items("notebook", "Garden")
        self.assertEqual([i["id"] for i in listed["items"]], [r["item"]])
        shown = m.item("notebook", r["item"])
        self.assertIn(MARK, shown["text"])
        self.assertEqual((shown["place"], shown["filed"], shown["proposed_by"]), ("Resources › Garden", True, None))
        # the journal, as the Journal tab reads it
        journal = m.client(self.p).timeline(20)
        mine = [(e["author"], e["what"], e["reason"]) for e in journal["entries"] if e.get("note_id") == r["item"]]
        self.assertIn(("owner", "created", "captured by the owner (note)"), mine)
        self.assertIn("owner", journal["authors"])

    def test_02_a_note_without_a_title_and_text_that_is_not_latin(self):
        m = self.manager
        r = self.keep(m.capture_note("notebook", JAPANESE + "\n二行目。"))
        self.assertEqual(r["title"], JAPANESE)
        self.assertTrue(r["filed"])
        self.assertEqual(m.item("notebook", r["item"])["text"].split("\n\n")[0], JAPANESE + "\n二行目。")
        r = self.keep(m.capture_note("notebook", ARABIC, title="  حديقة   الخضار "))
        self.assertEqual(r["title"], "حديقة الخضار")
        self.assertIn(ARABIC, m.item("notebook", r["item"])["text"])

    def test_03_a_long_pasted_text_keeps_its_lines_and_loses_the_control_characters(self):
        m = self.manager
        # 180 000 characters as a terminal pastes them: carriage returns, colour sequences, a bell. (Each line has
        # words of its own: the engine's search for related items slows down sharply on a long text that repeats
        # the same words, which is said in the run document and is not what this test measures.)
        head = "Readings of the weather station\r\n" + "Taken every hour at the allotment, copied from the logger. " * 8 + "\r\n"
        long_text = head + "\r\n".join(
            f"r{n:05d} \x1b[1mt{n * 7919 % 100000:05d}\x1b[0m h{n * 104729 % 100000:05d} w{n * 1299709 % 100000:05d}\x07 p{n:05d}q"
            for n in range(5000))
        self.assertGreater(len(long_text), 180_000)
        r = self.keep(m.capture_note("notebook", long_text))
        self.assertEqual(r["title"], "Readings of the weather station")
        self.assertTrue(r["filed"])
        text = m.item("notebook", r["item"])["text"]
        self.assertIn("r04999 t87081 h40271 w45291 p04999q", text)
        self.assertNotIn("\x1b", text)
        self.assertNotIn("\r", text)
        self.assertNotIn("\x07", text)
        self.assertGreaterEqual(text.count("\n"), 5000)

    def test_04_a_note_the_archivist_cannot_place_stays_in_the_inbox_with_its_question(self):
        r = self.keep(self.manager.capture_note("notebook", "Nobody said what this is for.", title="A loose end ???"))
        self.assertEqual((r["outcome"], r["filed"], r["place"]), ("inbox", False, "Inbox"))
        self.assertTrue(r["question"])
        self.assertEqual(r["reason"], f"the archivist asks: {r['question']}")
        self.assertIn("In the Inbox: « A loose end ??? ». Not filed: the archivist asks:", r["words"])
        inbox = self.manager.items("notebook", "inbox")["items"]
        self.assertEqual([(i["id"], i["question"]) for i in inbox], [(r["item"], r["question"])])

    def test_05_a_note_that_is_empty_or_too_long_is_refused_in_one_line(self):
        before = self.count()
        self.assertIn("a note needs some text", self.refused(self.manager.capture_note, "notebook", " \n\t "))
        said = self.refused(self.manager.capture_note, "notebook", MARK + "x" * core.NOTE_MAX)
        self.assertIn(f"a note holds {core.NOTE_MAX} characters at most", said)
        self.assertIn("capture the file", said)
        self.assertNotIn(MARK, said)
        self.assertEqual(self.count(), before)

    def test_06_the_same_note_twice_is_two_items_the_engine_does_not_compare_notes(self):
        m = self.manager
        one = self.keep(m.capture_note("notebook", "Seeds to order: chard and squash.", title="Seeds for spring"))
        two = self.keep(m.capture_note("notebook", "Seeds to order: chard and squash.", title="Seeds for spring"))
        self.assertNotEqual(one["item"], two["item"])
        self.assertEqual((one["duplicate"], two["duplicate"]), (False, False))

    # ------------------------------------------------------------------ a file
    def test_10_a_markdown_file_becomes_an_item_and_its_original_is_kept(self):
        m = self.manager
        text = f"# Sourdough\n\nFive hundred grams of flour, 375 g of water, ten of salt. {MARK}\n\nProof overnight in the fridge.\n"
        path = write(self.files / "sourdough.md", text)
        r = self.keep(m.capture_file("notebook", str(path)))
        self.assertEqual((r["kind"], r["given"], r["outcome"], r["filed"]), ("file", str(path), "filed", True))
        self.assertEqual(r["place"], "Resources › Articles")
        self.assertEqual([(e["author"], e["what"]) for e in r["journal"]], [("owner", "created"), ("assistant", "filed")])
        # the original: a copy the engine keeps in the Brain's folder, byte for byte the file
        original = Path(r["original"])
        self.assertTrue(str(original).startswith(self.p.folder + "/originals/"))
        self.assertEqual(original.read_bytes(), path.read_bytes())
        self.assertNotIn(MARK, json.dumps(r))
        shown = m.item("notebook", r["item"])
        self.assertEqual((shown["origin"], shown["origin_address"]), ("file", str(path)))
        # what the item's own text is: the model's summary and where it came from (the stand-in's here); the whole
        # text of the file is what the engine indexed, found by its words
        self.assertIn(f"Source: {path}", shown["text"])
        self.assertEqual(shown["original"], r["original"])
        self.assertNotIn("grams of flour", shown["text"])
        found = [x for x in m.search("notebook", MARK)["results"] if x["match"] == "document"]
        self.assertEqual([(x["id"], x["place"]) for x in found], [(r["item"], "Resources › Articles")])
        self.assertIn("grams of flour", found[0]["snippet"])
        # an item found by its own words too is listed once
        both = m.search("notebook", "sourdough")
        self.assertEqual([x["id"] for x in both["results"]].count(r["item"]), 1)

    def test_11_the_same_file_again_is_a_duplicate_and_nothing_is_added(self):
        m = self.manager
        first = m.capture_file("notebook", str(write(self.files / "tides.txt", "High water at 07:12 and 19:40 on the third of March.")))
        before = self.count()
        again = self.keep(m.capture_file("notebook", str(self.files / "tides.txt")))
        self.assertEqual((again["outcome"], again["duplicate"], again["item"]), ("duplicate", True, first["item"]))
        self.assertIn("Already in this Brain: « tides »", again["words"])
        self.assertIn("nothing was added", again["words"])
        # the same text under another name is the same thing to the engine
        copy = self.keep(m.capture_file("notebook", str(write(self.files / "copy-of-tides.txt", "High water at 07:12 and 19:40 on the third of March."))))
        self.assertEqual((copy["duplicate"], copy["item"]), (True, first["item"]))
        self.assertEqual(self.count(), before)
        self.assertEqual([e["what"] for e in copy["journal"]].count("created"), 1, "journaled once")

    def test_12_a_relative_path_is_the_person_s_not_the_engine_s(self):
        write(self.files / "relative.txt", "A note on walking: forty minutes before breakfast, whatever the weather.")
        here = os.getcwd()
        os.chdir(self.files)
        try:
            r = self.keep(self.manager.capture_file("notebook", "relative.txt"))
        finally:
            os.chdir(here)
        self.assertEqual(r["given"], str(self.files / "relative.txt"))
        self.assertTrue(r["filed"])

    def test_13_what_a_file_is_refused_for_in_one_line_each(self):
        m = self.manager
        before = self.count()
        missing = self.refused(m.capture_file, "notebook", str(self.files / "nowhere.md"))
        self.assertIn("nowhere.md was not taken: no file at this path: check it", missing)
        self.assertIn("is a folder: capture it as a folder", self.refused(m.capture_file, "notebook", str(self.files)))
        self.assertIn("a path is needed", self.refused(m.capture_file, "notebook", "  "))
        kind = self.refused(m.capture_file, "notebook", str(write(self.files / "drawing.xyz", MARK + " " * 40)))
        self.assertIn("drawing.xyz was not taken: unsupported file type .xyz; supported: ", kind)
        self.assertIn(".md", kind)
        empty = self.refused(m.capture_file, "notebook", str(write(self.files / "empty.txt", "hi")))
        self.assertIn("empty.txt was not taken: no readable text in it", empty)
        big = self.files / "big.txt"
        with big.open("wb") as fh:
            fh.truncate(core.FILE_MAX_BYTES + 1)
        self.assertIn("big.txt was not taken: larger than 15 MB, the most the engine reads", self.refused(m.capture_file, "notebook", str(big)))
        locked = write(self.files / "locked.txt", MARK + " nobody may read this file, not even its owner.")
        locked.chmod(0)
        try:
            if not os.access(locked, os.R_OK):  # (a root user reads everything)
                self.assertIn("locked.txt was not taken: it cannot be read", self.refused(m.capture_file, "notebook", str(locked)))
        finally:
            locked.chmod(0o600)
        self.assertEqual(self.count(), before, "a refusal adds nothing")

    # ------------------------------------------------------------------ a web address
    def test_20_a_page_of_the_local_server_becomes_an_item_with_its_title_and_text(self):
        m = self.manager
        address = self.pages.url + "/pruning"
        r = self.keep(m.capture_url("notebook", f"  {address} "))
        self.assertEqual((r["kind"], r["given"], r["outcome"], r["title"]), ("url", address, "filed", local_pages.PRUNING_TITLE))
        self.assertEqual(r["place"], "Resources › Articles")
        self.assertEqual([(e["author"], e["what"]) for e in r["journal"]], [("owner", "created"), ("assistant", "filed")])
        self.assertIn("/pruning", self.pages.asked)
        original = Path(r["original"])
        self.assertTrue(original.name.endswith(".html"))
        self.assertIn(local_pages.PRUNING_TEXT, original.read_text(encoding="utf-8"))
        shown = m.item("notebook", r["item"])
        self.assertEqual((shown["origin"], shown["origin_address"]), ("url", address))
        found = [x for x in m.search("notebook", "crossing branches")["results"] if x["match"] == "document"]
        self.assertEqual(found[0]["id"], r["item"])
        self.assertIn("Cut the crossing branches first", found[0]["snippet"])
        self.assertNotIn("Contact", found[0]["snippet"], "the menu of the page is not its text")
        # the same address again
        again = self.keep(m.capture_url("notebook", address))
        self.assertEqual((again["outcome"], again["item"]), ("duplicate", r["item"]))

    def test_21_a_page_that_is_not_latin_keeps_its_title(self):
        r = self.keep(self.manager.capture_url("notebook", self.pages.url + "/tea"))
        self.assertEqual((r["title"], r["filed"]), ("お茶の淹れ方", True))

    def test_22_an_address_that_gives_nothing_is_one_line_and_no_item(self):
        m = self.manager
        before = self.count()
        gone = self.refused(m.capture_url, "notebook", self.pages.url + "/no-such-page")
        self.assertIn("/no-such-page was not taken: the address did not answer (HTTP Error 404", gone)
        self.assertIn("no readable text", self.refused(m.capture_url, "notebook", self.pages.url + "/empty"))
        for bad in ("ftp://example.org/file", "example.org/page", "file:///etc/hostname", "http://", ""):
            self.assertIn("a web address starts with http:// or https://", self.refused(m.capture_url, "notebook", bad))
        self.assertEqual(self.count(), before)

    def test_23_every_other_local_or_private_address_is_refused_by_the_engine(self):
        m = self.manager
        other = f"http://127.0.0.1:{self.p.port}/health"  # the engine itself: not the test server's port
        for address in (other, "http://localhost/", "http://192.168.1.1/", "http://10.0.0.1/x", "http://[::1]/",
                        "http://no-such-host.invalid/"):
            said = self.refused(m.capture_url, "notebook", address)
            self.assertIn("the engine fetches public addresses only: this one is local or private, or its name does not resolve", said)

    # ------------------------------------------------------------------ a folder
    def folder(self) -> Path:
        root = self.files / "committee"
        if not root.exists():
            write(root / "01-bins.md", "# Compost bins\n\nThe bins move to the north fence before the frost.\n")
            write(root / "02-seeds.txt", "Seeds to order before the end of February: broad beans and chard.\n")
            write(root / "minutes" / "03-march.md", "Minutes of March: the water butt is to be mended by the Hendersons.\n")
            write(root / "minutes" / "04-april.md", "Minutes of April: the hedge on the east side is cut on the twelfth.\n")
            write(root / "05-empty.txt", "hi")
            write(root / "plan.xyz", MARK)
            write(root / ".draft.md", "A hidden draft that is nobody's business, with enough words to be read.")
        return root

    def test_30_the_count_of_a_folder_takes_nothing(self):
        m = self.manager
        before = self.count()
        c = self.keep(m.folder_count("notebook", str(self.folder())))
        self.assertEqual((c["files"], c["can_file"]), (5, True))
        self.assertEqual([os.path.relpath(f, c["folder"]) for f in c["paths"]],
                         ["01-bins.md", "02-seeds.txt", "05-empty.txt", "minutes/03-march.md", "minutes/04-april.md"])
        self.assertEqual([(os.path.basename(x["path"]), x["reason"]) for x in c["refused"]],
                         [("plan.xyz", "a type the engine does not read (.xyz)")])
        self.assertIn("5 files would be taken from", c["words"])
        self.assertIn("1 would not", c["words"])
        self.assertIn("two model calls", c["cost"])
        self.assertEqual(self.count(), before)
        self.assertIn("no folder at", self.refused(m.folder_count, "notebook", str(self.files / "nowhere")))
        self.assertIn("is a file, not a folder", self.refused(m.folder_count, "notebook", str(self.files / "committee" / "01-bins.md")))
        hollow = self.files / "hollow"
        hollow.mkdir(exist_ok=True)
        self.assertEqual(m.folder_count("notebook", str(hollow))["files"], 0)
        self.assertIn("nothing to take in", self.refused(m.capture_folder, "notebook", str(hollow)))

    def test_31_stopping_in_the_middle_leaves_what_was_taken_and_takes_nothing_more(self):
        m = self.manager
        before = self.count()
        seen: list[dict] = []
        out = self.keep(m.capture_folder("notebook", str(self.folder()), on_progress=seen.append,
                                         should_stop=lambda: len(seen) >= 2))
        self.assertEqual([(s["done"], s["total"], os.path.basename(s["path"])) for s in seen], [(1, 5, "01-bins.md"), (2, 5, "02-seeds.txt")])
        self.assertEqual((out["total"], out["taken"], out["stopped"], out["left"]), (5, 2, True, 3))
        self.assertIn("2 of 5 files taken (2 filed, 0 in the Inbox)", out["words"])
        self.assertIn("stopped: 3 files not tried, what was taken stays", out["words"])
        self.assertEqual(self.count(), before + 2)

    def test_32_the_whole_folder_names_what_was_refused_and_what_was_already_there(self):
        m = self.manager
        before = self.count()
        seen: list[dict] = []
        out = self.keep(m.capture_folder("notebook", str(self.folder()), on_progress=seen.append))
        self.assertEqual([s["done"] for s in seen], [1, 2, 3, 4, 5])
        self.assertEqual((out["total"], out["taken"], out["filed"], out["duplicates"], out["stopped"], out["left"]), (5, 2, 2, 2, False, 0))
        self.assertEqual(sorted((os.path.basename(x["path"]), x["reason"]) for x in out["refused"]),
                         [("05-empty.txt", "no readable text in it (an empty file, or pages that are pictures)"),
                          ("plan.xyz", "a type the engine does not read (.xyz)")])
        self.assertIn("2 of 5 files taken (2 filed, 0 in the Inbox) · 2 already there · 2 refused", out["words"])
        self.assertEqual(self.count(), before + 2)
        titles = {i["title"] for i in out["items"]}
        self.assertEqual(titles, {"01-bins", "02-seeds", "03-march", "04-april"})
        self.assertTrue(all(i["journal"][0]["author"] == "owner" for i in out["items"]))
        self.assertNotIn(".draft", json.dumps(out), "hidden files are left out")

    # ------------------------------------------------------------------ the rules
    def test_40_a_stopped_brain_is_said_before_anything_is_read(self):
        m = self.manager
        m.create("Asleep", start=False)
        for fn, arg in ((m.capture_note, "some text"), (m.capture_file, str(self.files / "sourdough.md")),
                        (m.capture_url, self.pages.url + "/plain"), (m.folder_count, str(self.folder()))):
            self.assertIn("Asleep is stopped: start it first", self.refused(fn, "asleep", arg))
        self.assertNotIn("/plain", self.pages.asked)

    def test_41_an_agent_s_proposal_is_still_named_as_the_agent_s(self):
        m = self.manager
        user = m.add_user("notebook", "Scout", "propose_items", trusted=True)
        made = propose(self.p.mcp_url, user["token"], "Hedges: when to cut", content="Not while the birds nest.")
        wait_until(lambda: not m.client(self.p).filing().get("running"), 30, what="the filing to end")
        authors = {e["author"] for e in m.client(self.p).history(made["item"])["entries"]}
        self.assertIn("mcp:Scout", authors)
        self.assertNotIn("owner", authors)

    def test_42_a_route_called_without_the_capture_mark_journals_nothing_as_before(self):
        c = self.manager.client(self.p)
        note = c.call("POST", "/brain/notes", {"title": "Typed in the old way", "body": "As the app did."})
        self.assertEqual(c.history(note["id"])["entries"], [])
        src = c.call("POST", "/sources/file", {"path": str(write(self.files / "old-way.txt", "A file sent the old way, with no mark of capture."))})
        self.assertEqual(c.history(src["note_id"])["entries"], [])

    def test_99_nothing_said_holds_the_content_or_the_owner_token(self):
        everything = "\n".join(self.said)
        self.assertGreater(len(self.said), 25)
        self.assertNotIn(MARK, everything)
        token = self.manager.registry.read_token("notebook")
        self.assertTrue(token)
        self.assertNotIn(token, everything)
        held = [str(f.relative_to(self.home)) for f in (self.home / "manager").rglob("*")
                if f.is_file() and MARK.encode() in f.read_bytes()]
        self.assertEqual(held, [], "the manager's own files hold no content")
        logs = [f for f in self.home.rglob("*.log") if MARK.encode() in f.read_bytes()]
        self.assertEqual(logs, [], "nor does any log under the home")


class PlainEngineTests(ManagerCase, unittest.TestCase):
    """The engine as it ships: the test server's address is a local address like any other."""

    def test_a_local_address_is_refused_and_nothing_is_fetched(self):
        pages = local_pages.PageServer().start()
        self.addCleanup(pages.stop)
        m = self.manager
        m.create("Plain")
        with self.assertRaises(ManagerError) as caught:
            m.capture_url("plain", pages.url + "/pruning")
        self.assertIn("the engine fetches public addresses only", str(caught.exception))
        self.assertEqual(pages.asked, [])
        self.assertEqual(m.client(m.project("plain")).overview()["items"], 0)

    def test_an_engine_that_stops_in_the_middle_of_a_folder_ends_the_run_and_says_so(self):
        import tempfile

        m = self.manager
        m.create("Fragile")
        with tempfile.TemporaryDirectory() as tmp:
            for n in range(4):
                write(Path(tmp) / f"note-{n}.txt", f"Note number {n} of a folder whose Brain stops half way through.")
            seen: list[dict] = []

            def progress(step: dict) -> None:
                seen.append(step)
                if len(seen) == 2:
                    m.stop("fragile")
            out = m.capture_folder("fragile", tmp, on_progress=progress)
        self.assertEqual((out["taken"], out["stopped"], out["left"]), (2, False, 1))
        self.assertIn("is stopped", out["interrupted"])
        self.assertIn("interrupted", out["words"])
        m.start("fragile")
        self.assertEqual(m.client(m.project("fragile")).overview()["items"], 2)


class NoModelTests(StubKeyCase, unittest.TestCase):
    """A Brain with no model: a capture is kept in the Inbox and says why; when a key is saved it is filed, with no
    restart. The provider is the stub of Loop 004 and the key a made-up string."""

    def test_captures_wait_in_the_inbox_and_are_filed_when_a_key_is_saved(self):
        m = self.manager
        p = m.create("Bare")
        files = Path(self._tmp.name) / "files"
        note = m.capture_note("bare", "Compost needs air and water.", title="Garden compost")
        doc = m.capture_file("bare", str(write(files / "walks.md", "Forty minutes before breakfast, whatever the weather.\n")))
        for r in (note, doc):
            self.assertEqual((r["outcome"], r["filed"], r["place"]), ("inbox", False, "Inbox"))
            self.assertEqual(r["reason"], core.NO_MODEL_REASON)
            self.assertIn("Not filed: this Brain has no model: it waits in the Inbox and is filed as soon as a key is saved", r["words"])
            self.assertEqual([(e["author"], e["what"]) for e in r["journal"]], [("owner", "created")])
        count = m.folder_count("bare", str(files))
        self.assertEqual((count["files"], count["can_file"]), (1, False))
        self.assertIn("this Brain has no model: the files wait in the Inbox", count["cost"])
        c = m.client(p)
        untouched = c.call("POST", "/brain/notes", {"title": "Typed with no mark", "body": "Not a capture."})
        self.assertEqual(c.overview()["inbox"], 3)
        pid = m.state(p)["pid"]

        self.assertTrue(m.set_key("bare", GOOD_KEY)["can_file"])
        wait_until(lambda: c.overview()["inbox"] == 1, 30, what="the two captures to be filed")
        self.assertEqual(m.state(p)["pid"], pid, "the same engine: no restart")
        for r, place in ((note, "Resources › Garden"), (doc, "Resources › Articles")):
            shown = m.item("bare", r["item"])
            self.assertEqual((shown["filed"], shown["place"]), (True, place))
            self.assertEqual([(e["author"], e["what"]) for e in shown["history"]], [("assistant", "filed"), ("owner", "created")])
        # what was not a capture and not a proposal is nobody's to file: it stays, as before this loop
        self.assertFalse(m.item("bare", untouched["id"])["filed"])
        # and a capture made now is filed at once
        self.assertTrue(m.capture_note("bare", "Seeds to order before the end of February.", title="Garden seeds")["filed"])


class EngineSideTests(unittest.TestCase):
    """The two things the engine learned in this loop, on a database of its own: the journal line of an owner's
    capture, and which items wait for the archivist."""

    def setUp(self) -> None:
        import tempfile

        from archivist import brain, database
        from archivist.paths import Layout
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        layout = Layout(Path(self._tmp.name) / "brain")
        for d in layout.directories():
            d.mkdir(parents=True, exist_ok=True)
        database.migrate(layout.database)
        self.conn = database.connect(layout.database)
        self.addCleanup(self.conn.close)
        brain.ensure_inbox(self.conn)

    def test_a_capture_is_journaled_as_the_owner_s_and_waits_until_the_archivist_has_seen_it(self):
        from archivist import brain
        from archivist.brain import archivist, timeline
        from archivist.mcp import proposals

        plain = brain.create_note(self.conn, "Typed in the app", "No mark of capture.")
        mine = brain.create_note(self.conn, "Captured", "By the owner, from the manager.")
        action = proposals.journal_capture(self.conn, mine["id"], mine["title"], "note")
        entry = next(e for e in timeline.entries(self.conn) if e["type"] == "action" and e["id"] == action)
        self.assertEqual((entry["author"], entry["what"], entry["reason"]), ("owner", "created", "captured by the owner (note)"))
        self.assertEqual(timeline.entries(self.conn, author="owner")[0]["id"], action)
        self.assertEqual(proposals.waiting_in_inbox(self.conn), [(None, mine["id"])])
        self.assertTrue(proposals._still_waiting(self.conn, mine["id"]))
        self.assertFalse(proposals._still_waiting(self.conn, plain["id"]))
        # once the archivist has said something about it (a question here), it is not taken again
        archivist.save_meta(self.conn, mine["id"], filed=0, question="Which project?", receipt="Kept in the Inbox.")
        self.assertEqual(proposals.waiting_in_inbox(self.conn), [])

    def test_a_capture_that_was_undone_or_moved_does_not_wait(self):
        from archivist import brain
        from archivist.mcp import proposals

        moved = brain.create_note(self.conn, "Moved by hand", "Out of the Inbox.")
        proposals.journal_capture(self.conn, moved["id"], moved["title"], "file")
        place = brain.create_space(self.conn, "Garden", "resource")
        brain.update_note(self.conn, moved["id"], space_id=place["id"])
        undone = brain.create_note(self.conn, "Undone", "Taken back.")
        action = proposals.journal_capture(self.conn, undone["id"], undone["title"], "web address")
        self.conn.execute("UPDATE assistant_actions SET undone_at = '2026-12-01T00:00:00Z' WHERE id = ?", (action,))
        self.assertEqual(proposals.waiting_in_inbox(self.conn), [])


if __name__ == "__main__":
    unittest.main()
