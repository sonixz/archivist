"""The first-run guide: in English, replaced once where the French one was never touched, and none when asked."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from archivist import brain, database
from archivist.assistant.llm import FakeChat
from archivist.brain import archivist, meaning, seed
from tests.python.engine_process import Engine

TITLES = ["Finding things again", "How an agent writes here", "Welcome to this memory"]


def start(db: Path, choice: str = "") -> None:
    """What the engine does with the guide at each start."""
    with mock.patch.dict(os.environ, {"ARCHIVIST_SEED": choice}), database.session(db) as conn:
        seed.seed_for_app(conn)


class GuideTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "brain.sqlite3"
        database.migrate(self.db)

    def french(self) -> None:
        """A Brain as an engine of before left it, with items of its user."""
        with mock.patch.object(seed, "GUIDE", seed.FRENCH_GUIDE):
            start(self.db)
        with database.session(self.db) as conn:
            place = brain.create_space(conn, "Garden", "resource")["id"]
            brain.create_note(conn, "Compost", "Leaves. See [[Welcome to this memory]] and [[Pruning]] #soil", place)
            nid = brain.create_note(conn, "Pruning", "In winter #guide", place)["id"]
            brain.create_note(conn, "Finding things again", "A title of my own")
            archivist.save_meta(conn, nid, summary="When to prune.")
            conn.execute("INSERT INTO tags (name) VALUES ('kept-though-unused')")
            rows = [dict(r) for r in meaning.pending_notes(conn, "fake-embed")]
            meaning.store_notes(conn, "fake-embed", rows,
                                FakeChat().embed("fake-embed", [r["title"] + " " + r["body"] for r in rows]), None)

    def guide(self) -> list[str]:
        with database.session(self.db) as conn:
            return sorted(r[0] for r in conn.execute("SELECT title FROM notes WHERE source = 'seed'"))

    def the_rest(self) -> dict[str, list]:
        """Every row that is not the guide's own (nor the setting that records the replacement)."""
        with database.session(self.db) as conn:
            ids = [r[0] for r in conn.execute("SELECT id FROM notes WHERE source = 'seed'")]
            out = {}
            for (table,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'notes_fts%'"
                                         " AND name NOT LIKE 'chunks_fts%' ORDER BY name").fetchall():
                out[table] = [tuple(r) for r in conn.execute(f"SELECT * FROM {table}")
                              if not any(i in tuple(r) for i in ids) and "guide_replaced_at" not in tuple(r)]
            return out

    def test_a_new_brain_gets_the_guide_in_english(self):
        start(self.db)
        self.assertEqual(self.guide(), TITLES)
        with database.session(self.db) as conn:
            notes = conn.execute("SELECT n.title, n.kind, s.name FROM notes n JOIN spaces s ON s.id = n.space_id ORDER BY 1").fetchall()
            self.assertEqual([tuple(n) for n in notes], [(TITLES[0], "note", "Getting started"),
                                                         (TITLES[1], "note", "Getting started"),
                                                         (TITLES[2], "idea", "Getting started")])
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM links").fetchone()[0], 4)
        start(self.db)
        self.assertEqual(self.guide(), TITLES)

    def test_an_untouched_french_guide_is_replaced_once(self):
        self.french()
        self.assertEqual(len(self.guide()), 5)
        before = self.the_rest()
        start(self.db)
        self.assertEqual(self.guide(), TITLES)
        self.assertEqual(self.the_rest(), before, "nothing else of the Brain moved")
        with database.session(self.db) as conn:
            self.assertEqual({r[0] for r in conn.execute("SELECT s.name FROM notes n JOIN spaces s ON s.id = n.space_id"
                                                         " WHERE n.source = 'seed'")}, {"Getting started"})
            pairs = {tuple(r) for r in conn.execute(
                "SELECT a.title, b.title FROM links l JOIN notes a ON a.id = l.from_note JOIN notes b ON b.id = l.to_note"
                " WHERE a.source = 'seed' AND b.source = 'seed'")}
            self.assertEqual(pairs, {(TITLES[2], TITLES[0]), (TITLES[2], TITLES[1]), (TITLES[0], TITLES[2]), (TITLES[1], TITLES[2])})
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
            hits = [h["title"] for h in brain.search(conn, "revoked token")]
            self.assertEqual(hits, ["How an agent writes here"], "the search by words knows the new notes")
            self.assertEqual([h for h in brain.search(conn, "Bienvenue")], [])
            # one deleted by the user does not come back
            brain.delete_note(conn, conn.execute("SELECT id FROM notes WHERE title = 'Welcome to this memory'").fetchone()[0])
        start(self.db)
        self.assertEqual(self.guide(), TITLES[:2])

    def left_alone(self, change) -> None:
        self.french()
        with database.session(self.db) as conn:
            change(conn, {r["title"]: r["id"] for r in conn.execute("SELECT id, title FROM notes WHERE source = 'seed'")})
        with database.session(self.db) as conn:
            before = list(conn.iterdump())
        start(self.db)
        with database.session(self.db) as conn:
            self.assertEqual(list(conn.iterdump()), before)

    def test_a_french_guide_with_a_note_edited_is_left_alone(self):
        self.left_alone(lambda conn, ids: brain.update_note(conn, ids["Tout faire à la voix"], body="My own words"))

    def test_a_french_guide_with_a_note_deleted_is_left_alone(self):
        self.left_alone(lambda conn, ids: brain.delete_note(conn, ids["Tout faire à la voix"]))

    def test_a_french_guide_with_a_note_in_the_trash_is_left_alone(self):
        self.left_alone(lambda conn, ids: brain.update_note(conn, ids["Retrouver et explorer"], status="archived"))

    def test_a_french_guide_an_item_links_to_is_left_alone(self):
        self.left_alone(lambda conn, ids: brain.create_note(conn, "Mine", "See [[Comment le Brain classe]]"))

    def test_none_starts_with_the_inbox_alone_and_stays_so(self):
        for choice in ("none", "none", ""):
            start(self.db, choice)
            with database.session(self.db) as conn:
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0], 0)
                self.assertEqual([s["name"] for s in brain.list_spaces(conn)], ["Inbox"])

    def test_none_writes_no_guide_over_a_french_one(self):
        self.french()
        start(self.db, "none")
        self.assertEqual(len(self.guide()), 5)

    def test_a_started_engine_with_none(self):
        engine = Engine(Path(self.tmp.name) / "home", extra_env={"ARCHIVIST_SEED": "none"}).start()
        try:
            self.assertEqual(engine.owner("GET", "/brain/notes")["notes"], [])
            self.assertEqual([s["name"] for s in engine.owner("GET", "/brain/spaces")["spaces"]], ["Inbox"])
        finally:
            engine.stop()


if __name__ == "__main__":
    unittest.main()
