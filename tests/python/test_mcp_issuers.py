"""Issuers (Loop 014): a token that can only make accesses, and revoke the accesses it made.

Three ways in. The functions, on a database: the bounds, the limit counted in the statement that makes the access
(twelve requests at once), what a revoked issuer leaves. A really started engine, with the requests a program that
gives each agent its own access sends: they work with an issuer's token in place of the owner token, and every other
route of the engine, walked from the application's own list, answers an issuer as it answers a stranger. The
application called in process, for the peer that is not this computer.
"""
import asyncio
import json
import os
import re
import tempfile
import threading
import unittest
from pathlib import Path

from archivist import database
from archivist.mcp import issuers, server
from tests.python.engine_process import OWNER_TOKEN, Engine, EngineCase

MAKE, REVOKE = ("POST", "/mcp/clients"), ("DELETE", "/mcp/clients/{cid}")
REASON = "the tests need something to file"


class IssuerFunctionsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="archivist-test-")
        self.db = Path(self._tmp.name) / "data" / "second_brain.sqlite3"
        database.migrate(self.db)
        self.conn = database.connect(self.db)

    def tearDown(self) -> None:
        self.conn.close()
        self._tmp.cleanup()

    def live(self, cid: str) -> bool:
        return self.conn.execute("SELECT revoked_at FROM mcp_clients WHERE id = ?", (cid,)).fetchone()[0] is None

    def test_an_issuer_has_bounds_and_only_the_hash_of_its_token_is_kept(self):
        made = issuers.create(self.conn, "  the   launcher ", "propose_items", False, 3)
        self.assertTrue(made["token"].startswith("sbiss_"))
        self.assertGreater(len(made["token"]), 40)
        self.assertEqual((made["name"], made["level"], made["direct"], made["max_live"], made["made"], made["live"]),
                         ("the launcher", "propose_items", 0, 3, 0, 0))
        row = dict(self.conn.execute("SELECT * FROM mcp_issuers").fetchone())
        self.assertEqual(row["token_hash"], server._hash(made["token"]))
        self.assertNotIn(made["token"], json.dumps(row))
        listed = issuers.listing(self.conn)
        self.assertEqual([i["id"] for i in listed], [made["id"]])
        self.assertNotIn("token", " ".join(listed[0]), "neither the token nor its hash is in a list")
        found = issuers.for_token(self.conn, made["token"])
        self.assertEqual((found["id"], found["level"], found["direct"], found["max_live"]), (made["id"], "propose_items", 0, 3))
        self.assertEqual(issuers.create(self.conn, "by default")["max_live"], issuers.LIMIT)

    def test_bounds_that_make_no_sense_are_refused(self):
        for args in (("", "read"), ("   ", "read"), ("x", "admin"), ("x", "read", False, 0),
                     ("x", "read", False, issuers.LIMIT_MAX + 1), ("x", "read", False, True), ("x", "read", False, "3")):
            with self.assertRaises(ValueError, msg=args):
                issuers.create(self.conn, *args)
        self.assertEqual(issuers.listing(self.conn), [])

    def test_another_token_is_not_an_issuer(self):
        client = server.create_client(self.conn, "an agent", "propose_changes")
        made = issuers.create(self.conn, "launcher")
        for token in (client["token"], OWNER_TOKEN, "", "sbiss_", "sbiss_this-issuer-was-never-made", made["token"] + "x"):
            self.assertIsNone(issuers.for_token(self.conn, token), token[:8])
        self.assertIsNone(server.client_for_token(self.conn, made["token"]), "an issuer's token is not a client's")

    def test_it_makes_an_access_within_its_level_with_its_trust(self):
        plain = issuers.for_token(self.conn, issuers.create(self.conn, "plain", "propose_items")["token"])
        trusted = issuers.for_token(self.conn, issuers.create(self.conn, "trusted", "propose_changes", True)["token"])
        a = issuers.issue(self.conn, plain, "  session   one ", "propose_items")
        b = issuers.issue(self.conn, plain, "", "read")
        c = issuers.issue(self.conn, trusted, "session three", "propose_items")
        self.assertTrue(a["token"].startswith("sbmcp_"))
        self.assertEqual((a["name"], a["level"], b["name"], b["level"], c["level"]),
                         ("session one", "propose_items", "AI tool", "read", "propose_items"))
        direct = {r["id"]: r["direct"] for r in self.conn.execute("SELECT id, direct FROM mcp_clients")}
        self.assertEqual((direct[a["id"]], direct[b["id"]], direct[c["id"]]), (0, 0, 1))
        self.assertEqual(server.client_for_token(self.conn, a["token"])["id"], a["id"], "the access answers")
        self.assertEqual(issuers.made_by(self.conn)[a["id"]], {"issuer_id": plain["id"], "issuer": "plain"})
        self.assertEqual(issuers.made_by(self.conn)[c["id"]]["issuer"], "trusted")
        mine = issuers.get(self.conn, plain["id"])
        self.assertEqual((mine["made"], mine["live"], mine["refused"]), (2, 2, 0))
        self.assertTrue(mine["last_used"])

    def test_a_wider_level_and_an_unknown_level_are_refused_not_narrowed(self):
        reader = issuers.for_token(self.conn, issuers.create(self.conn, "reader", "read")["token"])
        for level, status in (("propose_items", 403), ("propose_changes", 403), ("admin", 422), ("", 422)):
            with self.assertRaises(issuers.Refused) as caught:
                issuers.issue(self.conn, reader, "x", level)
            self.assertEqual(caught.exception.status, status, level)
        with self.assertRaises(issuers.Refused) as caught:
            issuers.issue(self.conn, reader, "x", "propose_items")
        self.assertIn("up to the level read: propose_items is wider", str(caught.exception))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM mcp_clients").fetchone()[0], 0, "nothing was made")

    def test_the_limit_counts_the_accesses_that_are_live(self):
        who = issuers.for_token(self.conn, issuers.create(self.conn, "two at once", "read", False, 2)["token"])
        one = issuers.issue(self.conn, who, "one", "read")
        issuers.issue(self.conn, who, "two", "read")
        with self.assertRaises(issuers.Refused) as caught:
            issuers.issue(self.conn, who, "three", "read")
        self.assertEqual(caught.exception.status, 429)
        self.assertIn("already has 2 live accesses, its limit", str(caught.exception))
        issuers.revoke_own(self.conn, who, one["id"])
        issuers.issue(self.conn, who, "three", "read")
        got = issuers.get(self.conn, who["id"])
        self.assertEqual((got["made"], got["live"]), (3, 2))
        other = issuers.for_token(self.conn, issuers.create(self.conn, "another", "read", False, 1)["token"])
        issuers.issue(self.conn, other, "its own count", "read")

    def test_twelve_requests_at_once_never_pass_the_limit(self):
        who = issuers.for_token(self.conn, issuers.create(self.conn, "crowd", "read", False, 5)["token"])
        self.conn.commit()
        results: list[str] = []
        gate = threading.Barrier(12)

        def ask(n: int) -> None:
            gate.wait(10)
            try:
                with database.session(self.db) as conn:
                    issuers.issue(conn, who, f"agent {n}", "read")
                results.append("made")
            except issuers.Refused as exc:
                results.append(str(exc.status))

        threads = [threading.Thread(target=ask, args=(n,)) for n in range(12)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(30)
        self.assertEqual((results.count("made"), results.count("429"), len(results)), (5, 7, 12), results)
        got = issuers.get(self.conn, who["id"])
        self.assertEqual((got["made"], got["live"]), (5, 5))

    def test_it_revokes_what_it_made_and_nothing_else(self):
        one = issuers.for_token(self.conn, issuers.create(self.conn, "one")["token"])
        two = issuers.for_token(self.conn, issuers.create(self.conn, "two")["token"])
        mine = issuers.issue(self.conn, one, "mine", "read")
        theirs = issuers.issue(self.conn, two, "theirs", "read")
        owners = server.create_client(self.conn, "the owner's", "read")
        sentences = set()
        for cid in (theirs["id"], owners["id"], "c0000000000", "", "' OR 1=1 --"):
            with self.assertRaises(issuers.Refused) as caught:
                issuers.revoke_own(self.conn, one, cid)
            self.assertEqual(caught.exception.status, 404)
            sentences.add(str(caught.exception))
        self.assertEqual(len(sentences), 1, "one answer, whether an access has this id or not")
        self.assertTrue(self.live(theirs["id"]) and self.live(owners["id"]) and self.live(mine["id"]))
        issuers.revoke_own(self.conn, one, mine["id"])
        self.assertFalse(self.live(mine["id"]))
        issuers.revoke_own(self.conn, one, mine["id"])  # asked again: the same answer, nothing more
        self.assertIsNone(server.client_for_token(self.conn, mine["token"]))

    def test_revoking_an_issuer_revokes_its_live_accesses_unless_they_are_kept(self):
        gone = issuers.create(self.conn, "gone")
        kept = issuers.create(self.conn, "kept")
        g, k = issuers.for_token(self.conn, gone["token"]), issuers.for_token(self.conn, kept["token"])
        g1, g2 = issuers.issue(self.conn, g, "g1", "read"), issuers.issue(self.conn, g, "g2", "read")
        issuers.revoke_own(self.conn, g, g1["id"])
        k1 = issuers.issue(self.conn, k, "k1", "read")
        owners = server.create_client(self.conn, "the owner's", "read")

        self.assertEqual(issuers.revoke(self.conn, gone["id"]),
                         {"revoked": gone["id"], "accesses_revoked": [g2["id"]], "accesses_kept": []})
        self.assertIsNone(issuers.for_token(self.conn, gone["token"]))
        self.assertFalse(self.live(g2["id"]))
        with self.assertRaises(issuers.Refused) as caught:  # a request that was already past the door
            issuers.issue(self.conn, g, "late", "read")
        self.assertEqual(caught.exception.status, 401)

        self.assertEqual(issuers.revoke(self.conn, kept["id"], keep=True),
                         {"revoked": kept["id"], "accesses_revoked": [], "accesses_kept": [k1["id"]]})
        self.assertIsNone(issuers.for_token(self.conn, kept["token"]))
        self.assertTrue(self.live(k1["id"]) and self.live(owners["id"]))
        self.assertEqual(issuers.made_by(self.conn)[k1["id"]]["issuer"], "kept", "who made it is still known")
        self.assertEqual(issuers.listing(self.conn), [])
        self.assertEqual(issuers.revoke(self.conn, kept["id"])["accesses_revoked"], [k1["id"]], "asked again, not kept")
        self.assertIsNone(issuers.revoke(self.conn, "i0000000000"))

    def test_the_manager_s_limits_are_the_engine_s(self):
        from archivist.manager import core
        self.assertEqual((core.ISSUER_LIMIT, core.ISSUER_LIMIT_MAX), (issuers.LIMIT, issuers.LIMIT_MAX))


class IssuerOverHttpTests(EngineCase, unittest.TestCase):
    """One engine with the fake model for the whole class; every test makes its own issuers."""

    def issuer(self, name: str, **bounds) -> dict:
        return self.engine.owner("POST", "/mcp/issuers", {"name": name, **bounds})

    def make(self, token: str, name: str, level: str = "propose_items") -> tuple[int, dict]:
        status, body, _ = self.engine.request("POST", "/mcp/clients", {"name": name, "level": level}, token=token)
        return status, body

    def listed(self, cid: str) -> dict | None:
        return next((c for c in self.engine.owner("GET", "/mcp/clients")["clients"] if c["id"] == cid), None)

    def test_the_two_requests_of_a_program_work_with_an_issuer_s_token(self):
        made = self.issuer("the launcher")
        self.assertTrue(made["token"].startswith("sbiss_"))
        self.assertEqual((made["level"], made["direct"], made["max_live"]), ("propose_items", 0, issuers.LIMIT))
        status, access = self.make(made["token"], "launcher · session #a1b2c3")
        self.assertEqual(status, 200, access)
        self.assertRegex(access["id"], r"^[A-Za-z0-9_-]{1,64}$")
        self.assertTrue(access["token"].startswith("sbmcp_"))
        self.assertEqual((access["name"], access["level"]), ("launcher · session #a1b2c3", "propose_items"))
        self.assertNotIn("token_file", access, "the token of an access an issuer made is in the answer only")
        self.assertFalse((self.engine.home / "mcp" / f"{access['id']}.token").exists())
        # the access is an agent's own: it reads, and what it proposes waits for the owner
        self.assertIn("items", self.engine.tool(access["token"], "overview")["data"])
        out = self.engine.tool(access["token"], "propose_item", title="A tide table", content="High water at six.", reason=REASON)
        self.assertEqual(out["data"]["status"], "pending")
        seen = self.listed(access["id"])
        self.assertEqual((seen["direct"], seen["issuer_id"], seen["issuer"]), (0, made["id"], "the launcher"))
        status, body, _ = self.engine.request("DELETE", f"/mcp/clients/{access['id']}", token=made["token"])
        self.assertEqual((status, body), (200, {"revoked": access["id"]}))
        self.assertEqual(self.engine.rpc(access["token"], "tools/list")[0], 401)
        self.assertIsNone(self.listed(access["id"]))
        status, body, _ = self.engine.request("DELETE", f"/mcp/clients/{access['id']}", token=made["token"])
        self.assertEqual(status, 200, "asked again: the same answer")
        mine = next(i for i in self.engine.owner("GET", "/mcp/issuers")["issuers"] if i["id"] == made["id"])
        self.assertEqual((mine["made"], mine["live"], mine["refused"]), (1, 0, 0))

    def test_its_bounds_hold_and_a_refusal_is_counted(self):
        made = self.issuer("bounded", level="propose_items", max_live=2)
        status, body = self.make(made["token"], "too wide", "propose_changes")
        self.assertEqual(status, 403, body)
        self.assertIn("up to the level propose_items: propose_changes is wider", body["detail"])
        status, body = self.make(made["token"], "no such level", "admin")
        self.assertEqual(status, 422, body)
        status, narrow = self.make(made["token"], "narrower", "read")
        self.assertEqual((status, narrow["level"]), (200, "read"))
        self.assertIn("error", self.engine.tool(narrow["token"], "propose_item", title="x", content="y", reason=REASON),
                      "an access asked at read is a read access")
        status, default = self.engine.request("POST", "/mcp/clients", {"name": "no level given"}, token=made["token"])[:2]
        self.assertEqual((status, default["level"]), (200, "read"), "as with the owner token: read when none is given")
        status, body = self.make(made["token"], "one too many")
        self.assertEqual(status, 429, body)
        self.assertIn("already has 2 live accesses, its limit", body["detail"])
        self.assertEqual(self.engine.request("DELETE", f"/mcp/clients/{narrow['id']}", token=made["token"])[0], 200)
        self.assertEqual(self.make(made["token"], "room again")[0], 200)
        mine = next(i for i in self.engine.owner("GET", "/mcp/issuers")["issuers"] if i["id"] == made["id"])
        self.assertEqual((mine["made"], mine["live"], mine["max_live"]), (3, 2, 2))
        self.assertEqual(mine["refused"], 3, "a wider level, an unknown one, one too many")
        self.assertIn("its limit", mine["last_refusal"])
        self.assertNotIn("sbiss_", json.dumps(mine))

    def test_a_trusted_issuer_makes_trusted_accesses_and_only_the_owner_makes_one(self):
        made = self.issuer("trusted launcher", direct=True)
        self.assertEqual(made["direct"], 1)
        status, access = self.make(made["token"], "a trusted session")
        self.assertEqual(status, 200, access)
        self.assertEqual(self.listed(access["id"])["direct"], 1)
        out = self.engine.tool(access["token"], "propose_item", title="Filed at once", content="No approval.", reason=REASON)
        self.assertEqual(out["data"]["status"], "applied", out)
        plain = self.issuer("plain launcher")
        status, access = self.engine.request("POST", "/mcp/clients", {"name": "wants trust", "level": "propose_items",
                                                                      "direct": True}, token=plain["token"])[:2]
        self.assertEqual((status, self.listed(access["id"])["direct"]), (200, 0), "trust is the issuer's, never asked")
        status, _, _ = self.engine.request("POST", f"/mcp/clients/{access['id']}/level",
                                           {"level": "propose_changes", "direct": True}, token=plain["token"])
        self.assertEqual(status, 401, "an issuer cannot raise what it made")
        seen = self.listed(access["id"])
        self.assertEqual((seen["level"], seen["direct"]), ("propose_items", 0))

    def test_every_other_route_answers_an_issuer_as_it_answers_a_stranger(self):
        """Walked from the application's own list of routes, so a route added later is covered without a line here."""
        from archivist.api.app import create_app
        from archivist.paths import Layout

        with tempfile.TemporaryDirectory(prefix="archivist-test-") as tmp:
            routes = sorted({(m, r.path) for r in create_app(Layout(Path(tmp)), OWNER_TOKEN, "test", 0).routes
                             for m in (getattr(r, "methods", None) or ()) if m not in ("HEAD", "OPTIONS")})
        self.assertGreater(len(routes), 90, "the whole engine, not a few routes")
        self.assertIn(MAKE, routes)
        self.assertIn(REVOKE, routes)
        made = self.issuer("walker")
        victim = self.engine.new_client("not the walker's", "read")
        note = self.engine.owner("POST", "/brain/notes", {"title": "A private note", "body": "Nobody reads this without a token."})
        before = (self.engine.owner("GET", "/mcp/clients"), self.engine.owner("GET", "/mcp/calls/keep"),
                  self.engine.owner("GET", "/brain/notes"))
        ids = {"cid": victim["id"], "iid": made["id"], "note_id": note["id"], "pid": "all", "choice": "approve"}
        opened = []
        for method, path in routes:
            if (method, path) in (MAKE, REVOKE):
                continue
            real = re.sub(r"\{(\w+)(?::\w+)?\}", lambda m: ids.get(m.group(1), "x"), path)
            body = None if method in ("GET", "DELETE") else {"name": "x", "level": "read", "keep_days": 1, "title": "x"}
            stranger = self.engine.request(method, real, body, token=None)[0]
            as_issuer, answer, _ = self.engine.request(method, real, body, token=made["token"])
            self.assertEqual(as_issuer, stranger, f"{method} {path}: {answer}")
            if as_issuer != 401:
                opened.append((method, path, as_issuer))
            self.assertNotIn("Nobody reads this", json.dumps(answer), f"{method} {path}")
        # what is open to an issuer is what is open to anyone: no token is asked there
        self.assertEqual(sorted(p for _, p, _ in opened), sorted(p for m, p in routes if p in ("/health", "/mcp") and m != "POST"),
                         opened)
        after = (self.engine.owner("GET", "/mcp/clients"), self.engine.owner("GET", "/mcp/calls/keep"),
                 self.engine.owner("GET", "/brain/notes"))
        self.assertEqual(before, after, "nothing was read, changed or revoked on the way")
        self.assertEqual(self.engine.rpc(made["token"], "tools/list")[0], 401, "an issuer's token does not open /mcp")
        self.assertEqual(self.engine.rpc(victim["token"], "tools/list")[0], 200)

    def test_it_cannot_revoke_an_access_it_did_not_make(self):
        one, two = self.issuer("one"), self.issuer("two")
        theirs = self.make(two["token"], "of the other issuer", "read")[1]
        owners = self.engine.new_client("of the owner", "read")
        answers = set()
        for cid in (theirs["id"], owners["id"], "c0000000000"):
            status, body, _ = self.engine.request("DELETE", f"/mcp/clients/{cid}", token=one["token"])
            self.assertEqual(status, 404, body)
            answers.add(json.dumps(body, sort_keys=True))
        self.assertEqual(len(answers), 1, "one answer, whether an access has this id or not")
        for token in (theirs["token"], owners["token"]):
            self.assertEqual(self.engine.rpc(token, "tools/list")[0], 200, "still answers")
        self.assertTrue((self.engine.home / "mcp" / f"{owners['id']}.token").exists(), "the owner's file is left alone")
        mine = next(i for i in self.engine.owner("GET", "/mcp/issuers")["issuers"] if i["id"] == one["id"])
        self.assertEqual((mine["refused"], mine["last_refusal"]), (3, "no access made by this issuer has this id"))

    def test_with_the_owner_token_the_two_routes_answer_as_before(self):
        made = self.engine.owner("POST", "/mcp/clients", {"name": "by the owner", "level": "admin"})
        self.assertEqual(sorted(made), ["calls", "created_at", "id", "last_seen", "level", "name", "revoked_at", "token", "token_file"])
        self.assertEqual(made["level"], "read", "an unknown level is read, as it was")
        token_file = Path(made["token_file"])
        self.assertEqual((token_file.read_text(), os.stat(token_file).st_mode & 0o777), (made["token"], 0o600))
        seen = self.listed(made["id"])
        self.assertEqual((seen["issuer_id"], seen["issuer"]), (None, None))
        issued = self.make(self.issuer("for the owner to revoke")["token"], "issued")[1]
        for cid in (made["id"], issued["id"], "c0000000000"):
            self.assertEqual(self.engine.owner("DELETE", f"/mcp/clients/{cid}"), {"revoked": cid})
        self.assertFalse(token_file.exists())
        self.assertEqual(self.engine.rpc(issued["token"], "tools/list")[0], 401, "the owner revokes what an issuer made")

    def test_revoking_an_issuer_refuses_its_token_and_its_accesses_unless_kept(self):
        gone, kept = self.issuer("gone"), self.issuer("kept")
        g1, g2 = self.make(gone["token"], "g1", "read")[1], self.make(gone["token"], "g2", "read")[1]
        k1 = self.make(kept["token"], "k1", "read")[1]
        out = self.engine.owner("DELETE", f"/mcp/issuers/{gone['id']}")
        self.assertEqual((out["revoked"], sorted(out["accesses_revoked"]), out["accesses_kept"]),
                         (gone["id"], sorted([g1["id"], g2["id"]]), []))
        status, body = self.make(gone["token"], "after")
        self.assertEqual((status, body["detail"]), (401, "missing or invalid local API token"), "as any wrong token")
        self.assertEqual(self.engine.request("DELETE", f"/mcp/clients/{g1['id']}", token=gone["token"])[0], 401)
        for access in (g1, g2):
            self.assertEqual(self.engine.rpc(access["token"], "tools/list")[0], 401)
        out = self.engine.owner("DELETE", f"/mcp/issuers/{kept['id']}?accesses=keep")
        self.assertEqual((out["accesses_revoked"], out["accesses_kept"]), ([], [k1["id"]]))
        self.assertEqual(self.make(kept["token"], "after")[0], 401)
        self.assertEqual(self.engine.rpc(k1["token"], "tools/list")[0], 200, "kept: it still answers")
        self.assertEqual(self.listed(k1["id"])["issuer"], "kept", "and the list still says who made it")
        names = [i["name"] for i in self.engine.owner("GET", "/mcp/issuers")["issuers"]]
        self.assertNotIn("gone", names)
        self.assertNotIn("kept", names)
        self.assertEqual(self.engine.request("DELETE", "/mcp/issuers/i0000000000", token=OWNER_TOKEN)[0], 404)
        self.assertEqual(self.engine.request("DELETE", f"/mcp/issuers/{kept['id']}?accesses=all", token=OWNER_TOKEN)[0], 422)

    def test_an_issuer_made_with_bounds_that_make_no_sense_is_refused(self):
        for body in ({}, {"name": ""}, {"name": "x", "level": "admin"}, {"name": "x", "max_live": 0},
                     {"name": "x", "max_live": issuers.LIMIT_MAX + 1}, {"name": "x", "max_live": "3"}, {"name": "x" * 61}):
            status, answer, _ = self.engine.request("POST", "/mcp/issuers", body, token=OWNER_TOKEN)
            self.assertEqual(status, 422, f"{body}: {answer}")
        status, answer, _ = self.engine.request("POST", "/mcp/issuers", {"name": "x", "level": "admin"}, token=OWNER_TOKEN)
        self.assertIn("unknown level 'admin'", answer["detail"])

    def test_the_token_is_in_the_answer_of_its_creation_only(self):
        made = self.issuer("never shown again")
        access = self.make(made["token"], "its access", "read")[1]
        self.make(made["token"], "refused", "propose_changes")
        self.engine.request("DELETE", "/mcp/clients/c0000000000", token=made["token"])
        for path in ("/mcp/issuers", "/mcp/clients", "/mcp/status", "/mcp/calls"):
            answer = json.dumps(self.engine.owner("GET", path))
            self.assertNotIn(made["token"], answer, path)
            self.assertNotIn(server._hash(made["token"]), answer, path)
            self.assertNotIn(access["token"], answer, path)
        self.assertNotIn(made["token"], self.engine.log())
        self.assertNotIn(access["token"], self.engine.log())
        on_disk = b"".join(p.read_bytes() for p in self.engine.home.rglob("*") if p.is_file())
        self.assertNotIn(made["token"].encode(), on_disk, "no file of the data folder holds the issuer's token")
        self.assertIn(server._hash(made["token"]).encode(), on_disk, "its hash is what is kept")
        self.assertNotIn(access["token"].encode(), on_disk, "nor the token of an access it made")


class OwnerTokenShapedLikeAnIssuerTests(unittest.TestCase):
    def test_an_owner_token_that_starts_like_an_issuer_s_is_still_the_owner_s(self):
        with tempfile.TemporaryDirectory(prefix="archivist-test-") as tmp:
            engine = Engine(Path(tmp) / "brain", token="sbiss_owner-token-0123456789abcdef").start()
            try:
                made = engine.owner("POST", "/mcp/clients", {"name": "by the owner", "level": "propose_changes"})
                self.assertEqual(made["level"], "propose_changes", "no bound applies to the owner")
                self.assertIn("token_file", made)
                self.assertEqual(engine.owner("DELETE", f"/mcp/clients/{made['id']}"), {"revoked": made["id"]})
                self.assertEqual(engine.owner("GET", "/mcp/issuers"), {"issuers": []})
            finally:
                engine.stop()


class ForeignPeerTests(unittest.TestCase):
    """An issuer is refused from a peer that is not this computer, like a client on /mcp. Called in process, as an
    ASGI application, with the peer address a remote caller would have."""

    def call(self, peer: str, token: str) -> tuple[int, dict]:
        body = json.dumps({"name": "from afar", "level": "read"}).encode()
        scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST", "scheme": "http",
                 "path": "/mcp/clients", "raw_path": b"/mcp/clients", "query_string": b"", "root_path": "",
                 "headers": [(b"content-type", b"application/json"), (b"authorization", f"Bearer {token}".encode())],
                 "client": (peer, 40000), "server": ("127.0.0.1", 8765)}
        sent: list[dict] = []

        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}

        async def send(message):
            sent.append(message)

        asyncio.run(self.app(scope, receive, send))
        status = next(m["status"] for m in sent if m["type"] == "http.response.start")
        return status, json.loads(b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body"))

    def test_an_issuer_is_refused_from_a_peer_that_is_not_local(self):
        from archivist.api.app import create_app
        from archivist.paths import Layout

        with tempfile.TemporaryDirectory(prefix="archivist-test-") as tmp:
            layout = Layout(Path(tmp))
            database.migrate(layout.database)
            with database.session(layout.database) as conn:
                token = issuers.create(conn, "remote", "read")["token"]
            self.app = create_app(layout, OWNER_TOKEN, "test", 8765)
            for peer in ("203.0.113.9", "10.0.0.5", "192.168.1.20", "::ffff:203.0.113.9"):
                status, body = self.call(peer, token)
                self.assertEqual((status, body["detail"]), (403, "the Brain answers this computer only"), peer)
            with database.session(layout.database) as conn:
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM mcp_clients").fetchone()[0], 0)
            status, body = self.call("127.0.0.1", token)
            self.assertEqual((status, body["level"]), (200, "read"))


if __name__ == "__main__":
    unittest.main()
