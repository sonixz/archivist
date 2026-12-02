"""A stand-in for the model provider's key check, on this computer: no test and no trial ever sends a key outside.

The engine checks a model key with one request, GET <provider>/v1/models/<model> with the key as a bearer token
(`archivist.api.key_routes.verify_key`). `StubProvider` answers that request on 127.0.0.1: 200 for the keys it was
told to accept, 401 for any other, as the provider does. The keys are made-up strings; none is a real key.

An engine is pointed at it by `tools/engine_stub_provider.py`, started in place of the engine's own module.

    python -m tools.stub_provider PORT ACCEPTED_KEY...     # for a trial by hand; ends on SIGTERM
"""
from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

GOOD_KEY = "stub-good-key-0123456789abcdefghij"     # made up: accepted by the stub, known to no provider
OTHER_GOOD_KEY = "stub-other-key-9876543210zyxwvuts"
WRONG_KEY = "stub-wrong-key-0000000000000000000"     # made up: the stub rejects it, as a provider rejects a bad key
ENGINE_MODULE = "tools.engine_stub_provider"
URL_VARIABLE = "STUB_PROVIDER_URL"


class StubProvider:
    def __init__(self, accepted: tuple[str, ...] = (GOOD_KEY, OTHER_GOOD_KEY), port: int = 0) -> None:
        self.accepted = set(accepted)
        self.checks: list[tuple[str, int]] = []  # (the model asked about, the status answered): never a key
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802 (the name the standard library calls)
                given = self.headers.get("Authorization", "").partition(" ")[2].strip()
                status = 200 if self.path.startswith("/v1/models/") and given in stub.accepted else 401
                stub.checks.append((self.path.rsplit("/", 1)[-1], status))
                body = json.dumps({"id": self.path.rsplit("/", 1)[-1]} if status == 200 else
                                  {"error": {"message": "Incorrect API key provided."}}).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self) -> None:  # noqa: N802
                self.send_response(401)  # nothing here answers a model call: the engines use the stand-in model
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *_args) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True, name="stub-provider")

    def start(self) -> "StubProvider":
        self.thread.start()
        return self

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()


def main(argv: list[str]) -> int:
    import signal

    if len(argv) < 2:
        print(__doc__.split("\n\n")[-1].strip(), file=sys.stderr)
        return 2
    stub = StubProvider(tuple(argv[1:]), int(argv[0])).start()
    print(f"stub provider on {stub.url}: accepts {len(stub.accepted)} made-up key(s)", flush=True)
    done = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: done.set())
    signal.signal(signal.SIGINT, lambda *_: done.set())
    done.wait()
    stub.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
