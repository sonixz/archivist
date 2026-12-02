"""What the manager does inside one Brain since Loop 004: its model key, reading what it holds, its data and its
backups. Real engines, real HTTP; the manager never opens a database.

The key tests use made-up keys and a provider that is a stub on this computer (tools/stub_provider.py): an engine
of these tests has no model until a key is saved, then files with the stand-in model, and cannot reach the real
provider at all (tools/engine_stub_provider.py). So what is exercised is the engine's own key routes, its private
file, the provider's refusal as the engine words it, and the filing of what waited; what is not exercised is the
real provider's answer to a real key.
"""
import json
import os
import unittest
from pathlib import Path

from archivist.manager import core
from archivist.manager.client import EngineClient, EngineError
from archivist.manager.core import Manager
from archivist.manager.registry import ManagerError
from tests.python.manager_support import (ITEMS, UNFILED, ManagerCase, StubKeyCase,
                                          fill, propose, test_environ, wait_until)
from tools.stub_provider import GOOD_KEY, OTHER_GOOD_KEY, WRONG_KEY

KEYS = (GOOD_KEY, OTHER_GOOD_KEY, WRONG_KEY)


def mode(path: Path) -> int:
    return os.stat(path).st_mode & 0o777


def holders(home: Path, secret: str) -> list[str]:
    """The files under a home that hold a secret, the engine's own key file left unopened (it is the one place a
    key belongs, and nothing but the engine reads it)."""
    return [str(p.relative_to(home)) for p in home.rglob("*")
            if p.is_file() and p.parent.name != "secrets" and secret.encode() in p.read_bytes()]


class GuardTests(unittest.TestCase):
    def test_the_bounds_of_a_key_and_the_models_offered_are_the_engine_s(self):
        from archivist.api.key_routes import KeyIn
        from archivist.assistant import llm

        limits = {m.__class__.__name__: m for m in KeyIn.model_fields["api_key"].metadata}
        self.assertEqual((limits["MinLen"].min_length, limits["MaxLen"].max_length), (core.KEY_MIN, core.KEY_MAX))
        self.assertEqual(sorted(core.MODEL_CHOICES), sorted(llm.PRICES))

    def test_the_made_up_keys_are_not_the_shape_of_a_real_one(self):
        for key in KEYS:
            self.assertTrue(key.startswith("stub-"))
            self.assertTrue(core.KEY_MIN <= len(key) <= core.KEY_MAX)


