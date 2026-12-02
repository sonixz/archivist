import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from archivist import brain, database
from archivist.assistant import core
from archivist.assistant.llm import FakeChat, estimate_cost, make_client
from archivist.brain.seed import seed_if_empty


class AssistantTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "a.sqlite3"
        database.migrate(self.db)
        self.conn = database.connect(self.db)
        seed_if_empty(self.conn)
        self.atlas = brain.create_space(self.conn, "Client Atlas")
        self.client = FakeChat()

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def test_no_key_no_client(self):
        with mock.patch.dict(os.environ, {"SBGD_ASSISTANT_PROVIDER": ""}):
            with self.assertRaises(PermissionError):
                make_client(None)

    def test_classify_applies_and_undoes(self):
        n = brain.create_note(self.conn, "Appeler client atlas demain")
        res = core.classify(self.conn, self.client, n["id"])
        self.assertTrue(res["applied"])
        moved = brain.get_note(self.conn, n["id"])
        self.assertEqual(moved["space_id"], self.atlas["id"])
        self.assertIn("fake", moved["tags"])
        core.undo(self.conn, res["action_id"])
        back = brain.get_note(self.conn, n["id"])
        self.assertEqual((back["space_id"], back["body"]), (brain.INBOX_ID, ""))
        self.assertEqual(core.undo(self.conn, res["action_id"])["undone"], False)

    def test_classify_low_confidence_leaves_note(self):
        n = brain.create_note(self.conn, "Something vague")
        res = core.classify(self.conn, self.client, n["id"])
        self.assertFalse(res["applied"])
        self.assertEqual(brain.get_note(self.conn, n["id"])["space_id"], brain.INBOX_ID)

    def test_cost_estimate(self):
        self.assertAlmostEqual(estimate_cost("gpt-4o-mini", {"prompt_tokens": 1_000_000, "completion_tokens": 0}), 0.15)
        self.assertAlmostEqual(estimate_cost("gpt-6-sol", {"prompt_tokens": 1_000_000, "completion_tokens": 100_000}), 3.0)
        # a dated name is priced as its model (2026-11-05: web search showed "cost unknown" for this one)
        self.assertAlmostEqual(estimate_cost("gpt-4o-mini-2024-07-18", {"prompt_tokens": 1_000_000,
                                                                        "completion_tokens": 0}), 0.15)
        self.assertIsNone(estimate_cost("some-unknown-model", {"prompt_tokens": 10, "completion_tokens": 10}))


if __name__ == "__main__":
    unittest.main()


class StructureToolTests(unittest.TestCase):
    def setUp(self):
        from archivist.brain import structure
        from archivist.brain.seed import seed_all
        self.structure = structure
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "s.sqlite3"
        database.migrate(self.db)
        self.conn = database.connect(self.db)
        seed_all(self.conn)
        self.client = FakeChat()

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def test_grocery_capture_becomes_list_items_and_undo_restores(self):
        n = brain.create_note(self.conn, "acheter lait, pain")
        res = core.classify(self.conn, self.client, n["id"])
        self.assertTrue(res["applied"])
        self.assertEqual(res["proposal"]["checklist_name"], "Épicerie")
        items = [i["text"] for i in self.structure.find_checklist(self.conn, "Épicerie")["items"]]
        self.assertEqual(items, ["lait", "pain"])
        with self.assertRaises(brain.NotFound):
            brain.get_note(self.conn, n["id"])
        back = core.undo(self.conn, res["action_id"])
        self.assertEqual(self.structure.find_checklist(self.conn, "Épicerie")["items"], [])
        self.assertEqual(brain.get_note(self.conn, back["note_id"])["title"], "acheter lait, pain")


class LanguageTests(unittest.TestCase):
    """The FR / EN switch (Loop 26): English is the product's language, French the other choice."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "a.sqlite3"
        database.migrate(self.db)
        self.conn = database.connect(self.db)
        seed_if_empty(self.conn)

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def test_english_by_default_french_on_the_switch(self):
        self.assertEqual(core.ui_language(self.conn), "en")
        self.assertIn("ANGLAIS par défaut", core.language_rule(self.conn))
        self.assertIn("Écris en anglais", core.write_in(self.conn))
        self.assertEqual(core.said(self.conn, "Done.", "C'est fait."), "Done.")
        database.set_setting(self.conn, "ui_language", "fr")
        rule = core.language_rule(self.conn)
        self.assertIn("français québécois naturel par défaut", rule)
        self.assertNotIn("ANGLAIS par défaut", rule)
        self.assertEqual(core.said(self.conn, "Done.", "C'est fait."), "C'est fait.")
