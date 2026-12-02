"""The start configuration: environment only, ARCHIVIST_* first, SBGD_* still read, one clear line per problem."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from archivist import config, env
from archivist.paths import default_data_dir
from tests.python.engine_process import REPO, base_env

TOKEN = "a-token-of-more-than-16-characters"


def environ(**values: str):
    return mock.patch.dict(os.environ, values, clear=True)


class EnvTests(unittest.TestCase):
    def test_the_new_name_wins_and_the_old_one_is_still_read(self):
        with environ(SBGD_SEED="demo"):
            self.assertEqual((env.get("SEED"), env.name_of("SEED")), ("demo", "SBGD_SEED"))
        with environ(SBGD_SEED="demo", ARCHIVIST_SEED=""):
            self.assertEqual((env.get("SEED"), env.name_of("SEED")), ("", "ARCHIVIST_SEED"))
        with environ():
            self.assertEqual((env.get("SEED"), env.get("SEED", "x"), env.name_of("SEED")), (None, "x", "ARCHIVIST_SEED"))

    def test_the_data_folder_follows_the_variable_then_xdg(self):
        with tempfile.TemporaryDirectory() as tmp:
            with environ(ARCHIVIST_HOME=tmp, SBGD_HOME="/somewhere/else"):
                self.assertEqual(default_data_dir(), Path(tmp).resolve())
            with environ(SBGD_HOME=tmp):
                self.assertEqual(default_data_dir(), Path(tmp).resolve())
            with environ(XDG_DATA_HOME=tmp, HOME="/nowhere"):
                self.assertEqual(default_data_dir(), Path(tmp) / "archivist")
            with environ(HOME=tmp):
                self.assertEqual(default_data_dir(), Path(tmp) / ".local" / "share" / "archivist")


class ConfigTests(unittest.TestCase):
    def problems(self, **values: str) -> list[str]:
        with environ(**values):
            with self.assertRaises(config.ConfigError) as caught:
                config.load()
        return caught.exception.problems

    def test_defaults_bind_loopback_and_the_token_leaves_the_environment(self):
        with tempfile.TemporaryDirectory() as tmp, environ(ARCHIVIST_API_TOKEN=TOKEN, HOME=tmp):
            cfg = config.load()
            self.assertEqual((cfg.host, cfg.port, cfg.token), ("127.0.0.1", 8765, TOKEN))
            self.assertEqual(cfg.home, Path(tmp) / ".local" / "share" / "archivist")
            self.assertEqual(len(cfg.instance_id), 32)
            self.assertNotIn("ARCHIVIST_API_TOKEN", os.environ)

    def test_every_value_is_read_under_both_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            with environ(ARCHIVIST_API_TOKEN=TOKEN, ARCHIVIST_HOST="::1", ARCHIVIST_PORT="9001", ARCHIVIST_HOME=tmp,
                         ARCHIVIST_INSTANCE_ID="one"):
                cfg = config.load()
            self.assertEqual((cfg.host, cfg.port, cfg.home, cfg.instance_id), ("::1", 9001, Path(tmp).resolve(), "one"))
            with environ(SBGD_API_TOKEN=TOKEN, SBGD_PORT="9002", SBGD_HOME=tmp):
                cfg = config.load()
                self.assertNotIn("SBGD_API_TOKEN", os.environ)
            self.assertEqual((cfg.token, cfg.port, cfg.home), (TOKEN, 9002, Path(tmp).resolve()))

    def test_a_missing_or_short_token_names_its_variable(self):
        self.assertEqual(len(self.problems()), 1)
        self.assertTrue(self.problems()[0].startswith("ARCHIVIST_API_TOKEN is missing"))
        self.assertTrue(self.problems(ARCHIVIST_API_TOKEN="   ")[0].startswith("ARCHIVIST_API_TOKEN is missing"))
        self.assertTrue(self.problems(ARCHIVIST_API_TOKEN="short")[0].startswith("ARCHIVIST_API_TOKEN is too short"))
        self.assertTrue(self.problems(SBGD_API_TOKEN="short")[0].startswith("SBGD_API_TOKEN is too short"))

    def test_an_address_that_is_not_loopback_is_refused(self):
        for host in ("0.0.0.0", "192.168.1.10", "::", "example.org", "10.0.0.1"):
            got = self.problems(ARCHIVIST_API_TOKEN=TOKEN, ARCHIVIST_HOST=host)
            self.assertEqual(len(got), 1, host)
            self.assertTrue(got[0].startswith(f"ARCHIVIST_HOST={host!r} is not a loopback address"), got[0])
        for host in ("127.0.0.1", "127.0.0.2", "::1", "localhost"):
            with environ(ARCHIVIST_API_TOKEN=TOKEN, ARCHIVIST_HOST=host, HOME="/nowhere"):
                self.assertEqual(config.load().host, host)

    def test_an_invalid_port_or_folder_names_its_variable(self):
        for port in ("0", "65536", "http", "-1", "80.5"):
            got = self.problems(ARCHIVIST_API_TOKEN=TOKEN, ARCHIVIST_PORT=port)
            self.assertTrue(got[0].startswith(f"ARCHIVIST_PORT={port!r} is not a port"), got[0])
        self.assertTrue(self.problems(ARCHIVIST_API_TOKEN=TOKEN, ARCHIVIST_HOME="")[0].startswith("ARCHIVIST_HOME is empty"))
        with tempfile.NamedTemporaryFile() as f:
            got = self.problems(ARCHIVIST_API_TOKEN=TOKEN, ARCHIVIST_HOME=f.name)
            self.assertIn("is not a folder", got[0])

    def test_every_problem_is_reported_at_once(self):
        got = self.problems(ARCHIVIST_HOST="0.0.0.0", ARCHIVIST_PORT="x")
        self.assertEqual([p.split("=")[0].split(" ")[0] for p in got], ["ARCHIVIST_HOST", "ARCHIVIST_PORT", "ARCHIVIST_API_TOKEN"])


class StartCommandTests(unittest.TestCase):
    """The real command, as its own process: it stops before opening anything."""

    def run_start(self, home: Path, *args: str, **values: str) -> subprocess.CompletedProcess:
        env_ = base_env(home)
        env_.update(values)
        return subprocess.run([sys.executable, "-m", "archivist", *args], cwd=str(home), env=env_, capture_output=True,
                              text=True, timeout=60)

    def test_without_a_token_the_start_stops_with_one_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.run_start(Path(tmp))
            self.assertEqual(out.returncode, 2)
            lines = out.stderr.strip().splitlines()
            self.assertEqual(len(lines), 1, out.stderr)
            self.assertTrue(lines[0].startswith("archivist: ARCHIVIST_API_TOKEN is missing"), lines[0])
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), [], "nothing was created")

    def test_a_public_address_stops_the_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.run_start(Path(tmp), ARCHIVIST_API_TOKEN=TOKEN, ARCHIVIST_HOST="0.0.0.0",
                                 ARCHIVIST_HOME=str(Path(tmp) / "brain"))
            self.assertEqual(out.returncode, 2)
            self.assertIn("ARCHIVIST_HOST='0.0.0.0' is not a loopback address", out.stderr)
            self.assertFalse((Path(tmp) / "brain").exists())

    def test_an_argument_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.run_start(Path(tmp), "--port", "1", ARCHIVIST_API_TOKEN=TOKEN)
            self.assertEqual(out.returncode, 2)
            self.assertIn("ARCHIVIST_* environment variables", out.stderr)

    def test_the_repository_documents_every_variable_the_code_reads(self):
        import ast
        read = set()
        for path in (REPO / "archivist").rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("get", "pop", "name_of") \
                        and isinstance(node.func.value, ast.Name) and node.func.value.id == "env" and node.args \
                        and isinstance(node.args[0], ast.Constant):
                    read.add("ARCHIVIST_" + node.args[0].value)
        self.assertIn("ARCHIVIST_API_TOKEN", read)
        example = (REPO / ".env.example").read_text(encoding="utf-8")
        self.assertEqual(sorted(v for v in read if v not in example), [], "variables missing from .env.example")
        self.assertIn("OPENAI_API_KEY", example)
        for line in example.splitlines():  # no value that looks like a secret
            if "=" in line and not line.lstrip().startswith("# "):
                name, _, value = line.lstrip("#").partition("=")
                if name.strip().endswith(("TOKEN", "KEY")):
                    self.assertEqual(value.strip(), "", line)


if __name__ == "__main__":
    unittest.main()