class KeyTests(StubKeyCase, unittest.TestCase):
    said: list[str] = []

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.p = cls.manager.create("Keyed")
        cls.user = cls.manager.add_user("keyed", "Writer", "propose_items", trusted=True)
        cls.said = []

    def keep(self, value):
        """Everything the manager returned or raised in these tests, searched for the keys at the end."""
        self.said.append(value if isinstance(value, str) else json.dumps(value, default=str))
        return value

    def refused(self, fn, *args) -> str:
        with self.assertRaises((ManagerError, EngineError)) as caught:
            fn(*args)
        return self.keep(str(caught.exception) + repr(caught.exception))

    def test_1_a_brain_with_no_key_cannot_file_and_keeps_what_is_proposed_in_the_inbox(self):
        m = self.manager
        st = self.keep(m.key_status("keyed"))
        self.assertEqual((st["can_file"], st["source"], st["key_saved"], st["stand_in"]), (False, "none", False, False))
        self.assertIn("waits in the Inbox", st["words"])
        receipt = propose(self.p.mcp_url, self.user["token"], "Waiting for a key")
        self.assertIn("added to the Inbox", receipt["receipt"])
        row = m.row(m.project("keyed"))
        self.assertEqual((row["items"], row["inbox"], row["model"]), (1, 1, "none"))
        self.assertIn("no key to test", self.refused(m.test_key, "keyed"))
        self.assertIn("no key is saved", self.refused(m.remove_key, "keyed"))
        steps = self.keep(m.next_steps("keyed"))
        self.assertEqual((steps["model"], steps["users"], steps["agent_connected"]), (False, 1, True))

    def test_2_a_wrong_key_is_refused_with_the_provider_s_reason_and_nothing_changes(self):
        m = self.manager
        said = self.refused(m.set_key, "keyed", WRONG_KEY)
        self.assertIn("the key was refused, nothing was saved: OpenAI rejected this key (401)", said)
        self.assertNotIn("\n", said.split("ManagerError")[0])
        self.assertEqual(self.stub.checks[-1][1], 401, "the engine really asked the provider")
        st = self.keep(m.key_status("keyed"))
        self.assertEqual((st["can_file"], st["source"]), (False, "none"))
        self.assertFalse((Path(self.p.folder) / "secrets" / "openai.key").exists())
        self.assertEqual(m.row(m.project("keyed"))["inbox"], 1)
        # what is not a key at all never reaches the engine, and is not repeated
        asked = len(self.stub.checks)
        for bad in ("short", "a key with spaces in it, long enough", "", "x" * 401):
            said = self.refused(m.set_key, "keyed", bad)
            self.assertIn("nothing was saved", said)
            if bad:
                self.assertNotIn(bad, said)
        self.assertEqual(len(self.stub.checks), asked)
        # a body the engine refuses is answered with a list that repeats it: the client keeps none of it
        with self.assertRaises(EngineError) as caught:
            m.client(self.p).set_key("too-short-secret")
        self.assertEqual(caught.exception.status, 422)
        self.assertNotIn("too-short-secret", str(caught.exception))

    def test_3_an_accepted_key_is_saved_in_the_brain_and_what_waited_is_filed(self):
        m = self.manager
        pid = m.project("keyed").pid
        st = self.keep(m.set_key("keyed", f"  {GOOD_KEY}\n"))
        self.assertEqual((st["can_file"], st["source"], st["key_saved"], st["tested"]), (True, "saved", True, True))
        self.assertIn("saved in this Brain", st["words"])
        self.assertEqual(st["stored_in"], str(Path(self.p.folder) / "secrets"))
        self.assertEqual(self.stub.checks[-1][1], 200)
        key_file = Path(self.p.folder) / "secrets" / "openai.key"
        self.assertEqual((mode(key_file), mode(key_file.parent)), (0o600, 0o700))
        self.assertEqual(key_file.stat().st_size, len(GOOD_KEY), "the engine kept it; nothing here opens the file")
        wait_until(lambda: m.row(m.project("keyed"))["inbox"] == 0, 30, what="the Inbox emptying after the key")
        row = m.row(m.project("keyed"))
        self.assertEqual((row["items"], row["model"], row["pid"]), (1, "set", pid), "filed without a restart")
        latest = m.client(self.p).overview()["recent"][0]
        self.assertEqual(latest["title"], "Waiting for a key")
        self.assertNotEqual(latest["place"], "Inbox", "the stand-in filed it in a place")
        test = self.keep(m.test_key("keyed"))
        self.assertEqual((test["ok"], test["message"][:12]), (True, "Key accepted"))
        self.assertEqual(self.keep(m.next_steps("keyed"))["model"], True)

    def test_4_replacing_it_by_a_wrong_key_keeps_the_one_that_works(self):
        m = self.manager
        self.assertIn("OpenAI rejected this key (401)", self.refused(m.set_key, "keyed", WRONG_KEY))
        st = self.keep(m.key_status("keyed"))
        self.assertEqual((st["can_file"], st["source"]), (True, "saved"))
        self.assertTrue(m.test_key("keyed")["ok"], "the earlier key is still the one in use")
        self.assertTrue(self.keep(m.set_key("keyed", OTHER_GOOD_KEY))["tested"])
        self.assertEqual((Path(self.p.folder) / "secrets" / "openai.key").stat().st_size, len(OTHER_GOOD_KEY))

    def test_5_the_model_that_files_can_be_changed(self):
        m = self.manager
        before = m.key_status("keyed")["model"]
        other = next(c for c in core.MODEL_CHOICES if c != before)
        out = self.keep(m.set_model("keyed", other))
        self.assertEqual((out["model"], out["priced"]), (other, True))
        self.assertEqual(m.key_status("keyed")["model"], other)
        self.assertEqual(m.test_key("keyed")["model"], other, "the key is checked against the model that files")
        self.assertFalse(m.set_model("keyed", "a-model-nobody-priced")["priced"])
        self.assertIn("one name without spaces", self.refused(m.set_model, "keyed", "two words"))
        m.set_model("keyed", before)

    def test_6_the_key_is_in_nothing_the_manager_returns_or_writes(self):
        m = self.manager
        self.keep([m.status(), m.environment(), m.row(m.project("keyed")), [vars(p) for p in m.projects()],
                   repr(m.client(self.p)), m.users("keyed"), m.proposals("keyed", "all")])
        everything = "\n".join(self.said)
        self.assertGreater(len(everything), 4000)
        for key in KEYS:
            self.assertNotIn(key, everything)
            self.assertNotIn(key[-12:], everything, "not even its end")
            self.assertEqual(holders(self.home, key), [], "in no file under the home but the engine's own key file")
        written = sorted(str(p.relative_to(self.home / "manager")) for p in (self.home / "manager").rglob("*") if p.is_file())
        self.assertEqual(written, [".lock", "logs/keyed.log", "projects.json", "tokens/keyed.token"],
                         "what the manager wrote: the registry, a log, a token; no file for a key")
        log = m.registry.log_file("keyed").read_text()
        self.assertIn("listening on http://127.0.0.1:", log)
        self.assertNotIn("stub-", log)
        self.assertNotIn("hint", json.dumps(m.key_status("keyed")))

    def test_7_removing_the_key_leaves_the_brain_without_a_model(self):
        m = self.manager
        out = self.keep(m.remove_key("keyed"))
        self.assertEqual((out["removed"], out["can_file"], out["source"], out["stored_in"]), (True, False, "none", None))
        self.assertFalse((Path(self.p.folder) / "secrets" / "openai.key").exists())
        self.assertIn("no key is saved", self.refused(m.remove_key, "keyed"))
        receipt = propose(self.p.mcp_url, self.user["token"], "After the key was removed")
        self.assertIn("added to the Inbox", receipt["receipt"])
        self.assertEqual(m.row(m.project("keyed"))["inbox"], 1)

    def test_8_a_stopped_brain_says_so(self):
        m = self.manager
        m.stop("keyed")
        for fn, args in ((m.key_status, ()), (m.set_key, (GOOD_KEY,)), (m.test_key, ()), (m.remove_key, ()),
                         (m.set_model, ("gpt-4o",))):
            self.assertIn("is stopped: start it first", self.refused(fn, "keyed", *args))


