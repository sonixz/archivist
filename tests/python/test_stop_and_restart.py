"""A stop in the middle of a filing loses nothing and applies nothing twice (tools/stop_during_filing.py).

The tool starts its own engine on a temporary folder with the fake model slowed down, approves a batch, lets a
trusted client propose at the same time, sends SIGTERM in the middle, starts the engine again and reads every
proposal back. The test runs it as a user would and checks its verdict and that the stop really fell in the middle.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.python.engine_process import REPO, base_env

TOOL = REPO / "tools" / "stop_during_filing.py"


@unittest.skipUnless(Path("/proc/self/status").exists(), "the tool's engine launcher reads /proc (Linux only)")
class StopDuringFilingTests(unittest.TestCase):
    def test_a_sigterm_in_the_middle_of_a_filing_then_a_restart(self):
        with tempfile.TemporaryDirectory(prefix="archivist-test-") as tmp:
            out_file = Path(tmp) / "stop.json"
            done = subprocess.run([sys.executable, str(TOOL), "--keep", str(Path(tmp) / "trial"), "--json", str(out_file)],
                                  env=base_env(Path(tmp)), cwd=tmp, capture_output=True, text=True, timeout=180)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            result = json.loads(out_file.read_text(encoding="utf-8"))
        self.assertEqual((result["lost"], result["twice"], result["stuck"]), ([], [], []), done.stdout)
        self.assertGreaterEqual(result["interrupted"], 1, "the stop fell in the middle: items existed that were not filed yet")
        approved = [r for r in result["rows"] if r["client"] == "careful"]
        self.assertEqual(len(approved), 8)
        for r in result["rows"]:   # after the restart: every proposal that exists is applied, its item filed once
            self.assertEqual((r["status"], r["created"], r["filed"], r["in_inbox"]), ("applied", 1, 1, False), r)
            self.assertNotIn("is filing", r["receipt"])
        # a proposal the client got no answer for left nothing behind: it can be sent again
        titles = {r["title"] for r in result["rows"]}
        for sent in result["sent_direct"]:
            self.assertEqual(sent["answer"] is not None, sent["title"] in titles, sent)
        self.assertTrue(any("left in the Inbox (start)" in m for m in result["events_after_restart"]))
        self.assertIn("Lost: 0", done.stdout)
        self.assertIn("Applied twice: 0", done.stdout)
        self.assertIn("Stuck after the restart: 0", done.stdout)


if __name__ == "__main__":
    unittest.main()
