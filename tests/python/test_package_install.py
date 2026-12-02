"""The package installs into a fresh virtual environment and makes a new Brain from there.

A wheel is built from a copy of the repository's package files, installed with pip into an environment made for the
test (no other package, no network), and used from a folder that is not the checkout, in Python's isolated mode: no
path can lead back to the repository. The migrations must then be found inside the installed package.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from tests.python.engine_process import REPO
from tests.python.test_migrations import SOURCE_SHA256

PACKAGE_FILES = ("pyproject.toml", "README.md", "LICENSE", "THIRD_PARTY_NOTICES.md")

NEW_BRAIN = r"""
import json, pathlib, sys
import archivist
from archivist import brain, database
from archivist.brain.seed import seed_brain
from archivist.paths import MIGRATIONS_DIR, Layout

layout = Layout(pathlib.Path(sys.argv[1]))
result = database.migrate(layout.database)
with database.session(layout.database) as conn:
    seeded = seed_brain(conn)
    note = brain.create_note(conn, "Made from the installed package", "No checkout on the path.")
    found = [r["id"] for r in brain.search(conn, "installed package", 5)]
print(json.dumps({"package": archivist.__file__, "version": archivist.VERSION, "migrations": str(MIGRATIONS_DIR),
                  "schema_version": result["schema_version"], "applied": len(result["applied"]), "seeded": seeded,
                  "found": note["id"] in found, "database": str(layout.database), "path": sys.path}))
"""


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=600, **kw)
    if out.returncode != 0:
        raise AssertionError(f"{' '.join(cmd)} failed ({out.returncode}):\n{out.stdout[-3000:]}\n{out.stderr[-3000:]}")
    return out


class InstalledPackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="archivist-install-")
        root = Path(cls.tmp.name)
        # a copy of what the build reads, so that nothing (build/, *.egg-info) is written in the checkout
        src = root / "src"
        src.mkdir()
        for name in PACKAGE_FILES:
            shutil.copy2(REPO / name, src / name)
        shutil.copytree(REPO / "archivist", src / "archivist", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (root / "wheels").mkdir()
        # setuptools is a pinned development dependency (see pyproject.toml): the build needs no network
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(root), "PYTHONDONTWRITEBYTECODE": "1"}
        run([sys.executable, "-c", "import sys; from setuptools import build_meta; print(build_meta.build_wheel(sys.argv[1]))",
             str(root / "wheels")], cwd=str(src), env=env)
        cls.wheel = next((root / "wheels").glob("archivist-*.whl"))
        cls.venv = root / "venv"
        run([sys.executable, "-m", "venv", str(cls.venv)], env=env)
        cls.python = cls.venv / ("Scripts" if os.name == "nt" else "bin") / "python"
        run([str(cls.python), "-m", "pip", "install", "--no-index", "--no-deps", "--disable-pip-version-check",
             str(cls.wheel)], cwd=str(root), env=env)
        cls.root, cls.env = root, env

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_wheel_carries_the_twenty_migrations_and_no_test(self):
        with zipfile.ZipFile(self.wheel) as z:
            names = z.namelist()
            sql = {Path(n).name: hashlib.sha256(z.read(n)).hexdigest() for n in names if n.endswith(".sql")}
        self.assertEqual(sql, SOURCE_SHA256)
        self.assertTrue(all(n.startswith(("archivist/", "archivist-")) for n in names), names[:5])
        self.assertIn("archivist/__main__.py", names)
        self.assertTrue(any(n.endswith("entry_points.txt") for n in names))

    def test_a_new_brain_is_made_from_the_installed_package(self):
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        home = self.root / "brain"
        out = run([str(self.python), "-I", "-c", NEW_BRAIN, str(home)], cwd=str(elsewhere), env=self.env)
        got = json.loads(out.stdout.strip().splitlines()[-1])
        site = self.venv.resolve()
        self.assertTrue(Path(got["package"]).resolve().is_relative_to(site), got["package"])
        self.assertTrue(Path(got["migrations"]).resolve().is_relative_to(site), got["migrations"])
        self.assertFalse(any(Path(p).resolve() == REPO or REPO in Path(p).resolve().parents for p in got["path"] if p),
                         got["path"])
        self.assertEqual((got["schema_version"], got["applied"], got["seeded"], got["found"]), (20, 20, True, True))
        self.assertEqual(Path(got["database"]), home / "data" / "second_brain.sqlite3")
        self.assertTrue((home / "data" / "second_brain.sqlite3").exists())
        installed = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(got["migrations"]).glob("*.sql")}
        self.assertEqual(installed, SOURCE_SHA256)

    def test_the_installed_command_exists_and_checks_its_configuration(self):
        script = self.python.with_name("archivist.exe" if os.name == "nt" else "archivist")
        self.assertTrue(script.exists())
        # the start imports the web framework, which this bare environment does not have: only the entry point's
        # own module is loaded here, to see that the command leads to it
        out = run([str(self.python), "-I", "-c",
                   "from importlib.metadata import entry_points; "
                   "print([e.value for e in entry_points(group='console_scripts') if e.name == 'archivist'])"],
                  cwd=str(self.root), env=self.env)
        # Loop 003: the command is the manager (the panel, the plain commands, `archivist serve`); before, it was
        # the engine's start, archivist.__main__:main, which `python -m archivist` still is
        self.assertEqual(out.stdout.strip(), "['archivist.manager.cli:main']")
        self.assertIn("archivist/manager/cli.py", zipfile.ZipFile(self.wheel).namelist())
        self.assertIn("archivist/manager/panel/app.py", zipfile.ZipFile(self.wheel).namelist())


if __name__ == "__main__":
    unittest.main()
