"""tools/mcp_client_trial.py against a really started engine: the official MCP Python SDK as the client.

The engine's own tests speak JSON-RPC by hand with the standard library. This one lets the SDK do it (its
negotiation, its transport, its types), so a departure from the protocol that a hand-written request would never
show fails here. Skipped, and saying why, when the SDK is not installed (`uv sync --no-group mcp-sdk`).
"""
import importlib.util
import json
import os
import subprocess
import sys
import unittest

from tests.python.engine_process import REPO, EngineCase, base_env

SCRIPT = REPO / "tools" / "mcp_client_trial.py"
SDK_MISSING = importlib.util.find_spec("mcp") is None
WHY = "the MCP SDK (package `mcp`, dependency group mcp-sdk) is not installed: run `uv sync --locked`"


def run_trial(url: str, token: str | None, *args: str) -> subprocess.CompletedProcess:
    env = base_env(REPO)
    env.pop("PYTHONPATH")  # the script is a client: it needs the SDK, not the engine's package
    if token is not None:
        env["ARCHIVIST_MCP_TOKEN"] = token
    return subprocess.run([sys.executable, str(SCRIPT), "--url", url + "/mcp", *args], env=env, cwd=os.path.dirname(SCRIPT),
                          capture_output=True, text=True, timeout=120)


@unittest.skipIf(SDK_MISSING, WHY)
class SdkClientTests(EngineCase, unittest.TestCase):

    def steps(self, token: str, *args: str) -> tuple[int, dict]:
        done = run_trial(self.engine.url, token, "--json", *args)
        self.assertNotIn(token, done.stdout + done.stderr)
        try:
            return done.returncode, json.loads(done.stdout)
        except ValueError:
            self.fail(f"no JSON from the script (exit {done.returncode}):\n{done.stdout}\n{done.stderr}")

    def test_a_trusted_client_goes_through_every_step_in_both_negotiation_modes(self):
        for mode in ("auto", "legacy"):
            with self.subTest(mode=mode):
                c = self.engine.new_client(f"sdk {mode}", "propose_changes", direct=True)
                code, out = self.steps(c["token"], "--mode", mode)
                by = {s["step"]: s for s in out["steps"]}
                self.assertEqual((code, out["failed"]), (0, []), out)
                self.assertEqual(list(by), ["initialize", "tools/list", "overview", "search", "recent", "propose_item",
                                            "my_proposals", "get_item", "propose_change"])
                self.assertFalse([s for s in out["steps"] if s.get("skipped")], out)
                self.assertEqual(by["initialize"]["protocol"], "2025-06-18")  # the newest one the engine speaks
                self.assertEqual(by["initialize"]["server"], "second-brain")
                self.assertIn("propose_change", by["tools/list"]["tools"])
                self.assertTrue(by["propose_item"]["detail"].startswith("applied: "), by["propose_item"])
                self.assertIn("went to the trash", by["propose_change"]["detail"])
                # the journal names this client as the author of what the SDK proposed
                mine = self.engine.owner("GET", f"/brain/timeline?author=mcp:sdk%20{mode}")["entries"]
                kinds = [e["kind"] for e in mine if e["type"] == "action"]
                self.assertIn("create_note", kinds)
                self.assertIn("update_note", kinds)  # the trash
                self.assertTrue(all(e["author"] == f"mcp:sdk {mode}" for e in mine), mine)

    def test_a_reader_reads_and_proposes_nothing(self):
        c = self.engine.new_client("sdk reader", "read")
        code, out = self.steps(c["token"])
        self.assertEqual((code, out["failed"]), (0, []), out)
        by = {s["step"]: s for s in out["steps"]}
        self.assertTrue(by["propose_item"]["skipped"])
        self.assertNotIn("propose_item", by["tools/list"]["tools"])
        self.assertNotIn("get_item", by)

    def test_a_client_that_waits_for_approval_gets_a_pending_receipt(self):
        c = self.engine.new_client("sdk waiting", "propose_items")
        code, out = self.steps(c["token"])
        self.assertEqual((code, out["failed"]), (0, []), out)
        by = {s["step"]: s for s in out["steps"]}
        self.assertTrue(by["propose_item"]["detail"].startswith("pending: "), by["propose_item"])
        self.assertTrue(by["get_item"]["skipped"] and by["propose_change"]["skipped"])

    def test_the_human_output_is_one_line_per_step(self):
        c = self.engine.new_client("sdk lines", "propose_changes", direct=True)
        done = run_trial(self.engine.url, c["token"])
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("all 9 steps passed", done.stdout)
        self.assertNotIn(c["token"], done.stdout + done.stderr)

    def test_a_failure_ends_with_a_non_zero_exit_and_never_prints_the_token(self):
        bad = "sbmcp_this-token-was-never-issued"
        code, out = self.steps(bad)
        self.assertEqual(code, 1)
        self.assertEqual(out["failed"], ["connection"])
        # a duplicate title is a refused step, so a failed trial
        c = self.engine.new_client("sdk twice", "propose_changes", direct=True)
        self.assertEqual(self.steps(c["token"], "--title", "Proposed twice by the SDK", "--keep-item")[0], 0)
        code, out = self.steps(c["token"], "--title", "Proposed twice by the SDK", "--keep-item")
        self.assertEqual((code, out["failed"]), (1, ["propose_item"]), out)
        refused = next(s for s in out["steps"] if s["step"] == "propose_item")
        self.assertIn("already in the Brain", refused["refused"])

    def test_the_stdio_relay_carries_the_same_trial(self):
        """A client that can only start a command: the SDK starts the relay, the relay finds the port and the token."""
        c = self.engine.new_client("sdk relay", "propose_changes", direct=True)
        env = base_env(REPO)
        env["ARCHIVIST_HOME"] = str(self.engine.home)
        done = subprocess.run([sys.executable, str(SCRIPT), "--relay", c["id"], "--json"], env=env, cwd=str(REPO),
                              capture_output=True, text=True, timeout=120)
        self.assertNotIn(c["token"], done.stdout + done.stderr)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        out = json.loads(done.stdout)
        self.assertEqual(out["failed"], [])
        self.assertEqual(len(out["steps"]), 9)
        mine = self.engine.owner("GET", "/brain/timeline?author=mcp:sdk%20relay")["entries"]
        self.assertIn("create_note", [e["kind"] for e in mine if e["type"] == "action"])

    def test_without_a_token_in_the_environment_nothing_is_tried(self):
        done = run_trial(self.engine.url, None)
        self.assertEqual(done.returncode, 2)
        self.assertIn("ARCHIVIST_MCP_TOKEN is not set", done.stderr)


class SdkIsOptionalTests(unittest.TestCase):
    """The engine never needs the SDK: no module of the package imports it."""

    def test_the_package_does_not_import_the_sdk(self):
        hits = [str(p.relative_to(REPO)) for p in (REPO / "archivist").rglob("*.py")
                if any(line.strip().startswith(("import mcp", "from mcp ", "from mcp.", "import mcp_types", "from mcp_types"))
                       for line in p.read_text(encoding="utf-8").splitlines())]
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