class UnreachableProviderTests(StubKeyCase, unittest.TestCase):
    def test_a_key_the_provider_could_not_check_is_kept_and_said_unconfirmed(self):
        """The engine refuses a key only when the provider rejects it (401, 403). When nothing answers, it keeps
        the key: the manager says the check did not confirm it, in words, and `tested` is false."""
        m = self.manager
        m.create("Offline")
        self.stub.stop()  # nothing listens at the provider's address any more
        st = m.set_key("offline", GOOD_KEY)
        self.assertEqual((st["tested"], st["source"], st["can_file"]), (False, "saved", True))
        self.assertIn("Cannot reach OpenAI", st["check"])
        self.assertNotIn(GOOD_KEY, json.dumps(st))
        test = m.test_key("offline")
        self.assertEqual(test["ok"], False)
        self.assertIn("Cannot reach OpenAI", test["message"])
        m.remove_key("offline")
        type(self).stub = type(self.stub)()  # a stub to stop at the end, like the others
        self.stub.start()


class StandInKeyTests(ManagerCase, unittest.TestCase):
    def test_a_brain_on_the_stand_in_model_says_so_and_has_no_key_to_test(self):
        m = self.manager
        m.create("Standin")
        st = m.key_status("standin")
        self.assertEqual((st["can_file"], st["source"], st["stand_in"], st["key_saved"]), (True, "stand-in", True, False))
        with self.assertRaises(ManagerError) as caught:
            m.test_key("standin")
        self.assertIn("stand-in model, which needs none", str(caught.exception))
        with self.assertRaises(ManagerError):
            m.remove_key("standin")


