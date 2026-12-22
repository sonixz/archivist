"""The manager with no screen, against really started engines (the fake model): the registry, the ports, start and
stop, engines found again, stale entries, the busy state, a failed start and its reason, adoption in place, the
owner token's privacy, and the engine's routes through the manager's client."""
import hashlib
import json
import os
import signal
import socket
import stat
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path

import psutil

from archivist import paths
from archivist.manager import engines
from archivist.manager.client import EngineClient, EngineError
from archivist.manager.core import LEVELS, Manager, summary
from archivist.manager.registry import ManagerError, Registry, port_is_free, slugify
from tests.python import GUARD_DATA_HOME
from tests.python.engine_process import Engine
from tests.python.manager_support import ManagerCase, mcp, propose, stop_all, test_environ, tool, wait_until


def health(port: int) -> dict:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as resp:
        return json.loads(resp.read())


def mode(path: Path) -> int:
    return stat.S_IMODE(os.stat(path).st_mode)


def everything_under(root: Path) -> dict[str, str]:
    """Every file under a folder with the hash of its content."""
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


class GuardTests(unittest.TestCase):
    def test_the_default_home_of_a_test_run_is_a_throwaway_folder(self):
        self.assertEqual(paths.default_data_dir(), Path(GUARD_DATA_HOME) / "archivist")
        self.assertEqual(Manager().home, Path(GUARD_DATA_HOME) / "archivist")
        real = Path.home() / ".local" / "share"
        self.assertNotIn(real, [Manager().home, *Manager().home.parents])

    def test_names_become_folder_safe_slugs(self):
        self.assertEqual(slugify("Recettes de Noël 2026"), "recettes-de-noel-2026")
        self.assertEqual(slugify("  ../../etc/passwd "), "etc-passwd")
        self.assertEqual(slugify("///"), "")

    def test_the_levels_are_the_engine_s(self):
        from archivist.mcp.server import LEVELS as engine_levels
        self.assertEqual(LEVELS, engine_levels)


def _binds(sock: socket.socket, port: int) -> bool:
    try:
        sock.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False


