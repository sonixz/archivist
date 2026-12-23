"""Loop 11: Brain packs — export a selection, import it elsewhere as a layer, switch it off, merge, remove."""
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from archivist import brain, database
from archivist.assistant.llm import FakeChat
from archivist.brain import archivist, meaning, packs
from archivist.brain.seed import seed_brain
from tests.python.engine_process import Engine


def make_brain(path: Path):
    database.migrate(path)
    with database.session(path) as conn:
        seed_brain(conn)
        database.set_setting(conn, "embeddings_model", "fake-embed")
        database.set_setting(conn, "embeddings_status", {"available": True})


class PackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.a, self.b = root / "a.sqlite3", root / "b.sqlite3"
        make_brain(self.a)
        make_brain(self.b)
        self.out = root / "exports"
        client = FakeChat()
        with database.session(self.a) as conn:
            sp = brain.create_space(conn, "Game design", "resource")
            self.n2 = brain.create_note(conn, "Économie", "Ressources rares et échanges #design", sp["id"])["id"]
            self.n1 = brain.create_note(conn, "Boucle de jeu", "Explorer, récolter, construire. Voir [[Économie]] #design", sp["id"])["id"]
            self.other = brain.create_note(conn, "Recette de pain", "Farine et levain")["id"]
            archivist.save_meta(conn, self.n1, summary="Une boucle simple.", themes=["design"], filed=1)
        with database.session(self.a) as conn:
            rows = [dict(r) for r in meaning.pending_notes(conn, "fake-embed")]
            vecs = client.embed("fake-embed", [r["title"] + " " + r["body"] for r in rows])
            meaning.store_notes(conn, "fake-embed", rows, vecs, None)

    def tearDown(self):
        self.tmp.cleanup()

    def export_place(self):
        return packs.export(self.a, {"place": "Game design"}, self.out, "Game design", author="Testeur", licence="CC-BY")

    def test_preview_lists_what_leaves_and_what_never_does(self):
        with database.session(self.a) as conn:
            pv = packs.preview(conn, {"place": "Game design"})
        self.assertEqual(pv["items"], 2)
        self.assertIn("Game design", pv["places"])
        self.assertIn("your API keys", pv["never_included"])

    def test_export_holds_only_the_selection_and_no_private_tables(self):
        res = self.export_place()
        path = Path(res["path"])
        self.assertTrue(path.name.startswith("game-design-") and path.suffix == ".brain")
        with zipfile.ZipFile(path) as z:
            self.assertEqual(set(z.namelist()), {"manifest.json", "data.sqlite"})
            man = json.loads(z.read("manifest.json"))
            data = Path(self.tmp.name) / "peek.sqlite3"
            data.write_bytes(z.read("data.sqlite"))
        self.assertEqual((man["format"], man["counts"]["items"], man["embedding_model"]), ("sbgd-brain-pack", 2, "fake-embed"))
        c = database.connect(data)
        titles = sorted(r["title"] for r in c.execute("SELECT title FROM notes"))
        self.assertEqual(titles, ["Boucle de jeu", "Économie"])  # not the bread recipe, not the guide
        for private in ("application_settings", "assistant_messages", "system_events"):
            self.assertEqual(c.execute(f"SELECT COUNT(*) FROM {private}").fetchone()[0], 0, private)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM note_embeddings").fetchone()[0], 2)
        c.close()

    def test_import_as_a_layer_then_off_on_merge(self):
        res = packs.import_pack(self.b, Path(self.export_place()["path"]))
        self.assertEqual(res["counts"]["items"], 2)
        self.assertEqual(res["counts"]["vectors_copied"], 2)  # same embedding model: vectors reused
        lid = res["layer_id"]
        with database.session(self.b) as conn:
            titles = {n["title"] for n in brain.list_notes(conn)}
            self.assertTrue({"Boucle de jeu", "Économie"} <= titles)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM links WHERE created_by = 'import'").fetchone()[0], 1)
            self.assertEqual(archivist.get_meta(conn, conn.execute("SELECT id FROM notes WHERE title = 'Boucle de jeu'").fetchone()[0])["summary"],
                             "Une boucle simple.")
            packs.set_enabled(conn, lid, False)
            self.assertFalse({"Boucle de jeu"} & {n["title"] for n in brain.list_notes(conn)})
            self.assertNotIn("Game design", [s["name"] for s in brain.list_spaces(conn)])
            packs.set_enabled(conn, lid, True)
            self.assertIn("Boucle de jeu", {n["title"] for n in brain.list_notes(conn)})
            packs.merge(conn, lid)
            self.assertEqual(packs.layers(conn), [])
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM notes WHERE layer_id IS NOT NULL").fetchone()[0], 0)

    def test_reimport_skips_duplicates_and_remove_only_touches_the_layer(self):
        path = Path(self.export_place()["path"])
        first = packs.import_pack(self.b, path)
        again = packs.import_pack(self.b, path)
        self.assertEqual((again["counts"]["items"], again["counts"]["duplicates"]), (0, 2))
        with database.session(self.b) as conn:
            mine = brain.create_note(conn, "Mon idée", "à moi")["id"]
            packs.remove(conn, first["layer_id"])
            titles = {n["title"] for n in brain.list_notes(conn)}
            self.assertNotIn("Boucle de jeu", titles)
            self.assertIn("Mon idée", titles)
            self.assertTrue(brain.get_note(conn, mine))

    def test_damaged_or_foreign_files_are_refused(self):
        path = Path(self.export_place()["path"])
        bad = Path(self.tmp.name) / "bad.brain"
        with zipfile.ZipFile(path) as z, zipfile.ZipFile(bad, "w") as w:
            w.writestr("manifest.json", z.read("manifest.json"))
            w.writestr("data.sqlite", z.read("data.sqlite") + b"tampered")
        with self.assertRaises(packs.PackError) as ctx:
            packs.import_pack(self.b, bad)
        self.assertIn("checksum", str(ctx.exception))
        evil = Path(self.tmp.name) / "evil.brain"
        with zipfile.ZipFile(evil, "w") as w:
            w.writestr("manifest.json", "{}")
            w.writestr("data.sqlite", b"")
            w.writestr("../escape.py", "print(1)")
        with self.assertRaises(packs.PackError):
            packs.import_pack(self.b, evil)
        text = Path(self.tmp.name) / "notes.txt"
        text.write_text("hello")
        with self.assertRaises(packs.PackError):
            packs.import_pack(self.b, text)
        with database.session(self.b) as conn:
            self.assertEqual(packs.layers(conn), [])  # nothing half-imported

    def test_other_embedding_model_leaves_items_to_re_embed(self):
        with database.session(self.b) as conn:
            database.set_setting(conn, "embeddings_model", "another-model")
        res = packs.import_pack(self.b, Path(self.export_place()["path"]))
        self.assertTrue(res["counts"]["re_embed"])
        with database.session(self.b) as conn:
            pending = {r["title"] for r in meaning.pending_notes(conn, "another-model")}
        self.assertTrue({"Boucle de jeu", "Économie"} <= pending)