class LibraryTests(ManagerCase, unittest.TestCase):
    """Reading a Brain: the places by kind, a page of items, one item in full, search. Nothing is changed."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.p = cls.manager.create("Library")
        cls.filled = fill(cls.manager, "library", more=27)
        cls.ids = cls.filled["ids"]

    def test_1_the_places_are_grouped_by_kind_with_their_counts(self):
        places = self.manager.places("library")
        self.assertEqual([g["label"] for g in places["groups"]], ["Projects", "Areas", "Resources", "Archives"])
        by_kind = {g["kind"]: {p["name"]: p["items"] for p in g["places"]} for g in places["groups"]}
        self.assertEqual(by_kind["project"], {"Garden shed": 2})
        self.assertEqual(by_kind["area"], {"Health": 1})
        self.assertEqual(by_kind["resource"]["Recipes"], 28)
        self.assertEqual(by_kind["archive"], {"Old flat": 1})
        self.assertEqual((places["inbox"]["name"], places["inbox"]["items"]), ("Inbox", 1))
        self.assertEqual(places["items"], len(ITEMS) + 1 + 27)
        self.assertEqual(places["items"], self.manager.client(self.p).overview()["items"], "counted as the overview counts")

    def test_2_a_place_gives_its_items_a_page_at_a_time(self):
        m = self.manager
        first = m.items("library", "Recipes")
        self.assertEqual((first["total"], first["page"], first["pages"], len(first["items"])), (28, 1, 2, 25))
        second = m.items("library", "recipes", 2)
        self.assertEqual((second["page"], len(second["items"])), (2, 3))
        titles = [i["title"] for i in first["items"] + second["items"]]
        self.assertEqual(len(set(titles)), 28)
        self.assertIn("Recipes: overnight sourdough", titles)
        self.assertEqual(set(first["items"][0]) >= {"id", "title", "type", "updated", "snippet", "question"}, True)
        by_id = m.items("library", first["place"]["id"])
        self.assertEqual(by_id["total"], 28)
        self.assertEqual(m.items("library", "Recipes", 9)["items"], [], "a page past the end is empty, not an error")
        inbox = m.items("library")
        self.assertEqual([(i["title"], i["question"]) for i in inbox["items"]], [(UNFILED[0], "C'est pour quel projet?")])
        with self.assertRaises(ManagerError) as caught:
            m.items("library", "Nowhere")
        self.assertIn("no place named 'Nowhere'", str(caught.exception))

    def test_3_one_item_in_full_with_who_proposed_it(self):
        m = self.manager
        i = m.item("library", self.ids["Garden shed: paint"])
        self.assertEqual(i["title"], "Garden shed: paint")
        self.assertIn("Garden shed", i["place"])
        self.assertTrue(i["filed"])
        self.assertIn("Two coats of linseed paint", i["text"])
        self.assertEqual((i["proposed_by"], i["origin"]), ("Filler", "agent"))
        self.assertTrue(i["themes"])
        self.assertRegex(i["created_at"], r"^\d{4}-\d\d-\d\dT")
        self.assertIn("classé dans", i["receipt"])
        self.assertEqual({h["author"] for h in i["history"]}, {"assistant", "mcp:Filler"})
        linked = {x["title"] for x in i["links_out"] + i["links_in"]} | {x["title"] for x in i["related"]}
        self.assertTrue(linked, "the stand-in links each item to another, and the engine finds related ones")
        waiting = m.item("library", self.ids[UNFILED[0]])
        self.assertEqual((waiting["filed"], waiting["question"]), (False, "C'est pour quel projet?"))
        for missing in ("0000000000000000", ""):
            with self.assertRaises(ManagerError):
                m.item("library", missing)

    def test_4_search_finds_a_word_of_a_text_and_says_how_it_searched(self):
        m = self.manager
        wait_until(lambda: (m.client(self.p).meaning_status().get("embeddings") or {}).get("available"), 30,
                   what="the stand-in model reading the items")
        found = m.search("library", "linseed")
        self.assertIn("Garden shed: paint", [r["title"] for r in found["results"]])
        hit = next(r for r in found["results"] if r["title"] == "Garden shed: paint")
        self.assertEqual((hit["match"], hit["place"]), ("words", "Garden shed"))
        self.assertIn("[linseed]", hit["snippet"])
        self.assertEqual((found["meaning"], found["note"][:27]), (True, "search by meaning is on: it"))
        self.assertEqual(m.search("library", "zzzzqqqq")["results"][:0], [])
        with self.assertRaises(ManagerError):
            m.search("library", "   ")

    def test_5_reading_changed_nothing(self):
        c = self.manager.client(self.p)
        before = (c.overview()["items"], c.overview()["links"], len(c.timeline(1000)["entries"]),
                  json.dumps(c.note(self.ids["Garden shed: paint"]), sort_keys=True))
        m = self.manager
        m.places("library"), m.items("library", "Recipes", 2), m.item("library", self.ids["Garden shed: paint"])
        m.search("library", "sourdough"), m.next_steps("library"), m.data("library")
        after = (c.overview()["items"], c.overview()["links"], len(c.timeline(1000)["entries"]),
                 json.dumps(c.note(self.ids["Garden shed: paint"]), sort_keys=True))
        self.assertEqual(before, after)
        import inspect
        for name in ("places", "items", "item", "search", "next_steps"):
            source = inspect.getsource(getattr(Manager, name))
            for verb in ('"POST"', '"PUT"', '"PATCH"', '"DELETE"', ".call("):
                self.assertNotIn(verb, source, f"Manager.{name} only reads")
        for name in ("places", "items", "item", "note", "related", "history", "search", "meaning_status"):
            self.assertIn('"GET"', inspect.getsource(getattr(EngineClient, name)), name)

    def test_6_the_read_routes_added_for_the_library(self):
        c = self.manager.client(self.p)
        places = c.places()
        self.assertTrue(all(set(p) == {"id", "name", "kind", "area_id", "items"} for p in places))
        self.assertEqual({p["kind"] for p in places}, {"inbox", "project", "area", "resource", "archive"})
        recipes = next(p for p in places if p["name"] == "Recipes")
        page = c.items(recipes["id"], 2)
        self.assertEqual((page["page"], page["pages"], page["total"], page["page_size"], len(page["items"])), (2, 2, 28, 25, 3))
        self.assertEqual(page["place"], {"id": recipes["id"], "name": "Recipes", "kind": "resource"})
        history = c.history(self.ids["Garden shed: paint"])
        self.assertEqual(history["proposed_by"], "Filler")
        self.assertEqual(history["proposal"]["status"], "applied")
        self.assertEqual([e["what"] for e in history["entries"]], ["filed", "created"], "newest first")
        for path, status in (("/brain/items?place=nowhere", 404), ("/brain/items", 422), ("/brain/items?place=inbox&page=0", 422),
                             ("/brain/items/0000000000000000/history", 404)):
            with self.assertRaises(EngineError) as caught:
                c.call("GET", path)
            self.assertEqual(caught.exception.status, status, path)
        for path in ("/brain/places", "/brain/items?place=inbox", f"/brain/items/{self.ids['Garden shed: paint']}/history"):
            with self.assertRaises(EngineError) as refused:
                EngineClient(self.p.url, "not-the-owner-token-0123456789").call("GET", path)
            self.assertEqual(refused.exception.status, 401, path)
            for method in ("POST", "PUT", "PATCH", "DELETE"):
                with self.assertRaises(EngineError) as closed:
                    c.call(method, path.split("?")[0], {})
                self.assertIn(closed.exception.status, (404, 405), f"{method} {path}: these routes only read")


class DataTests(ManagerCase, unittest.TestCase):
    """The data of a Brain and its backups. The restore is tried on this throwaway Brain only."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.p = cls.manager.create("Vault")
        cls.filled = fill(cls.manager, "vault")

    def test_1_where_the_data_is_and_how_much(self):
        d = self.manager.data("vault")
        self.assertEqual(d["folder"], self.p.folder)
        database = Path(d["database"]["path"])
        self.assertEqual(database, Path(self.p.folder) / "data" / "second_brain.sqlite3")
        self.assertGreaterEqual(d["database"]["bytes"], database.stat().st_size, "the file and what is not yet merged in it")
        self.assertGreater(d["database"]["bytes"], 100_000)
        self.assertEqual(d["counts"]["items"], len(ITEMS) + 1)
        self.assertEqual((d["counts"]["inbox"], d["counts"]["originals"]), (1, 0))
        self.assertGreaterEqual(d["counts"]["places"], 4)
        self.assertGreaterEqual(d["counts"]["links"], 1)
        self.assertGreaterEqual(d["schema_version"], 20)
        self.assertGreater(d["disk_free_bytes"], 0)
        self.assertTrue(d["backups_folder"].startswith(self.p.folder))

    def test_2_a_backup_made_now_is_verified_and_listed(self):
        m = self.manager
        made = m.create_backup("vault")
        self.assertEqual((made["kind"], made["verified"], made["problems"], made["notes"] >= len(ITEMS) + 1),
                         ("manual", True, [], True))
        self.assertTrue(Path(made["path"]).is_dir())
        self.assertGreater(made["bytes"], 100_000)
        listed = m.backups("vault")["backups"]
        self.assertEqual(listed[0]["id"], made["id"], "newest first")
        self.assertIsNone(listed[0]["verified"], "a list says what it knows: not checked again unless asked")
        self.assertEqual(m.backups("vault", verify=True)["backups"][0]["verified"], True)
        self.assertEqual(m.verify_backup("vault", "latest")["verified"], True)
        self.assertEqual(m.verify_backup("vault", made["id"])["id"], made["id"])
        for bad in ("nothing-like-a-backup", "../../etc", ""):
            with self.assertRaises(ManagerError) as caught:
                m.verify_backup("vault", bad)
            self.assertIn("no backup", str(caught.exception))
        type(self).backup_id = made["id"]

    def test_3_a_damaged_backup_is_said_and_not_restored(self):
        m = self.manager
        spare = m.create_backup("vault")
        snapshot = Path(spare["path"]) / "brain.sqlite3"
        with open(snapshot, "r+b") as f:  # the test's own throwaway backup
            f.seek(4096)
            f.write(b"\0" * 64)
        checked = m.verify_backup("vault", spare["id"])
        self.assertEqual(checked["verified"], False)
        self.assertTrue(checked["problems"])
        before = m.client(self.p).overview()["items"]
        with self.assertRaises(ManagerError) as caught:
            m.restore_backup("vault", spare["id"])
        self.assertIn("damaged, nothing was changed", str(caught.exception))
        self.assertEqual(m.client(self.p).overview()["items"], before)

    def test_4_restore_says_what_it_replaces_then_brings_back_what_the_backup_held(self):
        m = self.manager
        c = m.client(self.p, 15.0)
        held = c.overview()["items"]
        added = propose(self.p.mcp_url, self.filled["user"]["token"], "Recipes: written after the backup")
        wait_until(lambda: not c.filing().get("running"), 30, what="the filing to end")
        self.assertEqual(c.overview()["items"], held + 1)
        asked = m.restore_question("vault", self.backup_id)
        self.assertEqual((asked["items_now"], asked["backup"]["id"]), (held + 1, self.backup_id))
        self.assertNotIn("\n", asked["question"])
        self.assertIn(f"It replaces what Vault holds now ({held + 1} items); a safety copy is made first.", asked["question"])
        self.assertEqual(c.overview()["items"], held + 1, "asking changed nothing")
        out = m.restore_backup("vault", self.backup_id)
        self.assertEqual((out["restored"], out["items_now"]), (self.backup_id, held))
        self.assertIn("before-restore", out["safety_copy"])
        with self.assertRaises(ManagerError):
            m.item("vault", added["item"])
        self.assertEqual(m.item("vault", self.filled["ids"]["Garden shed: paint"])["title"], "Garden shed: paint")
        self.assertEqual(m.state(m.project("vault"))["state"], "running", "the engine went on, on the restored data")
        kinds = [b["kind"] for b in m.backups("vault")["backups"]]
        self.assertIn("before-restore", kinds)
        # the safety copy holds what was replaced: restoring it brings the later item back
        back = m.restore_backup("vault", out["safety_copy"])
        self.assertEqual(back["items_now"], held + 1)
        self.assertEqual(m.item("vault", added["item"])["title"], "Recipes: written after the backup")


class PreferenceTests(unittest.TestCase):
    def test_what_the_panel_remembers_is_a_private_file_and_reading_creates_nothing(self):
        import tempfile

        with tempfile.TemporaryDirectory(prefix="archivist-prefs-") as tmp:
            home = Path(tmp) / "home"
            m = Manager(home, test_environ(home))
            self.assertIsNone(m.preference("theme"))
            self.assertEqual(m.preference("theme", "textual-dark"), "textual-dark")
            self.assertFalse(home.exists(), "reading a preference creates nothing")
            m.set_preference("theme", "textual-light")
            self.assertEqual(Manager(home, test_environ(home)).preference("theme"), "textual-light")
            self.assertEqual(mode(home / "manager" / "panel.json"), 0o600)
            (home / "manager" / "panel.json").write_text("not json")
            self.assertIsNone(m.preference("theme"), "a file that cannot be read is no preference")
            m.set_preference("theme", "textual-dark")
            self.assertEqual(m.preference("theme"), "textual-dark")


if __name__ == "__main__":
    unittest.main()
