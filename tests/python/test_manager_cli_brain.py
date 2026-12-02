"""The plain commands of Loop 004, each run as its own process: `archivist key`, `places`, `items`, `data`,
`backups`. The key commands run through tools/archivist_stub.py: the same command, with engines whose provider is
a stub on this computer and whose keys are made-up strings (see tests/python/test_manager_brain.py)."""
import json
import os
import pty
import select
import subprocess
import sys
import time
import unittest

from tests.python.engine_process import REPO
from tests.python.manager_support import ITEMS, UNFILED, propose, wait_until
from tests.python.test_manager_cli import CommandCase
from tools.stub_provider import GOOD_KEY, WRONG_KEY, StubProvider


class KeyCommandTests(CommandCase, unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.stub = StubProvider().start()

    @classmethod
    def tearDownClass(cls) -> None:
        try:
            super().tearDownClass()
        finally:
            cls.stub.stop()

    @classmethod
    def env(cls, **more: str) -> dict[str, str]:
        env = super().env(**more)
        del env["ARCHIVIST_ASSISTANT_PROVIDER"]
        env["STUB_PROVIDER_URL"] = cls.stub.url
        return env

    @classmethod
    def run_cli(cls, *args: str, stdin: str | None = None, **more_env: str) -> subprocess.CompletedProcess:
        out = subprocess.run([sys.executable, str(REPO / "tools" / "archivist_stub.py"), *args], cwd=str(cls.home.parent),
                             env=cls.env(**more_env), capture_output=True, text=True, timeout=120,
                             **({"input": stdin} if stdin is not None else {"stdin": subprocess.DEVNULL}))
        cls.outputs += [out.stdout, out.stderr]
        return out

    def typed(self, *args: str, keys: str) -> tuple[int, str]:
        """Runs a command in a pseudo-terminal and types `keys` at its prompt: (exit code, everything the terminal
        showed)."""
        master, slave = pty.openpty()
        proc = subprocess.Popen([sys.executable, str(REPO / "tools" / "archivist_stub.py"), *args], cwd=str(self.home.parent),
                                env=self.env(), stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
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
                if not sent and b"not shown as you type" in shown:
                    time.sleep(0.3)  # the prompt has turned the echo off
                    os.write(master, keys.encode())
                    sent = True
                if proc.poll() is not None and not ready:
                    break
        finally:
            os.close(master)
        code = proc.wait(30)
        text = shown.decode("utf-8", "replace")
        type(self).outputs.append(text)
        return code, text

    def test_1_status_of_a_brain_with_no_key(self):
        made = self.js("projects", "create", "Keyed")
        self.pids.add(made["pid"])
        text = self.ok("key", "status", "keyed")
        self.assertIn("The archivist cannot file: no model.", text)
        self.assertIn("Give it one: archivist key set keyed", text)
        st = self.js("key", "status", "keyed")
        self.assertEqual((st["can_file"], st["source"]), (False, "none"))
        self.assertIn("no key to test", self.fails("key", "test", "keyed"))
        self.assertIn("no key is saved", self.fails("key", "remove", "keyed"))

    def test_2_the_key_is_never_an_argument(self):
        out = self.run_cli("key", "set", "keyed", GOOD_KEY)
        self.assertEqual(out.returncode, 2)
        self.assertIn("the key is never given as an argument", out.stderr)
        self.assertNotIn(GOOD_KEY, out.stderr + out.stdout)
        self.assertEqual(self.js("key", "status", "keyed")["source"], "none", "and nothing was saved")
        help_text = self.ok("key", "set", "--help")
        self.assertIn("usage: archivist key set [-h] [--json] project\n", help_text, "one argument: the project")
        self.assertIn("never an argument and never printed", " ".join(help_text.split()))

    def test_3_a_wrong_key_on_standard_input_is_refused_with_the_reason(self):
        out = self.run_cli("key", "set", "keyed", stdin=WRONG_KEY + "\n")
        self.assertEqual(out.returncode, 1)
        self.assertEqual(out.stdout, "")
        self.assertEqual(out.stderr.strip(), "archivist: the key was refused, nothing was saved: OpenAI rejected this key "
                                             "(401). Check that it was copied entirely.")
        self.assertEqual(self.js("key", "status", "keyed")["source"], "none")
        empty = self.run_cli("key", "set", "keyed", stdin="\n")
        self.assertEqual((empty.returncode, empty.stderr.strip()), (1, "archivist: no key was given: nothing was saved"))
        self.assertIn("this is not a key", self.run_cli("key", "set", "keyed", stdin="short\n").stderr)

    def test_4_a_key_typed_at_the_prompt_is_not_echoed_and_is_saved(self):
        user = self.js("users", "add", "keyed", "Writer", "--trusted")
        row = self.js("status")["projects"][0]
        propose(row["mcp_url"], user["token"], "Waiting for a key")
        self.assertEqual(self.js("status")["projects"][0]["inbox"], 1)
        code, shown = self.typed("key", "set", "keyed", keys=GOOD_KEY + "\n")
        self.assertEqual(code, 0, shown)
        self.assertIn("Model key for Keyed (not shown as you type):", shown)
        self.assertNotIn(GOOD_KEY, shown, "the terminal never showed the key")
        self.assertNotIn(GOOD_KEY[:16], shown)
        self.assertIn("The provider accepted the key; it is saved in this Brain.", shown)
        self.assertIn("It will not be shown again", shown)
        self.assertIn("The archivist can file.", shown)
        st = self.js("key", "status", "keyed")
        self.assertEqual((st["can_file"], st["source"], st["key_saved"]), (True, "saved", True))
        self.assertIn("Kept in:", self.ok("key", "status", "keyed"))
        wait_until(lambda: self.js("status")["projects"][0]["inbox"] == 0, 30, what="the Inbox emptying after the key")
        self.assertEqual(self.js("status")["projects"][0]["pid"], row["pid"], "no restart")

    def test_5_test_model_replace_and_json(self):
        self.assertIn("The provider accepts the key. Key accepted", self.ok("key", "test", "keyed"))
        self.assertEqual(self.js("key", "test", "keyed")["ok"], True)
        shown = self.ok("key", "model", "keyed")
        self.assertIn("Files with: gpt-6-sol", shown)
        self.assertIn("gpt-4o-mini", shown)
        self.assertIn("now files with gpt-4o-mini", self.ok("key", "model", "keyed", "gpt-4o-mini"))
        self.assertEqual(self.js("key", "model", "keyed")["model"], "gpt-4o-mini")
        self.assertIn("no price for it", self.ok("key", "model", "keyed", "some-other-model"))
        out = self.run_cli("key", "set", "keyed", "--json", stdin=GOOD_KEY + "\n")
        self.assertEqual(out.returncode, 0, out.stderr)
        answered = json.loads(out.stdout)
        self.assertEqual((answered["tested"], answered["source"]), (True, "saved"))
        self.assertNotIn(GOOD_KEY, out.stdout)
        refused = self.run_cli("key", "set", "keyed", stdin=WRONG_KEY + "\n")
        self.assertEqual(refused.returncode, 1)
        self.assertEqual(self.js("key", "test", "keyed")["ok"], True, "the key that works stayed")

    def test_6_remove(self):
        self.assertIn("The key saved in this Brain is removed.", self.ok("key", "remove", "keyed"))
        self.assertEqual(self.js("key", "status", "keyed")["can_file"], False)
        self.assertIn("no key is saved", self.fails("key", "remove", "keyed"))

    def test_7_no_key_is_in_any_output_or_file_of_the_manager(self):
        everything = "\n".join(self.outputs)
        self.assertGreater(len(everything), 3000)
        for key in (GOOD_KEY, WRONG_KEY):
            self.assertNotIn(key, everything)
            self.assertNotIn(key[-12:], everything)
            held = [str(p) for p in self.home.rglob("*") if p.is_file() and p.parent.name != "secrets"
                    and key.encode() in p.read_bytes()]
            self.assertEqual(held, [])
        self.assertIn("stopped", self.ok("projects", "stop", "keyed"))
        self.assertIn("is stopped: start it first", self.fails("key", "set", "keyed"))


class ReadAndDataCommandTests(CommandCase, unittest.TestCase):
    """places, items, data, backups, on a Brain filled through its own doors (the stand-in model files)."""

    def test_1_fill_a_brain(self):
        made = self.js("projects", "create", "Shelf")
        self.pids.add(made["pid"])
        user = self.js("users", "add", "shelf", "Filler", "--trusted")
        import urllib.request

        owner = (self.home / "manager" / "tokens" / "shelf.token").read_text().strip()
        for name, kind in (("Garden shed", "project"), ("Recipes", "resource")):
            req = urllib.request.Request(made["url"] + "/brain/spaces", data=json.dumps({"name": name, "kind": kind}).encode(),
                                         method="POST", headers={"Authorization": f"Bearer {owner}", "Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=10).close()
        type(self).ids = {}
        for title, content in ITEMS[:3] + (UNFILED,):
            self.ids[title] = propose(made["mcp_url"], user["token"], title, content=content)["item"]
            time.sleep(0.12)
        type(self).user, type(self).mcp_url = user, made["mcp_url"]
        wait_until(lambda: self.js("status")["projects"][0]["inbox"] == 1, 30, what="the filing to end")

    def test_2_places(self):
        text = self.ok("places", "shelf")
        self.assertRegex(text, r"Projects\s+Garden shed\s+2")
        self.assertRegex(text, r"Resources\s+Recipes\s+1")
        self.assertRegex(text, r"Inbox\s+Inbox\s+1")
        out = self.js("places", "shelf")
        self.assertEqual([g["kind"] for g in out["groups"]], ["project", "area", "resource", "archive"])
        self.assertEqual(out["items"], 4)

    def test_3_items_list_show_search(self):
        inbox = self.ok("items", "list", "shelf")
        self.assertIn("Inbox: 1 item, page 1 of 1", inbox)
        self.assertIn("THE ARCHIVIST ASKS", inbox)
        self.assertIn("C'est pour quel projet?", inbox)
        shed = self.ok("items", "list", "shelf", "--place", "garden shed")
        self.assertIn("Garden shed: 2 items, page 1 of 1", shed)
        self.assertIn(self.ids["Garden shed: paint"], shed)
        self.assertEqual(self.js("items", "list", "shelf", "--place", "Garden shed", "--page", "2")["items"], [])
        self.assertIn("no place named", self.fails("items", "list", "shelf", "--place", "Attic"))
        shown = self.ok("items", "show", "shelf", self.ids["Garden shed: paint"])
        for said in ("Garden shed: paint", "Place: ", "Themes: ", "Proposed by: Filler", "Two coats of linseed paint", "Receipt: "):
            self.assertIn(said, shown)
        self.assertEqual(self.js("items", "show", "shelf", self.ids["Garden shed: paint"])["proposed_by"], "Filler")
        self.assertIn("no item", self.fails("items", "show", "shelf", "nothing"))
        found = self.ok("items", "search", "shelf", "linseed", "paint")
        self.assertIn("for « linseed paint »", found)
        self.assertIn("Garden shed: paint", found)
        self.assertIn("search by meaning is", found)
        nothing = self.js("items", "search", "shelf", "zzzzqqqq")  # the stand-in's « meaning » may still offer something
        self.assertEqual([r for r in nothing["results"] if r["match"] == "words"], [])

    def test_4_data_and_backups(self):
        text = self.ok("data", "shelf")
        self.assertIn(f"Data folder: {self.home}/brains/shelf", text)
        self.assertRegex(text, r"Database: \S+/data/second_brain\.sqlite3 \(\d+ KB, schema version \d+\)")
        self.assertIn("Holds: 4 items (1 in the Inbox)", text)
        data = self.js("data", "shelf")
        self.assertEqual(data["counts"]["items"], 4)
        made = self.js("backups", "create", "shelf")
        self.assertEqual((made["verified"], made["notes"] >= 4), (True, True))
        self.assertIn("Checked again in full: it reads back.", self.ok("backups", "create", "shelf"))
        listed = self.ok("backups", "list", "shelf")
        self.assertIn(made["id"], listed)
        self.assertIn("when written", listed)
        self.assertIn("verified now", self.ok("backups", "list", "shelf", "--verify"))
        self.assertIn("verified, it reads back in full", self.ok("backups", "verify", "shelf", made["id"]))
        self.assertIn("no backup", self.fails("backups", "verify", "shelf", "nothing"))
        type(self).backup = made

    def test_5_restore_asks_first_and_brings_back_what_the_backup_held(self):
        propose(self.mcp_url, self.user["token"], "Recipes: written after the backup")
        wait_until(lambda: self.js("data", "shelf")["counts"]["items"] == 5, 30, what="the new item")
        refused = self.fails("backups", "restore", "shelf", self.backup["id"])  # no terminal to ask in, no --yes
        self.assertIn("give --yes", refused)
        self.assertIn("It replaces what Shelf holds now (5 items); a safety copy is made first.", refused)
        self.assertEqual(self.js("data", "shelf")["counts"]["items"], 5, "nothing was restored")
        text = self.ok("backups", "restore", "shelf", self.backup["id"], "--yes")
        self.assertIn("the Brain holds 4 items again", text)
        self.assertIn("before-restore", text)
        self.assertEqual(self.js("data", "shelf")["counts"]["items"], 4)
        self.assertIn("before-restore", self.ok("backups", "list", "shelf"))

    def test_6_help_lists_the_new_commands_and_the_owner_token_is_in_no_output(self):
        text = self.ok("--help")
        for word in ("key", "places", "items", "data", "backups"):
            self.assertRegex(text, rf"(?m)^\s+{word}\s")
        owner = (self.home / "manager" / "tokens" / "shelf.token").read_text().strip()
        self.assertNotIn(owner, "\n".join(self.outputs))
        for args in (("key",), ("items",), ("backups",), ("items", "show", "shelf")):
            self.assertEqual(self.run_cli(*args).returncode, 2, args)


if __name__ == "__main__":
    unittest.main()