class ProjectsTests(ManagerCase, unittest.TestCase):
    """Two projects on one home: folders, ports, tokens, start, stop, found again."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.alpha = cls.manager.create("Alpha notes")
        cls.beta = cls.manager.create("Beta")

    def token(self, slug: str) -> str:
        return self.manager.registry.read_token(slug)

    def test_1_each_project_has_its_folder_its_port_and_a_running_engine(self):
        a, b = self.alpha, self.beta
        self.assertEqual((a.slug, a.name, b.slug), ("alpha-notes", "Alpha notes", "beta"))
        self.assertEqual(Path(a.folder), self.home / "brains" / "alpha-notes")
        self.assertEqual(Path(b.folder), self.home / "brains" / "beta")
        self.assertNotEqual(a.port, b.port)
        for p in (a, b):
            self.assertTrue((Path(p.folder) / "data" / "second_brain.sqlite3").is_file())
            self.assertEqual(health(p.port)["instance_id"], p.instance_id)
            self.assertEqual(self.manager.state(p)["state"], "running")
        rows = {r["slug"]: r for r in self.manager.status()["projects"]}
        self.assertEqual(rows["alpha-notes"]["state"], "running")
        self.assertEqual((rows["beta"]["address"], rows["beta"]["port"]), ("127.0.0.1", b.port))
        self.assertEqual((rows["beta"]["items"], rows["beta"]["inbox"], rows["beta"]["proposals_waiting"]), (0, 0, 0))
        self.assertGreater(rows["beta"]["memory_bytes"], 1_000_000)
        self.assertEqual(rows["beta"]["model"], "stand-in")

    def test_1_names_are_checked(self):
        with self.assertRaisesRegex(ManagerError, "already exists"):
            self.manager.create("alpha NOTES")
        with self.assertRaisesRegex(ManagerError, "needs a name"):
            self.manager.create("  ?? ")
        with self.assertRaisesRegex(ManagerError, "no project named"):
            self.manager.project("gamma")
        self.assertEqual(self.manager.project("ALPHA NOTES").slug, "alpha-notes")

    def test_2_every_engine_listens_on_the_loopback_address_only(self):
        for p in (self.alpha, self.beta):
            listening = [c.laddr for c in psutil.Process(p.pid).net_connections(kind="inet") if c.status == psutil.CONN_LISTEN]
            self.assertEqual([(a.ip, a.port) for a in listening], [("127.0.0.1", p.port)])
            self.assertEqual(self.manager.client(p).system_status()["api"]["host"], "127.0.0.1")

    def test_2_the_owner_token_is_private_and_appears_nowhere(self):
        reg = self.manager.registry
        a_token, b_token = self.token("alpha-notes"), self.token("beta")
        self.assertEqual(len(a_token), 64)
        self.assertNotEqual(a_token, b_token)
        for slug in ("alpha-notes", "beta"):
            self.assertEqual(mode(reg.token_file(slug)), 0o600)
            self.assertEqual(mode(reg.log_file(slug)), 0o600)
        self.assertEqual(mode(reg.tokens), 0o700)
        self.assertEqual(mode(reg.dir), 0o700)
        self.assertEqual(mode(reg.file), 0o600)
        # the token is in its own file and nowhere else under the home, and in nothing the manager returns
        said = json.dumps([self.manager.status(), self.manager.environment(), self.manager.users("alpha-notes"),
                           self.manager.proposals("alpha-notes"), [vars(p) for p in self.manager.projects()],
                           repr(self.manager.client(self.alpha))], default=str)
        for token in (a_token, b_token):
            self.assertNotIn(token, said)
            holders = [str(p.relative_to(self.home)) for p in self.home.rglob("*")
                       if p.is_file() and token.encode() in p.read_bytes()]
            self.assertEqual(len(holders), 1, holders)
            self.assertTrue(holders[0].startswith("manager/tokens/"))
        # it is the engine's owner token for real: the engine refuses anything else
        self.assertEqual(self.manager.client(self.alpha).clients(), [])
        with self.assertRaises(EngineError) as refused:
            EngineClient(self.alpha.url, "not-the-owner-token-0123456789").clients()
        self.assertEqual(refused.exception.status, 401)

    def test_3_another_manager_finds_the_engines_again(self):
        again = Manager(self.home, test_environ(self.home))
        found = {p.slug: p for p in again.projects()}
        self.assertEqual({s: p.port for s, p in found.items()}, {"alpha-notes": self.alpha.port, "beta": self.beta.port})
        self.assertEqual([again.state(p)["state"] for p in found.values()], ["running", "running"])
        self.assertEqual(again.start("beta")["state"], "running", "starting a running Brain starts nothing")
        self.assertEqual(again.project("beta").pid, self.beta.pid)

    def test_4_stop_frees_the_port_and_start_reuses_it_with_the_data(self):
        m = self.manager
        user = m.add_user("beta", "writer", "propose_items", trusted=True)
        receipt = propose(self.beta.mcp_url, user["token"], "Kept across a stop")
        self.assertEqual(receipt["status"], "applied", receipt)
        before, old_token, old_pid = m.row(m.project("beta")), self.token("beta"), m.project("beta").pid
        self.assertEqual(before["items"], 1)
        out = m.stop("beta")
        self.assertEqual((out["stopped"], out["forced"], out["pid"]), (True, False, old_pid))
        self.assertFalse(psutil.pid_exists(old_pid) and psutil.Process(old_pid).status() != psutil.STATUS_ZOMBIE)
        self.assertTrue(port_is_free(self.beta.port))
        self.assertIsNone(self.token("beta"), "the token dies with the engine")
        self.assertEqual(m.state(m.project("beta"))["state"], "stopped")
        self.assertEqual(m.stop("beta")["stopped"], False)
        with self.assertRaisesRegex(ManagerError, "is stopped: start it first"):
            m.users("beta")
        self.assertEqual(m.start("beta")["state"], "running")
        now = m.project("beta")
        self.assertEqual(now.port, self.beta.port)
        self.assertNotEqual(now.pid, old_pid)
        self.assertNotEqual(self.token("beta"), old_token, "a new owner token at each start")
        self.assertEqual(m.row(now)["items"], 1)
        self.assertEqual(tool(now.mcp_url, user["token"], "recent")["items"][0]["title"], "Kept across a stop")
        type(self).beta = now

    def test_5_an_engine_that_died_is_said_and_not_trusted(self):
        m = self.manager
        gamma = m.create("Gamma")
        os.kill(gamma.pid, signal.SIGKILL)  # this pid only: the engine this test started
        wait_until(lambda: not engines.alive(gamma.pid, gamma.pid_started), what="the engine's end")
        st = m.state(m.project("gamma"))
        self.assertEqual(st["state"], "stopped")
        self.assertIn(f"its engine (pid {gamma.pid}) is gone and was not stopped from here", st["note"])
        self.assertIsNone(m.project("gamma").pid, "the stale pid is forgotten")
        self.assertIsNone(self.token("gamma"))
        self.assertIn("gone", m.state(m.project("gamma"))["note"], "the note stays until the next start")
        # the port taken by something else: said while stopped, and the start refuses with the reason
        with socket.socket() as squatter:
            squatter.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            # a killed engine's main thread can be gone a moment before the system has closed its listening socket
            # (seen on the CI machines, never locally): wait for the port instead of taking it at once
            wait_until(lambda: _binds(squatter, gamma.port), what="the dead engine's port to be free")
            squatter.listen(1)
            self.assertIn(f"port {gamma.port} is used by another program", m.state(m.project("gamma"))["note"])
            with self.assertRaisesRegex(ManagerError, f"port {gamma.port} is used by another program"):
                m.start("gamma")
            failed = m.state(m.project("gamma"))
            self.assertEqual(failed["state"], "failed")
            self.assertIn("used by another program", failed["reason"])
            moved = m.start("gamma", new_port=True)
            self.assertEqual(moved["state"], "running")
            self.assertNotEqual(m.project("gamma").port, gamma.port)
        self.assertIsNone(m.state(m.project("gamma"))["note"])
        m.stop("gamma")

    def test_5_a_pid_given_to_another_program_is_not_ours(self):
        m = self.manager
        delta = m.create("Delta", start=False)
        self.assertEqual(m.state(delta)["state"], "stopped")
        # the registry claims this test's own pid, with another start time: alive, but not the engine
        m.registry.update("delta", pid=os.getpid(), pid_started=engines.process_mark(os.getpid()) - 5000, instance_id="x")
        st = m.state(m.project("delta"))
        self.assertEqual(st["state"], "stopped")
        self.assertEqual(m.stop("delta")["stopped"], False, "and nothing is sent to that pid")
        self.assertTrue(engines.alive(os.getpid(), engines.process_mark(os.getpid())))
        self.assertEqual(engines.process_mark(self.alpha.pid), self.alpha.pid_started,
                         "the mark of a process does not move with the machine's clock")
        # a live engine of ours whose port answers with another instance id: not running, with the reason
        m.registry.update("delta", pid=self.alpha.pid, pid_started=self.alpha.pid_started, instance_id="not-this-one",
                          port=self.alpha.port)
        st = m.state(m.project("delta"))
        self.assertEqual(st["state"], "failed")
        self.assertIn("another Archivist engine", st["reason"])
        m.registry.update("delta", pid=None, pid_started=None, instance_id=None)
        self.assertEqual(m.remove("delta")["removed"], "delta")

    def test_6_a_start_that_fails_gives_the_engine_s_own_reason(self):
        m = self.manager
        broken = m.create("Broken", start=False)
        (Path(broken.folder) / "data").write_text("a file where the engine wants a folder")
        with self.assertRaisesRegex(ManagerError, r"stopped while starting \(exit 3\): cannot open the data folder"):
            m.start("broken")
        st = m.state(m.project("broken"))
        self.assertEqual(st["state"], "failed")
        self.assertIn("cannot open the data folder", st["reason"])
        self.assertIsNone(m.project("broken").pid)
        self.assertIsNone(self.token("broken"))
        self.assertEqual(summary([m.row(m.project("broken"))], m.model())["failed"], 1)
        (Path(broken.folder) / "data").unlink()
        self.assertEqual(m.start("broken")["state"], "running")
        self.assertIsNone(m.project("broken").last_error)
        m.stop("broken")

    def test_7_remove_takes_a_project_off_the_list_and_keeps_its_data(self):
        m = self.manager
        eps = m.create("Epsilon")
        with self.assertRaisesRegex(ManagerError, "is running: stop it first"):
            m.remove("epsilon")
        m.stop("epsilon")
        files = everything_under(Path(eps.folder))
        out = m.remove("epsilon")
        self.assertEqual(out, {"removed": "epsilon", "data_kept_in": eps.folder})
        self.assertNotIn("epsilon", [p.slug for p in m.projects()])
        self.assertEqual(everything_under(Path(eps.folder)), files)
        with self.assertRaisesRegex(ManagerError, "already holds something"):
            m.create("Epsilon")

    def test_8_the_environment_says_where_things_are_and_never_a_key(self):
        e = self.manager.environment()
        self.assertEqual(e["home"], str(self.home))
        self.assertGreater(e["home_size_bytes"], 100_000)
        self.assertRegex(e["python"], r"^3\.1[23]\.")
        self.assertEqual(e["address"], "127.0.0.1")
        self.assertIn(self.alpha.port, [p["port"] for p in e["ports"] if p["listening"]])
        self.assertEqual(e["model"]["source"], "stand-in")
        secret = "sk-test-not-a-real-key-0123456789"
        with_key = Manager(self.home, {"PATH": os.environ.get("PATH", ""), "OPENAI_API_KEY": secret})
        self.assertEqual((with_key.model()["available"], with_key.model()["source"]), (True, "environment"))
        self.assertNotIn(secret, json.dumps(with_key.environment(with_size=False)))
        self.assertNotIn(secret[-4:], json.dumps(with_key.environment(with_size=False)))
        self.assertEqual(Manager(self.home, {}).model()["available"], False)


class LoopbackTests(unittest.TestCase):
    def test_no_variable_of_the_shell_can_change_the_address_or_the_folder(self):
        with tempfile.TemporaryDirectory(prefix="archivist-manager-") as tmp:
            home = Path(tmp) / "home"
            hostile = test_environ(home, ARCHIVIST_HOST="0.0.0.0", SBGD_HOST="0.0.0.0", ARCHIVIST_PORT="1",
                                   ARCHIVIST_HOME="/nowhere", ARCHIVIST_API_TOKEN="chosen-by-the-shell-0123456789",
                                   SBGD_API_TOKEN="chosen-by-the-shell-0123456789")
            m = Manager(home, hostile)
            try:
                p = m.create("Fenced")
                env = engines.engine_environment(p, "t" * 64, "i", hostile)
                self.assertEqual((env["ARCHIVIST_HOST"], env["ARCHIVIST_HOME"], env["ARCHIVIST_PORT"]),
                                 ("127.0.0.1", p.folder, str(p.port)))
                self.assertNotIn("SBGD_HOST", env)
                self.assertNotIn("SBGD_API_TOKEN", env)
                self.assertEqual(m.client(p).system_status()["api"]["host"], "127.0.0.1")
                self.assertNotEqual(m.registry.read_token("fenced"), "chosen-by-the-shell-0123456789")
                listening = [c.laddr.ip for c in psutil.Process(p.pid).net_connections(kind="inet")
                             if c.status == psutil.CONN_LISTEN]
                self.assertEqual(listening, ["127.0.0.1"])
            finally:
                stop_all(m)

    def test_no_function_of_the_manager_takes_an_address(self):
        import inspect

        from archivist.manager import core, registry
        for module in (core, engines, registry):
            for name, fn in inspect.getmembers(module, inspect.isfunction):
                self.assertNotIn("host", inspect.signature(fn).parameters, f"{module.__name__}.{name}")
        for name, fn in inspect.getmembers(Manager, inspect.isfunction):
            self.assertNotIn("host", inspect.signature(fn).parameters, name)


class UsersAndProposalsTests(ManagerCase, unittest.TestCase):
    """One Brain: users, their calls, proposals approved and rejected, and the engine's read routes."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.p = cls.manager.create("Work")

    def test_1_a_user_gets_a_token_once_and_revoking_refuses_it_at_once(self):
        m = self.manager
        with self.assertRaisesRegex(ManagerError, "unknown level"):
            m.add_user("work", "x", "admin")
        user = m.add_user("work", "  Reading   agent ", "read")
        self.assertEqual((user["name"], user["level"], user["trusted"]), ("Reading agent", "read", False))
        self.assertTrue(user["token"].startswith("sbmcp_"))
        block = json.loads(user["configuration"])
        self.assertEqual(block["mcpServers"]["archivist-work"], {
            "type": "http", "url": f"http://127.0.0.1:{self.p.port}/mcp",
            "headers": {"Authorization": f"Bearer {user['token']}"}})
        # the same as one line to paste in a shell, for the two agents that were tried
        url = f"http://127.0.0.1:{self.p.port}/mcp"
        self.assertEqual(user["commands"]["claude"],
                         f'claude mcp add --transport http archivist-work {url} --header "Authorization: Bearer {user["token"]}"')
        self.assertEqual(user["commands"]["codex"].splitlines(),
                         [f"export ARCHIVIST_TOKEN={user['token']}",
                          f"codex mcp add archivist-work --url {url} --bearer-token-env-var ARCHIVIST_TOKEN"])
        listed = m.users("work")
        self.assertEqual([(u["id"], u["name"]) for u in listed], [(user["id"], "Reading agent")])
        self.assertNotIn(user["token"], json.dumps(listed), "the token is shown once, never listed")
        status, body = mcp(self.p.mcp_url, user["token"], "tools/list")
        self.assertEqual(status, 200)
        self.assertNotIn("propose_item", [t["name"] for t in body["result"]["tools"]])
        changed = m.set_user("work", "reading agent", level="propose_items", trusted=True)
        self.assertEqual((changed["level"], changed["trusted"]), ("propose_items", True))
        self.assertEqual(m.set_user("work", user["id"], trusted=False)["trusted"], False)
        self.assertEqual(tool(self.p.mcp_url, user["token"], "overview")["items"], 0)
        self.assertEqual(m.revoke_user("work", "Reading agent"), {"revoked": user["id"], "name": "Reading agent"})
        self.assertEqual(mcp(self.p.mcp_url, user["token"], "tools/list")[0], 401)
        self.assertEqual(m.users("work"), [])
        with self.assertRaisesRegex(ManagerError, "no user"):
            m.revoke_user("work", "Reading agent")

    def test_2_a_proposal_waits_is_approved_with_a_receipt_or_rejected_with_no_item(self):
        m = self.manager
        user = m.add_user("work", "Proposer")
        self.assertEqual(user["level"], "propose_items")
        first = propose(self.p.mcp_url, user["token"], "Sourdough starter", reason="the owner bakes on Sundays",
                        suggested_place="Recipes")
        second = propose(self.p.mcp_url, user["token"], "A thing nobody wants")
        self.assertEqual((first["status"], second["status"]), ("pending", "pending"))
        waiting = {w["id"]: w for w in m.proposals("work")}
        self.assertEqual(set(waiting), {first["proposal"], second["proposal"]})
        w = waiting[first["proposal"]]
        self.assertEqual((w["who"], w["why"], w["title"]), ("Proposer", "the owner bakes on Sundays", "Sourdough starter"))
        self.assertIn("Sourdough starter", w["what"])
        self.assertEqual(m.row(self.p)["proposals_waiting"], 2)
        self.assertEqual(m.status()["summary"]["proposals_waiting"], 2)
        approved = m.decide("work", first["proposal"], "approve")
        self.assertEqual(approved["status"], "applied")
        self.assertTrue(approved["receipt"] and approved["item"])
        rejected = m.decide("work", second["proposal"], "reject")
        self.assertEqual((rejected["status"], rejected["receipt"], rejected["item"]), ("rejected", "rejected by the user", None))
        with self.assertRaisesRegex(ManagerError, "no waiting proposal"):
            m.decide("work", first["proposal"], "approve")
        with self.assertRaisesRegex(ManagerError, "no waiting proposal"):
            m.decide("work", "p-unknown", "reject")
        self.assertEqual(m.proposals("work"), [])
        c = m.client(self.p)
        wait_until(lambda: not c.filing()["running"], what="the end of the filing")
        over = c.overview()
        self.assertEqual(over["items"], 1)
        self.assertEqual([i["title"] for i in over["recent"]], ["Sourdough starter"])
        self.assertEqual(over["proposals_waiting"], 0)
        done = {d["id"]: d for d in m.proposals("work", "all")}
        self.assertEqual(done[second["proposal"]]["status"], "rejected")
        self.assertNotIn("is filing it", done[first["proposal"]]["receipt"], "the receipt says where the item went")

    def test_3_the_read_routes_added_for_the_panel(self):
        c = self.manager.client(self.p)
        over = c.overview()
        self.assertEqual(sorted(over), ["inbox", "inbox_items", "items", "links", "places", "proposals_waiting", "recent", "themes"])
        self.assertTrue(all(set(pl) == {"id", "name", "kind", "items"} for pl in over["places"]))
        # GET /brain/briefing records a visit and answers the one before; the overview must record none
        c.call("GET", "/brain/briefing")
        time.sleep(1.2)
        between = c.call("GET", "/health", auth=False)["time"]
        time.sleep(1.2)
        c.overview()
        self.assertLess(c.call("GET", "/brain/briefing")["previous_visit_at"], between, "the overview recorded no visit")
        usage = c.usage()
        self.assertEqual(usage["day"], time.strftime("%Y-%m-%d", time.gmtime()))
        self.assertGreaterEqual(usage["calls"], 1, "the filing of test 2 was one model call")
        # the day's sum counts every call, the vectors too (Loop 007): the stand-in's 100 tokens are the filing's
        filing = next(k for k in c.call("GET", "/assistant/costs?days=1")["by_kind"] if k["kind"] == "filing")
        self.assertGreaterEqual(filing["calls"], 1)
        self.assertEqual(filing["prompt_tokens"], 100 * filing["calls"])
        self.assertGreaterEqual(usage["prompt_tokens"], filing["prompt_tokens"])
        self.assertEqual((usage["estimated_cost_usd"], usage["unpriced"]), (0.0, 0), "the stand-in costs nothing")
        self.assertEqual(c.usage("1999-01-01")["calls"], 0)
        with self.assertRaises(EngineError) as bad:
            c.usage("yesterday")
        self.assertEqual(bad.exception.status, 422)
        calls = c.calls()
        self.assertEqual((calls["kept"], calls["keep_days"]), (len(calls["calls"]), 90))
        self.assertGreaterEqual(len(calls["calls"]), 3)
        newest = calls["calls"][0]
        self.assertEqual(set(newest) >= {"client", "tool", "ms", "ok", "at"}, True)
        self.assertGreaterEqual(newest["at"], calls["calls"][-1]["at"], "newest first")
        self.assertNotIn("hint", c.key_status())
        self.assertEqual(c.assistant_status()["provider"], "fake")
        journal = c.timeline()
        self.assertTrue(any(e["author"] == "mcp:Proposer" for e in journal["entries"]), journal["entries"][:3])
        for path in ("/brain/overview", "/assistant/usage", "/mcp/calls"):
            with self.assertRaises(EngineError) as refused:
                EngineClient(self.p.url, "not-the-owner-token-0123456789").call("GET", path)
            self.assertEqual(refused.exception.status, 401, path)


