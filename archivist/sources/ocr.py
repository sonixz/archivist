"""Local OCR: the text of scanned PDFs and images, read on this machine.

Tesseract is used when it is installed (`tesseract` on PATH, with `fra`): nothing leaves the machine.
ARCHIVIST_OCR=fake (tests) returns a fixed text; ARCHIVIST_OCR=off disables local OCR; ARCHIVIST_OCR=recorded
replays the pages a real OCR read, from the JSON file ARCHIVIST_OCR_PAGES.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Callable

from archivist import env

RENDER_WIDTH = 2400   # pages are enlarged before reading: small print is read far better
TIMEOUT_S = 300


class OcrError(RuntimeError):
    pass


def engine_name() -> str | None:
    """Which local OCR engine this machine has ("tesseract", "fake") or None."""
    mode = (env.get("OCR") or "").strip().lower()
    if mode == "off":
        return None
    if mode in ("fake", "recorded"):
        return mode
    if shutil.which("tesseract"):
        return "tesseract"
    return None


Progress = Callable[[str, int, int], None]   # (stage, done, total): "render" or "ocr", pages done so far


def read_images(paths: list[Path], lang: str = "", on_page: Progress | None = None, pdf_pages: bool = False) -> list[str]:
    """Text of each image, in order. on_page("ocr", k, n) after each one. pdf_pages: the rendered pages of a PDF
    (the recorded mode replays its pages only for those; any other picture reads as what was recorded for it)."""
    engine = engine_name()
    if engine is None:
        raise OcrError("no local OCR on this machine")
    n = len(paths)
    tick = on_page or (lambda _s, _d, _t: None)
    if engine == "fake":
        out = []
        for i in range(n):
            out.append(f"Texte lu par OCR local (image {i + 1}) : Guide du compost, alterner matières vertes et brunes.")
            tick("ocr", i + 1, n)
        return out
    if engine == "recorded":
        import time

        import hashlib

        recorded = json.loads(Path(env.get("OCR_PAGES") or "").read_text(encoding="utf-8"))
        pages, pictures = recorded.get("pages", []), recorded.get("images", {})
        out = []
        for i in range(n):
            time.sleep(0.8)  # a real page takes about a second: the progress line has time to show
            if pdf_pages:
                out.append(pages[i] if i < len(pages) else "")
            else:  # a picture: only what a real OCR read in that very picture (by its content), else nothing
                out.append(str(pictures.get(hashlib.sha256(Path(paths[i]).read_bytes()).hexdigest(), "")))
            tick("ocr", i + 1, n)
        return out
    langs = "fra+eng"
    try:
        have = subprocess.run(["tesseract", "--list-langs"], capture_output=True, timeout=30).stdout.decode("utf-8", "replace")
        if "fra" not in have.split():
            langs = "eng"
    except (OSError, subprocess.TimeoutExpired):
        langs = "eng"
    texts = []
    for i, p in enumerate(paths):
        try:
            out = subprocess.run(["tesseract", str(p), "stdout", "-l", langs], capture_output=True, timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired as exc:
            raise OcrError("Tesseract took too long") from exc
        if out.returncode != 0:
            raise OcrError("Tesseract failed: " + out.stderr.decode("utf-8", "replace").strip()[:200])
        texts.append(out.stdout.decode("utf-8", "replace").strip())
        tick("ocr", i + 1, n)
    return texts


def read_pdf(path: Path, pages: int, max_pages: int = 60, on_progress: Progress | None = None) -> str:
    """Every page of a PDF made of images, rendered large and read locally."""
    from archivist.sources import render

    tick = on_progress or (lambda _s, _d, _t: None)
    n = min(pages, max_pages)
    with tempfile.TemporaryDirectory(prefix="sbgd-ocr-") as tmp:
        files = []
        for page in range(1, n + 1):
            f = Path(tmp) / f"p{page}.png"
            f.write_bytes(render.render_page(path, page, RENDER_WIDTH, Path(tmp) / "cache"))
            files.append(f)
            tick("render", page, n)
        texts = read_images(files, on_page=tick, pdf_pages=True)
    parts = [t.strip() for t in texts if t and t.strip()]
    if pages > max_pages:
        parts.append(f"[Pages {max_pages + 1} à {pages} non lues.]")
    return "\n\n".join(parts)
