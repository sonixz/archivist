#!/usr/bin/env python3
"""Check that the tracked files hold nothing that should not be published.

    python tools/check_public.py            # the tracked files of this repository
    python tools/check_public.py FILE ...   # only these files (paths relative to the repository)

It reads every file `git ls-files` lists (binary files are skipped) and prints one line per finding,
`file:line: rule: excerpt`, then exits 1. With nothing found it prints a count and exits 0.

What it looks for:

- machine: a path of the machine that built the repository (a Windows drive mounted in WSL, a home
  directory with a real name, the scratch folders of a session, the owner's own test home);
- key: a string shaped like a secret (a model key, a client token, a GitHub token, a private key);
- word: a cloud vendor's name, or words about selling, outside the one rule in VISION.md;
- speech: a sentence in French between « and », which is how the owner's spoken words were quoted
  before they were removed on 2026-12-01.

It is a net with wide meshes, not a proof: it knows a few shapes and a few words. Standard library only.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SELF = "tools/check_public.py"  # this file names what it looks for

# ---------------------------------------------------------------------------------------------
# The allow-list. Keep it short; each entry says why it is there.
# ---------------------------------------------------------------------------------------------

# Home directory names that are placeholders, not a person's.
PLACEHOLDER_HOMES = {"you", "user", "username", "name", "me", "alice", "bob", "runner"}

# Made-up tokens written in the tests and the documents; none ever opened anything.
KNOWN_FAKE_KEYS = {
    "sbmcp_this-token-was-never-issued",  # tests/python/test_http_mcp.py, test_sdk_client.py
    "sk-test-not-a-real-key-0123456789",  # tests/python/test_manager.py
}

# Files where a rule does not apply, as (rule, path): reason.
ALLOWED_FILES = {
    # The mission of the loop that did the cleaning names what had to go.
    ("word", "loops/006-mission.md"),
}

# The one line of VISION.md that states the rule: nothing of the kind is built here.
VISION_RULE = "The place where a commercial service is built or sold"

# The product's own French: examples of what a user may say to the archivist, in a docstring of
# archivist/brain/archivist.py and in the starter notes of archivist/brain/seed.py. Exact strings.
PRODUCT_FRENCH = {
    "Je veux structurer le projet X",
    "ajoute ça au Brain",
    "annule ça",
    "relis-moi ça",
    "l'article sur les agents qui…",
    "ouvre les captures",
}

# ---------------------------------------------------------------------------------------------
# The rules
# ---------------------------------------------------------------------------------------------

MACHINE = [
    re.compile(r"/mnt/[a-z]/"),
    re.compile(r"/tmp/claude-"),
]
# /home/<name>/ — but not <tmp>/home/…, $HOME-like placeholders, or a path inside another path.
HOME = re.compile(r"(?<![\w>.~$}-])/home/([A-Za-z_][A-Za-z0-9_.-]*)/")

KEYS = [
    re.compile(r"\bsk-[A-Za-z0-9_-]{24,}"),
    re.compile(r"\bsbmcp_[A-Za-z0-9_-]{24,}"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
]

WORDS = [
    re.compile(r"fly\.io", re.I),
    re.compile(r"monetis|monetiz", re.I),
    re.compile(r"commerci", re.I),
]

SPAN = re.compile(r"«([^«»]*)»")
# Function words of spoken French, with the spaces that keep them from matching inside English.
FRENCH = re.compile(
    r"(?: c'est | j'ai | ça | puis | qu'on | là,| est-ce que | t'es | on a | il faut | je | tu "
    r"| pour l'| avec le | dans le | qu'il | n'a | pas | lui | une | des | les | est | que )",
    re.I,
)


def tracked_files() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True
    ).stdout.decode("utf-8")
    return [name for name in out.split("\0") if name]


def line_of(text: str, position: int) -> int:
    return text.count("\n", 0, position) + 1


def excerpt(value: str) -> str:
    value = " ".join(value.split())
    return value if len(value) <= 70 else value[:67] + "..."


def masked(value: str) -> str:
    """A key-shaped string is never printed whole."""
    return value[:8] + "…" if len(value) > 8 else value


def check_text(path: str, text: str) -> list[tuple[int, str, str]]:
    """Findings of one file as (line, rule, excerpt)."""
    found: list[tuple[int, str, str]] = []

    if ("machine", path) not in ALLOWED_FILES:
        for pattern in MACHINE:
            for match in pattern.finditer(text):
                found.append((line_of(text, match.start()), "machine", excerpt(match.group(0))))
        for match in HOME.finditer(text):
            if match.group(1).lower() not in PLACEHOLDER_HOMES:
                found.append((line_of(text, match.start()), "machine", excerpt(match.group(0))))

    if ("key", path) not in ALLOWED_FILES:
        for pattern in KEYS:
            for match in pattern.finditer(text):
                if match.group(0) not in KNOWN_FAKE_KEYS:
                    found.append((line_of(text, match.start()), "key", masked(match.group(0))))

    if ("word", path) not in ALLOWED_FILES:
        for number, line in enumerate(text.split("\n"), start=1):
            if path == "VISION.md" and VISION_RULE in line:
                continue
            for pattern in WORDS:
                match = pattern.search(line)
                if match:
                    found.append((number, "word", excerpt(match.group(0))))

    if ("speech", path) not in ALLOWED_FILES:
        for match in SPAN.finditer(text):
            words = " ".join(match.group(1).split())
            if words not in PRODUCT_FRENCH and FRENCH.search(" " + words + " "):
                found.append((line_of(text, match.start()), "speech", excerpt(match.group(0))))

    return sorted(found)


def check(paths: list[str] | None = None) -> list[str]:
    """One line per finding, for the given files or for every tracked file."""
    lines: list[str] = []
    for path in paths if paths is not None else tracked_files():
        if path == SELF:
            continue
        try:
            text = (ROOT / path).read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
            continue  # a binary file, or a file removed and not yet committed
        for number, rule, shown in check_text(path, text):
            lines.append(f"{path}:{number}: {rule}: {shown}")
    return lines


def main(argv: list[str]) -> int:
    paths = argv or None
    findings = check(paths)
    for line in findings:
        print(line)
    if findings:
        print(f"{len(findings)} thing(s) that should not be published.", file=sys.stderr)
        return 1
    count = len(paths) if paths is not None else len(tracked_files())
    print(f"Nothing found in {count} file(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
