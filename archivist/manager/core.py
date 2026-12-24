"""`Manager`: what the plain commands and the panel both call. No screen, no printing.

Every method that reaches a Brain goes through its engine's HTTP routes; none opens a database. The owner tokens
never leave this module and `registry`: no method returns one.
"""
from __future__ import annotations

import json
import os
import platform
import re
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any, Callable, Mapping

from archivist import VERSION
from archivist.manager import engines
from archivist.manager.client import EngineClient, EngineError
from archivist.manager.registry import LOOPBACK, ManagerError, Project, Registry, port_is_free, slugify
from archivist.paths import Layout, default_data_dir

LEVELS = ("read", "propose_items", "propose_changes")  # the engine's (archivist.mcp.server.LEVELS); a test compares
ISSUER_LIMIT, ISSUER_LIMIT_MAX = 20, 500  # the engine's (archivist.mcp.issuers.LIMIT, LIMIT_MAX); a test compares
LEVEL_WORDS = {"read": "reads", "propose_items": "reads, proposes items",
               "propose_changes": "reads, proposes items and changes"}
MODEL_KEY_VARIABLE = "OPENAI_API_KEY"
KEY_MIN, KEY_MAX = 20, 400  # the engine's own bounds for a key (archivist.api.key_routes.KeyIn); a test compares
# The models the engine has a price for (archivist.assistant.llm.PRICES; a test compares): what the panel offers.
MODEL_CHOICES = ("gpt-4o-mini", "gpt-4o", "gpt-6-luna", "gpt-6-sol", "gpt-6-astra")
PLACE_KINDS = (("project", "Projects"), ("area", "Areas"), ("resource", "Resources"), ("archive", "Archives"))
KEY_REFUSED = "the key was refused, nothing was saved: "
KEY_KEPT_NOTE = "a file only you can read; the manager never opens it"
NOTE_MAX = 200_000                  # characters of a note's text (archivist.api.brain_routes.NoteIn); a test compares
TITLE_MAX = 300                     # characters of a title (the same model)
FILE_MAX_BYTES = 15 * 1024 * 1024   # the largest file the engine reads (archivist.sources.extract.MAX_BYTES); a test compares
FOLDER_MAX_FILES = 5000             # a folder with more files than this is not counted to the end: give a subfolder
CAPTURE_KINDS = (("note", "a note typed here"), ("file", "a file of this computer, by its path"),
                 ("folder", "a folder: every file it holds that the engine can read"),
                 ("url", "a web address: the engine fetches the page"))
NO_MODEL_REASON = "this Brain has no model: it waits in the Inbox and is filed as soon as a key is saved"
COST_PERIODS = ((1, "today"), (7, "the last 7 days"), (30, "the last 30 days"))  # what the Costs tab offers
COSTS_MAX_DAYS = 366                # the engine's own bound (archivist.assistant.usage.MAX_DAYS); a test compares
CEILING_MAX = 100_000.0             # the engine's own bound (archivist.assistant.usage.CEILING_MAX); a test compares
ESTIMATE_NOTE = ("An estimate, not an invoice: the tokens the provider's answers reported, priced with a table kept "
                 "in the code. Left out: calls that failed before an answer, calls whose model has no price in the "
                 "table (counted apart), and what only the provider knows (its rounding, cached or discounted "
                 "tokens, taxes).")
FIXED_MODELS_NOTE = ("The model you chose files, summarises and answers your questions. Pictures are described by a small vision model and "
                     "vectors are made by a vector model, whatever the choice: they show as their own lines.")
QUESTION_MAX = 2000                 # characters of a question (archivist.assistant.conversation.QUESTION_MAX); a test compares
THREAD_KEPT = 6                     # turns of a thread sent with a question (the engine sends no more to the model)
NOT_KEPT_NOTE = ("The conversation is not kept: the Brain writes nothing down, and closing it ends the thread. "
                 "Each answer is one model call, counted in Costs as « conversation ».")
NEXT_STEPS_NOTE = "A new Brain is empty until an agent proposes something: the archivist is the only door."


