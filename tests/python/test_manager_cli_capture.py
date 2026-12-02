"""The plain commands of Loop 005, each run as its own process: `archivist capture note | file | folder | url`.
They run through tools/archivist_local_pages.py: the same command, with engines that may fetch the pages of a test
server on this computer and refuse every other local address (see tests/python/test_manager_capture.py). The
model is the stand-in; no command fetches an address outside."""
import json
import os
import pty
import select
import signal
import subprocess
import sys
import time
import unittest
from pathlib import Path

from tests.python.engine_process import REPO
from tests.python.test_manager_capture import JAPANESE, MARK, write
from tests.python.test_manager_cli import CommandCase
from tools import local_pages

COMMAND = [sys.executable, str(REPO / "tools" / "archivist_local_pages.py")]


class CaptureCommandTests(CommandCase, unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.pages = local_pages.PageServer().start()
        cls.files = Path(cls._tmp.name) / "files"
        made = json.loads(cls.run_cli("projects", "create", "Notebook", "--json").stdout)
        cls.pids.add(made["pid"])
        cls.folder = made["folder"]

    @classmethod
    def tearDownClass(cls) -> None:
        try:
            super().tearDownClass()
        finally:
            cls.pages.stop()

    @classmethod
    def env(cls, **more: str) -> dict[str, str]:
        return super().env(**{local_pages.URL_VARIABLE: cls.pages.url, **more})

    @classmethod
    def run_cli(cls, *args: str, stdin: str | None = None, **more_env: str) -> subprocess.CompletedProcess:
        out = subprocess.run([*COMMAND, *args], cwd=str(cls.home.parent), env=cls.env(**more_env), capture_output=True,
                             text=True, timeout=120, **({"input": stdin} if stdin is not None else {"stdin": subprocess.DEVNULL}))
        cls.outputs += [out.stdout, out.stderr]
        return out

    def refused(self, *args: str, stdin: str | None = None) -> str:
        out = self.run_cli(*args, stdin=stdin)
        self.assertEqual((out.returncode, out.stdout), (1, ""), f"{args}: {out.stderr}")
        self.assertNotIn("Traceback", out.stderr)
        self.assertTrue(out.stderr.startswith("archivist: "))
        self.assertEqual(out.stderr.count("\n"), 1, "one line")
        return out.stderr

    def items(self) -> int:
        return next(p for p in self.js("status")["projects"] if p["slug"] == "notebook")["items"]

    def test_01_help_lists_the_capture_commands(self):
        self.assertIn("capture", self.ok("--help"))
        text = " ".join(self.ok("capture", "folder", "--help").split())
        self.assertIn("usage: archivist capture folder [-h] [--json] [--dry-run] [--yes] project path", text)
        self.assertIn("Counts first and asks before it takes anything", text)
        self.assertIn("the one call that leaves this computer", " ".join(self.ok("capture", "url", "--help").split()))
        self.assertEqual(self.run_cli("capture").returncode, 2)

    def test_02_a_note_from_standard_input_and_from_an_option(self):
        out = self.run_cli("capture", "note", "notebook", "--title", "Garden compost", stdin=f"Compost needs air and water.\n{MARK}\n")
        self.assertEqual((out.returncode, out.stderr), (0, ""))
        lines = out.stdout.splitlines()
        self.assertEqual(lines[0], "Filed: « Garden compost » in Resources › Garden (a new place) · themes: garden")
        self.assertTrue(lines[1].startswith("Receipt: "))
        self.assertEqual(lines[2], "Journal: created by owner; filed by the archivist")
        self.assertRegex(lines[3], r"^Item: [0-9a-f]{16}   \(archivist items show notebook [0-9a-f]{16}\)$")
        shown = self.ok("items", "show", "notebook", lines[3].split()[1])
        self.assertIn(MARK, shown)
        self.assertIn("Place: Resources › Garden", shown)
        r = self.js("capture", "note", "notebook", "--text", JAPANESE)
        self.assertEqual((r["kind"], r["outcome"], r["title"], r["journal"][0]["author"]), ("note", "filed", JAPANESE, "owner"))
        waits = self.js("capture", "note", "notebook", "--title", "A loose end ???", "--text", "Nobody said what it is for.")
        self.assertEqual((waits["outcome"], waits["filed"], waits["place"]), ("inbox", False, "Inbox"))
        text = self.ok("capture", "note", "notebook", "--title", "Another loose end ???", "--text", "Still nobody.")
        self.assertIn("In the Inbox: « Another loose end ??? ». Not filed: the archivist asks: ", text)

    def test_03_a_note_with_no_text_is_refused(self):
        self.assertEqual(self.refused("capture", "note", "notebook", stdin="  \n"), "archivist: a note needs some text: nothing was taken\n")
        self.assertIn("no project named 'nobody'", self.refused("capture", "note", "nobody", "--text", "x"))

    def test_04_a_file_then_the_same_file(self):
        path = write(self.files / "sourdough.md", f"# Sourdough\n\nFive hundred grams of flour and ten of salt. {MARK}\n")
        out = self.ok("capture", "file", "notebook", str(path))
        self.assertIn("Filed: « sourdough » in Resources › Articles", out)
        self.assertIn(f"Original kept: {self.folder}/originals/", out)
        self.assertIn("Journal: created by owner; filed by the archivist", out)
        kept = Path(next(x for x in out.splitlines() if x.startswith("Original kept: ")).split(": ", 1)[1])
        self.assertEqual(kept.read_bytes(), path.read_bytes())
        before = self.items()
        again = self.run_cli("capture", "file", "notebook", str(path), "--json")
        self.assertEqual((again.returncode, again.stderr), (1, ""), "already there: not added, and said on the output")
        r = json.loads(again.stdout)
        self.assertEqual((r["outcome"], r["duplicate"]), ("duplicate", True))
        text = self.run_cli("capture", "file", "notebook", str(path))
        self.assertEqual(text.returncode, 1)
        self.assertIn("Already in this Brain: « sourdough », in Resources › Articles.", text.stdout)
        self.assertEqual(self.items(), before)

    def test_045_a_relative_path_is_taken_from_the_folder_the_command_is_run_in(self):
        """The engine runs in the Brain's folder, in another process: the command sends it a whole path, made from
        the shell's working folder (and from the home for « ~ »)."""
        work = self.files / "desk"
        write(work / "walks.md", "# Walks\n\nForty minutes before breakfast, whatever the weather.\n")
        write(work / "pile" / "one.md", "# One\n\nThe first sheet of the pile, about the north fence.\n")
        write(work / "pile" / "deep" / "two.txt", "The second sheet of the pile, about the water butt.\n")
        write(Path(self.env()["HOME"]) / "from-home.md", "# From home\n\nA sheet kept in the home folder, about chard.\n")

        def run(*args: str) -> subprocess.CompletedProcess:
            out = subprocess.run([*COMMAND, *args], cwd=str(work), env=self.env(), capture_output=True, text=True,
                                 timeout=120, stdin=subprocess.DEVNULL)
            type(self).outputs += [out.stdout, out.stderr]
            return out

        for given, whole in (("walks.md", work / "walks.md"), ("./pile/../pile/one.md", work / "pile" / "one.md"),
                             ("~/from-home.md", Path(self.env()["HOME"]) / "from-home.md")):
            out = run("capture", "file", "notebook", given, "--json")
            self.assertEqual((out.returncode, out.stderr), (0, ""), given)
            r = json.loads(out.stdout)
            self.assertEqual(r["given"], str(whole), "the whole path, made where the command was run")
            self.assertEqual(Path(r["original"]).read_bytes(), whole.read_bytes(), "the right file reached the engine")
        counted = run("capture", "folder", "notebook", "pile", "--dry-run", "--json")
        self.assertEqual((counted.returncode, counted.stderr), (0, ""))
        count = json.loads(counted.stdout)
        self.assertEqual((count["folder"], count["files"]), (str(work / "pile"), 2))
        self.assertEqual(count["paths"], [str(work / "pile" / "one.md"), str(work / "pile" / "deep" / "two.txt")])
        taken = run("capture", "folder", "notebook", "pile", "--yes", "--json")
        self.assertEqual(taken.returncode, 0, "every readable file is in the Brain (one.md was there already)")
        done = json.loads(taken.stdout)
        self.assertEqual((done["folder"], done["taken"], done["duplicates"]), (str(work / "pile"), 1, 1))
        missing = run("capture", "file", "notebook", "nowhere.md")
        self.assertEqual(missing.returncode, 1)
        self.assertIn(f"{work / 'nowhere.md'} was not taken: no file at this path", missing.stderr)

    def test_05_files_that_are_refused(self):
        before = self.items()
        self.assertIn("nowhere.md was not taken: no file at this path: check it", self.refused("capture", "file", "notebook", str(self.files / "nowhere.md")))
        said = self.refused("capture", "file", "notebook", str(write(self.files / "drawing.xyz", MARK * 3)))
        self.assertIn("drawing.xyz was not taken: unsupported file type .xyz; supported: ", said)
        self.assertIn("is a folder: capture it as a folder", self.refused("capture", "file", "notebook", str(self.files)))
        self.assertEqual(self.items(), before)

    def test_06_a_web_address(self):
        address = self.pages.url + "/pruning"
        out = self.ok("capture", "url", "notebook", address)
        self.assertIn(f"Filed: « {local_pages.PRUNING_TITLE} » in Resources › Articles", out)
        self.assertIn("Original kept: ", out)
        r = json.loads(self.run_cli("capture", "url", "notebook", address, "--json").stdout)
        self.assertEqual((r["outcome"], r["given"]), ("duplicate", address))
        before = self.items()
        self.assertIn("the address did not answer (HTTP Error 404", self.refused("capture", "url", "notebook", self.pages.url + "/gone"))
        self.assertIn("a web address starts with http:// or https://", self.refused("capture", "url", "notebook", "example.org"))
        self.assertIn("the engine fetches public addresses only", self.refused("capture", "url", "notebook", "http://127.0.0.1:1/x"))
        self.assertEqual(self.items(), before)

    def make_folder(self, name: str, with_refused: bool = True) -> Path:
        root = self.files / name
        write(root / "01-bins.md", f"# Compost bins ({name})\n\nThe bins move to the north fence before the frost.\n")
        write(root / "02-seeds.txt", f"Seeds to order for {name} before the end of February: broad beans and chard.\n")
        write(root / "minutes" / "03-march.md", f"Minutes of March for {name}: the water butt is to be mended.\n")
        if with_refused:
            write(root / "04-empty.txt", "hi")
            write(root / "plan.xyz", MARK)
        return root

    def test_07_a_folder_is_counted_first_and_taken_only_after_a_yes(self):
        root = self.make_folder("committee")
        before = self.items()
        dry = self.ok("capture", "folder", "notebook", str(root), "--dry-run")
        self.assertIn(f"4 files would be taken from {root}; 1 would not.", dry)
        self.assertIn("  not taken: plan.xyz: a type the engine does not read (.xyz)", dry)
        self.assertIn("Each file is two model calls with this Brain's model", dry)
        self.assertIn("Nothing was taken (--dry-run).", dry)
        count = self.js("capture", "folder", "notebook", str(root), "--dry-run")
        self.assertEqual((count["files"], count["dry_run"], len(count["refused"])), (4, True, 1))
        said = self.refused("capture", "folder", "notebook", str(root))
        self.assertIn("4 files would be taken", said)
        self.assertIn("give --yes to take them without a terminal to ask in", said)
        self.assertEqual(self.items(), before, "nothing was taken yet")

        out = self.run_cli("capture", "folder", "notebook", str(root), "--yes")
        self.assertEqual((out.returncode, out.stderr), (1, ""), "one file was refused: the exit code says so")
        lines = out.stdout.splitlines()
        self.assertEqual(lines[0], "[1/4] 01-bins.md: Filed: « 01-bins » in Resources › Articles · themes: 01-bins")
        self.assertEqual(lines[2], "[3/4] 04-empty.txt: not taken: no readable text in it (an empty file, or pages that are pictures)")
        self.assertTrue(lines[3].startswith("[4/4] minutes/03-march.md: Filed: "))
        self.assertEqual(lines[4], "3 of 4 files taken (3 filed, 0 in the Inbox) · 2 refused.")
        self.assertEqual(sorted(lines[5:]), ["  not taken: 04-empty.txt: no readable text in it (an empty file, or pages that are pictures)",
                                             "  not taken: plan.xyz: a type the engine does not read (.xyz)"])
        self.assertEqual(self.items(), before + 3)

    def test_08_a_folder_with_nothing_refused_ends_with_zero_and_json_is_one_document(self):
        root = self.make_folder("allotment", with_refused=False)
        out = self.run_cli("capture", "folder", "notebook", str(root), "--yes", "--json")
        self.assertEqual((out.returncode, out.stderr), (0, ""))
        r = json.loads(out.stdout)
        self.assertEqual((r["total"], r["taken"], r["filed"], r["refused"], r["stopped"]), (3, 3, 3, [], False))
        self.assertEqual({i["journal"][0]["author"] for i in r["items"]}, {"owner"})
        self.assertIn("nothing to take in", self.refused("capture", "folder", "notebook", str(write(self.files / "hollow" / "x.xyz", "x").parent), "--yes"))
        self.assertIn("no folder at", self.refused("capture", "folder", "notebook", str(self.files / "nowhere"), "--dry-run"))

    def in_a_terminal(self, *args: str, answer: str) -> tuple[int, str]:
        master, slave = pty.openpty()
        proc = subprocess.Popen([*COMMAND, *args], cwd=str(self.home.parent), env=self.env(), stdin=slave, stdout=slave,
                                stderr=slave, start_new_session=True)
        os.close(slave)
        shown, sent, deadline = b"", False, time.monotonic() + 60
        try:
            while time.monotonic() < deadline:
                ready, _, _ = select.select([master], [], [], 0.2)
                if ready:
                    try:
                        chunk = os.read(master, 4096)
                    except OSError:
                        break
                    if not chunk:
                        break
                    shown += chunk
                if not sent and b"[y/N]" in shown:
                    os.write(master, answer.encode())
                    sent = True
                if proc.poll() is not None and not ready:
                    break
        finally:
            os.close(master)
        code = proc.wait(30)
        text = shown.decode("utf-8", "replace")
        type(self).outputs.append(text)
        return code, text

    def test_09_in_a_terminal_the_folder_asks_and_no_takes_nothing(self):
        root = self.make_folder("orchard", with_refused=False)
        before = self.items()
        code, shown = self.in_a_terminal("capture", "folder", "notebook", str(root), answer="n\n")
        self.assertEqual(code, 1)
        self.assertIn("3 files would be taken from", shown)
        self.assertIn("Take 3 files into notebook? [y/N]", shown)
        self.assertIn("archivist: nothing was taken", shown)
        self.assertEqual(self.items(), before)
        code, shown = self.in_a_terminal("capture", "folder", "notebook", str(root), answer="y\n")
        self.assertEqual(code, 0, shown)
        self.assertIn("3 of 3 files taken (3 filed, 0 in the Inbox).", shown)
        self.assertEqual(self.items(), before + 3)

    def test_10_ctrl_c_stops_after_the_file_under_way(self):
        made = json.loads(self.run_cli("projects", "create", "Slow", "--json", ARCHIVIST_FAKE_DELAY_MS="700").stdout)
        self.pids.add(made["pid"])
        root = self.files / "long"
        for n in range(6):
            write(root / f"note-{n}.txt", f"Note number {n} of a folder that takes its time, one model call after the other.\n")
        proc = subprocess.Popen([*COMMAND, "capture", "folder", "slow", str(root), "--yes"], cwd=str(self.home.parent),
                                env=self.env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        first = proc.stdout.readline()
        self.assertTrue(first.startswith("[1/6] note-0.txt: Filed: "), first)
        proc.send_signal(signal.SIGINT)
        out, err = proc.communicate(timeout=60)
        type(self).outputs += [first, out, err]
        self.assertEqual(proc.returncode, 1)
        self.assertIn("Stopping after the file under way", err)
        self.assertNotIn("Traceback", err)
        last = out.strip().splitlines()[-1]
        self.assertRegex(last, r"^[12] of 6 files taken \([12] filed, 0 in the Inbox\) · stopped: [45] files not tried, what was taken stays\.$")
        taken = int(last[0])
        slow = next(p for p in self.js("status")["projects"] if p["slug"] == "slow")
        self.assertEqual(slow["items"], taken, "what was taken stays, and nothing more came")

    def test_99_no_output_holds_the_content_or_the_owner_token(self):
        everything = "\n".join(self.outputs)
        captures = "\n".join(o for o in self.outputs if "Place: " not in o)  # `items show` prints an item's text: its job
        self.assertNotIn(MARK, captures)
        for slug in ("notebook", "slow"):
            token = (self.home / "manager" / "tokens" / f"{slug}.token").read_text().strip()
            self.assertGreater(len(token), 20)
            self.assertNotIn(token, everything)


if __name__ == "__main__":
    unittest.main()
