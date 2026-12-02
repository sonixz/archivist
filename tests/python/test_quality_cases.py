"""The quality cases are well formed, and their runner refuses the fake model unless it is told to smoke-test.

The runner (quality/run.py) judges the filing of a REAL model and spends real credit: that run is never made here.
These tests only read the cases file and start the runner against an engine that has the fake model and no key, so
nothing can be spent: the refusal, then `--allow-fake`, which exercises the runner's own code and whose scores mean
nothing.
"""
import importlib.util
import json
import os
import subprocess
import sys
import unittest

from tests.python.engine_process import OWNER_TOKEN, REPO, EngineCase, base_env

RUNNER = REPO / "quality" / "run.py"
CASES = REPO / "quality" / "cases.jsonl"


def load_runner():
    spec = importlib.util.spec_from_file_location("quality_run", RUNNER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class QualityCasesFileTests(unittest.TestCase):
    def test_the_cases_are_well_formed(self):
        cases = load_runner().load_cases(CASES)
        self.assertTrue(20 <= len(cases) <= 30, len(cases))
        self.assertEqual(len({c["id"] for c in cases}), len(cases))
        self.assertEqual(len({c["title"].casefold() for c in cases}), len(cases), "a duplicate title would be refused")
        languages = {c["language"] for c in cases}
        self.assertEqual(languages, {"en", "fr"})
        for c in cases:
            exp = c["expect"]
            self.assertLessEqual(len(c["content"]), 20_000, c["id"])
            self.assertEqual(set(exp), {"place_kinds", "place_keywords", "links_to", "stays_in_inbox", "type"}, c["id"])
            self.assertTrue(set(exp["place_kinds"]) <= {"project", "area", "resource"}, c["id"])
            if exp["stays_in_inbox"]:
                self.assertEqual((exp["place_kinds"], exp["place_keywords"], exp["links_to"]), ([], [], []), c["id"])
            else:
                self.assertTrue(exp["place_kinds"] and exp["place_keywords"], c["id"])
            self.assertEqual(exp["type"], c.get("type"), c["id"])
        self.assertTrue(any(c["expect"]["stays_in_inbox"] for c in cases))
        self.assertTrue(any(c["expect"]["type"] for c in cases))
        self.assertGreaterEqual(sum(1 for c in cases if c["expect"]["links_to"]), 5)

    def test_the_score_of_one_row(self):
        run = load_runner()
        case = {"expect": {"place_kinds": ["area"], "place_keywords": ["opérations"], "links_to": ["q01"],
                           "stays_in_inbox": False, "type": None}}
        row = {"in_inbox": False, "refused": None, "place_kind": "area", "place_name": "Operations & on-call",
               "linked_cases": ["q01"], "type": "note"}
        self.assertEqual(run.score(case, row), {"inbox": True, "kind": True, "place": True, "links": True, "type": None})
        row.update(place_kind="resource", place_name="Divers", linked_cases=[])
        self.assertEqual(run.score(case, row), {"inbox": True, "kind": False, "place": False, "links": False, "type": None})
        vague = {"expect": {"place_kinds": [], "place_keywords": [], "links_to": [], "stays_in_inbox": True, "type": None}}
        self.assertEqual(run.score(vague, {**row, "in_inbox": True}),
                         {"inbox": True, "kind": None, "place": None, "links": None, "type": None})


class QualityRunnerGuardTests(EngineCase, unittest.TestCase):
    """An engine with the fake model and no key: whatever the runner does here costs nothing."""

    def runner(self, *args: str, token: str | None = OWNER_TOKEN) -> subprocess.CompletedProcess:
        env = base_env(REPO)
        env.pop("PYTHONPATH")
        if token:
            env["ARCHIVIST_API_TOKEN"] = token
        return subprocess.run([sys.executable, str(RUNNER), "--url", self.engine.url, *args], env=env,
                              cwd=os.path.dirname(RUNNER), capture_output=True, text=True, timeout=180)

    def test_it_refuses_the_fake_model_then_smoke_tests_when_told_to(self):
        done = self.runner(token=None)
        self.assertEqual(done.returncode, 2)
        self.assertIn("ARCHIVIST_API_TOKEN is not set", done.stderr)

        done = self.runner()
        self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
        self.assertIn("this engine runs the fake model", done.stderr)
        self.assertEqual(self.engine.owner("GET", "/mcp/proposals?status=all")["proposals"], [], "nothing was proposed")

        out_file = self.engine.home.parent / "quality.json"
        done = self.runner("--allow-fake", "--pause", "0", "--json", str(out_file))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertNotIn(OWNER_TOKEN, done.stdout + done.stderr)
        result = json.loads(out_file.read_text(encoding="utf-8"))
        self.assertEqual(result["provider"], "fake")
        self.assertEqual((result["cases"], result["refused"], len(result["rows"])), (26, 0, 26))
        self.assertEqual(result["usage"]["calls"], 26, "one model call per case, read from the engine's events")
        self.assertEqual(result["usage"]["estimated_cost_usd"], 0)
        self.assertIn("| **Right** |", done.stdout)
        # the run's own client is revoked at the end
        self.assertEqual([c for c in self.engine.owner("GET", "/mcp/clients")["clients"] if c["name"].startswith("quality run")], [])

        done = self.runner("--allow-fake", "--pause", "0")   # the Brain is no longer empty
        self.assertEqual(done.returncode, 2)
        self.assertIn("already holds 26 item(s)", done.stderr)


if __name__ == "__main__":
    unittest.main()
