"""Which key the archivist spends (ARCHIVIST_KEY_SOURCE), what a start says of it, and a refused key that is repeated
nowhere: not in the answer, not in the engine's log. Every key here is made up, and none leaves: those that would be
sent to the provider are never sent by these tests."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from archivist import config, keystore
from archivist.manager.core import Manager
from archivist.paths import Layout
from tests.python.engine_process import OWNER_TOKEN, Engine

FROM_SHELL = "made-up-shell-key-0123456789"
SAVED = "made-up-saved-key-0123456789"


class SourceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.layout = Layout(Path(tmp.name))

    def environ(self, **values):
        patch = mock.patch.dict(os.environ, values)
        patch.start()
        self.addCleanup(patch.stop)

    def test_brain_leaves_the_shell_s_key_alone(self):
        self.environ(OPENAI_API_KEY=FROM_SHELL, OPENAI_ADMIN_KEY=FROM_SHELL, ARCHIVIST_KEY_SOURCE="brain")
        self.assertEqual(keystore.get(self.layout, "openai"), (None, "none"))
        self.assertEqual(keystore.get(self.layout, "openai_admin"), (None, "none"))
        self.assertIn("OPENAI_API_KEY is set and ignored", keystore.words(self.layout))
        keystore.store(self.layout, "openai", SAVED)
        self.assertEqual(keystore.get(self.layout, "openai"), (SAVED, "file"))
        self.assertTrue(keystore.words(self.layout).startswith("the one saved in this Brain ("))

    def test_without_the_variable_nothing_changes(self):
        self.environ(OPENAI_API_KEY=FROM_SHELL)
        for value in (None, "any", ""):
            with mock.patch.dict(os.environ, {} if value is None else {"ARCHIVIST_KEY_SOURCE": value}):
                self.assertEqual(keystore.get(self.layout, "openai"), (FROM_SHELL, "env"))
        self.assertEqual(keystore.words(self.layout), "from the environment variable OPENAI_API_KEY")

    def test_a_wrong_value_stops_the_start(self):
        self.environ(ARCHIVIST_API_TOKEN=OWNER_TOKEN, ARCHIVIST_KEY_SOURCE="brian", OPENAI_API_KEY=FROM_SHELL)
        with self.assertRaises(config.ConfigError) as bad:
            config.load()
        self.assertEqual(len(bad.exception.problems), 1)
        self.assertTrue(bad.exception.problems[0].startswith("ARCHIVIST_KEY_SOURCE='brian' is not known"))
        self.assertEqual(keystore.get(self.layout, "openai"), (None, "none"), "in doubt, the shell's key is not spent")

    def test_the_manager_does_not_announce_a_key_that_is_ignored(self):
        shell = {"OPENAI_API_KEY": FROM_SHELL}
        self.assertTrue(Manager(self.layout.root, shell).model()["available"])
        model = Manager(self.layout.root, {**shell, "ARCHIVIST_KEY_SOURCE": "brain"}).model()
        self.assertEqual((model["available"], model["source"]), (False, "none"))
        self.assertIn("only the key saved in it", model["words"])


class StartedEngineTests(unittest.TestCase):
    def start(self, **extra) -> Engine:
        tmp = tempfile.TemporaryDirectory(prefix="archivist-key-")
        self.addCleanup(tmp.cleanup)
        engine = Engine(Path(tmp.name) / "brain", fake_model=False, extra_env=extra).start()
        self.addCleanup(engine.stop)
        return engine

    def test_the_first_line_and_the_route_say_where_the_key_comes_from(self):
        engine = self.start(OPENAI_API_KEY=FROM_SHELL, ARCHIVIST_KEY_SOURCE="brain")
        status = engine.owner("GET", "/keys/openai")
        self.assertEqual((status["configured"], status["source"], status["brain_only"]), (False, "none", True))
        engine.stop()
        first = engine.log().splitlines()[0]
        self.assertIn("model key: none, items will wait in the Inbox (OPENAI_API_KEY is set and ignored", first)
        self.assertNotIn(FROM_SHELL[-4:], first)
        keystore.store(Layout(engine.home), "openai", SAVED)
        engine.start()
        self.assertEqual(engine.owner("GET", "/keys/openai")["source"], "file")
        engine.stop()
        self.assertIn("model key: the one saved in this Brain", engine.log())
        self.assertNotIn(SAVED, engine.log())

    def test_a_refused_key_is_repeated_nowhere(self):
        engine = self.start()
        mark = "MADEUP"
        for body in ({"api_key": mark + "-short"}, {"api_key": mark * 100}, mark + "-not-in-an-object-0123456789",
                     [mark], {"api_key": {"value": mark}}, {"api_key": mark + "-line-0123456789\nbreak"},
                     {"api_key": mark + "-with a space-0123456789"}, {"api_key": mark + "-accent-é-0123456789"},
                     {"api_key": mark + "-quote-’-0123456789"}, {"api_key": " " * 30}):
            status, answer, _ = engine.request("PUT", "/keys/openai", body, token=OWNER_TOKEN)
            self.assertEqual(status, 422, (body, answer))
            self.assertNotIn(mark, str(answer))
            self.assertTrue(answer["detail"], "it still says what is wrong")
        # the same rule on another route: a private text too long for its field
        status, answer, _ = engine.request("POST", "/mcp/clients", {"name": mark * 20}, token=OWNER_TOKEN)
        self.assertEqual((status, answer["detail"][0]["loc"], sorted(answer["detail"][0])), (422, ["body", "name"], ["loc", "msg", "type"]))
        self.assertFalse(engine.owner("GET", "/keys/openai")["configured"])
        engine.stop()
        self.assertNotIn(mark, engine.log_path.read_text(encoding="utf-8"))

    def test_a_waiting_proposal_s_receipt_names_no_app(self):
        engine = self.start()
        agent = engine.new_client("Agent", "propose_items")
        receipt = engine.tool(agent["token"], "propose_item", title="t", content="c", reason="r")["data"]["receipt"]
        self.assertRegex(receipt, r"^waiting for the user's approval \(proposal p\w+\); check later with my_proposals$")


if __name__ == "__main__":
    unittest.main()
