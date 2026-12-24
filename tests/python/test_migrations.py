"""The schema is the source's, byte for byte: every Brain records the checksum of each migration it applied and
refuses to open when one differs. The list below was computed from second-brain-gd at 49fdae7
(`git show 49fdae7:engine/database/migrations/<file> | sha256sum`), not from this repository. Archivist's own
migrations start at 0021: once released they never change either."""
import hashlib
import tempfile
import unittest
from pathlib import Path

from archivist import database
from archivist.paths import MIGRATIONS_DIR

SOURCE_COMMIT = "49fdae7"
SOURCE_SHA256 = {
    "0001_initial.sql": "40cdc47a18410205a31bdaffa2eea4a0c9a170369586263863ce30ed56bac960",
    "0002_knowledge.sql": "63b10e14f92f56450cfa2f8dd85b0de842cbe67b02391e0bda92f63d220be487",
    "0003_assistant.sql": "cabd930f40b31c472f07a84e36ce4fce0656bb73c802cfb33e300883c58a5e6f",
    "0004_structure.sql": "889888e51d92afb0f1e415d6d822fac43e15adf0ffc88627ca3953725ecd387d",
    "0005_sources.sql": "622344a54e127f2484290c058f9fd44d1ca9febe6895e5350961526beaa76d40",
    "0006_meaning.sql": "3a540e6307f531dc7f3730a009f83900f818cc9b8c78474b2e05207545e7826b",
    "0007_items.sql": "03aa5e36bc1659165933e76cccc7d889fda67f858baae7416945efd7b6362cf8",
    "0008_packs.sql": "2bef95c533fc8f3fc24754799ef7d823c2f6e443b62bd8404fd21055e9cd8320",
    "0009_originals.sql": "38e5b6679cb3eee22b0e2329d959ede121daa7e304c3266316d80f4a5f4e3746",
    "0010_related_choices.sql": "3cd99d92ca0a439aba9da13037efea3d6f6f0219f5def7d97cc18959acd9fa47",
    "0011_text_engine.sql": "05742b00b30faac5989067135df67e18c551697a8b1c0e338a124ce7fbc99ab7",
    "0012_graph_positions.sql": "c99bbc58422d226b129d8559f310a5041d2e504bf5d7835ddf6b3941862d1fca",
    "0013_source_images.sql": "a724dd92dc45313b306e6f4fcc33fe36afea9db8da17b2b3d892a6f27f27c8d9",
    "0014_missions.sql": "ebb05075204b2724864773773dc108a4c82df9c8a6bebafedd574cb735774059",
    "0015_item_props.sql": "0f7ae791efa4c2c8f092905d0ece7a75bbd13c9bddfa974cba8f5c3d68a7f809",
    "0016_mcp_clients.sql": "0ee87405d7afee562b1b9f19967dcaf6a5cd261f900cc9779c8932a277ad895e",
    "0017_mcp_proposals.sql": "7932ec0466a08a74a9fb41630e793f1589f9a34f195951903713d24170e23119",
    "0018_restore_points.sql": "4bb8ee6b6407b463fbafae7e143c9805bc85a7c2ac49b233137ca3d4bd883b95",
    "0019_mcp_out.sql": "66f0a51d7e5a8645b0750644ad44b2a196b0a008ef337bfca46778629c5040ea",
    "0020_mcp_questions.sql": "d56224fa90b27fc715e07509baf7d5e400ee928003b3fe445050387ba78d6a1c",
}
OWN_SHA256 = {
    "0021_mcp_calls.sql": "01b4e4ca5becb93e932da02f9ead71166dbb9b97c2f4e8d62848e04c98416539",
    "0022_mcp_issuers.sql": "d995212daf556be2309cfd02934b74798e22aa25fd7f22702169572194f737a8",
}
ALL_SHA256 = {**SOURCE_SHA256, **OWN_SHA256}


class MigrationFilesTests(unittest.TestCase):
    def test_the_twenty_migrations_are_the_source_s_byte_for_byte_and_ours_follow(self):
        found = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(MIGRATIONS_DIR.glob("*.sql"))}
        self.assertEqual(len(SOURCE_SHA256), 20)
        self.assertEqual(sorted(found), sorted(ALL_SHA256), "the twenty files and ours, no more, no less")
        self.assertGreater(min(OWN_SHA256), max(SOURCE_SHA256), "ours come after the source's")
        for name, digest in SOURCE_SHA256.items():
            self.assertEqual(found[name], digest, f"{name} differs from the source at {SOURCE_COMMIT}")
        for name, digest in OWN_SHA256.items():
            self.assertEqual(found[name], digest, f"{name} changed: a Brain that applied it would refuse to open")

    def test_the_recorded_checksums_are_these(self):
        """What a Brain stores in schema_migrations is the same hash (line endings normalised, and these are LF)."""
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "data" / "second_brain.sqlite3"
            result = database.migrate(db)
            self.assertEqual(result["schema_version"], 22)
            conn = database.connect(db)
            try:
                rows = {r["name"] + ".sql": r["checksum"] for r in conn.execute("SELECT name, checksum FROM schema_migrations")}
            finally:
                conn.close()
            self.assertEqual(rows, ALL_SHA256)
            again = database.migrate(db)  # a Brain that already has them opens without a migration error
            self.assertEqual((again["schema_version"], again.get("applied", [])), (22, []))

    def test_a_changed_migration_refuses_to_open_an_existing_brain(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "b.sqlite3"
            database.migrate(db)
            edited = Path(tmp) / "migrations"
            edited.mkdir()
            for p in MIGRATIONS_DIR.glob("*.sql"):
                (edited / p.name).write_bytes(p.read_bytes() + (b"\n-- edited\n" if p.name.startswith("0007") else b""))
            with self.assertRaises(database.MigrationError):
                database.migrate(db, edited)


if __name__ == "__main__":
    unittest.main()