class Manager:
    def __init__(self, home: Path | None = None, environ: Mapping[str, str] | None = None) -> None:
        self.environ: Mapping[str, str] = os.environ if environ is None else environ
        self.home = Path(home) if home is not None else default_data_dir()
        self.registry = Registry(self.home)

    # ------------------------------------------------------------------ projects
    def projects(self) -> list[Project]:
        return self.registry.load()

    def project(self, ref: str) -> Project:
        """A project by its slug or its name (case does not matter)."""
        projects = self.projects()
        wanted = ref.strip().casefold()
        for p in projects:
            if p.slug == wanted or p.name.casefold() == wanted or p.slug == slugify(ref):
                return p
        known = ", ".join(p.slug for p in projects) or "none yet"
        raise ManagerError(f"no project named {ref!r} (known: {known})")

    def create(self, name: str, start: bool = True) -> Project:
        """A new project: a Brain in its own folder under the home, on the next free loopback port; started."""
        name = " ".join(str(name or "").split())
        slug = slugify(name)
        if not slug:
            raise ManagerError("a project needs a name with at least one letter or digit")
        with self.registry.changing() as projects:
            if any(p.slug == slug for p in projects):
                raise ManagerError(f"a project named {slug!r} already exists")
            folder = self.registry.brains / slug
            if folder.exists() and any(folder.iterdir()):
                raise ManagerError(f"the folder {folder} already holds something (a project removed from the list "
                                   "keeps its data): choose another name")
            folder.mkdir(parents=True, exist_ok=True, mode=0o700)
            project = Project(slug=slug, name=name[:60], folder=str(folder), port=self.registry.free_port(projects),
                              created_at=_now())
            projects.append(project)
        if start:
            self.start(slug)
        return self.project(slug)

    def adoptable(self) -> Path | None:
        """The folder of a single Brain made before the manager (the home itself, holding data/second_brain.sqlite3),
        when no project uses it yet. Looking does not touch it."""
        if not Layout(self.home).database.is_file():
            return None
        if any(Path(p.folder) == self.home for p in self.projects()):
            return None
        return self.home

    def adopt(self, name: str = "", start: bool = False) -> Project:
        """Takes the existing Brain as a project, where it is: nothing is moved, copied or opened. It stays as it
        was until it is started."""
        folder = self.adoptable()
        if folder is None:
            raise ManagerError(f"no existing Brain to adopt in {self.home}")
        name = " ".join(str(name or "").split()) or "My Brain"
        slug = slugify(name)
        if not slug:
            raise ManagerError("a project needs a name with at least one letter or digit")
        with self.registry.changing() as projects:
            if any(p.slug == slug for p in projects):
                raise ManagerError(f"a project named {slug!r} already exists")
            projects.append(Project(slug=slug, name=name[:60], folder=str(folder), adopted=True,
                                    port=self.registry.free_port(projects), created_at=_now()))
        if start:
            self.start(slug)
        return self.project(slug)

    def start(self, ref: str, new_port: bool = False) -> dict[str, Any]:
        project = self.project(ref)
        if new_port and not engines.alive(project.pid, project.pid_started):
            with self.registry.changing() as projects:
                port = self.registry.free_port(projects)
                next(p for p in projects if p.slug == project.slug).port = port
            project = self.project(project.slug)
        return engines.start(self.registry, project, self.environ)

    def stop(self, ref: str) -> dict[str, Any]:
        return engines.stop(self.registry, self.project(ref))

    def remove(self, ref: str) -> dict[str, Any]:
        """Takes a project off the list. Its data folder is kept as it is; a running Brain must be stopped first."""
        project = self.project(ref)
        if engines.alive(project.pid, project.pid_started):
            raise ManagerError(f"{project.name} is running: stop it first (archivist projects stop {project.slug})")
        with self.registry.changing() as projects:
            projects[:] = [p for p in projects if p.slug != project.slug]
        self.registry.drop_token(project.slug)
        return {"removed": project.slug, "data_kept_in": project.folder}

    # ------------------------------------------------------------------ state
    def state(self, project: Project, timeout: float = engines.HEALTH_TIMEOUT_S) -> dict[str, Any]:
        return engines.state(self.registry, project, timeout)

    def client(self, project: Project, timeout: float = 4.0) -> EngineClient:
        return EngineClient(project.url, self.registry.read_token(project.slug), timeout)

    def _running_client(self, ref: str, timeout: float = 4.0) -> tuple[Project, EngineClient]:
        project = self.project(ref)
        if not engines.alive(project.pid, project.pid_started):
            raise ManagerError(f"{project.name} is stopped: start it first (archivist projects start {project.slug})")
        return project, self.client(project, timeout)

    def row(self, project: Project, timeout: float = engines.HEALTH_TIMEOUT_S) -> dict[str, Any]:
        """One line of the list of Brains: the state, the address, and the counts when the engine answers."""
        st = self.state(project, timeout)
        row: dict[str, Any] = {"slug": project.slug, "name": project.name, "state": st["state"], "address": LOOPBACK,
                               "port": project.port, "url": project.url, "mcp_url": project.mcp_url,
                               "folder": project.folder, "adopted": project.adopted, "pid": st["pid"],
                               "reason": st["reason"], "note": st["note"], "uptime_s": st["uptime_s"],
                               "memory_bytes": st["memory_bytes"], "items": None, "inbox": None,
                               "proposals_waiting": None, "model": None,
                               "month_estimate_usd": None, "ceiling_usd": None, "ceiling_level": None,
                               "ceiling_percent": None}
        if st["state"] == "running":
            try:
                c = self.client(project, max(timeout, 2.0))
                o = c.overview()
                row.update(items=o["items"], inbox=o["inbox"], proposals_waiting=o["proposals_waiting"])
                a = c.assistant_status()
                row["model"] = ("stand-in" if a.get("provider") == "fake" else "set") if a.get("configured") else "none"
                try:
                    month = c.costs(1)  # the month under way comes with any range: the smallest one is asked
                    row.update(month_estimate_usd=month["month"]["estimated_cost_usd"],
                               ceiling_usd=month["ceiling"]["monthly_usd"], ceiling_level=month["ceiling"]["level"],
                               ceiling_percent=month["ceiling"]["percent"])
                except EngineError as exc:
                    if exc.kind != "http":  # an engine that does not know the route keeps its row; a busy one is busy
                        raise
            except EngineError as exc:
                if exc.kind == "timeout":
                    row.update(state="busy", note="alive, not answering in time: the archivist is probably filing")
                else:
                    row["note"] = str(exc)
        return row

    def status(self, timeout: float = engines.HEALTH_TIMEOUT_S) -> dict[str, Any]:
        """Everything `archivist status` says: the environment in short and one row per project."""
        rows = [self.row(p, timeout) for p in self.projects()]
        adopt = self.adoptable()
        return {"version": VERSION, "home": str(self.home), "address": LOOPBACK, "model": self.model(),
                "projects": rows, "adoptable": str(adopt) if adopt else None,
                "summary": summary(rows, self.model())}

    # ------------------------------------------------------------------ the environment
    def model(self) -> dict[str, Any]:
        """Whether a Brain started now would have a model, and from where. Never the key itself: only whether the
        variable is set. A key saved inside one Brain's folder is that engine's to report (its Archivist tab)."""
        if (self.environ.get("ARCHIVIST_ASSISTANT_PROVIDER") or self.environ.get("SBGD_ASSISTANT_PROVIDER")) == "fake":
            return {"available": True, "source": "stand-in",
                    "words": "the stand-in model (ARCHIVIST_ASSISTANT_PROVIDER=fake): no key, no outside call"}
        source = self.environ.get("ARCHIVIST_KEY_SOURCE", self.environ.get("SBGD_KEY_SOURCE")) or "any"
        if source.strip().lower() != "any":
            return {"available": False, "source": "none",
                    "words": "each Brain uses only the key saved in it (ARCHIVIST_KEY_SOURCE=brain): archivist key set <project>"}
        if (self.environ.get(MODEL_KEY_VARIABLE) or "").strip():
            return {"available": True, "source": "environment",
                    "words": f"a key is set in the environment variable {MODEL_KEY_VARIABLE}"}
        return {"available": False, "source": "none",
                "words": f"no key in this shell: a Brain started now would keep its items in the Inbox; a running Brain keeps the key it was started with (give one Brain its own with archivist key set <project>, or export {MODEL_KEY_VARIABLE} first)"}

    def environment(self, with_size: bool = True, with_ports: bool = True) -> dict[str, Any]:
        in_venv = sys.prefix != sys.base_prefix
        projects = self.projects() if with_ports else []
        ports = []
        for p in projects:
            st = self.state(p, 1.0)["state"]
            ports.append({"port": p.port, "project": p.name, "slug": p.slug, "state": st,
                          "listening": st in ("running", "busy") or not port_is_free(p.port)})
        return {"python": platform.python_version(), "python_executable": sys.executable,
                "virtual_environment": sys.prefix if in_venv else None, "archivist": VERSION,
                "platform": f"{platform.system()} {platform.release()} ({platform.machine()})",
                "home": str(self.home), "home_exists": self.home.exists(),
                "home_size_bytes": folder_size(self.home) if with_size else None,
                "registry": str(self.registry.file), "address": LOOPBACK, "model": self.model(), "ports": ports}

    # ------------------------------------------------------------------ users (MCP clients)
    def users(self, ref: str) -> list[dict[str, Any]]:
        _, c = self._running_client(ref)
        return [_user(u) for u in c.clients()]

    def add_user(self, ref: str, name: str, level: str = "propose_items", trusted: bool = False) -> dict[str, Any]:
        """A new user of a Brain. The answer holds its token, shown once: the engine keeps only its hash."""
        if level not in LEVELS:
            raise ManagerError(f"unknown level {level!r}: one of {', '.join(LEVELS)}")
        name = " ".join(str(name or "").split())
        if not name:
            raise ManagerError("a user needs a name")
        project, c = self._running_client(ref)
        made = c.create_client(name, level)
        if trusted:
            c.set_level(made["id"], level, True)
        user = _user({**made, "direct": 1 if trusted else 0})
        user["token"] = made["token"]
        user["mcp_url"] = project.mcp_url
        user["configuration"] = configuration_block(project, made["token"])
        user["commands"] = agent_commands(project, made["token"])
        return user

    def _user_id(self, c: EngineClient, user: str) -> dict[str, Any]:
        users = c.clients()
        found = [u for u in users if u["id"] == user] or [u for u in users if u["name"].casefold() == user.casefold()]
        if not found:
            raise ManagerError(f"no user {user!r} in this Brain")
        if len(found) > 1:
            raise ManagerError(f"several users are named {user!r}: give the id ({', '.join(u['id'] for u in found)})")
        return found[0]

    def set_user(self, ref: str, user: str, level: str | None = None, trusted: bool | None = None) -> dict[str, Any]:
        if level is not None and level not in LEVELS:
            raise ManagerError(f"unknown level {level!r}: one of {', '.join(LEVELS)}")
        _, c = self._running_client(ref)
        u = self._user_id(c, user)
        c.set_level(u["id"], level or u["level"], trusted)
        return _user(next(x for x in c.clients() if x["id"] == u["id"]))

    def revoke_user(self, ref: str, user: str) -> dict[str, Any]:
        _, c = self._running_client(ref)
        u = self._user_id(c, user)
        c.revoke_client(u["id"])
        return {"revoked": u["id"], "name": u["name"]}

    # ------------------------------------------------------------------ issuers
    def issuers(self, ref: str) -> list[dict[str, Any]]:
        """The issuers of a Brain: tokens that can only make users, within bounds, and revoke those they made."""
        _, c = self._running_client(ref)
        return [_issuer(i) for i in c.issuers()]

    def add_issuer(self, ref: str, name: str, level: str = "propose_items", trusted: bool = False,
                   limit: int = ISSUER_LIMIT) -> dict[str, Any]:
        """A new issuer of a Brain. The answer holds its token, shown once: the engine keeps only its hash."""
        if level not in LEVELS:
            raise ManagerError(f"unknown level {level!r}: one of {', '.join(LEVELS)}")
        name = " ".join(str(name or "").split())
        if not name:
            raise ManagerError("an issuer needs a name")
        if not 1 <= limit <= ISSUER_LIMIT_MAX:
            raise ManagerError(f"the limit of live users is a number from 1 to {ISSUER_LIMIT_MAX}")
        project, c = self._running_client(ref)
        made = c.create_issuer(name, level, trusted, limit)
        issuer = _issuer(made)
        issuer["token"] = made["token"]
        issuer["url"] = project.url
        return issuer

    def revoke_issuer(self, ref: str, issuer: str, keep: bool = False) -> dict[str, Any]:
        """Revokes an issuer, and the users it made that are not revoked yet unless `keep`."""
        _, c = self._running_client(ref)
        all_ = c.issuers()
        found = [i for i in all_ if i["id"] == issuer] or [i for i in all_ if i["name"].casefold() == issuer.casefold()]
        if not found:
            raise ManagerError(f"no issuer {issuer!r} in this Brain")
        if len(found) > 1:
            raise ManagerError(f"several issuers are named {issuer!r}: give the id ({', '.join(i['id'] for i in found)})")
        out = c.revoke_issuer(found[0]["id"], keep)
        return {"revoked": found[0]["id"], "name": found[0]["name"], "users_revoked": out["accesses_revoked"],
                "users_kept": out["accesses_kept"]}

    # ------------------------------------------------------------------ proposals
    def proposals(self, ref: str, status: str = "pending") -> list[dict[str, Any]]:
        _, c = self._running_client(ref)
        return [_proposal(p) for p in c.proposals(status)]

    def decide(self, ref: str, proposal_id: str, choice: str) -> dict[str, Any]:
        """Approves or rejects one waiting proposal and returns its receipt. Approving creates the item at once;
        the archivist then files it in the background, and the receipt of the proposal is rewritten to say where."""
        if choice not in ("approve", "reject"):
            raise ManagerError("approve or reject")
        _, c = self._running_client(ref)
        waiting = {p["id"] for p in c.proposals("pending")}
        if proposal_id not in waiting:
            raise ManagerError(f"no waiting proposal {proposal_id!r} in this Brain")
        out = c.decide(proposal_id, choice)
        result = (out.get("results") or [{}])[0]
        return {"proposal": proposal_id, "status": result.get("status"), "receipt": result.get("receipt"),
                "item": result.get("item"), "filing": out.get("filing", 0)}


    # ------------------------------------------------------------------ the model key of one Brain
    def key_status(self, ref: str) -> dict[str, Any]:
        """Whether this Brain's archivist can file, and where its model comes from: a key saved in this Brain, the
        environment its engine was started with, the stand-in model, or nothing. Never the key."""
        project, c = self._running_client(ref)
        return key_state(project, c.key_status(), c.assistant_status())

    def set_key(self, ref: str, key: str) -> dict[str, Any]:
        """Gives a Brain its model key. The engine checks it with the provider before keeping it: a key the
        provider rejects is refused with the provider's reason and nothing changes. The key is kept by the engine
        in a private file of the Brain's folder; the manager keeps it nowhere and returns it in nothing."""
        key = str(key or "").strip()
        if not KEY_MIN <= len(key) <= KEY_MAX or any(ch.isspace() for ch in key):
            raise ManagerError(f"this is not a key ({KEY_MIN} to {KEY_MAX} characters, no space): nothing was saved")
        project, c = self._running_client(ref)
        try:
            out = c.set_key(key)
        except EngineError as exc:
            said = hide(str(exc), key)
            if exc.kind == "http" and exc.status == 422:
                raise ManagerError(KEY_REFUSED + (said or "the provider rejected it")) from None
            raise EngineError(exc.kind, said, exc.status) from None
        state = key_state(project, out, c.assistant_status())
        check = out.get("check") or {}
        state["tested"] = bool(check.get("ok"))
        state["check"] = hide(str(check.get("message") or ""), key)
        return state

    def test_key(self, ref: str) -> dict[str, Any]:
        """Asks the provider whether the key this Brain uses is accepted for the model it files with."""
        project, c = self._running_client(ref)
        try:
            out = c.test_key()
        except EngineError as exc:
            if exc.kind == "http" and exc.status == 404:
                state = key_state(project, c.key_status(), c.assistant_status())
                raise ManagerError("no key to test in this Brain"
                                   + (": it files with the stand-in model, which needs none" if state["stand_in"] else
                                      f" (archivist key set {project.slug})")) from None
            raise
        return {"ok": bool(out.get("ok")), "message": str(out.get("message") or ""), "model": c.key_status().get("model")}

    def remove_key(self, ref: str) -> dict[str, Any]:
        """Removes the key saved in this Brain. A key that comes from the environment is not this command's to
        remove: it lasts as long as the engine that was started with it."""
        project, c = self._running_client(ref)
        before = c.key_status()
        if before.get("source") != "file":
            raise ManagerError("no key is saved in this Brain" + (
                f": the one it uses comes from the environment variable {MODEL_KEY_VARIABLE} of the shell that "
                "started it, and goes when it is started without it" if before.get("source") == "env" else ""))
        return {"removed": True, **key_state(project, c.remove_key(), c.assistant_status())}

    def set_model(self, ref: str, model: str) -> dict[str, Any]:
        """The model the archivist files with. The engine takes any name; the ones it has a price for are
        MODEL_CHOICES."""
        model = str(model or "").strip()
        if not model or len(model) > 60 or any(ch.isspace() for ch in model):
            raise ManagerError("a model is one name without spaces, for example " + MODEL_CHOICES[0])
        project, c = self._running_client(ref)
        c.set_model(model)
        return {**key_state(project, c.key_status(), c.assistant_status()), "priced": model in MODEL_CHOICES}

    # ------------------------------------------------------------------ what a Brain's model calls cost
    def costs(self, ref: str, days: int = 30) -> dict[str, Any]:
        """What the model calls of the last `days` days add up to (UTC days, today included), as the engine sums
        its own usage events: the total, every day, by kind of use, by model, the items filed and the average
        for one, the calls with no price, the calendar month under way and the ceiling. Every amount is an
        estimate from a price table, never an invoice. Reading changes nothing."""
        try:
            days = int(days)
        except (TypeError, ValueError):
            raise ManagerError("--days takes a whole number of days") from None
        if not 1 <= days <= COSTS_MAX_DAYS:
            raise ManagerError(f"a range is 1 to {COSTS_MAX_DAYS} days")
        project, c = self._running_client(ref)
        out = c.costs(days)
        a = c.assistant_status()
        stand_in = a.get("provider") == "fake"
        return {"brain": project.slug, "name": project.name, "estimate": True, "note": ESTIMATE_NOTE,
                "models_note": FIXED_MODELS_NOTE, "stand_in": stand_in,
                "can_file": bool(a.get("configured")), "files_with": a.get("assistant_classify_model"),
                "range": out["range"], "total": out["total"], "by_day": out["by_day"], "by_kind": out["by_kind"],
                "by_model": out["by_model"], "items_filed": out["items_filed"], "per_item_usd": out["per_item_usd"],
                "month": out["month"], "ceiling": {**out["ceiling"], "words": ceiling_words(out["ceiling"], out["month"])},
                "prices": {k: out["prices"][k] for k in ("read", "source", "currency")}, "by_user": out.get("by_user", "")}

    def set_ceiling(self, ref: str, amount: Any) -> dict[str, Any]:
        """The monthly ceiling of a Brain: an amount in dollars above 0, or none (« none », « off », nothing) to
        remove it. A warning only: at 80 percent and at 100 percent the panel and the commands say so, and
        nothing is blocked."""
        value = parse_amount(amount)
        project, c = self._running_client(ref)
        try:
            out = c.set_ceiling(value)
        except EngineError as exc:
            if exc.kind == "http" and exc.status == 422:
                raise ManagerError(f"not a ceiling ({exc}): nothing was changed") from None
            raise
        return {"brain": project.slug, "name": project.name, "ceiling": {**out["ceiling"],
                "words": ceiling_words(out["ceiling"], out["month"])}, "month": out["month"], "nothing_is_blocked": True}

    # ------------------------------------------------------------------ the library: reading what a Brain holds
    def places(self, ref: str) -> dict[str, Any]:
        """The places of a Brain grouped by PARA kind (projects, areas, resources, archives), each with its number
        of items, and the Inbox apart."""
        _, c = self._running_client(ref)
        return grouped(c.places())

    def _place(self, c: EngineClient, place: str) -> dict[str, Any]:
        places = c.places()
        wanted = str(place or "").strip()
        found = [p for p in places if p["id"] == wanted] or \
                [p for p in places if p["name"].casefold() == wanted.casefold()] or \
                [p for p in places if p["kind"] == "inbox" and wanted.casefold() == "inbox"]
        if not found:
            raise ManagerError(f"no place named {wanted!r} in this Brain")
        if len(found) > 1:
            raise ManagerError(f"several places are named {wanted!r}: give the id ({', '.join(p['id'] for p in found)})")
        return found[0]

    def items(self, ref: str, place: str = "inbox", page: int = 1) -> dict[str, Any]:
        """One page of the items of a place (its id or its name; « inbox » for the Inbox), newest first."""
        _, c = self._running_client(ref)
        out = c.items(self._place(c, place)["id"], max(1, int(page)))
        return {"place": out["place"], "page": out["page"], "pages": out["pages"], "total": out["total"],
                "page_size": out.get("page_size"), "items": out["items"]}

    def item(self, ref: str, item_id: str) -> dict[str, Any]:
        """One item in full: its text, where it is filed, its themes, its links, where it came from (and where the
        original of a file or a page is kept), who proposed or captured it, and the items the engine finds
        related."""
        _, c = self._running_client(ref)
        item_id = str(item_id or "").strip()
        if not item_id:
            raise ManagerError("an item is named by its id (archivist items list shows them)")
        try:
            i, n = c.item(item_id), c.note(item_id)
        except EngineError as exc:
            if exc.kind == "http" and exc.status == 404:
                raise ManagerError(f"no item {item_id!r} in this Brain") from None
            raise
        h = c.history(item_id)
        related = [{"id": r["id"], "title": r["title"], "score": round(float(r.get("score") or 0), 2)} for r in c.related(item_id)]
        origin = (i.get("source") or {}).get("uri") or i.get("origin_uri") or ""
        original = (i.get("source") or {}).get("original")
        return {"id": i["id"], "title": i["title"], "place": i.get("place") or "", "place_id": i.get("space_id"),
                "type": i.get("item_type") or i.get("kind"), "filed": bool(i.get("filed")),
                "themes": [str(t.get("name") if isinstance(t, dict) else t) for t in (i.get("themes") or [])],
                "tags": list(n.get("tags") or []), "origin": i.get("origin") or "", "origin_address": origin,
                "original": os.path.join(self.project(ref).folder, original) if original else None,
                "proposed_by": h.get("proposed_by"), "proposed_at": (h.get("proposal") or {}).get("created_at"),
                "created_at": n.get("created_at"), "updated_at": n.get("updated_at"),
                "summary": i.get("summary") or "", "question": i.get("question") or "", "receipt": i.get("receipt") or "",
                "links_out": list(n.get("links_out") or []), "links_in": list(n.get("links_in") or []),
                "related": related, "history": h.get("entries") or [], "text": n.get("body") or ""}

    def search(self, ref: str, query: str, limit: int = 25) -> dict[str, Any]:
        """Items found for some words: by meaning when this Brain has a model and has read its items with it, and
        always by the words themselves. Says which."""
        query = " ".join(str(query or "").split())[:200]
        if not query:
            raise ManagerError("search needs at least one word")
        _, c = self._running_client(ref)
        model = bool(c.assistant_status().get("configured"))
        ready = bool((c.meaning_status().get("embeddings") or {}).get("available"))
        names = {p["id"]: p["name"] for p in c.places()}
        results = [{"id": r["id"], "title": r["title"], "place": names.get(r.get("space_id"), ""),
                    "match": r.get("match") or "words", "updated": str(r.get("updated_at") or "")[:10],
                    "snippet": " ".join(str(r.get("snippet") or "").split())[:200]} for r in c.search(query, limit)]
        # An item made from a file or a web page holds a summary; the words of the document itself are in what
        # the engine read of it. Items found there and not above are added, and say so.
        seen = {r["id"]: r for r in results}
        words = [w for w in query.casefold().split() if len(w) >= 3]
        for d in c.search_documents(query[:300], 30):
            item_id = d.get("note_id")
            passage = " ".join(str(d.get("snippet") or "").replace("[", "").replace("]", "").split())
            if not item_id or not (d.get("match") == "words" or any(w in passage.casefold() for w in words)):
                continue  # only a passage that holds the words: what is close in meaning is already above
            if item_id in seen:
                if seen[item_id]["match"] == "meaning":  # found by meaning, and its document holds the words: say so
                    seen[item_id].update(match="document", snippet=passage[:200])
                    try:  # the same « Kind › Place » as a document found below, whichever way it was found first
                        seen[item_id]["place"] = c.item(item_id).get("place") or seen[item_id]["place"]
                    except EngineError:
                        pass
                continue
            if len(results) >= limit + 8:
                break
            try:
                i = c.item(item_id)
            except EngineError:
                continue
            seen[item_id] = {"id": item_id, "title": i.get("title") or d.get("title") or "", "place": i.get("place") or "",
                             "match": "document", "updated": str(i.get("created_at") or "")[:10], "snippet": passage[:200]}
            results.append(seen[item_id])
        if model and ready:
            note = "search by meaning is on: items close in meaning come first, then those that hold the words"
        elif model:
            note = "search by meaning is not ready yet (the model has not read the items): searching by words"
        else:
            note = "search by meaning is off (this Brain has no model): searching by words"
        return {"query": query, "meaning": model and ready, "note": note, "results": results}

    def ask(self, ref: str, question: str, thread: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """A question to a Brain's archivist: it answers from what the Brain holds, with the items it rests on
        (numbered, the ones the answer cites marked), using the model chosen for filing. `thread` is the turns
        before, oldest first, as `turn` gives them back: the caller keeps it, the engine keeps nothing. Without a
        model: no answer, a sentence that says why, and what the search by words found. Reads only."""
        question = " ".join(clean_text(str(question or "")).split())
        if not question:
            raise ManagerError("a question needs some words")
        if len(question) > QUESTION_MAX:
            raise ManagerError(f"a question holds {QUESTION_MAX} characters at most (this one has {len(question)})")
        project, c = self._running_client(ref)
        sent = [{"question": str(t.get("question") or "")[:QUESTION_MAX], "answer": str(t.get("answer") or "")[:20_000],
                 "sources": [str(i) for i in (t.get("sources") or [])][:30]}
                for t in (thread or [])[-THREAD_KEPT:] if str(t.get("question") or "").strip()]
        out = c.ask(question, sent)
        sources = [{"n": int(s.get("n") or n), "id": s["id"], "title": s.get("title") or "", "place": s.get("place") or "",
                    "type": s.get("type") or "", "match": s.get("match") or "words", "cited": bool(s.get("cited")),
                    "updated": s.get("updated") or "", "excerpt": s.get("excerpt") or ""}
                   for n, s in enumerate(out.get("sources") or [], 1)]
        answered = bool(out.get("answered"))
        return {"brain": project.slug, "name": project.name, "question": out.get("question") or question,
                "answered": answered, "answer": out.get("answer") if answered else None, "notice": out.get("notice"),
                "model": out.get("model"), "searched": out.get("searched") or {}, "sources": sources,
                "calls": int(out.get("calls") or 0), "estimate": True,
                "estimated_cost_usd": float(out.get("estimated_cost_usd") or 0.0),
                "turn": {"question": out.get("question") or question, "answer": out.get("answer") or "",
                         "sources": [s["id"] for s in sources]}}

    def next_steps(self, ref: str) -> dict[str, Any]:
        """What a Brain still lacks before it holds anything: a model, a user, an agent that connected. For the
        screen of a Brain that is empty."""
        project, c = self._running_client(ref)
        key = key_state(project, c.key_status(), c.assistant_status())
        users = c.clients()
        called = sum(int(u.get("calls") or 0) for u in users)
        return {"brain": project.name, "address": project.mcp_url, "model": key["can_file"], "model_source": key["source"],
                "users": len(users), "agent_connected": called > 0, "note": NEXT_STEPS_NOTE}

    # ------------------------------------------------------------------ capture: what the owner gives a Brain
    # A capture is the owner's own act: it needs no approval. The engine makes the item (in the Inbox) and writes
    # the owner as its author in the journal; then the archivist files it, exactly as it files what agents propose.
    # What comes back says where the item went, or why it stays in the Inbox. Never the content.
    def capture_note(self, ref: str, text: str, title: str = "") -> dict[str, Any]:
        """A note typed by the owner. Without a title, the first line of the text is the title."""
        text = clean_text(text)
        if not text.strip():
            raise ManagerError("a note needs some text: nothing was taken")
        if len(text) > NOTE_MAX:
            raise ManagerError(f"a note holds {NOTE_MAX} characters at most (this one has {len(text)}): save it as a "
                               "file and capture the file")
        title = " ".join(clean_text(title).split())[:TITLE_MAX] or first_line(text)
        project, c = self._running_client(ref)
        made = _taken(lambda: c.capture_note(title, text), "the note")
        return self._filed(project, c, "note", title, made["id"])

    def capture_file(self, ref: str, path: str) -> dict[str, Any]:
        """A file of this computer, by its path: the engine reads it (the manager and the engine are on the same
        machine), keeps a copy as the original, and makes an item of it."""
        target = local_path(path)
        if os.path.isdir(target):
            raise ManagerError(f"{target} is a folder: capture it as a folder (archivist capture folder)")
        problem = unreadable(target)
        if problem:
            raise ManagerError(f"{target} was not taken: {problem}")
        project, c = self._running_client(ref)
        made = _taken(lambda: c.capture_file(target), os.path.basename(target))
        return self._filed(project, c, "file", target, made.get("note_id"), made)

    def capture_url(self, ref: str, address: str) -> dict[str, Any]:
        """A web address: the engine fetches it. This is the one call of a capture that leaves the machine; the
        engine refuses local and private addresses."""
        address = "".join(str(address or "").split())
        parts = urllib.parse.urlparse(address)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise ManagerError("a web address starts with http:// or https:// (for example https://example.org/page): "
                               "nothing was fetched")
        if len(address) > 2000:
            raise ManagerError("this address is longer than 2000 characters: nothing was fetched")
        project, c = self._running_client(ref)
        made = _taken(lambda: c.capture_url(address), address)
        return self._filed(project, c, "url", address, made.get("note_id"), made)

    def capture_info(self, ref: str) -> dict[str, Any]:
        """What the capture dialog says before anything is given: whether this Brain can file now, and what the
        engine reads."""
        project, c = self._running_client(ref)
        return {"brain": project.name, "can_file": bool(c.assistant_status().get("configured")),
                "supported": sorted(x.lower() for x in c.supported()), "file_max_mb": FILE_MAX_BYTES // (1024 * 1024),
                "kinds": [k for k, _ in CAPTURE_KINDS]}

    def folder_count(self, ref: str, path: str) -> dict[str, Any]:
        """What a folder holds, before anything is taken: the files the engine can read, the ones it cannot and why,
        and whether this Brain has a model to file them with. Nothing is sent to the engine but the question of
        which types it reads."""
        folder = local_path(path)
        if not os.path.exists(folder):
            raise ManagerError(f"no folder at {folder}: check the path")
        if not os.path.isdir(folder):
            raise ManagerError(f"{folder} is a file, not a folder: capture it as a file (archivist capture file)")
        if not os.access(folder, os.R_OK | os.X_OK):
            raise ManagerError(f"{folder} cannot be read (its permissions do not allow it)")
        project, c = self._running_client(ref)
        supported = {x.lower() for x in c.supported()}
        can_file = bool(c.assistant_status().get("configured"))
        files, refused, more = [], [], False
        for found in walk_folder(folder):
            if len(files) + len(refused) >= FOLDER_MAX_FILES:
                more = True
                break
            suffix = os.path.splitext(found)[1].lower()
            if suffix not in supported:
                refused.append({"path": found, "reason": f"a type the engine does not read ({suffix or 'no suffix'})"})
                continue
            problem = unreadable(found)
            if problem:
                refused.append({"path": found, "reason": problem})
            else:
                files.append(found)
        if more:
            raise ManagerError(f"{folder} holds more than {FOLDER_MAX_FILES} files: give one of its subfolders")
        n = len(files)
        if not n:
            words = f"nothing to take in {folder}: no file of a type the engine reads"
        else:
            words = f"{n} file{'s' if n != 1 else ''} would be taken from {folder}"
        if refused:
            words += f"; {len(refused)} would not"
        cost = ("each file is two model calls with this Brain's model (a summary, then the filing); the engine gives "
                "no estimate of their cost" if can_file else
                "this Brain has no model: the files wait in the Inbox and are filed as soon as a key is saved")
        return {"brain": project.slug, "folder": folder, "files": n, "bytes": sum(_size(f) for f in files),
                "paths": files, "refused": refused, "supported": sorted(supported), "can_file": can_file,
                "cost": cost, "words": words}

    def capture_folder(self, ref: str, path: str, on_progress: Callable[[dict[str, Any]], None] | None = None,
                       should_stop: Callable[[], bool] | None = None) -> dict[str, Any]:
        """Every readable file of a folder, one after the other, each as its own capture. `on_progress` is told
        after each file; `should_stop` is asked before each one: when it answers yes, what was taken stays and
        nothing more is taken."""
        count = self.folder_count(ref, path)
        if not count["files"]:
            raise ManagerError(count["words"])
        items: list[dict[str, Any]] = []
        refused = list(count["refused"])
        total, stopped, broken = count["files"], False, ""
        for n, found in enumerate(count["paths"]):
            if should_stop is not None and should_stop():
                stopped = True
                break
            last: dict[str, Any]
            try:
                last = self.capture_file(ref, found)
                items.append(last)
            except ManagerError as exc:
                last = {"path": found, "reason": _reason(str(exc), found)}
                refused.append(last)
                if "is stopped" in str(exc):
                    broken = str(exc)
                    break
            except EngineError as exc:
                broken = ("the Brain did not answer in time" if exc.kind == "timeout" else str(exc))
                refused.append({"path": found, "reason": broken})
                break
            if on_progress is not None:
                on_progress({"done": n + 1, "total": total, "path": found, "last": last})
        tried = len(items) + len(refused) - len(count["refused"])
        added = [i for i in items if not i["duplicate"]]
        out = {"brain": count["brain"], "folder": count["folder"], "total": total, "taken": len(added),
               "filed": sum(1 for i in added if i["filed"]), "inbox": sum(1 for i in added if not i["filed"]),
               "duplicates": sum(1 for i in items if i["duplicate"]), "refused": refused, "stopped": stopped,
               "interrupted": broken or None, "left": total - tried, "items": items}
        out["words"] = folder_words(out)
        return out

    def _filed(self, project: Project, c: EngineClient, kind: str, given: str, item_id: str | None,
               made: dict[str, Any] | None = None) -> dict[str, Any]:
        """Hands a captured item to the archivist and says what happened to it."""
        if not item_id:
            raise ManagerError("the engine took it but made no item of it")
        duplicate = bool((made or {}).get("duplicate"))
        reason, new_place = "", False
        if not duplicate:
            try:
                if not c.assistant_status().get("configured"):
                    reason = NO_MODEL_REASON
                else:
                    new_place = bool(c.classify(item_id).get("created_space"))
            except EngineError as exc:
                if exc.kind == "http" and exc.status == 409:
                    reason = NO_MODEL_REASON
                elif exc.kind == "timeout":
                    reason = ("the archivist did not answer in time: the item is in the Inbox and is filed when it "
                              "answers, or when the Brain starts again")
                elif exc.kind == "http" and exc.status == 502:
                    reason = "the model could not be reached: the item is in the Inbox and is filed when the Brain starts again"
                else:
                    raise
        try:
            i, h = c.item(item_id), c.history(item_id)
        except EngineError as exc:
            if exc.kind == "http" and exc.status == 404 and duplicate:
                raise ManagerError("the engine has read the same text before, but its item is no longer there: "
                                   "nothing was added") from None
            raise
        original = (i.get("source") or {}).get("original")
        filed = bool(i.get("filed"))
        question = i.get("question") or ""
        if not filed and not reason and not duplicate:
            reason = f"the archivist asks: {question}" if question else "the archivist left it in the Inbox"
        out = {"brain": project.slug, "kind": kind, "given": given, "item": item_id, "title": i.get("title") or "",
               "outcome": "duplicate" if duplicate else ("filed" if filed else "inbox"), "duplicate": duplicate,
               "filed": filed, "place": i.get("place") or "Inbox", "place_id": i.get("space_id"), "new_place": new_place,
               "themes": [str(t.get("name") if isinstance(t, dict) else t) for t in (i.get("themes") or [])],
               "question": question, "reason": reason, "receipt": i.get("receipt") or "",
               "original": os.path.join(project.folder, original) if original else None,
               "journal": [{"author": e["author"], "what": e["what"], "at": e["at"]} for e in reversed(h.get("entries") or [])]}
        out["words"] = capture_words(out)
        return out

    # ------------------------------------------------------------------ the data of one Brain
    def data(self, ref: str) -> dict[str, Any]:
        """Where a Brain's data is and how much there is: the folder, the database file and its size, the counts,
        the schema version, and its backups."""
        project, c = self._running_client(ref)
        storage, system, over = c.storage(), c.system_status(), c.overview()
        entries = storage.get("entries") or {}
        places = [p for p in c.places() if p["kind"] != "inbox"]
        return {"folder": project.folder,
                "database": {"path": (system.get("database") or {}).get("path") or (entries.get("database") or {}).get("path"),
                             "bytes": (entries.get("database") or {}).get("bytes")},
                "schema_version": (system.get("database") or {}).get("schema_version"),
                "counts": {"items": over["items"], "inbox": over["inbox"], "places": len(places), "links": over["links"],
                           "originals": (entries.get("originals") or {}).get("files") or 0},
                "originals_bytes": (entries.get("originals") or {}).get("bytes") or 0,
                "disk_free_bytes": (storage.get("disk") or {}).get("free_bytes"),
                **backups_view(c.backups())}

    def backups(self, ref: str, verify: bool = False) -> dict[str, Any]:
        """The backups of a Brain, newest first. With `verify`, each one is reopened and checked now."""
        _, c = self._running_client(ref)
        out = backups_view(c.backups())
        if verify:
            for b in out["backups"]:
                check = c.verify_backup(b["id"])
                b.update(verified=bool(check["ok"]), problems=check["problems"])
        return out

    def _backup_id(self, c: EngineClient, backup_id: str) -> dict[str, Any]:
        listed = backups_view(c.backups())["backups"]
        wanted = str(backup_id or "").strip()
        if wanted == "latest" and listed:
            return listed[0]
        found = [b for b in listed if b["id"] == wanted]
        if not found:
            raise ManagerError(f"no backup {wanted!r} in this Brain (archivist backups list shows them)")
        return found[0]

    def create_backup(self, ref: str) -> dict[str, Any]:
        """Makes a backup now and checks it again in full: the answer says whether it reads back."""
        _, c = self._running_client(ref)
        made = _guarded(c.backup)
        check = c.verify_backup(made["id"])
        row = next((b for b in backups_view(c.backups())["backups"] if b["id"] == made["id"]), _backup(made))
        return {**row, "path": made.get("path"), "seconds": made.get("seconds"),
                "verified": bool(check["ok"]), "problems": check["problems"]}

    def verify_backup(self, ref: str, backup_id: str) -> dict[str, Any]:
        _, c = self._running_client(ref)
        b = self._backup_id(c, backup_id)
        check = c.verify_backup(b["id"])
        return {**b, "verified": bool(check["ok"]), "problems": check["problems"]}

    def restore_question(self, ref: str, backup_id: str) -> dict[str, Any]:
        """What a restore would replace, in one line, before anything is done."""
        project, c = self._running_client(ref)
        b = self._backup_id(c, backup_id)
        now = c.overview()["items"]
        return {"backup": b, "items_now": now,
                "question": f"Restore the backup of {b['created_at']}? It replaces what {project.name} holds now "
                            f"({now} items); a safety copy is made first."}

    def restore_backup(self, ref: str, backup_id: str) -> dict[str, Any]:
        """Replaces what the Brain holds by what a backup held. The engine checks the backup first, then makes a
        safety copy of the present content (a backup of kind « before-restore », which can be restored in turn)."""
        _, c = self._running_client(ref)
        b = self._backup_id(c, backup_id)
        out = _guarded(lambda: c.restore_backup(b["id"]))
        return {"restored": out["restored"], "created_at": out.get("created_at"), "safety_copy": out.get("safety"),
                "items_now": c.overview()["items"]}

    # ------------------------------------------------------------------ what the panel remembers
    def preference(self, name: str, default: Any = None) -> Any:
        return self.registry.preferences().get(name, default)

    def set_preference(self, name: str, value: Any) -> None:
        self.registry.set_preference(name, value)


# ---------------------------------------------------------------------- helpers
def clean_text(text: str) -> str:
    """Text as it was typed or pasted, without what a terminal adds: line ends of one kind, no control character
    but the line end and the tab (an escape sequence pasted with the text would otherwise be kept in the item)."""
    text = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\x1b\[[0-9;?]*[ -/]*[@-~]", "", text)  # a terminal's escape sequences, whole
    return "".join(ch for ch in text if ch in "\n\t" or (ord(ch) >= 32 and ord(ch) != 127 and not 0x80 <= ord(ch) < 0xa0))


def first_line(text: str) -> str:
    line = next((" ".join(x.split()) for x in text.splitlines() if x.strip()), "")
    return line[:80].rstrip() + ("…" if len(line) > 80 else "")


def local_path(path: str) -> str:
    """A path as the person gave it, made whole: the engine runs in the Brain's folder, not where the person is."""
    path = str(path or "").strip()
    if not path:
        raise ManagerError("a path is needed: nothing was taken")
    if len(path) > 1900:
        raise ManagerError("this path is longer than 1900 characters: nothing was taken")
    return os.path.abspath(os.path.expanduser(path))


def unreadable(path: str) -> str:
    """Why a file cannot be taken, seen from here before the engine is asked; empty when nothing is wrong."""
    if not os.path.exists(path):
        return "no file at this path: check it"
    if not os.path.isfile(path):
        return "not a file"
    if not os.access(path, os.R_OK):
        return "it cannot be read (its permissions do not allow it)"
    if _size(path) > FILE_MAX_BYTES:
        return f"larger than {FILE_MAX_BYTES // (1024 * 1024)} MB, the most the engine reads"
    return ""


def _size(path: str) -> int:
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def walk_folder(folder: str):
    """The files of a folder and its subfolders, in order; hidden files and folders (a name that starts with a
    dot) and links are left out."""
    for base, dirs, files in os.walk(folder, onerror=lambda _e: None, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not os.path.islink(os.path.join(base, d)))
        for name in sorted(files):
            full = os.path.join(base, name)
            if not name.startswith(".") and not os.path.islink(full):
                yield full


def _taken(fn, what: str) -> dict[str, Any]:
    """One capture call. What the engine refuses (a type, a size, an address, a text it cannot read) comes back as
    one line: what was not taken and the engine's own sentence, which never holds the content."""
    try:
        return fn()
    except EngineError as exc:
        if exc.kind == "http" and exc.status in (404, 422):
            raise ManagerError(f"{what} was not taken: {_refusal(str(exc))}") from None
        if exc.kind == "http" and exc.status == 502:
            raise ManagerError(f"{what} was not taken: the model could not be reached ({str(exc)[:120]})") from None
        raise


REFUSALS = (("this address points to a local or private network",
             "the engine fetches public addresses only: this one is local or private, or its name does not resolve"),
            ("cannot download the page", "the address did not answer"),
            ("only http(s) links are supported", "a web address starts with http:// or https://"),
            ("no readable text found", "no readable text in it (an empty file, or pages that are pictures)"),
            ("file not found", "no file at this path: check it"),
            ("file is larger than 15 MB", "larger than 15 MB, the most the engine reads"),
            ("page is larger than 15 MB", "the page is larger than 15 MB, the most the engine reads"))


def _refusal(said: str) -> str:
    for theirs, ours in REFUSALS:
        if said.startswith(theirs):
            rest = said[len(theirs):].strip(" :")
            return ours + (f" ({rest[:160]})" if rest and theirs == "cannot download the page" else "")
    return said[:300] if said and not said.startswith("the engine answered HTTP") else "the engine refused it"


def _reason(said: str, path: str) -> str:
    """The reason alone, for a list of files that already names each one."""
    for lead in (f"{path} was not taken: ", f"{os.path.basename(path)} was not taken: "):
        if said.startswith(lead):
            return said[len(lead):]
    return said


def capture_words(r: dict[str, Any]) -> str:
    """One line that says where a capture went."""
    title = f"« {r['title']} »"
    if r["duplicate"]:
        return f"Already in this Brain: {title}, in {r['place']}. The engine has read the same text before; nothing was added."
    if r["filed"]:
        themes = f" · themes: {', '.join(r['themes'])}" if r["themes"] else ""
        return f"Filed: {title} in {r['place']}{' (a new place)' if r['new_place'] else ''}{themes}"
    return f"In the Inbox: {title}. Not filed: {r['reason']}"


def folder_words(r: dict[str, Any]) -> str:
    def files(n: int) -> str:
        return f"{n} file{'s' if n != 1 else ''}"
    parts = [f"{r['taken']} of {files(r['total'])} taken ({r['filed']} filed, {r['inbox']} in the Inbox)"]
    if r["duplicates"]:
        parts.append(f"{r['duplicates']} already there")
    if r["refused"]:
        parts.append(f"{len(r['refused'])} refused")
    if r["stopped"]:
        parts.append(f"stopped: {files(r['left'])} not tried, what was taken stays")
    elif r["interrupted"]:
        parts.append(f"interrupted ({r['interrupted']}): {files(r['left'])} not tried")
    return " · ".join(parts)


def money(value: float | None) -> str:
    """An estimated amount in dollars, with no more digits than it deserves: cents from one dollar up, four
    decimals below (a filing costs a fraction of a cent), and never a zero for something that is not one."""
    if value is None:
        return "-"
    if value == 0:
        return "$0.00"
    if value < 0.00005:
        return "under $0.0001"
    return f"${value:,.2f}" if value >= 1 else f"${value:.4f}"


def count(n: int) -> str:
    return f"{int(n):,}"


def parse_amount(amount: Any) -> float | None:
    """What a person types for a ceiling: 5, 5.50, $5, 5,5 or « none ». None means no ceiling."""
    if amount is None:
        return None
    if isinstance(amount, bool):
        raise ManagerError("a ceiling is an amount in dollars above 0, or none: nothing was changed")
    if isinstance(amount, (int, float)):
        value = float(amount)
    else:
        text = "".join(str(amount).split()).casefold().lstrip("$").rstrip("$")
        if text in ("", "none", "no", "off", "remove", "0"):
            return None
        if text.count(",") == 1 and "." not in text:
            text = text.replace(",", ".")
        try:
            value = float(text)
        except ValueError:
            raise ManagerError(f"{str(amount)[:40]!r} is not an amount: give dollars for one month (for example 5), "
                               "or none; nothing was changed") from None
    if value != value or value in (float("inf"), float("-inf")) or not 0 < value <= CEILING_MAX:
        raise ManagerError(f"a ceiling is an amount above 0 (at most {CEILING_MAX:,.0f}), or none: nothing was changed")
    return value


def ceiling_words(ceiling: dict[str, Any], month: dict[str, Any]) -> str:
    """The ceiling and where the month's estimate stands against it, in one sentence."""
    spent = money(month.get("estimated_cost_usd"))
    if ceiling.get("monthly_usd") is None:
        return f"no ceiling set; this month's estimate so far is {spent}"
    limit, percent = money(ceiling["monthly_usd"]), f"{ceiling['percent']:.0f}%" if ceiling["percent"] >= 10 else f"{ceiling['percent']:.1f}%"
    if ceiling["level"] == "over":
        return (f"OVER THE CEILING: this month's estimate is {spent}, {percent} of the {limit} ceiling. Nothing is "
                "blocked: the archivist goes on filing")
    if ceiling["level"] == "warning":
        return (f"WARNING: this month's estimate is {spent}, {percent} of the {limit} ceiling "
                f"(the warning starts at {ceiling['warn_at']}%). Nothing is blocked")
    return f"this month's estimate is {spent}, {percent} of the {limit} ceiling"


BARS = " ▁▂▃▄▅▆▇█"


def day_bars(days: list[dict[str, Any]]) -> str:
    """One small bar per day, oldest first, as tall as the day's estimate against the dearest day. A day with
    calls and no cost (the stand-in, or models with no price) is drawn from its calls instead, and says so."""
    values, _ = bar_values(days)
    top = max(values, default=0)
    if not top:
        return "·" * len(days)
    return "".join("·" if not v else BARS[max(1, round(v / top * 8))] for v in values)


def bar_values(days: list[dict[str, Any]]) -> tuple[list[float], str]:
    """What the bars measure: the estimates when there is one, otherwise the numbers of calls."""
    if any(d["estimated_cost_usd"] for d in days):
        return [float(d["estimated_cost_usd"]) for d in days], "estimate"
    return [float(d["calls"]) for d in days], "calls"


def share(part: float, whole: float) -> str:
    return f"{part / whole * 100:.0f}%" if whole else "-"


def hide(text: str, secret: str) -> str:
    """A sentence without a secret that could have been repeated in it."""
    return text.replace(secret, "(the key)") if secret else text


def key_state(project: Project, key: dict[str, Any], assistant: dict[str, Any]) -> dict[str, Any]:
    """The four cases of a Brain's model, in words a person reads. Built from the engine's answers, never from the
    key: the engine reports where it found one, and the manager repeats only that."""
    stand_in = assistant.get("provider") == "fake"
    saved = key.get("source") == "file"
    where = f"{project.folder}/secrets"
    if stand_in:
        source, words = "stand-in", "the stand-in model: no key is needed and no outside call is made" + (
            " (a key is also saved in this Brain)" if saved else "")
    elif saved:
        source, words = "saved", "a key saved in this Brain; it is never shown again"
    elif key.get("configured"):
        source, words = "environment", (f"a key from the environment variable {MODEL_KEY_VARIABLE} of the shell that "
                                        "started this Brain")
    else:
        source, words = "none", "no key: what agents propose is created and waits in the Inbox"
    return {"can_file": bool(stand_in or key.get("configured")), "source": source, "words": words, "key_saved": saved,
            "stand_in": stand_in, "stored_in": where if saved else None,
            "model": assistant.get("assistant_classify_model") or key.get("model"), "choices": list(MODEL_CHOICES)}


def grouped(places: list[dict[str, Any]]) -> dict[str, Any]:
    names = {p["id"]: p["name"] for p in places}
    rows = [{"id": p["id"], "name": p["name"], "kind": p["kind"], "items": int(p.get("items") or 0),
             "area": names.get(p.get("area_id") or "", "")} for p in places]
    inbox = next((r for r in rows if r["kind"] == "inbox"), None)
    groups = []
    for kind, label in PLACE_KINDS:
        of_kind = [r for r in rows if r["kind"] == kind]
        groups.append({"kind": kind, "label": label, "places": of_kind, "items": sum(r["items"] for r in of_kind)})
    known = {k for k, _ in PLACE_KINDS} | {"inbox"}
    other = [r for r in rows if r["kind"] not in known]
    if other:
        groups.append({"kind": "other", "label": "Other", "places": other, "items": sum(r["items"] for r in other)})
    return {"inbox": inbox, "groups": groups, "places": sum(len(g["places"]) for g in groups),
            "items": sum(r["items"] for r in rows)}


def _backup(b: dict[str, Any]) -> dict[str, Any]:
    # `notes` is the engine's count of everything written in the backup: the items, plus the first-run guide and
    # what was archived, which the counts of a running Brain leave out. It is not compared with them.
    return {"id": b["id"], "kind": b.get("kind"), "created_at": b.get("created_at"),
            "notes": (b.get("counts") or {}).get("notes"), "places": (b.get("counts") or {}).get("spaces"),
            "links": (b.get("counts") or {}).get("links"), "originals": b.get("originals") or 0,
            "bytes": int(b.get("db_bytes") or 0) + int(b.get("originals_bytes") or 0),
            "schema_version": b.get("schema_version"),
            "verified": None, "problems": []}  # None: written and read back by the engine then, not checked again now


def backups_view(status: dict[str, Any]) -> dict[str, Any]:
    return {"backups_folder": status.get("destination"), "backups_on_the_same_disk": bool(status.get("same_disk")),
            "automatic": bool((status.get("settings") or {}).get("enabled")),
            "last_backup": (status.get("last") or {}).get("at"),
            "backups": [_backup(b) for b in status.get("backups") or []]}


def _guarded(fn):
    """A backup or a restore the engine could not do: its own sentence, as something the person can read."""
    try:
        return fn()
    except EngineError as exc:
        if exc.kind == "http" and exc.status in (409, 507):
            raise ManagerError(str(exc)) from None
        raise


def configuration_block(project: Project, token: str) -> str:
    """The JSON an MCP client's configuration takes (the README's block), with this Brain's address."""
    return json.dumps({"mcpServers": {f"archivist-{project.slug}": {
        "type": "http", "url": project.mcp_url, "headers": {"Authorization": f"Bearer {token}"}}}}, indent=2)


def agent_commands(project: Project, token: str) -> dict[str, str]:
    """The one line that adds this Brain to a coding agent, ready to paste in a shell: for Claude Code, and for
    Codex (whose command reads the token from an environment variable). The token is in the line: a shell keeps
    what is typed in its history."""
    name = f"archivist-{project.slug}"
    return {
        "claude": f'claude mcp add --transport http {name} {project.mcp_url} --header "Authorization: Bearer {token}"',
        "codex": (f"export ARCHIVIST_TOKEN={token}\n"
                  f"codex mcp add {name} --url {project.mcp_url} --bearer-token-env-var ARCHIVIST_TOKEN"),
    }


def summary(rows: list[dict[str, Any]], model: dict[str, Any]) -> dict[str, Any]:
    """The four answers of the first screen: is the system up, on which ports, can the archivist file, does anything
    wait for me."""
    up = [r for r in rows if r["state"] in ("running", "busy", "starting")]
    waiting = sum(r["proposals_waiting"] or 0 for r in rows)
    failed = [r for r in rows if r["state"] == "failed"]
    running_models = {r["model"] for r in rows if r["state"] == "running" and r["model"]}
    can_file = bool(running_models - {"none"}) if running_models else model["available"]
    counted = [r for r in rows if r.get("month_estimate_usd") is not None]
    return {"brains": len(rows), "up": len(up), "failed": len(failed), "ports": [r["port"] for r in up],
            "busy": [r["slug"] for r in rows if r["state"] == "busy"],
            "archivist_can_file": can_file, "proposals_waiting": waiting,
            # the month under way, summed over the Brains that answered: an estimate, as each of its parts
            "month_estimate_usd": round(sum(r["month_estimate_usd"] for r in counted), 6) if counted else None,
            "month_estimate_brains": len(counted),
            "over_ceiling": [r["slug"] for r in rows if r.get("ceiling_level") == "over"],
            "near_ceiling": [r["slug"] for r in rows if r.get("ceiling_level") == "warning"]}


def month_words(s: dict[str, Any]) -> str:
    """The month's estimate of the running Brains and the ceilings that warn, in one line; empty when no Brain
    answered."""
    if s.get("month_estimate_usd") is None:
        return ""
    n = s["month_estimate_brains"]
    line = f"This month so far, estimate: {money(s['month_estimate_usd'])} for {n} running Brain{'s' if n != 1 else ''}"
    if s["over_ceiling"]:
        line += f" · OVER its ceiling: {', '.join(s['over_ceiling'])}"
    if s["near_ceiling"]:
        line += f" · near its ceiling: {', '.join(s['near_ceiling'])}"
    return line


def folder_size(root: Path) -> int:
    total = 0
    for base, _dirs, files in os.walk(root, onerror=lambda _e: None):
        for name in files:
            try:
                total += os.lstat(os.path.join(base, name)).st_size
            except OSError:
                pass
    return total


def human_bytes(n: int | None) -> str:
    if n is None:
        return "-"
    value = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit in ("B", "KB") else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


def _user(u: dict[str, Any]) -> dict[str, Any]:
    return {"id": u["id"], "name": u["name"], "level": u["level"], "trusted": bool(u.get("direct")),
            "created_at": u.get("created_at"), "last_seen": u.get("last_seen"), "calls": u.get("calls") or 0,
            "issuer": u.get("issuer")}  # the issuer that made it; None: the owner


def _issuer(i: dict[str, Any]) -> dict[str, Any]:
    return {"id": i["id"], "name": i["name"], "level": i["level"], "trusted": bool(i.get("direct")),
            "limit": i.get("max_live"), "live": i.get("live") or 0, "made": i.get("made") or 0,
            "refused": i.get("refused") or 0, "last_refusal": i.get("last_refusal"),
            "created_at": i.get("created_at"), "last_used": i.get("last_used")}


def _proposal(p: dict[str, Any]) -> dict[str, Any]:
    payload = p.get("payload") or {}
    return {"id": p["id"], "who": p.get("client_name"), "kind": p.get("kind"), "what": p.get("summary"),
            "why": payload.get("reason") or payload.get("why") or "", "status": p.get("status"),
            "receipt": p.get("receipt"), "item": p.get("note_id"), "created_at": p.get("created_at"),
            "decided_at": p.get("decided_at"), "title": payload.get("title"),
            "text": (payload.get("body") or payload.get("content") or payload.get("text") or "")[:2000]}


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
