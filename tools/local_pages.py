"""A few web pages served on this computer, for the tests and the trials of the capture of a web address: no test
and no trial ever fetches an address outside.

The engine refuses to fetch a local or private address (`archivist.sources.extract._public_host`), and that stays.
So an engine of these tests is `tools/engine_local_pages.py`: the real engine, which accepts ONE more address, the
one of this server, and still refuses every other local address.

    python -m tools.local_pages PORT          # for a trial by hand; ends on SIGTERM or Ctrl+C
"""
from __future__ import annotations

import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ENGINE_MODULE = "tools.engine_local_pages"
URL_VARIABLE = "LOCAL_PAGES_URL"

PRUNING_TITLE = "Winter pruning of apple trees"
PRUNING_TEXT = ("Prune apple trees in late winter, before the buds swell. Cut the crossing branches first, then the "
                "water shoots. Never take more than a quarter of the crown in one year.")
PAGES = {
    "/pruning": ("text/html; charset=utf-8",
                 f"<!doctype html><html lang='en'><head><title>{PRUNING_TITLE}</title></head><body><nav>Home · Orchard · "
                 f"Contact</nav><article><h1>{PRUNING_TITLE}</h1><p>{PRUNING_TEXT}</p></article>"
                 "<footer>A page of the local test server</footer></body></html>"),
    "/grafting": ("text/html; charset=utf-8",
                  "<!doctype html><html lang='en'><head><title>Grafting apple trees in spring</title></head><body><nav>Home · "
                  "Orchard</nav><article><h1>Grafting apple trees in spring</h1><p>Cut the scions in January and keep them cold. "
                  "Graft when the sap rises, whip and tongue, and bind the union with tape for one summer.</p></article></body></html>"),
    "/tea": ("text/html; charset=utf-8",
             "<!doctype html><html lang='ja'><head><title>お茶の淹れ方</title></head><body><p>お湯を七十度まで冷まし、"
             "茶葉を急須に入れて一分待ちます。最後の一滴まで注ぎ切ります。</p></body></html>"),
    "/plain": ("text/plain; charset=utf-8", "Tide tables for March: high water at 07:12 and 19:40 on the third day.\n"),
    "/empty": ("text/html; charset=utf-8", "<html><head><title>Nothing</title></head><body></body></html>"),
}


class PageServer:
    def __init__(self, port: int = 0) -> None:
        self.asked: list[str] = []  # the paths that were fetched, in order

        server = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802 (the name the standard library calls)
                server.asked.append(self.path)
                kind, text = PAGES.get(self.path, ("text/plain; charset=utf-8", ""))
                body = text.encode("utf-8")
                self.send_response(200 if self.path in PAGES else 404)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True, name="local-pages")

    def start(self) -> "PageServer":
        self.thread.start()
        return self

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()


def main(argv: list[str]) -> int:
    if len(argv) != 1 or not argv[0].isdigit():
        print("usage: python -m tools.local_pages PORT", file=sys.stderr)
        return 2
    pages = PageServer(int(argv[0]))
    print(f"local pages on {pages.url}: {', '.join(PAGES)}", flush=True)
    try:
        pages.server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
