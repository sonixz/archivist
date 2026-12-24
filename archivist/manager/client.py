"""A small client of one engine's HTTP API. Stdlib only; every call has a timeout.

The token is the engine's owner token; it is sent in the Authorization header and appears nowhere else: not in an
error, not in a representation of this object. The model key crosses this file once, in the body of `set_key`, and
comes back in nothing: an error keeps only a sentence the engine wrote itself (never the list a refused body is
answered with, which repeats what was sent), and the key's last characters the engine reports stop here.
"""
from __future__ import annotations

import json
import socket
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_TIMEOUT_S = 4.0
LONG_TIMEOUT_S = 30.0     # the provider's answer to a key check (the engine itself gives it ten seconds)
BACKUP_TIMEOUT_S = 300.0  # writing, checking or restoring a backup of a large Brain
CAPTURE_TIMEOUT_S = 180.0  # the engine reads a document, asks the model for a summary, then for a place
ASK_TIMEOUT_S = 180.0      # a search, then the model's answer; an engine busy filing answers late
KEY_FIELDS = ("configured", "source", "model", "provider")  # what is kept of the engine's answers about the key


class EngineError(Exception):
    """kind: "timeout" (connected, no answer in time: the engine is busy), "refused" (nothing listens),
    "http" (an answer that is not a success; `status` and the engine's own sentence)."""

    def __init__(self, kind: str, message: str, status: int = 0) -> None:
        super().__init__(message)
        self.kind, self.status = kind, status


