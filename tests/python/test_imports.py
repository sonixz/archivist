"""No file of the package leads back to the desktop app: a check on every import, lazy ones included.

The engine keeps several imports inside functions (its packages would otherwise import each other in a circle), so
a module left behind would only fail at run time, on the day its function is called. This walks the syntax tree of
every file of the package and fails when an import names: a part left out of the extraction (the installer, the
voice relays, the agent room, the browser backend, the old package name), a Windows-only API, a module of the
package that does not exist, or a third-party package that is not a declared dependency.
"""
import ast
import importlib.util
import sys
import tomllib
import unittest
from pathlib import Path

from tests.python.engine_process import REPO

PACKAGE = REPO / "archivist"
# Parts of Second Brain GD that are not in Archivist. A prefix matches the module and everything under it.
LEFT_OUT = {
    "engine": "the old package name",
    "archivist.installer": "the installer", "archivist.bootstrap": "the installer's start contract",
    "archivist.procutil": "Windows process helpers",
    "archivist.voice": "the voice relays", "websockets": "the voice relays' dependency",
    "archivist.agents": "the agent room", "archivist.assistant.agents": "the chat agents",
    "archivist.browser": "the browser backend", "archivist.api.capture_routes": "the capture bookmarklet",
    "archivist.missions": "missions", "archivist.api.mission_routes": "missions",
    "archivist.billing": "billing", "archivist.api.billing_routes": "billing",
    "archivist.mcp.client": "the engine as an MCP client", "archivist.mcp.oauth": "the engine as an MCP client",
    "archivist.mcp.local": "the engine as an MCP client", "archivist.mcp.catalog": "the engine as an MCP client",
    "archivist.brain.showcase": "the showcase", "archivist.brain.export_doc": "the printed export",
    "archivist.brain.mentions": "the chat's @ picker", "archivist.assistant.recording": "record and replay",
    "archivist.assistant.web": "the chat's web search", "archivist.sources.audio": "voice memos",
}
WINDOWS_ONLY = {"winreg", "_winreg", "msvcrt", "winsound", "_winapi", "nt", "win32api", "win32con", "pywintypes",
                "ctypes.wintypes"}
WINDOWS_NAMES = {"windll", "WinDLL", "oledll", "OleDLL", "WINFUNCTYPE"}  # ctypes.windll and its kin
WINDOWS_PROGRAMS = ("powershell", "pwsh", "cmd.exe")
# Imported by the package's own code although only fastapi is declared: fastapi requires them, the lock pins them.
COMES_WITH_A_DEPENDENCY = {"pydantic": "fastapi", "starlette": "fastapi", "rich": "textual"}
# The interface library of the control panel: only the panel may import it, and nothing of the engine imports the
# panel or the manager.
PANEL_ONLY = ("textual", "rich")
PANEL = "archivist/manager/panel/"
MANAGER = "archivist/manager/"


def declared_dependencies() -> set[str]:
    project = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    names = set()
    for spec in project["dependencies"]:
        name = spec
        for sep in ("==", ">=", "<=", "~=", "!=", ">", "<", "[", ";", " "):
            name = name.split(sep, 1)[0]
        names.add(name.strip().lower().replace("-", "_"))
    return names


def module_file(name: str) -> Path | None:
    """The file of a module of this package, or None when there is none."""
    path = REPO.joinpath(*name.split("."))
    if path.with_suffix(".py").is_file():
        return path.with_suffix(".py")
    if (path / "__init__.py").is_file():
        return path / "__init__.py"
    return None


def defines(module: str, attr: str) -> bool:
    """Whether a module of this package defines `attr` at its top level (a function, a class, a name, an import)."""
    tree = ast.parse(module_file(module).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == attr:
            return True
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(n, ast.Name) and n.id == attr for t in targets for n in ast.walk(t)):
                return True
        if isinstance(node, (ast.Import, ast.ImportFrom)) and any((a.asname or a.name).split(".")[0] == attr for a in node.names):
            return True
    return False


