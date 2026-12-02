"""The plain commands, each run as its own process the way a script would: `python -m archivist.manager ...` is the
`archivist` command. The engines they start outlive them; the last test stops every one by its pid."""
import fcntl
import json
import os
import pty
import struct
import subprocess
import sys
import tempfile
import termios
import unittest
import urllib.request
from pathlib import Path

import psutil

from tests.python.engine_process import REPO, base_env, free_port
from tests.python.manager_support import mcp, propose, tool, wait_until


class CommandCase:
    home: Path
    outputs: list[str]

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory(prefix="archivist-cli-")
        cls.home = Path(cls._tmp.name) / "home"
        cls.outputs = []
        cls.pids: set[int] = set()

    @classmethod
    def tearDownClass(cls) -> None:
        try:
            cls.run_cli("status", "--json")  # forgets the pids of engines that are gone
            registry = cls.home / "manager" / "projects.json"
            if registry.is_file():
                for p in json.loads(registry.read_text())["projects"]:
                    if p.get("pid"):
                        out = cls.run_cli("projects", "stop", p["slug"])
                        assert out.returncode == 0, out.stderr
            left = [pid for pid in cls.pids if psutil.pid_exists(pid) and psutil.Process(pid).status() != psutil.STATUS_ZOMBIE]
            assert not left, f"engines left running: {left}"
        finally:
            cls._tmp.cleanup()

    @classmethod
    def env(cls, **more: str) -> dict[str, str]:
        env = base_env(cls.home.parent)
        env.update({"ARCHIVIST_HOME": str(cls.home), "ARCHIVIST_ASSISTANT_PROVIDER": "fake", "ARCHIVIST_BACKUPS": "off"})
        env.update(more)
        return env

    @classmethod
    def run_cli(cls, *args: str, **more_env: str) -> subprocess.CompletedProcess:
        out = subprocess.run([sys.executable, "-m", "archivist.manager", *args], cwd=str(cls.home.parent),
                             env=cls.env(**more_env), capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
        cls.outputs += [out.stdout, out.stderr]
        return out

    def ok(self, *args: str) -> str:
        out = self.run_cli(*args)
        self.assertEqual(out.returncode, 0, f"{args}: {out.stdout}\n{out.stderr}")
        self.assertEqual(out.stderr, "", args)
        return out.stdout

    def js(self, *args: str):
        return json.loads(self.ok(*args, "--json"))

    def fails(self, *args: str, code: int = 1) -> str:
        out = self.run_cli(*args)
        self.assertEqual(out.returncode, code, f"{args}: {out.stdout}\n{out.stderr}")
        self.assertNotIn("Traceback", out.stderr)
        return out.stderr


class CommandsTests(CommandCase, unittest.TestCase):
    """The whole path without the panel, in order: a project, a user, a proposal approved, another rejected, the
    user revoked, the Brain stopped and removed from the list."""

    def test_1_status_with_no_project(self):
        text = self.ok("status")
        self.assertIn(f"home {self.home}", text)
        self.assertIn("local only (127.0.0.1)", text)
        self.assertIn("No project yet: archivist projects create <name>", text)
        st = self.js("status")
        self.assertEqual((st["projects"], st["adoptable"], st["model"]["source"]), ([], None, "stand-in"))
        self.assertFalse((self.home / "brains").exists(), "looking creates nothing")

    def test_2_create_a_project_and_a_second_one(self):
        text = self.ok("projects", "create", "Field notes")
        self.assertRegex(text, r"Created Field notes \(field-notes\): running on http://127\.0\.0\.1:\d+")
        self.assertIn(str(self.home / "brains" / "field-notes"), text)
        second = self.js("projects", "create", "Second")
        self.assertEqual((second["slug"], second["state"], second["items"]), ("second", "running", 0))
        rows = {r["slug"]: r for r in self.js("projects", "list")["projects"]}
        self.assertEqual({r["state"] for r in rows.values()}, {"running"})
        self.assertNotEqual(rows["field-notes"]["port"], rows["second"]["port"])
        for r in rows.values():  # the commands that started them have ended; the engines answer
            type(self).pids.add(r["pid"])
            with urllib.request.urlopen(r["url"] + "/health", timeout=5) as resp:
                self.assertEqual(json.loads(resp.read())["status"], "ok")
            self.assertNotEqual(psutil.Process(r["pid"]).ppid(), os.getpid())
        table = self.ok("projects", "list")
        self.assertRegex(table, r"Field notes\s+field-notes\s+running\s+127\.0\.0\.1:%d\s+0\s+0\s+0" % rows["field-notes"]["port"])
        self.assertIn("2 Brains, 2 up on ports", table)
        self.assertIn("already exists", self.fails("projects", "create", "field notes"))

    def test_3_a_user_a_proposal_approved_another_rejected_the_user_revoked(self):
        url = {r["slug"]: r for r in self.js("status")["projects"]}["field-notes"]["mcp_url"]
        text = self.ok("users", "add", "field-notes", "Research agent")
        self.assertIn("shown once", text)
        self.assertIn('"Authorization": "Bearer sbmcp_', text)
        token = next(ln.strip() for ln in text.splitlines() if ln.strip().startswith("sbmcp_"))
        self.assertIn(f'  claude mcp add --transport http archivist-field-notes {url} --header "Authorization: Bearer {token}"', text)
        self.assertIn(f"  codex mcp add archivist-field-notes --url {url} --bearer-token-env-var ARCHIVIST_TOKEN", text)
        self.assertEqual(tool(url, token, "overview")["items"], 0, "a real MCP call with the token printed")
        made = self.js("users", "add", "field-notes", "Second agent", "--level", "read", "--trusted")
        self.assertEqual((made["level"], made["trusted"], made["mcp_url"]), ("read", True, url))
        self.assertEqual(json.loads(made["configuration"])["mcpServers"]["archivist-field-notes"]["url"], url)
        self.assertEqual(sorted(made["commands"]), ["claude", "codex"])
        listing = self.ok("users", "list", "field-notes")
        self.assertRegex(listing, r"Research agent\s+c\w+\s+propose_items\s+no")
        self.assertNotIn("sbmcp_", listing)
        self.assertEqual(self.js("users", "set", "field-notes", "Second agent", "--untrusted", "--level", "propose_changes")["trusted"], False)
        self.assertIn("nothing to change", self.fails("users", "set", "field-notes", "Second agent"))

        one = propose(url, token, "Tide tables for March", reason="asked for during the walk")
        two = propose(url, token, "Not worth keeping")
        waiting = self.ok("proposals", "list", "field-notes")
        self.assertIn("from Research agent", waiting)
        self.assertIn("why:  asked for during the walk", waiting)
        self.assertEqual({p["id"] for p in self.js("proposals", "list", "field-notes")}, {one["proposal"], two["proposal"]})
        self.assertIn("2 proposals wait for you", self.ok("status"))
        approved = self.ok("proposals", "approve", "field-notes", one["proposal"])
        self.assertIn(f"{one['proposal']}: applied", approved)
        self.assertIn("receipt: ", approved)
        rejected = self.js("proposals", "reject", "field-notes", two["proposal"])
        self.assertEqual((rejected["status"], rejected["item"]), ("rejected", None))
        self.assertIn("no waiting proposal", self.fails("proposals", "approve", "field-notes", two["proposal"]))
        self.assertEqual(self.ok("proposals", "list", "field-notes").strip(), "Nothing waits.")
        wait_until(lambda: self.js("status")["projects"][0]["items"] == 1, what="one item, the approved one")
        self.assertEqual(len(self.js("proposals", "list", "field-notes", "--all")), 2)

        self.assertIn("its token is refused from now on", self.ok("users", "revoke", "field-notes", "Research agent"))
        self.assertEqual(mcp(url, token, "tools/list")[0], 401)
        self.assertIn("no user", self.fails("users", "revoke", "field-notes", "Research agent"))

    def test_4_stop_start_remove(self):
        rows = {r["slug"]: r for r in self.js("status")["projects"]}
        pid, port = rows["second"]["pid"], rows["second"]["port"]
        text = self.ok("projects", "stop", "second")
        self.assertIn(f"stopped (pid {pid})", text)
        self.assertIn(f"Port {port} is free", text)
        wait_until(lambda: not psutil.pid_exists(pid), what="the engine's end")
        self.assertIn("was not running", self.ok("projects", "stop", "second"))
        self.assertIn("is stopped: start it first", self.fails("users", "list", "second"))
        again = self.js("projects", "start", "second")
        type(self).pids.add(again["pid"])
        self.assertEqual((again["state"], again["port"]), ("running", port))
        self.assertIn("is running: stop it first", self.fails("projects", "remove", "second"))
        self.ok("projects", "stop", "second")
        removed = self.ok("projects", "remove", "second")
        self.assertIn("Its data was not deleted", removed)
        self.assertIn(str(self.home / "brains" / "second"), removed)
        self.assertTrue((self.home / "brains" / "second" / "data" / "second_brain.sqlite3").is_file())
        self.assertEqual([r["slug"] for r in self.js("status")["projects"]], ["field-notes"])
        self.assertIn("no project named", self.fails("projects", "stop", "nowhere"))

    def test_5_the_owner_token_is_in_no_output(self):
        token_file = self.home / "manager" / "tokens" / "field-notes.token"
        owner = token_file.read_text().strip()
        self.assertEqual(len(owner), 64)
        self.assertEqual(os.stat(token_file).st_mode & 0o777, 0o600)
        self.ok("status")
        self.js("status")
        everything = "\n".join(self.outputs)
        self.assertGreater(len(everything), 3000)
        self.assertNotIn(owner, everything)
        log = (self.home / "manager" / "logs" / "field-notes.log").read_text()
        self.assertIn("listening on http://127.0.0.1:", log)
        self.assertNotIn(owner, log)

    def test_6_usage_errors_do_not_trace(self):
        for args in (("projects",), ("users", "add", "field-notes"), ("nonsense",), ("projects", "start", "x", "--host", "0.0.0.0")):
            out = self.run_cli(*args)
            self.assertEqual(out.returncode, 2, args)
            self.assertNotIn("Traceback", out.stderr + out.stdout)
        self.assertIn("unrecognized arguments: --host", self.run_cli("projects", "create", "x", "--host", "0.0.0.0").stderr)
        self.assertNotIn("--host", self.ok("--help") + self.ok("projects", "start", "--help"))
        self.assertRegex(self.ok("--version"), r"^archivist \d+\.\d+")


class NoPanelTests(CommandCase, unittest.TestCase):
    def test_in_a_pipe_archivist_prints_one_line_and_the_plain_commands(self):
        out = self.run_cli()
        self.assertEqual(out.returncode, 2)
        self.assertEqual(out.stdout, "")
        lines = out.stderr.strip().splitlines()
        self.assertEqual(len(lines), 1, out.stderr)
        self.assertIn("the control panel needs a terminal", lines[0])
        self.assertIn("archivist status", lines[0])
        self.assertFalse(self.home.exists(), "nothing was created")

    def test_in_a_terminal_too_small_archivist_prints_one_line(self):
        master, slave = pty.openpty()
        try:
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 10, 60, 0, 0))  # 10 lines, 60 columns
            env = {k: v for k, v in self.env().items() if k not in ("COLUMNS", "LINES")}
            proc = subprocess.Popen([sys.executable, "-m", "archivist.manager"], cwd=str(self.home.parent), env=env,
                                    stdin=slave, stdout=slave, stderr=subprocess.PIPE, text=True)
            _, err = proc.communicate(timeout=60)
        finally:
            os.close(master)
            os.close(slave)
        self.assertEqual(proc.returncode, 2, err)
        self.assertEqual(len(err.strip().splitlines()), 1, err)
        self.assertIn("needs a terminal of 80 x 24 or more (this one is 60 x 10)", err)
        self.assertNotIn("Traceback", err)