class BusyTests(ManagerCase, unittest.TestCase):
    """The engine answers nobody while it files a trusted client's proposal: that is « busy », not « stopped »."""

    EXTRA_ENV = {"ARCHIVIST_FAKE_DELAY_MS": "5000"}

    def test_a_brain_that_is_filing_is_busy_then_running_again(self):
        m = self.manager
        p = m.create("Slow")
        user = m.add_user("slow", "Trusted", "propose_items", trusted=True)
        got: dict = {}
        sender = threading.Thread(target=lambda: got.update(propose(p.mcp_url, user["token"], "Filed slowly", timeout=60)))
        sender.start()
        try:
            started = time.monotonic()
            seen = wait_until(lambda: (lambda st: st if st["state"] == "busy" else None)(m.state(p, timeout=0.5)),
                              timeout_s=4.0, every_s=0.05, what="the busy state")
            self.assertEqual(seen["pid"], p.pid)
            self.assertIn("filing", seen["note"])
            row = m.row(p, timeout=0.5)
            self.assertEqual((row["state"], row["items"]), ("busy", None))
            self.assertEqual(m.status(timeout=0.5)["summary"]["busy"], ["slow"])
            self.assertEqual(m.status(timeout=0.5)["summary"]["up"], 1, "busy counts as up")
            self.assertLess(time.monotonic() - started, 4.5, "the checks themselves did not wait for the engine")
        finally:
            sender.join(60)
        self.assertEqual(got.get("status"), "applied", got)
        self.assertEqual(wait_until(lambda: m.row(p)["state"] == "running" and m.row(p), what="running again")["items"], 1)


