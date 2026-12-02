"""The assistant's graph actions (2026-11-04 owner test): find items by what they are called, move them, unlink,
delete, and never report a change that did not happen."""
import json
import tempfile
import unittest
from pathlib import Path

from archivist import brain, database
from archivist.assistant import actions as act
from archivist.assistant import core
from archivist.brain.seed import seed_if_empty


def call(name, **args):
    return {"id": "c-" + name, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}


class GraphActionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "g.sqlite3"
        database.migrate(self.db)
        self.conn = database.connect(self.db)
        seed_if_empty(self.conn)
        self.job = brain.create_space(self.conn, "Recherche d'emploi")
        self.cv1 = brain.create_note(self.conn, "Résumé de carrière de Pierre-Yves Forget - Français", "Azure, 17 ans.", None, "reference")
        self.cv2 = brain.create_note(self.conn, "Profil professionnel de Pierre-Yves Forget - Français", "Architecte.", None, "reference")
        self.voice = brain.create_note(self.conn, "Deux CV pour Airudi et Beneva", "un pour Airudi, l'autre pour Beneva",
                                       self.job["id"], "note", source="voice")
        self.actions = []

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def run_tool(self, name, **args):
        # Archivist: the chat's tool dispatcher (core.run_tool) stayed in Second Brain GD. This is its branch for the
        # graph actions, as it was there, so the tests below still reach archivist.assistant.actions the same way.
        client, _journal, actions, conn = None, core._journal, self.actions, self.conn
        try:
            if name == "find_items":
                return act.find_items(conn, client, str(args.get("query") or ""), str(args.get("place") or ""))
            if name == "move_items":
                out = act.move_items(conn, client, _journal, actions, [str(i) for i in args.get("items") or []], str(args.get("place") or ""))
            elif name == "unlink_items":
                out = act.unlink_items(conn, client, _journal, actions, str(args.get("item") or ""), str(args.get("other") or ""))
            elif name == "link_items":
                out = act.link_items(conn, client, _journal, actions, str(args.get("item") or ""), str(args.get("other") or ""))
            elif name == "remove_place":
                out = act.remove_place(conn, _journal, actions, str(args.get("place") or ""))
            elif name == "remove_tag":
                out = act.remove_tag(conn, client, _journal, actions, str(args.get("item") or ""), str(args.get("tag") or ""))
            elif name == "trash_items":
                out = act.trash_items(conn, client, _journal, actions, [str(i) for i in args.get("items") or []])
            else:
                raise AssertionError(f"not a graph action: {name}")
        except (brain.NotFound, ValueError) as exc:
            return {"error": str(exc), "changed": 0}
        return out

    def test_find_lists_what_waits_in_the_inbox_with_places(self):
        out = self.run_tool("find_items", place="Inbox")
        titles = [i["title"] for i in out["items"]]
        self.assertIn(self.cv1["title"], titles)
        self.assertNotIn(self.voice["title"], titles)
        self.assertEqual(out["place"], "Inbox")

    def test_move_by_title_moves_exactly_those_and_says_so(self):
        out = self.run_tool("move_items", items=["Résumé de carrière", "profil professionnel de pierre-yves forget"],
                            place="Recherche d’emploi")  # curly apostrophe, partial and lower-case titles
        self.assertEqual(out["changed"], 2)
        self.assertEqual(sorted(out["moved"]), sorted([self.cv1["title"], self.cv2["title"]]))
        self.assertEqual(out["place"], "Projets › Recherche d'emploi")
        for n in (self.cv1, self.cv2):
            self.assertEqual(brain.get_note(self.conn, n["id"])["space_id"], self.job["id"])
        again = self.run_tool("move_items", items=["Résumé de carrière"], place="Recherche d'emploi")
        self.assertEqual((again["changed"], again["already_there"]), (0, [self.cv1["title"]]))
        core.undo(self.conn, self.actions[0]["action_id"])  # each move is undoable
        self.assertEqual(brain.get_note(self.conn, self.actions[0]["note_id"])["space_id"], "inbox")

    def test_unknown_place_moves_nothing_and_lists_the_real_ones(self):
        out = self.run_tool("move_items", items=["Résumé de carrière"], place="Carrière")
        self.assertIn("error", out)
        self.assertIn("Projets › Recherche d'emploi", out["existing_places"])
        self.assertEqual(brain.get_note(self.conn, self.cv1["id"])["space_id"], "inbox")

    def test_ambiguous_and_missing_items_are_reported_not_guessed(self):
        out = self.run_tool("move_items", items=["Pierre-Yves Forget", "Lettre pour Desjardins"], place="Recherche d'emploi")
        self.assertEqual(out["changed"], 0)
        self.assertEqual(len(out["ambiguous"][0]["candidates"]), 2)
        self.assertEqual(out["not_found"], ["Lettre pour Desjardins"])

    def test_unlink_and_undo(self):
        self.run_tool("link_items", item="Deux CV pour Airudi", other="Résumé de carrière")
        self.assertEqual(len(act._link_rows(self.conn, self.voice["id"], self.cv1["id"])), 1)
        out = self.run_tool("unlink_items", item="Deux CV pour Airudi et Beneva", other="Résumé de carrière")
        self.assertEqual(out["changed"], 1)
        self.assertEqual(act._link_rows(self.conn, self.voice["id"], self.cv1["id"]), [])
        core.undo(self.conn, self.actions[-1]["action_id"])
        self.assertEqual(len(act._link_rows(self.conn, self.voice["id"], self.cv1["id"])), 1)

    def test_unlinking_a_written_link_keeps_the_words(self):
        n = brain.create_note(self.conn, "Plan", "Voir [[Deux CV pour Airudi et Beneva]] demain.")
        out = self.run_tool("unlink_items", item="Plan", other="Deux CV pour Airudi et Beneva")
        self.assertEqual(out["changed"], 1)
        self.assertEqual(brain.get_note(self.conn, n["id"])["body"], "Voir Deux CV pour Airudi et Beneva demain.")

    def test_unlinking_items_that_only_share_a_tag_explains_it(self):
        a = brain.create_note(self.conn, "Note A", "x #carriere")  # noqa: F841
        b = brain.create_note(self.conn, "Note B", "y #carriere")
        out = self.run_tool("unlink_items", item="Note A", other="Note B")
        self.assertEqual(out["changed"], 0)
        self.assertEqual(out["shared"]["tags"], ["carriere"])
        self.run_tool("remove_tag", item="Note B", tag="#carriere")
        self.assertNotIn("#carriere", brain.get_note(self.conn, b["id"])["body"])

    def test_trash_and_undo(self):
        out = self.run_tool("trash_items", items=["Deux CV pour Airudi et Beneva"])
        self.assertEqual(out["changed"], 1)
        self.assertNotIn(self.voice["id"], {n["id"] for n in brain.graph(self.conn)["nodes"]})
        core.undo(self.conn, self.actions[-1]["action_id"])
        self.assertIn(self.voice["id"], {n["id"] for n in brain.graph(self.conn)["nodes"]})

    def test_remove_a_place_items_back_in_inbox_and_undo(self):
        area = brain.create_space(self.conn, "Carrière", "area")
        self.conn.execute("UPDATE spaces SET area_id = ? WHERE id = ?", (area["id"], self.job["id"]))
        out = self.run_tool("remove_place", place="recherche d'emploi")
        self.assertEqual((out["changed"], out["removed_place"], out["items_back_in_inbox"]), (1, "Recherche d'emploi", 1))
        self.assertEqual(brain.get_note(self.conn, self.voice["id"])["space_id"], "inbox")
        self.assertNotIn(self.job["id"], {s["id"] for s in brain.list_spaces(self.conn)})
        self.assertEqual(self.run_tool("remove_place", place="Inbox")["changed"], 0)
        gone_area = self.run_tool("remove_place", place="Carrière")
        self.assertEqual(gone_area["changed"], 1)
        core.undo(self.conn, self.actions[0]["action_id"])  # the place and its item come back
        self.assertEqual(brain.get_note(self.conn, self.voice["id"])["space_id"], self.job["id"])
        self.assertIn(self.job["id"], {s["id"] for s in brain.list_spaces(self.conn)})
        core.undo(self.conn, self.actions[1]["action_id"])  # and the project is back under its area
        self.assertEqual(brain.get_space(self.conn, self.job["id"])["area_id"], area["id"])


if __name__ == "__main__":
    unittest.main()