def rows_of(path: Path) -> dict[str, list]:
    """Every row of every table, to see that nothing moved."""
    conn = database.connect(path)
    try:
        names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
        return {n: [tuple(r) for r in conn.execute(f"SELECT * FROM {n}")] for n in names}
    finally:
        conn.close()


class SameItemTwiceTests(unittest.TestCase):
    """A Brain can hold two items with the same title and text; a pack of it is imported, the item once."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.a, self.b = self.root / "a.sqlite3", self.root / "b.sqlite3"
        make_brain(self.a)
        make_brain(self.b)

    def tearDown(self):
        self.tmp.cleanup()

    def pack(self, records: int) -> Path:
        """Two identical items and a third one, each with a vector; the first `records` of them with an item_meta row."""
        with database.session(self.a) as conn:
            sp = brain.create_space(conn, "Kitchen", "resource")["id"]
            ids = [brain.create_note(conn, t, b, sp)["id"] for t, b in
                   (("Rye bread", "Flour and water"), ("Rye bread", "Flour and water"), ("Soup", "Leeks. See [[Rye bread]]"))]
            for nid in ids[:records]:
                archivist.save_meta(conn, nid, summary="A loaf.", filed=1)
            rows = [dict(r) for r in meaning.pending_notes(conn, "fake-embed") if r["id"] in ids]
            meaning.store_notes(conn, "fake-embed", rows,
                                FakeChat().embed("fake-embed", [r["title"] + " " + r["body"] for r in rows]), None)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM note_related WHERE owner = ? AND other = ?",
                                          ids[:2]).fetchone()[0], 1, "the two are each other's closest idea")
            for nid in ids[:2]:  # the same file behind both
                conn.execute("INSERT INTO sources (id, kind, uri, title, content_hash, status, note_id, created_at, updated_at)"
                             " VALUES (?, 'file', 'rye.txt', 'rye.txt', 'same-text', 'ready', ?, '2026-01-01', '2026-01-01')",
                             ("src-" + nid, nid))
        return Path(packs.export(self.a, {"place": "Kitchen"}, self.root / "out", "Kitchen")["path"])

    def check(self, db: Path, counts: dict, records: int) -> None:
        self.assertEqual({k: counts[k] for k in ("items", "duplicates", "repeated", "vectors_copied")},
                         {"items": 2, "duplicates": 0, "repeated": 1, "vectors_copied": 2})
        with database.session(db) as conn:
            def count(sql: str) -> int:
                return conn.execute(sql).fetchone()[0]
            layer = "(SELECT id FROM notes WHERE layer_id IS NOT NULL)"
            self.assertEqual(count(f"SELECT COUNT(*) FROM {layer}"), 2)
            self.assertEqual(count(f"SELECT COUNT(*) FROM note_embeddings WHERE note_id IN {layer}"), 2)
            self.assertEqual(count(f"SELECT COUNT(*) FROM item_meta WHERE note_id IN {layer}"), records)
            self.assertEqual(count("SELECT COUNT(*) FROM links WHERE created_by = 'import'"), 1)
            self.assertEqual(count("SELECT COUNT(*) FROM note_related WHERE owner = other"), 0, "not related to itself")
            self.assertEqual(count(f"SELECT COUNT(*) FROM sources WHERE note_id IN {layer}"), 1)
            ids = [n["id"] for n in brain.graph(conn)["nodes"]]
            self.assertEqual(len(ids), len(set(ids)), "one node per item")

    def test_twins_with_a_vector_each(self):
        self.check(self.b, packs.import_pack(self.b, self.pack(records=0))["counts"], records=0)

    def test_twins_with_a_vector_and_a_record_each(self):
        self.check(self.b, packs.import_pack(self.b, self.pack(records=2))["counts"], records=1)

    def test_what_was_already_there_and_what_is_repeated_are_told_apart(self):
        path = self.pack(records=2)
        with database.session(self.b) as conn:
            brain.create_note(conn, "Soup", "Leeks. See [[Rye bread]]")
        first = packs.import_pack(self.b, path)["counts"]
        self.assertEqual((first["items"], first["duplicates"], first["repeated"], first["vectors_copied"]), (1, 1, 1, 1))
        again = packs.import_pack(self.b, path)["counts"]
        self.assertEqual((again["items"], again["duplicates"], again["repeated"], again["vectors_copied"]), (0, 3, 0, 0))

    def test_an_import_that_breaks_at_its_end_leaves_the_brain_as_it_was(self):
        path, before = self.pack(records=2), rows_of(self.b)
        with mock.patch.object(packs.database, "record_event", side_effect=RuntimeError("broken")):
            with self.assertRaises(RuntimeError):
                packs.import_pack(self.b, path)
        self.assertEqual(rows_of(self.b), before)

    def test_over_http_on_a_started_engine(self):
        path = self.pack(records=2)
        engine = Engine(self.root / "home").start()
        try:
            out = engine.owner("POST", "/packs/import", {"path": str(path)})
            self.assertEqual((out["counts"]["items"], out["counts"]["repeated"]), (2, 1))
            self.assertEqual([x["items_now"] for x in engine.owner("GET", "/packs/layers")["layers"]], [2])
        finally:
            engine.stop()


class LayerExportTests(unittest.TestCase):
    """What came in as a layer leaves in an export like the rest."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.a, self.b, self.c = (self.root / f"{n}.sqlite3" for n in "abc")
        for db in (self.a, self.b, self.c):
            make_brain(db)
        with database.session(self.a) as conn:
            garden = brain.create_space(conn, "Garden", "area")["id"]
            beds = brain.create_space(conn, "Raised beds", "project")["id"]
            conn.execute("UPDATE spaces SET area_id = ? WHERE id = ?", (garden, beds))
            brain.create_note(conn, "Compost", "Leaves and peelings #soil", garden)
            brain.create_note(conn, "Planks", "Larch. See [[Compost]]", beds)
            nid = brain.create_note(conn, "Loose", "No place yet")["id"]
            archivist.save_meta(conn, nid, summary="Unfiled.")
            conn.execute("INSERT INTO sources (id, kind, uri, title, content_hash, status, note_id, created_at, updated_at)"
                         " VALUES ('src', 'file', 'loose.txt', 'loose.txt', 'some-text', 'ready', ?, '2026-01-01', '2026-01-01')",
                         (nid,))
            rows = [dict(r) for r in meaning.pending_notes(conn, "fake-embed")]
            meaning.store_notes(conn, "fake-embed", rows,
                                FakeChat().embed("fake-embed", [r["title"] + " " + r["body"] for r in rows]), None)
        self.first = Path(packs.export(self.a, {"all": True}, self.root / "out", "First")["path"])

    def there_and_back(self, selection: dict, titles: set[str]) -> dict:
        """Exports from b, checks the file, imports it into c: the items of c that came with it."""
        out = packs.export(self.b, selection, self.root / "out", "Second")
        self.assertEqual(out["manifest"]["counts"]["items"], len(titles))
        with zipfile.ZipFile(out["path"]) as z:
            data = self.root / "peek.sqlite3"
            data.write_bytes(z.read("data.sqlite"))
        conn = database.connect(data)
        try:
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
            for table in ("notes", "spaces"):
                self.assertEqual(conn.execute(f"SELECT COUNT(*) FROM {table} WHERE layer_id IS NOT NULL").fetchone()[0], 0)
        finally:
            conn.close()
        res = packs.import_pack(self.c, Path(out["path"]))
        with database.session(self.c) as conn:
            got = [r[0] for r in conn.execute("SELECT title FROM notes WHERE layer_id = ?", (res["layer_id"],))]
        self.assertEqual(sorted(got), sorted(titles))
        return res["counts"]

    def test_a_brain_that_holds_a_layer_is_exported_whole(self):
        layer = packs.import_pack(self.b, self.first)["layer_id"]
        with database.session(self.b) as conn:
            brain.create_note(conn, "Mine", "Written here")
        before = rows_of(self.b)
        counts = self.there_and_back({"all": True}, {"Compost", "Planks", "Loose", "Mine"})
        self.assertEqual((counts["items"], counts["duplicates"], counts["links"], counts["vectors_copied"]), (4, 0, 1, 3))
        with database.session(self.c) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0], 1)
            area = conn.execute("SELECT a.name FROM spaces p JOIN spaces a ON a.id = p.area_id WHERE p.name = 'Raised beds'")
            self.assertEqual(area.fetchone()[0], "Garden")
        self.assertEqual(rows_of(self.b), before, "the Brain exported keeps its layer")
        with database.session(self.b) as conn:
            self.assertEqual([x["id"] for x in packs.layers(conn)], [layer])

    def test_one_place_of_the_layer(self):
        packs.import_pack(self.b, self.first)
        with database.session(self.b) as conn:
            sid = conn.execute("SELECT id FROM spaces WHERE name = 'Raised beds'").fetchone()[0]
        self.there_and_back({"space_id": sid}, {"Planks"})

    def test_one_item_of_the_layer(self):
        packs.import_pack(self.b, self.first)
        with database.session(self.b) as conn:
            nid = conn.execute("SELECT id FROM notes WHERE title = 'Compost'").fetchone()[0]
        self.there_and_back({"note_ids": [nid]}, {"Compost"})

    def test_an_item_of_the_layer_moved_into_a_place_of_ones_own(self):
        packs.import_pack(self.b, self.first)
        with database.session(self.b) as conn:
            own = brain.create_space(conn, "Own", "resource")["id"]
            conn.execute("UPDATE notes SET space_id = ? WHERE title = 'Loose'", (own,))
        self.there_and_back({"space_id": own}, {"Loose"})

    def test_a_layer_made_from_a_folder(self):
        from archivist.sources import folder_import
        folder = self.root / "notes" / "Trips"
        folder.mkdir(parents=True)
        (folder / "Lisbon.md").write_text("Tram 28", encoding="utf-8")
        (folder / "Porto.md").write_text("After [[Lisbon]]", encoding="utf-8")
        with database.session(self.b) as conn:
            folder_import.run(conn, str(self.root / "notes"))
        self.there_and_back({"all": True}, {"Lisbon", "Porto"})

    def test_a_pack_refers_to_no_table_it_leaves_empty(self):
        """A column added later to an item or a place, that refers to a table a pack does not hold, breaks the export."""
        filled = ("spaces", "notes", "links", "tags", "note_tags", "item_meta", "note_embeddings", "note_related",
                  "sources", "source_chunks", "source_images")
        with database.session(self.b) as conn:
            outside = {(t, r["from"]) for t in filled for r in conn.execute(f"PRAGMA foreign_key_list({t})")
                       if r["table"] not in filled}
        self.assertEqual({t for t, _ in outside}, {"notes", "spaces"})
        self.assertEqual({c for _, c in outside}, set(packs.NOT_COPIED))

    def test_over_http_on_a_started_engine(self):
        engine = Engine(self.root / "home").start()
        try:
            engine.owner("POST", "/packs/import", {"path": str(self.first)})
            out = engine.owner("POST", "/packs/export", {"selection": {"all": True}, "title": "Everything"})
            self.assertEqual(out["manifest"]["counts"]["items"], 3)
        finally:
            engine.stop()
        self.assertEqual(packs.import_pack(self.c, Path(out["path"]))["counts"]["items"], 3)


