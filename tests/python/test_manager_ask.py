"""The conversation with the archivist, from the manager (Loop 008): `Manager.ask`, and the plain commands
`archivist ask` and `archivist chat`. Real engines, real HTTP; the manager never opens a database. The model is the
stand-in; no key and no call outside."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

from archivist.assistant import conversation
from archivist.manager import core
from archivist.manager.core import Manager
from archivist.manager.registry import ManagerError
from tests.python.engine_process import base_env
from tests.python.manager_support import ManagerCase, stop_all
from tests.python.test_manager_cli import CommandCase

STARTER = "Feed the sourdough starter with rye flour every second day. It doubles in six hours at 24 degrees."
SOUP = "Leeks, potatoes and stock; forty minutes on a low fire."


class BoundsTests(unittest.TestCase):
    def test_the_bounds_are_the_engine_s(self):
        self.assertEqual(core.QUESTION_MAX, conversation.QUESTION_MAX)
        self.assertLessEqual(core.THREAD_KEPT, conversation.THREAD_MAX)
        self.assertEqual(core.THREAD_KEPT, conversation.THREAD_SENT)


class AskTests(ManagerCase, unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.manager.create("Pantry")
        cls.starter = cls.manager.capture_note("pantry", STARTER, "Sourdough starter")
        cls.soup = cls.manager.capture_note("pantry", SOUP, "Leek soup")

    def test_a_question_is_answered_with_its_sources(self):
        a = self.manager.ask("pantry", "How often do I feed the sourdough starter?")
        self.assertTrue(a["answered"])
        self.assertIn("[[Sourdough starter]]", a["answer"])
        first = a["sources"][0]
        self.assertEqual((first["n"], first["id"], first["title"]), (1, self.starter["item"], "Sourdough starter"))
        self.assertEqual(first["place"], self.starter["place"])
        self.assertTrue(first["cited"])
        self.assertTrue(a["estimate"])
        self.assertGreaterEqual(a["calls"], 1)
        self.assertEqual(a["turn"], {"question": a["question"], "answer": a["answer"],
                                     "sources": [s["id"] for s in a["sources"]]})

    def test_a_follow_up_keeps_the_thread(self):
        first = self.manager.ask("pantry", "How often do I feed the sourdough starter?")
        second = self.manager.ask("pantry", "And how long does it take to double?", [first["turn"]])
        self.assertIn("follow-up", second["answer"])
        self.assertIn(self.starter["item"], [s["id"] for s in second["sources"]])

    def test_what_is_refused_before_the_engine(self):
        for bad in ("", "   ", "x" * (core.QUESTION_MAX + 1)):
            with self.assertRaises(ManagerError):
                self.manager.ask("pantry", bad)
        with self.assertRaises(ManagerError):
            self.manager.ask("nobody", "a question")

    def test_asking_writes_nothing_in_the_brain(self):
        before = self.manager.places("pantry")
        journal = self.manager.client(self.manager.project("pantry")).timeline(100)
        self.manager.ask("pantry", "leek soup")
        self.assertEqual(self.manager.places("pantry"), before)
        self.assertEqual(self.manager.client(self.manager.project("pantry")).timeline(100), journal)

    def test_the_answers_show_in_the_costs_as_their_own_line(self):
        self.manager.ask("pantry", "leek soup")
        kinds = {k["kind"]: k for k in self.manager.costs("pantry", 1)["by_kind"]}
        self.assertGreaterEqual(kinds["conversation"]["calls"], 1)


class AskWithoutModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import tempfile

        cls._tmp = tempfile.TemporaryDirectory(prefix="archivist-ask-")
        cls.home = Path(cls._tmp.name) / "home"
        env = base_env(cls.home.parent)
        env.update({"ARCHIVIST_BACKUPS": "off"})  # no stand-in, no key: this Brain has no model
        cls.manager = Manager(cls.home, env)
        cls.manager.create("Shed")
        cls.note = cls.manager.capture_note("shed", "The gutter goes on the north side of the shed.", "Gutter")

    @classmethod
    def tearDownClass(cls) -> None:
        try:
            stop_all(cls.manager)
        finally:
            cls._tmp.cleanup()

    def test_no_answer_a_sentence_and_what_the_words_found(self):
        a = self.manager.ask("shed", "gutter shed")
        self.assertFalse(a["answered"])
        self.assertIsNone(a["answer"])
        self.assertIn("no model key", a["notice"])
        self.assertEqual([s["id"] for s in a["sources"]], [self.note["item"]])
        self.assertEqual(a["calls"], 0)


class AskCommandTests(CommandCase, unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        made = json.loads(cls.run_cli("projects", "create", "Larder", "--json").stdout)
        cls.pids.add(made["pid"])
        cls.item = json.loads(cls.run_cli("capture", "note", "larder", "--title", "Sourdough starter", "--text", STARTER,
                                          "--json").stdout)["item"]
        bare = json.loads(cls.run_cli("projects", "create", "Bare", "--json", ARCHIVIST_ASSISTANT_PROVIDER="").stdout)
        cls.pids.add(bare["pid"])
        cls.run_cli("capture", "note", "bare", "--title", "Bike tyres", "--text", "Pump the tyres to four bars.")

    @classmethod
    def chat(cls, project: str, lines: str, *more: str) -> subprocess.CompletedProcess:
        out = subprocess.run([sys.executable, "-m", "archivist.manager", "chat", project, *more],
                             cwd=str(cls.home.parent), env=cls.env(), capture_output=True, text=True, timeout=120,
                             input=lines)
        cls.outputs += [out.stdout, out.stderr]
        return out

    def test_1_ask_prints_the_answer_and_its_sources(self):
        text = self.ok("ask", "larder", "How often do I feed the sourdough starter?")
        self.assertIn("[[Sourdough starter]]", text)
        self.assertRegex(text, rf"(?m)^\s+1\* Sourdough starter · Resources › \S+ · .* · {self.item}$")
        self.assertIn("estimate $0.00 · nothing was written to the Brain", text)
        self.assertIn(self.item, self.ok("ask", "larder", "sourdough", "starter"), "a question given as words")

    def test_2_ask_json_is_one_document(self):
        a = self.js("ask", "larder", "sourdough starter")
        self.assertTrue(a["answered"])
        self.assertEqual(a["sources"][0]["id"], self.item)
        self.assertEqual(a["brain"], "larder")

    def test_3_ask_without_a_model_says_why_and_exits_1(self):
        out = self.run_cli("ask", "bare", "bike tyres")
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertIn("no model key", out.stdout)
        self.assertIn("Bike tyres", out.stdout)
        self.assertEqual(out.stderr, "")
        self.assertFalse(json.loads(self.run_cli("ask", "bare", "bike tyres", "--json").stdout)["answered"])

    def test_4_chat_keeps_a_thread_opens_a_source_and_starts_again(self):
        out = self.chat("larder", "How often do I feed the sourdough starter?\nand how long to double?\n/open 1\n"
                                  "/open 7\n/new\nsourdough\n/quit\nnever asked\n")
        self.assertEqual(out.returncode, 0, out.stderr)
        text = " ".join(out.stdout.split())  # the terminal's width wraps the answers
        self.assertIn("A conversation with the archivist of Larder", text)
        self.assertIn("you › How often do I feed the sourdough starter?", text)
        self.assertEqual(text.count("archivist › "), 3)
        self.assertIn("(follow-up, question 2 of this thread)", text)
        self.assertIn("Place: Resources › ", text)
        self.assertIn(STARTER, text, "/open 1 shows the item")
        self.assertIn("/open takes the number of a source, 1 to 1.", text)
        self.assertIn("A new thread", text)
        after_new = text.split("A new thread")[1]
        self.assertNotIn("follow-up", after_new, "/new forgot the thread")
        self.assertIn("The conversation ends here", text)
        self.assertNotIn("never asked", text, "nothing is read after /quit")

    def test_5_chat_ends_at_the_end_of_the_input_and_json_gives_one_line_an_answer(self):
        out = self.chat("larder", "sourdough starter\n")
        self.assertEqual(out.returncode, 0)
        self.assertIn("The conversation ends here", out.stdout)
        lines = self.chat("larder", "sourdough starter\n/open 1\n", "--json").stdout.splitlines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(json.loads(lines[0])["answered"])
        self.assertIn("Sourdough starter", json.loads(lines[1])["said"])

    def test_6_the_costs_show_the_conversation(self):
        self.assertRegex(self.ok("costs", "larder", "--days", "1"), r"(?m)^conversation\s+\d")

    def test_7_what_is_refused_is_one_line(self):
        for args in (("ask", "larder", " "), ("ask", "nobody", "a question"), ("chat", "nobody")):
            said = self.fails(*args)
            self.assertTrue(said.startswith("archivist: ") and said.count("\n") == 1, said)
        self.assertEqual(self.run_cli("ask", "larder").returncode, 2)

    def test_8_no_token_in_any_output(self):
        for slug in ("larder", "bare"):
            token = (self.home / "manager" / "tokens" / f"{slug}.token").read_text().strip()
            self.assertTrue(token)
            self.assertNotIn(token, "".join(self.outputs))


if __name__ == "__main__":
    unittest.main()