def problems_in(source: str, where: str, this_module: str = "archivist.x") -> list[str]:
    """Every forbidden or unresolved import of one file, as readable lines."""
    out: list[str] = []
    deps = declared_dependencies()

    def check(module: str, line: int) -> None:
        for prefix, what in LEFT_OUT.items():
            if module == prefix or module.startswith(prefix + "."):
                out.append(f"{where}:{line}: imports {module} ({what}: left out of Archivist)")
                return
        if module in WINDOWS_ONLY or module.split(".")[0] in WINDOWS_ONLY:
            out.append(f"{where}:{line}: imports {module} (a Windows-only API)")
            return
        top = module.split(".")[0]
        if top == "archivist":
            if module_file(module) is None:
                out.append(f"{where}:{line}: imports {module}, which does not exist")
        elif top in sys.stdlib_module_names:
            return
        elif top.lower() in deps or COMES_WITH_A_DEPENDENCY.get(top) in deps:
            if importlib.util.find_spec(top) is None:
                out.append(f"{where}:{line}: imports {module}, a declared dependency that is not installed")
        else:
            out.append(f"{where}:{line}: imports {module}, which is neither the standard library nor a declared dependency")

    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            for alias in node.names:
                check(alias.name, node.lineno)
        elif isinstance(node, ast.ImportFrom):
            if node.level:  # a relative import: resolve it against this file's package
                base = this_module.split(".")[:-node.level]
                module = ".".join(base + ([node.module] if node.module else []))
            else:
                module = node.module or ""
            before = len(out)
            check(module, node.lineno)
            if len(out) > before:
                continue
            for alias in node.names:
                full = f"{module}.{alias.name}"
                if any(full == p or full.startswith(p + ".") for p in LEFT_OUT):
                    out.append(f"{where}:{node.lineno}: imports {full} ({LEFT_OUT.get(full, 'left out of Archivist')})")
                elif full in WINDOWS_ONLY or (module == "ctypes" and alias.name in WINDOWS_NAMES):
                    out.append(f"{where}:{node.lineno}: imports {full} (a Windows-only API)")
                elif module.split(".")[0] == "archivist" and alias.name != "*" and module_file(full) is None \
                        and not defines(module, alias.name):
                    out.append(f"{where}:{node.lineno}: imports {alias.name} from {module}, which has no such name")
        elif isinstance(node, ast.Attribute) and node.attr in WINDOWS_NAMES and isinstance(node.value, ast.Name) \
                and node.value.id in ("ctypes", "ct"):
            out.append(f"{where}:{node.lineno}: uses ctypes.{node.attr} (a Windows-only API)")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "__import__" and node.args \
                and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
            check(node.args[0].value, node.lineno)
        elif isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "import_module" and node.args \
                and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
            check(node.args[0].value, node.lineno)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and not _is_docstring_like(node.value) \
                and node.value.strip().lower().split(" ")[0] in WINDOWS_PROGRAMS:
            out.append(f"{where}:{node.lineno}: names the program {node.value.strip()!r} (Windows only)")
    return out


def _is_docstring_like(text: str) -> bool:
    return "\n" in text or len(text) > 60


