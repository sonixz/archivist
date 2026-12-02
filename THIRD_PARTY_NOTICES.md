# Third-party notices

Archivist is built on the work of others. It ships no third-party code: installing it downloads the packages
below from PyPI, at the versions pinned in `pyproject.toml` and `uv.lock`. Each package carries its full licence
text in its `*.dist-info` folder once installed. The licences are those each package declares in its metadata.

## Installed with the engine

| Package | Version | Licence |
|---|---|---|
| fastapi | 0.115.12 | MIT |
| starlette | 0.46.2 | BSD-3-Clause |
| uvicorn | 0.34.2 | BSD-3-Clause |
| click | 8.5.0 | BSD-3-Clause |
| h11 | 0.16.0 | MIT |
| anyio | 4.16.0 | MIT |
| idna | 3.20 | BSD-3-Clause |
| pydantic | 2.14.2 | MIT |
| pydantic-core | 2.50.2 | MIT |
| annotated-types | 0.8.0 | MIT |
| typing-extensions | 4.16.0 | PSF-2.0 |
| typing-inspection | 0.4.4 | MIT |
| psutil | 7.0.0 | BSD-3-Clause |
| pypdfium2 (with PDFium) | 4.30.0 | Apache-2.0 or BSD-3-Clause, and PDFium's third-party licences |

## Installed with the package for the control panel (never imported by the engine)

The panel in the terminal (`archivist` with no argument) is drawn with Textual. These eight packages are pure
Python; they are loaded only when the panel opens, never by `archivist serve`, the API or the plain commands
(`tests/python/test_imports.py` checks it). typing-extensions, listed above, is also required by Textual.

| Package | Version | Licence |
|---|---|---|
| textual | 8.2.8 | MIT |
| rich | 15.0.0 | MIT |
| markdown-it-py | 4.3.0 | MIT |
| mdit-py-plugins | 0.7.0 | MIT |
| mdurl | 0.1.2 | MIT |
| linkify-it-py | 2.2.0 | MIT |
| platformdirs | 4.14.9 | MIT |
| pygments | 2.21.0 | BSD-2-Clause |

## Development only (tests and CI, never imported by the engine)

| Package | Version | Licence |
|---|---|---|
| setuptools | 84.2.1 | MIT |
| ruff | 0.17.6 | MIT |

The official MCP Python SDK (group `mcp-sdk`: `tools/mcp_client_trial.py` and its test, a client of the engine)
and what it pulls in beyond the packages already listed above:

| Package | Version | Licence |
|---|---|---|
| mcp | 2.3.0 | MIT |
| mcp-types | 2.3.0 | MIT |
| attrs | 26.1.0 | MIT |
| httpcore2 | 2.17.0 | BSD-3-Clause |
| httpx2 | 2.17.0 | BSD-3-Clause |
| jsonschema | 4.26.0 | MIT |
| jsonschema-specifications | 2025.9.1 | MIT |
| opentelemetry-api | 1.45.2 | Apache-2.0 |
| pyjwt | 2.15.1 | MIT |
| python-multipart | 0.0.34 | Apache-2.0 |
| referencing | 0.37.0 | MIT |
| rpds-py | 2026.9.1 | MIT |
| sse-starlette | 3.0.3 | BSD-3-Clause |
| truststore | 0.10.5 | MIT |
| httpx2-jsfetch | 1.0 | BSD-3-Clause (in the lock for the `emscripten` platform only; not installed on Linux) |
| pywin32 | 312 | PSF-2.0 (in the lock for Windows only; not installed on Linux) |

## Used when present, never installed by Archivist

| Program | Licence | When |
|---|---|---|
| Tesseract OCR | Apache-2.0 | Reads scanned PDFs and pictures locally when `tesseract` is on the PATH. |

## Origin

The code is the engine of Second Brain GD (MIT, Copyright (c) 2026 sonixz), extracted at commit `49fdae7`.
See `docs/extraction-inventory.md` for what was kept, split and left out.