class EngineClient:
    def __init__(self, url: str, token: str | None, timeout: float = DEFAULT_TIMEOUT_S) -> None:
        self.url, self._token, self.timeout = url.rstrip("/"), token, timeout

    def __repr__(self) -> str:
        return f"EngineClient({self.url!r})"

    def call(self, method: str, path: str, body: Any = None, timeout: float | None = None, auth: bool = True) -> Any:
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if auth:
            if not self._token:
                raise EngineError("http", "the manager holds no token for this engine (it was not started from here)", 401)
            headers["Authorization"] = f"Bearer {self._token}"
        req = urllib.request.Request(self.url + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                parsed = json.loads(exc.read() or b"null")
                said = (parsed.get("detail") or parsed.get("error") or "") if isinstance(parsed, dict) else ""
                detail = said if isinstance(said, str) else ""  # a list repeats the body that was sent: never shown
            except (ValueError, OSError):
                pass
            raise EngineError("http", detail or f"the engine answered HTTP {exc.code}", exc.code) from None
        except (socket.timeout, TimeoutError):
            raise EngineError("timeout", "the engine did not answer in time (busy)") from None
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, (socket.timeout, TimeoutError)):
                raise EngineError("timeout", "the engine did not answer in time (busy)") from None
            raise EngineError("refused", f"nothing answers at {self.url}") from None
        except OSError:
            raise EngineError("refused", f"nothing answers at {self.url}") from None
        try:
            return json.loads(raw) if raw else None
        except ValueError:
            raise EngineError("http", "the answer was not JSON: this is not an Archivist engine") from None

    # ------------------------------------------------------------------ state
    def health(self, timeout: float | None = None) -> dict[str, Any]:
        out = self.call("GET", "/health", timeout=timeout, auth=False)
        if not isinstance(out, dict) or "instance_id" not in out:
            raise EngineError("http", "the answer is not an Archivist engine's")
        return out

    def system_status(self) -> dict[str, Any]:
        return self.call("GET", "/system/status")

    # ------------------------------------------------------------------ what the Brain holds
    def overview(self) -> dict[str, Any]:
        return self.call("GET", "/brain/overview")

    def timeline(self, limit: int = 100) -> dict[str, Any]:
        return self.call("GET", f"/brain/timeline?limit={int(limit)}")

    # ------------------------------------------------------------------ the library (read only)
    def places(self) -> list[dict[str, Any]]:
        return self.call("GET", "/brain/places")["places"]

    def items(self, place_id: str, page: int = 1) -> dict[str, Any]:
        return self.call("GET", f"/brain/items?place={urllib.parse.quote(place_id)}&page={int(page)}")

    def item(self, item_id: str) -> dict[str, Any]:
        return self.call("GET", f"/brain/items/{urllib.parse.quote(item_id, safe='')}")

    def note(self, item_id: str) -> dict[str, Any]:
        return self.call("GET", f"/brain/notes/{urllib.parse.quote(item_id, safe='')}")

    def related(self, item_id: str) -> list[dict[str, Any]]:
        return self.call("GET", f"/brain/notes/{urllib.parse.quote(item_id, safe='')}/related")["related"]

    def history(self, item_id: str) -> dict[str, Any]:
        return self.call("GET", f"/brain/items/{urllib.parse.quote(item_id, safe='')}/history")

    def search(self, query: str, limit: int = 25) -> list[dict[str, Any]]:
        return self.call("GET", f"/brain/search?q={urllib.parse.quote(query)}&limit={int(limit)}",
                         timeout=max(self.timeout, 15.0))["results"]

    def search_documents(self, query: str, limit: int = 8) -> list[dict[str, Any]]:
        """Passages of the documents and pages the Brain has read (their whole text, not the item's summary) that
        hold the words. Read only."""
        return self.call("GET", f"/sources/search?q={urllib.parse.quote(query)}&limit={int(limit)}",
                         timeout=max(self.timeout, 15.0))["results"]

    def meaning_status(self) -> dict[str, Any]:
        return self.call("GET", "/brain/meaning/status")

    # ------------------------------------------------------------------ capture: what the owner gives
    # `capture: true` is what makes the engine write the owner as the author in the journal. These three create an
    # item in the Inbox; `classify` is the archivist filing it. None of them returns or logs the content.
    def capture_note(self, title: str, text: str) -> dict[str, Any]:
        return self.call("POST", "/brain/notes", {"title": title, "body": text, "capture": True})

    def capture_file(self, path: str) -> dict[str, Any]:
        """The engine reads the file at this path of this computer, keeps a copy as the original, makes an item."""
        return self.call("POST", "/sources/file", {"path": path, "capture": True}, timeout=max(self.timeout, CAPTURE_TIMEOUT_S))

    def capture_url(self, address: str) -> dict[str, Any]:
        """The engine fetches the address: the one call of a capture that leaves the machine."""
        return self.call("POST", "/sources/url", {"url": address, "capture": True}, timeout=max(self.timeout, CAPTURE_TIMEOUT_S))

    def classify(self, item_id: str) -> dict[str, Any]:
        """The archivist files one item now (one model call). 409 when the Brain has no model."""
        return self.call("POST", f"/assistant/classify/{urllib.parse.quote(item_id, safe='')}",
                         timeout=max(self.timeout, CAPTURE_TIMEOUT_S))

    def supported(self) -> list[str]:
        """The file types the engine reads (their suffixes)."""
        return list(self.call("GET", "/sources").get("supported") or [])

    # ------------------------------------------------------------------ the data
    def storage(self) -> dict[str, Any]:
        return self.call("GET", "/system/storage")

    def backups(self) -> dict[str, Any]:
        return self.call("GET", "/data/backups")

    def backup(self) -> dict[str, Any]:
        return self.call("POST", "/data/backups", timeout=BACKUP_TIMEOUT_S)

    def verify_backup(self, backup_id: str) -> dict[str, Any]:
        return self.call("POST", f"/data/backups/{urllib.parse.quote(backup_id, safe='')}/verify", timeout=BACKUP_TIMEOUT_S)

    def restore_backup(self, backup_id: str) -> dict[str, Any]:
        """Replaces the Brain's content by a backup's. The engine checks the backup, then makes a safety copy of
        what is there now (a backup of kind « before-restore »), and only then replaces."""
        return self.call("POST", f"/data/backups/{urllib.parse.quote(backup_id, safe='')}/restore", {"confirm": "RESTORE"},
                         timeout=BACKUP_TIMEOUT_S)

    # ------------------------------------------------------------------ the archivist
    def assistant_status(self) -> dict[str, Any]:
        return self.call("GET", "/assistant/status")

    def key_status(self) -> dict[str, Any]:
        """Whether a model key is set and where it comes from. The engine also returns the key's last four
        characters: they stop here."""
        out = self.call("GET", "/keys/openai")
        return {k: out.get(k) for k in KEY_FIELDS}

    def set_key(self, key: str) -> dict[str, Any]:
        """Hands a model key to the engine, which checks it with the provider and keeps it in a private file of the
        Brain's folder. A key the provider rejects is answered 422 with the provider's reason, and nothing is kept."""
        out = self.call("PUT", "/keys/openai", {"api_key": key}, timeout=max(self.timeout, LONG_TIMEOUT_S))
        check = out.get("check") or {}
        return {**{k: out.get(k) for k in KEY_FIELDS}, "check": {k: check.get(k) for k in ("ok", "status", "message")}}

    def test_key(self) -> dict[str, Any]:
        out = self.call("POST", "/keys/openai/test", timeout=max(self.timeout, LONG_TIMEOUT_S))
        return {k: out.get(k) for k in ("ok", "status", "message")}

    def remove_key(self) -> dict[str, Any]:
        out = self.call("DELETE", "/keys/openai")
        return {k: out.get(k) for k in KEY_FIELDS}

    def set_model(self, model: str) -> dict[str, Any]:
        return self.call("PATCH", "/assistant/settings", {"classify_model": model})

    def usage(self, day: str = "") -> dict[str, Any]:
        return self.call("GET", "/assistant/usage" + (f"?day={urllib.parse.quote(day)}" if day else ""))

    def ask(self, question: str, thread: list[dict[str, Any]]) -> dict[str, Any]:
        """A question answered by the archivist from what the Brain holds, with its sources. The thread is the
        turns before, oldest first. The engine writes nothing but its usage events."""
        return self.call("POST", "/assistant/ask", {"question": question, "thread": thread}, timeout=ASK_TIMEOUT_S)

    def costs(self, days: int = 30) -> dict[str, Any]:
        """The usage of the last `days` days (UTC), summed by the engine: by day, by kind, by model, the month under
        way and the ceiling. Read only; every amount is an estimate."""
        return self.call("GET", f"/assistant/costs?days={int(days)}", timeout=max(self.timeout, 10.0))

    def set_ceiling(self, amount: float | None) -> dict[str, Any]:
        """The monthly ceiling of this Brain, in dollars; None removes it. It only warns."""
        return self.call("PUT", "/assistant/costs/ceiling", {"monthly_usd": amount})

    def filing(self) -> dict[str, Any]:
        return self.call("GET", "/mcp/filing")

    # ------------------------------------------------------------------ MCP: clients, calls, proposals
    def calls(self) -> dict[str, Any]:
        return self.call("GET", "/mcp/calls")

    def mcp_status(self) -> dict[str, Any]:
        return self.call("GET", "/mcp/status")

    def clients(self) -> list[dict[str, Any]]:
        return self.call("GET", "/mcp/clients")["clients"]

    def create_client(self, name: str, level: str) -> dict[str, Any]:
        return self.call("POST", "/mcp/clients", {"name": name, "level": level})

    def set_level(self, client_id: str, level: str, trusted: bool | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {"level": level}
        if trusted is not None:
            body["direct"] = trusted
        return self.call("POST", f"/mcp/clients/{urllib.parse.quote(client_id)}/level", body)

    def revoke_client(self, client_id: str) -> dict[str, Any]:
        return self.call("DELETE", f"/mcp/clients/{urllib.parse.quote(client_id)}")

    def issuers(self) -> list[dict[str, Any]]:
        return self.call("GET", "/mcp/issuers")["issuers"]

    def create_issuer(self, name: str, level: str, trusted: bool, limit: int) -> dict[str, Any]:
        return self.call("POST", "/mcp/issuers", {"name": name, "level": level, "direct": trusted, "max_live": limit})

    def revoke_issuer(self, issuer_id: str, keep: bool = False) -> dict[str, Any]:
        return self.call("DELETE", f"/mcp/issuers/{urllib.parse.quote(issuer_id)}?accesses={'keep' if keep else 'revoke'}")

    def proposals(self, status: str = "pending") -> list[dict[str, Any]]:
        return self.call("GET", f"/mcp/proposals?status={urllib.parse.quote(status)}")["proposals"]

    def decide(self, proposal_id: str, choice: str) -> dict[str, Any]:
        return self.call("POST", f"/mcp/proposals/{urllib.parse.quote(proposal_id)}/{choice}", timeout=max(self.timeout, 15.0))