class ImportTests(unittest.TestCase):
    def test_no_file_of_the_package_imports_what_was_left_out_or_does_not_exist(self):
        files = sorted(PACKAGE.rglob("*.py"))
        self.assertGreater(len(files), 40)
        found: list[str] = []
        for path in files:
            module = ".".join(path.relative_to(REPO).with_suffix("").parts)
            found += problems_in(path.read_text(encoding="utf-8"), str(path.relative_to(REPO)), module)
        self.assertEqual(found, [], "\n" + "\n".join(found))

    def test_the_check_sees_what_it_must_see(self):
        """The check itself, on small pieces of code: each of these must be reported."""
        cases = {
            "from archivist.installer.state import load_state": "the installer",
            "def f():\n    from archivist.voice import live\n    return live": "the voice relays",
            "import archivist.voice.realtime": "the voice relays",
            "def f():\n    from archivist.agents.session import AgentManager": "the agent room",
            "async def f():\n    from archivist.browser.hub import HUB": "the browser backend",
            "from archivist import missions": "missions",
            "from archivist.mcp import client as mcp": "the engine as an MCP client",
            "from engine import brain": "the old package name",
            "import websockets": "the voice relays' dependency",
            "import winreg": "Windows-only",
            "def f():\n    import ctypes\n    return ctypes.windll.kernel32": "Windows-only",
            "from ctypes import windll": "Windows-only",
            "from ctypes import wintypes": "Windows-only",
            "import ctypes\napi = ctypes.WinDLL('advapi32')": "Windows-only",
            "import subprocess\nsubprocess.run(['powershell', '-NoProfile'])": "Windows only",
            "from archivist.brain import nothing_here": "no such name",
            "from archivist import no_such_module": "no such name",
            "import archivist.sources.nowhere": "does not exist",
            "def f():\n    from archivist.assistant.core import run_tool": "no such name",
            "__import__('archivist.missions')": "missions",
            "import importlib\nimportlib.import_module('archivist.voice.live')": "the voice relays",
            "import requests": "neither the standard library nor a declared dependency",
        }
        for code, expected in cases.items():
            got = problems_in(code, "case")
            self.assertTrue(got and any(expected in line for line in got), f"{code!r} gave {got}")
        fine = ("import json\nfrom pathlib import Path\nfrom archivist import brain, database\n"
                "from archivist.brain import archivist, meaning\nfrom archivist.assistant.core import _journal\n"
                "from fastapi import APIRouter\nfrom pydantic import BaseModel\nimport uvicorn\nimport psutil\n"
                "def f():\n    import pypdfium2 as pdfium\n    from archivist.sources import ocr\n    import ctypes\n")
        self.assertEqual(problems_in(fine, "fine"), [])

    def test_only_the_panel_imports_the_interface_library_and_the_engine_imports_no_manager(self):
        """Walks every import of the package, lazy ones included: `textual` and `rich` appear under
        archivist/manager/panel/ only; outside it the panel is imported inside a function only (when it opens);
        and no file outside archivist/manager/ imports archivist.manager."""
        wrong: list[str] = []
        panel_files = 0

        def walk(node: ast.AST, where: str, in_function: bool) -> None:
            for child in ast.iter_child_nodes(node):
                names: list[str] = []
                if isinstance(child, ast.Import):
                    names = [a.name for a in child.names]
                elif isinstance(child, ast.ImportFrom) and not child.level:
                    names = [child.module or ""] + [f"{child.module}.{a.name}" for a in child.names]
                for name in names:
                    if name.split(".")[0] in PANEL_ONLY and not where.startswith(PANEL):
                        wrong.append(f"{where}:{child.lineno}: imports {name} outside the panel")
                    if name.startswith("archivist.manager.panel") and not where.startswith(PANEL) and not in_function:
                        wrong.append(f"{where}:{child.lineno}: imports the panel at the top of the file")
                    if (name == "archivist.manager" or name.startswith("archivist.manager.")) and not where.startswith(MANAGER):
                        wrong.append(f"{where}:{child.lineno}: the engine imports {name}")
                walk(child, where, in_function or isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)))

        for path in sorted(PACKAGE.rglob("*.py")):
            where = path.relative_to(REPO).as_posix()
            panel_files += where.startswith(PANEL)
            walk(ast.parse(path.read_text(encoding="utf-8")), where, False)
        self.assertGreaterEqual(panel_files, 2)
        self.assertEqual(wrong, [], "\n" + "\n".join(wrong))
        seen: list[str] = []
        walk(ast.parse("import textual\ndef f():\n    from rich.text import Text\nfrom archivist.manager.panel import run\n"
                       "from archivist.manager import core\n"), "archivist/api/x.py", False)
        seen, wrong[:] = list(wrong), []
        for expected in ("x.py:1: imports textual outside the panel", "x.py:3: imports rich.text outside the panel",
                         "x.py:4: imports the panel at the top of the file", "x.py:5: the engine imports archivist.manager"):
            self.assertTrue(any(expected in line for line in seen), f"the check missed {expected!r}: {seen}")

    def test_the_engine_and_the_plain_commands_run_without_loading_the_interface_library(self):
        """For real, in a fresh interpreter: after importing the package, the engine's application, its start
        module and the command line, and after running a plain command, the engine's start checks and the bare
        command in a pipe, neither `textual` nor `rich` is among the loaded modules. Then again with the two
        packages made impossible to import: everything answers the same."""
        import subprocess
        import tempfile

        from tests.python.engine_process import base_env
        code = (
            "import sys, io, contextlib\n"
            "if BLOCK:\n"
            "    sys.modules['textual'] = None; sys.modules['rich'] = None\n"
            "import archivist, archivist.api.app, archivist.api.server, archivist.api.mcp_routes, archivist.mcp.server\n"
            "import archivist.manager, archivist.manager.cli as cli, archivist.manager.core, archivist.manager.engines\n"
            "out = io.StringIO()\n"
            "with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):\n"
            "    codes = [cli.main(['status', '--json']), cli.main(['serve']), cli.main([])]\n"
            "loaded = sorted(m for m in sys.modules if m.split('.')[0] in ('textual', 'rich') and sys.modules[m] is not None)\n"
            "print(codes, loaded)\n"
            "print(out.getvalue())\n")
        with tempfile.TemporaryDirectory(prefix="archivist-imports-") as tmp:
            env = base_env(Path(tmp))
            env["ARCHIVIST_HOME"] = str(Path(tmp) / "home")
            for block in ("False", "True"):
                out = subprocess.run([sys.executable, "-c", code.replace("BLOCK", block)], cwd=tmp, env=env,
                                     capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
                self.assertEqual(out.returncode, 0, out.stderr)
                # status answered (0); serve stopped at its own check, no token (2); the panel refused a pipe (2)
                self.assertEqual(out.stdout.splitlines()[0], "[0, 2, 2] []", out.stdout)
                self.assertIn("ARCHIVIST_API_TOKEN is missing", out.stdout)
                self.assertIn('"projects": []', out.stdout)

    def test_the_folders_left_out_are_not_there(self):
        for name in ("installer", "voice", "agents", "browser"):
            self.assertFalse((PACKAGE / name).exists(), name)
        self.assertEqual(sorted(p.name for p in PACKAGE.rglob("*") if p.suffix in (".ps1", ".bat", ".exe")), [])


if __name__ == "__main__":
    unittest.main()