class AdoptionTests(unittest.TestCase):
    """A single Brain made before the manager, in the home itself: taken as a project where it is."""

    def test_an_existing_brain_is_adopted_in_place_with_its_items(self):
        with tempfile.TemporaryDirectory(prefix="archivist-manager-") as tmp:
            home = Path(tmp) / "home"
            m = Manager(home, test_environ(home))
            self.assertIsNone(m.adoptable(), "nothing to adopt in a home that does not exist")
            self.assertFalse(home.exists(), "looking creates nothing")
            old = Engine(home).start()  # the engine as Loop 001 started it: one Brain, the home is its data folder
            try:
                writer = old.new_client("writer", "propose_items", direct=True)
                self.assertEqual(old.tool(writer["token"], "propose_item", title="From before the manager",
                                          content="An item of the single Brain.", reason="a test")["data"]["status"], "applied")
            finally:
                old.stop()
            before = everything_under(home)
            self.assertEqual(m.adoptable(), home)
            self.assertEqual(m.status()["adoptable"], str(home))
            self.assertEqual(everything_under(home), before, "looking and listing changed nothing")
            p = m.adopt("Old brain")
            self.assertEqual((p.folder, p.adopted, m.state(p)["state"]), (str(home), True, "stopped"))
            after = everything_under(home)
            self.assertEqual({k: v for k, v in after.items() if not k.startswith("manager/")}, before,
                             "adopting moved, copied and changed nothing of the Brain")
            self.assertIsNone(m.adoptable(), "adopted once")
            try:
                self.assertEqual(m.start("old-brain")["state"], "running")
                over = m.client(m.project("old-brain")).overview()
                self.assertEqual((over["items"], [i["title"] for i in over["recent"]]), (1, ["From before the manager"]))
                self.assertTrue((home / "data" / "second_brain.sqlite3").is_file())
                self.assertEqual(sorted(x.name for x in (home / "brains").iterdir()), [])
                other = m.create("New one")
                self.assertEqual(Path(other.folder), home / "brains" / "new-one")
                self.assertEqual(m.client(other).overview()["items"], 0)
            finally:
                stop_all(m)


class RegistryTests(unittest.TestCase):
    def test_a_registry_file_that_is_not_json_is_said_not_overwritten(self):
        with tempfile.TemporaryDirectory(prefix="archivist-manager-") as tmp:
            reg = Registry(Path(tmp) / "home")
            reg.prepare()
            reg.file.write_text("{ not json")
            with self.assertRaisesRegex(ManagerError, "cannot be read"):
                reg.load()
            with self.assertRaises(ManagerError):
                Manager(Path(tmp) / "home", {}).create("x", start=False)
            self.assertEqual(reg.file.read_text(), "{ not json")


if __name__ == "__main__":
    unittest.main()