class OriginalsInPacksTests(unittest.TestCase):
    def test_originals_travel_in_the_pack_and_are_verified(self):
        from archivist.sources import core as sources, originals
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        for d in ("a", "b"):
            (root / d / "data").mkdir(parents=True)
        a, b = root / "a" / "data" / "second_brain.sqlite3", root / "b" / "data" / "second_brain.sqlite3"
        make_brain(a)
        make_brain(b)
        png = Path(__file__).resolve().parent.parent / "fixtures" / "docs" / "sample.png"
        with database.session(a) as conn:
            src = sources.ingest_file(conn, FakeChat(), str(png))
            nid = src["note_id"]
        out = packs.export(a, {"note_ids": [nid]}, root / "out", "Image", include_originals=True)
        self.assertEqual(out["manifest"]["counts"]["originals"], 1)
        res = packs.import_pack(b, Path(out["path"]))
        self.assertEqual(res["counts"]["originals"], 1)
        with database.session(b) as conn:
            rel = conn.execute("SELECT original FROM sources").fetchone()[0]
        self.assertTrue(originals.resolve(root / "b", rel).is_file())
        # a tampered original is refused
        bad = root / "bad.brain"
        with zipfile.ZipFile(out["path"]) as z, zipfile.ZipFile(bad, "w") as w:
            for name in z.namelist():
                w.writestr(name, z.read(name) + (b"x" if name.startswith("originals/") else b""))
        with self.assertRaises(packs.PackError):
            packs.import_pack(b, bad)
        tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
