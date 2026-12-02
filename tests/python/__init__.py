"""Test isolation: never reach the user's real OpenAI key.

The engine looks for the key in a private file of the data folder (each test has its own), then in
OPENAI_API_KEY. Tests drop the variable, so engines started by the tests (and their background meaning worker)
never call the real API or spend the user's credit. Tests that need a key set their own.
"""
import os

os.environ.pop("OPENAI_API_KEY", None)
os.environ.pop("OPENAI_ADMIN_KEY", None)

# The tests carried over from Second Brain GD set the SBGD_* names, which Archivist still reads. An ARCHIVIST_* name
# left in the developer's shell would win over them, so none reaches the tests.
for _name in [n for n in os.environ if n.startswith("ARCHIVIST_")]:
    os.environ.pop(_name)

# Local OCR is deterministic in tests (a fixed text); test_ocr runs the real Tesseract where it is installed.
os.environ.setdefault("SBGD_OCR", "fake")

# No test may reach the person's real data home (~/.local/share/archivist): the default home of this test run is a
# throwaway folder. A test that needs a home gives its own; one that forgets lands here, never in the real one.
# Processes the tests start get their own HOME (engine_process.base_env), or inherit this.
import atexit as _atexit
import shutil as _shutil
import tempfile as _tempfile

os.environ.pop("SBGD_HOME", None)
GUARD_DATA_HOME = _tempfile.mkdtemp(prefix="archivist-tests-default-home-")
os.environ["XDG_DATA_HOME"] = GUARD_DATA_HOME
_atexit.register(_shutil.rmtree, GUARD_DATA_HOME, True)