class ServeTests(CommandCase, unittest.TestCase):
    """`archivist serve` is the old bare `archivist`: one engine in the foreground, configured by the environment."""

    def test_serve_runs_one_engine_from_the_environment_as_before(self):
        port, token = free_port(), "serve-owner-token-0123456789abcdef"
        env = self.env(ARCHIVIST_PORT=str(port), ARCHIVIST_API_TOKEN=token, ARCHIVIST_HOME=str(self.home / "single"))
        proc = subprocess.Popen([sys.executable, "-m", "archivist.manager", "serve"], cwd=str(self.home.parent), env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            def up():
                if proc.poll() is not None:
                    raise AssertionError(f"serve ended: {proc.stdout.read()}")
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as resp:
                        return json.loads(resp.read())
                except OSError:
                    return None
            self.assertEqual(wait_until(up, 30, what="GET /health")["status"], "ok")
            req = urllib.request.Request(f"http://127.0.0.1:{port}/mcp/clients", headers={"Authorization": f"Bearer {token}"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                self.assertEqual(json.loads(resp.read()), {"clients": []})
            self.assertTrue((self.home / "single" / "data" / "second_brain.sqlite3").is_file())
            self.assertFalse((self.home / "single" / "manager").exists(), "serve is not the manager: no registry")
        finally:
            proc.terminate()  # this pid only
            try:
                proc.wait(20)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(20)
            proc.stdout.close()

    def test_serve_keeps_the_start_checks_and_their_lines(self):
        out = self.run_cli("serve")
        self.assertEqual(out.returncode, 2)
        self.assertEqual(out.stderr.strip().splitlines(), [l for l in out.stderr.strip().splitlines() if l.startswith("archivist: ARCHIVIST_API_TOKEN is missing")])
        out = self.run_cli("serve", ARCHIVIST_API_TOKEN="x" * 32, ARCHIVIST_HOST="0.0.0.0")
        self.assertEqual(out.returncode, 2)
        self.assertIn("is not a loopback address", out.stderr)
        out = self.run_cli("serve", "--port", "1", ARCHIVIST_API_TOKEN="x" * 32)
        self.assertEqual(out.returncode, 2)
        self.assertIn("ARCHIVIST_* environment variables", out.stderr)

    def test_the_command_installed_by_the_package_is_the_manager(self):
        import tomllib
        scripts = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]["scripts"]
        self.assertEqual(scripts, {"archivist": "archivist.manager.cli:main"})


if __name__ == "__main__":
    unittest.main()
