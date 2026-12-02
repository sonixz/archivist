"""The scale tools work on a small Brain: tools/make_synthetic_brain.py and tools/measure_scale.py.

The figures of docs/scale.md come from the same two commands at 1,000, 5,000 and 10,000 items; here they run on 120
items, to keep the tools from rotting: the generator writes what it says, refuses a folder that holds a Brain, gives
the same Brain for the same seed, and the measure starts an engine on it and prints its table.
"""
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.python.engine_process import REPO, base_env

MAKE = REPO / "tools" / "make_synthetic_brain.py"
MEASURE = REPO / "tools" / "measure_scale.py"


def run(tmp: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *args], env=base_env(Path(tmp)), cwd=tmp, capture_output=True, text=True,
                          timeout=300)


def titles(home: Path) -> list[str]:
    conn = sqlite3.connect(home / "data" / "second_brain.sqlite3")
    try:
        return [r[0] for r in conn.execute("SELECT title FROM notes ORDER BY rowid")]
    finally:
        conn.close()


@unittest.skipUnless(Path("/proc/self/status").exists(), "tools/measure_scale.py reads /proc (Linux only)")
class ScaleToolsTests(unittest.TestCase):
    def test_a_synthetic_brain_is_made_refused_twice_reproducible_and_measured(self):
        with tempfile.TemporaryDirectory(prefix="archivist-test-") as tmp:
            one, two, other = Path(tmp) / "one", Path(tmp) / "two", Path(tmp) / "other"
            done = run(tmp, str(MAKE), str(one), "--items", "120", "--seed", "7", "--quiet")
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            made = json.loads(done.stdout)
            self.assertEqual((made["items"], made["notes_in_database"], made["vectors_in_database"]), (120, 120, 120))
            self.assertEqual(made["en"] + made["fr"], 120)
            self.assertTrue(made["en"] and made["fr"] and made["proposed"] and made["links_in_database"])
            self.assertGreater(made["longest"], 1000)
            self.assertEqual(json.loads((one / "synthetic.json").read_text())["seed"], 7)

            # a folder that already holds a Brain is refused, and left as it was
            before = titles(one)
            again = run(tmp, str(MAKE), str(one), "--items", "5")
            self.assertNotEqual(again.returncode, 0)
            self.assertIn("already exists: give a new folder", again.stderr)
            self.assertEqual(titles(one), before)

            # the same seed gives the same items; another seed, other items
            self.assertEqual(run(tmp, str(MAKE), str(two), "--items", "120", "--seed", "7", "--quiet").returncode, 0)
            self.assertEqual(run(tmp, str(MAKE), str(other), "--items", "120", "--seed", "8", "--quiet",
                                 "--vectors", "direct").returncode, 0)
            self.assertEqual(titles(two), before)
            self.assertNotEqual(titles(other), before)

            out_file = Path(tmp) / "measure.json"
            done = run(tmp, str(MEASURE), str(one), "--json", str(out_file))
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            self.assertIn("| Resident memory at the peak, VmHWM (MB) |", done.stdout)
            self.assertIn("Machine: ", done.stdout)
            result = json.loads(out_file.read_text())["results"][0]
            self.assertEqual(result["pending_vectors"], 0)
            self.assertEqual(result["items"], 120)
            for key in ("words_only", "search_words_http", "search_mcp", "proposal", "overview"):
                self.assertEqual(result[key]["calls"], 20)
                self.assertGreater(result[key]["worst_ms"], 0)
            self.assertGreater(result["rss_peak_mb"], 20)
            self.assertGreaterEqual(result["rss_peak_mb"], result["rss_rest_mb"])
            self.assertIn("meaning", result["search_matches"])
            self.assertEqual(len(titles(one)), 140, "the measure adds its twenty proposals to the folder")
            refused = run(tmp, str(MEASURE), str(one), "--calls", "5")
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn("--calls must be at least 20", refused.stderr)


if __name__ == "__main__":
    unittest.main()
