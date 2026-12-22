"""The panel: Brains (the projects), Environment, and inside a Brain the tabs Overview, Archivist, MCP, Access,
Journal, Library, Data and Costs, plus the proposals that wait.

Rules of this file:
- every call to the manager or to an engine runs in a worker thread, with the manager's timeouts; the screen only
  shows what a worker brought back. A Brain that is alive but does not answer is « busy », and its last figures stay;
- keyboard only; the footer of every screen lists its keys; Escape goes back and changes nothing;
- stop, revoke, reject, removing a key and restoring a backup ask once, in one line that says what will happen;
- the Library reads: nothing in it changes an item. What changes a Brain goes through its archivist;
- capture (the key « a » on Overview and Library) gives the Brain a note, a file, a folder or a web address as its
  owner (for a file or a folder the dialog says which folder the panel is in, and a path is made whole from it): the manager hands it to the engine, the archivist files it, and the result says where it went. A folder
  is counted first and taken only after a yes. What was typed or read is never put in a notification or kept;
- the model key is typed in a field that shows dots, goes to the manager and from there to the Brain's engine, and
  is kept by nothing here: no attribute, no notification, no screen ever holds it afterwards;
- a cost is always shown with the word « estimate »: the Costs tab (key 8) and the list of Brains show the engine's
  own sums of its usage events, priced with a table in the code. The monthly ceiling warns; it blocks nothing;
- the conversation (the key « q » in a Brain) asks the archivist a question and shows its answer and the items it
  rests on; it reads only, and its thread lives as long as the Brain's screen. Enter on a source opens it in the
  Library. Typing a question never fires the Brain screen's keys: it is a screen of its own;
- every screen's first key is « ? »: it lists all the keys of the screen, for a terminal too narrow to show them;
- an engine's owner token never comes here: the manager returns none. A user's token is shown once, in a dialog,
  and kept nowhere by the panel;
- colours come from the theme's variables (Ctrl+T switches between the dark and the light one, and the choice is
  remembered in the home).
"""
from __future__ import annotations

import io
import os
import threading
import time
from datetime import datetime, timezone
from typing import Any, Callable

from rich.console import Console
from rich.text import Text
from textual import actions, events, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import DataTable, Footer, Input, OptionList, Static, TabbedContent, TabPane, TextArea
from textual.widgets.option_list import Option

from archivist import VERSION
from archivist.manager.client import EngineError
from archivist.manager.core import (CAPTURE_KINDS, COST_PERIODS, KEY_KEPT_NOTE, KEY_MAX, KEY_REFUSED, LEVEL_WORDS,
                                    LEVELS, NOTE_MAX, QUESTION_MAX, THREAD_KEPT, TITLE_MAX, Manager, bar_values, ceiling_words, count, day_bars,
                                    human_bytes, local_path, money, month_words, share, summary)
from archivist.manager.registry import LOOPBACK, ManagerError

STATE_MARKS = {"running": "● running", "busy": "◐ busy", "starting": "◌ starting", "stopped": "○ stopped",
               "failed": "✕ failed"}
# The theme's colours meant for text: they keep their contrast on the dark and on the light background.
STATE_COLOURS = {"running": "text-success", "busy": "text-warning", "starting": "text-warning", "failed": "text-error"}
CALLS_NOTE = ("Each call is one row in this Brain: who, which tool, when, how it ended. Not what was asked or answered.")
COST_NOTE = "an estimate from the engine's own price table, not an invoice · more: 8"

CSS = """
Screen { background: $surface; color: $text; }
#top { height: 1; background: $primary; color: $text; }
#top-left { width: 1fr; padding: 0 1; text-style: bold; }
#top-right { width: auto; padding: 0 1; }
#glance { height: 5; margin: 1 1 0 1; }
.card { width: 1fr; height: 5; border: round $foreground 35%; padding: 0 1; margin-right: 1; }
.card.last { margin-right: 0; }
#banner { height: auto; margin: 0 1; padding: 0 1; color: $text; background: $warning-muted; display: none; }
#banner.shown { display: block; }
#banner.error { background: $error-muted; }
DataTable { height: 1fr; margin: 0 1; background: $surface; }
#brains { margin-top: 1; }
.caption { height: 1; margin: 1 1 0 1; color: $text-muted; text-style: bold; }
.facts { height: auto; margin: 1 1 0 1; }
.note { height: auto; margin: 0 1; color: $text-muted; }
#detail { height: 4; margin: 0 1; padding: 0 1; border-top: solid $foreground 35%; color: $text-muted; }
#empty { margin: 2 3; height: auto; display: none; }
#empty.shown { display: block; }
#counts { height: 3; margin: 1 1 0 1; }
.count { width: 1fr; height: 3; border: round $foreground 35%; padding: 0 1; margin-right: 1; }
#places-side { width: 41; }
#items-side { width: 1fr; }
TabbedContent { height: 1fr; }
TabPane { padding: 0; }
ModalScreen { align: center middle; background: $background 60%; }
.dialog { width: 76; max-width: 96%; height: auto; max-height: 90%; border: round $primary; background: $panel;
          padding: 1 2; }
.dialog.wide { width: 96; }
.dialog-title { text-style: bold; margin-bottom: 1; }
.dialog Input { margin: 1 0; }
.dialog OptionList { height: auto; max-height: 8; margin-bottom: 1; }
.dialog .keys { color: $text-muted; margin-top: 1; }
#confirm { width: 100%; height: auto; border: round $warning; background: $panel; padding: 0 1; }
#token-block { border: round $foreground 35%; padding: 0 1; margin: 1 0; height: auto; }
#decided { height: auto; max-height: 6; margin: 0 1; padding: 0 1; border-top: solid $foreground 35%; }
#proposal-detail { height: 7; margin: 0 1; padding: 0 1; border-top: solid $foreground 35%; }
.steps { height: auto; margin: 1 3; display: none; }
.steps.shown { display: block; }
.off { display: none; }
#key-said { height: auto; margin: 1 1 0 1; padding: 0 1; background: $warning-muted; display: none; }
#key-said.shown { display: block; }
#key-said.good { background: $success-muted; }
#key-said.bad { background: $error-muted; }
#library-path { height: 1; margin: 1 1 0 1; text-style: bold; }
#library-note { height: 1; margin: 0 1; color: $text-muted; }
#item-view { height: 1fr; margin: 0 1; padding: 0 1; }
#item-links { height: auto; max-height: 8; }
#keys-list { height: auto; margin: 0; }
.dialog.tall { max-height: 100%; }
.dialog #capture-title { margin: 1 0 0 0; }
#capture-text { height: 6; margin: 0 0 1 0; }
#capture-said { height: auto; color: $text-error; }
#capture-where { height: auto; margin: 1 0 0 0; color: $text-muted; }
#run-status { height: auto; }
#run-items { height: auto; max-height: 8; margin: 1 0 0 0; }
#month { height: auto; margin: 1 1 0 1; color: $text-muted; display: none; }
#month.shown { display: block; }
#month.warn { color: $text; background: $warning-muted; padding: 0 1; }
#month.over { color: $text; background: $error-muted; padding: 0 1; }
#costs-scroll { height: 1fr; margin: 0 1; }
#costs-said { height: auto; margin: 1 0 0 0; padding: 0 1; background: $warning-muted; display: none; }
#costs-said.shown { display: block; }
#costs-said.over { background: $error-muted; }
#costs-text { height: auto; margin: 1 0 0 0; }
#costs-done { height: auto; margin: 1 0 0 0; padding: 0 1; background: $success-muted; display: none; }
#costs-done.shown { display: block; }
#costs-done.bad { background: $error-muted; }
#talk-head { height: auto; margin: 1 1 0 1; color: $text-muted; }
#talk-head.none { color: $text; background: $warning-muted; padding: 0 1; }
#talk-scroll { height: 1fr; margin: 0 1; padding: 0 1; border: round $foreground 35%; }
#talk-text { height: auto; }
#talk-sources { height: auto; max-height: 7; }
#talk-thinking { height: 1; margin: 0 1; color: $text-warning; }
#talk-input { margin: 0 1; }
"""


# ---------------------------------------------------------------------- small helpers
def when(iso: str | None) -> str:
    """An engine timestamp (UTC) in the local time of the person: the hour today, the date before."""
    if not iso:
        return "never"
    try:
        t = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
        t = t.astimezone()
    except ValueError:
        return str(iso)[:16]
    return t.strftime("%H:%M:%S") if t.date() == datetime.now().astimezone().date() else t.strftime("%Y-%m-%d %H:%M")


def duration(seconds: float | None) -> str:
    if seconds is None:
        return "-"
    s = int(seconds)
    if s < 90:
        return f"{s} s"
    if s < 5400:
        return f"{s // 60} min"
    if s < 172800:
        return f"{s // 3600} h"
    return f"{s // 86400} d"


def number(value: Any) -> str:
    return "-" if value is None else str(value)


def plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else (many or one + 's')}"


def shortened(path: str, room: int) -> str:
    """A path that fits in `room` characters: whole when it can, otherwise its start, « … », and its end (the end
    is what tells one folder from another)."""
    if len(path) <= room:
        return path
    if room < 8:
        return "…" + path[-(room - 1):] if room > 1 else "…"
    head = max(3, (room - 1) // 4)
    return path[:head] + "…" + path[-(room - 1 - head):]


def selected_key(table: DataTable) -> str | None:
    if not table.row_count:
        return None
    try:
        return table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
    except Exception:
        return None


def fill(table: DataTable, rows: list[tuple[str, list[Any]]]) -> None:
    """Puts rows in a table without moving the cursor: cells are updated in place when the rows are the same."""
    # a title or a text is shown as it is: square brackets in it are characters, not instructions for the screen
    rows = [(k, [Text(c) if isinstance(c, str) else c for c in cells]) for k, cells in rows]
    keys = [k for k, _ in rows]
    if keys == [r.value for r in table.rows]:
        columns = list(table.columns)
        for key, cells in rows:
            for column, cell in zip(columns, cells):
                table.update_cell(key, column, cell)
        return
    selected = selected_key(table)
    table.clear()
    for key, cells in rows:
        table.add_row(*cells, key=key)
    if selected in keys:
        table.move_cursor(row=keys.index(selected), animate=False)


def screen_text(app: App) -> str:
    """The characters of the current screen, as the terminal shows them (for the tests and the transcripts)."""
    width, height = app.size
    console = Console(width=width, height=height, file=io.StringIO(), force_terminal=True, color_system="truecolor",
                      record=True, legacy_windows=False, safe_box=False)
    console.print(app.screen._compositor.render_update(full=True, screen_stack=app._background_screens, simplify=False))
    return "\n".join(console.export_text().split("\n")[:height]) + "\n"  # the export adds a line: keep the screen's own


# ---------------------------------------------------------------------- dialogs
class Confirm(ModalScreen[bool]):
    """One line that says what will happen; y does it, n or Escape does not."""

    BINDINGS = [Binding("y", "yes", "Yes, do it"), Binding("n", "no", "No"), Binding("escape", "cancel", "Cancel")]

    def __init__(self, question: str) -> None:
        super().__init__()
        self.question = question

    def compose(self) -> ComposeResult:
        yield Static(f"{self.question}  [b]y[/b] yes · [b]n[/b] no", id="confirm")
        yield Footer()

    def action_yes(self) -> None:
        self.dismiss(True)

    def action_no(self) -> None:
        self.dismiss(False)

    def action_cancel(self) -> None:
        self.dismiss(False)


class Ask(ModalScreen[str | None]):
    """One line of text: a name."""

    BINDINGS = [Binding("escape", "cancel", "Cancel"), Binding("enter", "submit", "Confirm", priority=True)]

    def __init__(self, title: str, hint: str, value: str = "", placeholder: str = "") -> None:
        super().__init__()
        self.title_text, self.hint, self.value, self.placeholder = title, hint, value, placeholder

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog"):
            yield Static(self.title_text, classes="dialog-title")
            yield Static(self.hint)
            yield Input(value=self.value, placeholder=self.placeholder, max_length=60, id="ask-input")
        yield Footer()

    def action_submit(self) -> None:
        text = " ".join(self.query_one(Input).value.split())
        if text:
            self.dismiss(text)

    def action_cancel(self) -> None:
        self.dismiss(None)


class Choose(ModalScreen[str | None]):
    """One choice in a short list."""

    BINDINGS = [Binding("escape", "cancel", "Cancel")]

    def __init__(self, title: str, options: list[tuple[str, str]], current: str | None = None) -> None:
        super().__init__()
        self.title_text, self.options, self.current = title, options, current

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog"):
            yield Static(self.title_text, classes="dialog-title")
            yield OptionList(*[Option(label, id=key) for key, label in self.options])
            yield Static("↑ ↓ choose · Enter confirm", classes="keys")
        yield Footer()

    def on_mount(self) -> None:
        keys = [k for k, _ in self.options]
        if self.current in keys:
            self.query_one(OptionList).highlighted = keys.index(self.current)

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(event.option.id)

    def action_cancel(self) -> None:
        self.dismiss(None)


class NewUser(ModalScreen[tuple[str, str, bool] | None]):
    """A name, a level, and whether its proposals wait for approval. Enter goes from one to the next."""

    BINDINGS = [Binding("escape", "cancel", "Cancel"), Binding("enter", "next", "Next, then create", priority=True)]

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog"):
            yield Static("New user", classes="dialog-title")
            yield Static("A user is an agent that connects to this Brain over MCP, with its own token.\n"
                         "Its name (the agent it is for), then Enter:")
            yield Input(placeholder="for example: research agent", max_length=60, id="user-name")
            yield Static("What it may do (↑ ↓, then Enter):")
            yield OptionList(*[Option(f"{LEVEL_WORDS[level]}  ({level})", id=level) for level in LEVELS], id="user-level")
            yield Static("What happens to its proposals (↑ ↓, then Enter to create):")
            yield OptionList(Option("they wait for your approval", id="wait"),
                             Option("trusted: they are filed at once, without your approval", id="trusted"), id="user-trust")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#user-level", OptionList).highlighted = LEVELS.index("propose_items")
        self.query_one("#user-trust", OptionList).highlighted = 0

    def action_next(self) -> None:
        name = " ".join(self.query_one(Input).value.split())
        level, trust = self.query_one("#user-level", OptionList), self.query_one("#user-trust", OptionList)
        if not name:  # set_focus moves the focus now: keys typed fast after Enter go to the next field, not this one
            self.set_focus(self.query_one(Input))
        elif self.focused is self.query_one(Input):
            self.set_focus(level)
        elif self.focused is level:
            self.set_focus(trust)
        else:
            self.dismiss((name, LEVELS[level.highlighted or 0], trust.highlighted == 1))

    def action_cancel(self) -> None:
        self.dismiss(None)


class AskKey(ModalScreen[str | None]):
    """The model key of one Brain, typed in a field that shows dots. The value leaves with the answer and stays in
    nothing here."""

    BINDINGS = [Binding("escape", "cancel", "Cancel"), Binding("enter", "submit", "Check with the provider and save", priority=True)]

    def __init__(self, brain: str, replacing: bool) -> None:
        super().__init__()
        self.brain, self.replacing = brain, replacing

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog"):
            yield Static(f"{'Replace the' if self.replacing else 'A'} model key for {self.brain}", classes="dialog-title")
            yield Static("Type or paste the key (it shows as dots), then Enter.")
            yield Input(password=True, max_length=KEY_MAX, placeholder="the key of your model provider", id="key-input")
            yield Static("The provider checks it before it is kept: a key it rejects is not saved, and what was there "
                         "stays. An accepted key goes to this Brain's engine, which keeps it in a private file of the "
                         "Brain's folder. It is never shown again: not here, not in a log, not by a command.",
                         classes="keys")
        yield Footer()

    def action_submit(self) -> None:
        field = self.query_one(Input)
        key = field.value.strip()
        if key:
            field.value = ""
            self.dismiss(key)

    def action_cancel(self) -> None:
        self.query_one(Input).value = ""
        self.dismiss(None)


CAPTURE_HINTS = {
    "note": "A note: its title (it may stay empty: the first line is used), Enter, then its text.",
    "file": "A file of this computer: its path, then Enter. The engine reads it and keeps a copy as the original.",
    "folder": "A folder of this computer: its path, then Enter. It is counted first: nothing is taken before you "
              "say yes.",
    "url": "A web address, then Enter. The engine fetches the page: the one call that leaves this computer. "
           "Local and private addresses are refused.",
}
CAPTURE_PLACEHOLDERS = {"file": "for example: ~/notes/sourdough.md", "folder": "for example: ~/notes",
                        "url": "for example: https://example.org/page"}


class CaptureAsk(ModalScreen[tuple[str, dict[str, str]] | None]):
    """What the owner gives the Brain: one choice (a note, a file, a folder, a web address), then one field. The
    answer leaves with the dialog; nothing typed here is kept or shown anywhere else."""

    BINDINGS = [Binding("escape", "back", "Back, or close"), Binding("ctrl+s", "give", "Give the note to the archivist"),
                Binding("enter", "enter", "Choose, then confirm", show=False)]

    def __init__(self, brain: str, info: dict[str, Any]) -> None:
        super().__init__()
        self.brain, self.info = brain, info
        self.kind = ""

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog tall"):
            yield Static(f"Give something to {self.brain}", classes="dialog-title")
            yield Static("", id="capture-hint")
            yield OptionList(*[Option(f"{key:<7} {words}", id=key) for key, words in CAPTURE_KINDS], id="capture-kind")
            yield Static("", id="capture-where", classes="off")
            yield Input(placeholder="title (optional)", max_length=TITLE_MAX, id="capture-title", classes="off")
            yield TextArea(id="capture-text", classes="off", soft_wrap=True, show_line_numbers=False)
            yield Input(max_length=2000, id="capture-field", classes="off")
            yield Static("", id="capture-said")
            yield Static("", id="capture-keys", classes="keys")
        yield Footer()

    def on_mount(self) -> None:
        self.choose("")

    def choose(self, kind: str) -> None:
        """Shows the choice (kind empty) or the field of one kind."""
        self.kind = kind
        self.query_one("#capture-kind").set_class(bool(kind), "off")
        self.query_one("#capture-title").set_class(kind != "note", "off")
        self.query_one("#capture-text").set_class(kind != "note", "off")
        field = self.query_one("#capture-field", Input)
        field.set_class(kind in ("", "note"), "off")
        where = self.query_one("#capture-where", Static)
        where.set_class(kind not in ("file", "folder"), "off")
        if kind in ("file", "folder"):
            # the folder the panel was started in: a path that does not start with / or ~ is taken from there
            room = max(10, where.size.width or (min(76, int(self.app.size.width * 0.96)) - 6)) - len("You are in: ")
            where.update(Text(f"You are in: {shortened(os.getcwd(), room)}\n"
                              "A path that is not whole is taken from there; ~ is your home folder."))
        self.query_one("#capture-said", Static).update("")
        hint, keys = self.query_one("#capture-hint", Static), self.query_one("#capture-keys", Static)
        model = "The archivist files it at once: your own capture needs no approval." if self.info.get("can_file") else \
            "This Brain has no model: what you give waits in the Inbox and is filed when a key is saved (tab 2, then k)."
        if not kind:
            hint.update(Text(f"What is it? {model}"))
            keys.update("↑ ↓ choose · Enter confirm · Esc close")
            self.set_focus(self.query_one("#capture-kind"))
            return
        hint.update(Text(CAPTURE_HINTS[kind]))
        if kind == "note":
            keys.update("Enter next field · Ctrl+S give it to the archivist · Esc back")
            self.set_focus(self.query_one("#capture-title"))
            return
        field.value = ""
        field.placeholder = CAPTURE_PLACEHOLDERS[kind]
        reads = " ".join(self.info.get("supported") or [])
        more = {"file": f"The engine reads: {reads} · {self.info.get('file_max_mb')} MB at most.\n",
                "folder": f"Files it reads: {reads}. Hidden files are left out.\n", "url": ""}[kind]
        keys.update(Text(f"{more}Enter confirm · Esc back to the choice"))
        self.set_focus(field)

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self.choose(str(event.option.id))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "capture-title":
            self.set_focus(self.query_one("#capture-text"))
        else:
            self.action_give()

    def on_input_changed(self, _event: Input.Changed) -> None:
        self.query_one("#capture-said", Static).update("")  # what was missing is being typed

    def on_text_area_changed(self, _event: TextArea.Changed) -> None:
        self.query_one("#capture-said", Static).update("")

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if action == "give":
            return self.kind == "note"
        return True

    def action_enter(self) -> None:
        """Enter where no field takes it (the focus is on nothing): back to where typing goes."""
        if not self.kind:
            self.set_focus(self.query_one("#capture-kind"))

    def action_give(self) -> None:
        said = self.query_one("#capture-said", Static)
        if self.kind == "note":
            area = self.query_one("#capture-text", TextArea)
            text, title = area.text, self.query_one("#capture-title", Input).value
            if not text.strip():
                said.update("A note needs some text: type it in the large field, then Ctrl+S.")
                self.set_focus(area)
                return
            if len(text) > NOTE_MAX:
                said.update(f"A note holds {NOTE_MAX} characters at most (this one has {len(text)}): save it as a file "
                            "and give the file.")
                return
            area.text = ""
            self.dismiss(("note", {"title": title, "text": text}))
        elif self.kind:
            value = self.query_one("#capture-field", Input).value.strip()
            if not value:
                said.update({"url": "An address is needed."}.get(self.kind, "A path is needed."))
                return
            if self.kind != "url":
                # made whole here, from the folder the panel is in: the engine is another process, in another folder
                try:
                    value = local_path(value)
                except ManagerError as exc:
                    said.update(str(exc)[:1].upper() + str(exc)[1:])
                    return
            self.dismiss((self.kind, {"address" if self.kind == "url" else "path": value}))

    def action_back(self) -> None:
        if self.kind:
            self.query_one("#capture-text", TextArea).text = ""
            self.query_one("#capture-title", Input).value = ""
            self.choose("")
        else:
            self.dismiss(None)


class CaptureRun(ModalScreen[str | None]):
    """One capture under way, then what happened to it: where the archivist filed it and why, or the question that
    keeps it in the Inbox, or the one line of a refusal. A folder shows its count first and asks; then its
    progress, with a stop. Enter leaves with the item to open in the Library. The work runs in a worker thread:
    the seconds that pass are shown, and the screen never waits for the engine."""

    BINDINGS = [Binding("question_mark", "keys", "Keys", key_display="?"),
                Binding("enter", "open", "Open it in the Library", priority=True),
                Binding("y", "yes", "Yes, take them"), Binding("n", "no", "No"), Binding("x", "stop", "Stop"),
                Binding("escape", "close", "Close")]

    def __init__(self, slug: str, brain: str, kind: str, given: dict[str, str]) -> None:
        super().__init__()
        self.slug, self.brain, self.kind, self.given = slug, brain, kind, given
        self.phase = "counting" if kind == "folder" else "running"  # counting → asking → running → done
        self.result: dict[str, Any] | None = None
        self.count: dict[str, Any] | None = None
        self.rows: dict[str, str | None] = {}   # the folder's table: row → the item to open, when there is one
        self.started = time.monotonic()
        self.progress = ""
        self._stop = threading.Event()
        self._clock = None

    @property
    def manager(self) -> Manager:
        return self.app.manager  # type: ignore[attr-defined]

    def compose(self) -> ComposeResult:
        what = {"note": "A note", "file": "A file", "folder": "A folder", "url": "A web address"}[self.kind]
        named = self.given.get("path") or self.given.get("address") or " ".join(self.given.get("title", "").split()) \
            or "(its first line is its title)"
        with Vertical(classes="dialog tall"):
            yield Static(f"Capture · {self.brain}", classes="dialog-title")
            yield Static(Text(f"{what}: {named}"), id="run-what")
            yield Static("", id="run-status")
            t = DataTable(id="run-items", cursor_type="row", zebra_stripes=True, classes="off")
            t.add_column("File", width=24)
            t.add_column("What happened", width=44)
            yield t
            yield Static("", id="run-keys", classes="keys")
        yield Footer()

    def on_mount(self) -> None:
        self._clock = self.set_interval(0.5, self.tick)
        self.tick()
        if self.kind == "folder":
            self.work_count()
        else:
            self.work_one()

    # ---- what is said while it works
    def tick(self) -> None:
        if self.phase not in ("counting", "running"):
            return
        seconds = int(time.monotonic() - self.started)
        status, keys = self.query_one("#run-status", Static), self.query_one("#run-keys", Static)
        if self.phase == "counting":
            status.update(Text(f"Counting what this folder holds… {seconds} s\nNothing is taken yet."))
            keys.update("Esc close")
        elif self.kind == "folder":
            stopping = "\nStopping after the file under way: what was taken stays." if self._stop.is_set() else ""
            status.update(Text(f"Taking the folder, one file after the other… {seconds} s\n{self.progress or 'the first file…'}{stopping}"))
            keys.update("x stop after the file under way (what was taken stays)")
        else:
            step = "fetches the page" if self.kind == "url" else ("reads the file" if self.kind == "file" else "receives the note")
            status.update(Text(f"The Brain {step}, then the archivist files it… {seconds} s\n"
                               "Busy, not frozen: this window answers; the Brain is at work."))
            keys.update("Esc close this window (the capture goes on in the Brain)")
        self.refresh_bindings()

    def from_thread(self, fn: Callable[..., Any], *args: Any) -> None:
        try:
            self.app.call_from_thread(fn, *args)
        except Exception:  # the window or the panel is closing
            pass

    # ---- the work, off the screen's thread
    @work(thread=True, group="capture")
    def work_one(self) -> None:
        m, g = self.manager, self.given
        try:
            if self.kind == "note":
                out = m.capture_note(self.slug, g["text"], g.get("title", ""))
            elif self.kind == "file":
                out = m.capture_file(self.slug, g["path"])
            else:
                out = m.capture_url(self.slug, g["address"])
        except (ManagerError, EngineError) as exc:
            self.from_thread(self.refused, exc)
        except Exception as exc:  # said in the window, whatever it is: a capture never ends the panel
            self.from_thread(self.refused, ManagerError(f"unexpected: {exc.__class__.__name__}"))
        else:
            self.from_thread(self.done_one, out)
        finally:
            self.given = {k: v for k, v in g.items() if k != "text"}  # the text is not kept once it was sent

    @work(thread=True, group="capture")
    def work_count(self) -> None:
        try:
            out = self.manager.folder_count(self.slug, self.given["path"])
        except (ManagerError, EngineError) as exc:
            self.from_thread(self.refused, exc)
        else:
            self.from_thread(self.ask, out)

    @work(thread=True, group="capture")
    def work_folder(self) -> None:
        try:
            out = self.manager.capture_folder(self.slug, self.given["path"], on_progress=lambda s: self.from_thread(self.step, s),
                                              should_stop=self._stop.is_set)
        except (ManagerError, EngineError) as exc:
            self.from_thread(self.refused, exc)
        else:
            self.from_thread(self.done_folder, out)

    # ---- what is shown
    def settle(self, phase: str, status: Text, keys: str) -> None:
        if not self.is_attached:
            return
        self.phase = phase
        self.query_one("#run-status", Static).update(status)
        self.query_one("#run-keys", Static).update(keys)
        self.refresh_bindings()

    def refused(self, exc: Exception) -> None:
        text = Text()
        if isinstance(exc, EngineError) and exc.kind == "timeout":
            text.append("The Brain is busy and did not answer in time.\n", style="bold")
            text.append("What you gave may still arrive: look in the Inbox (Library, then i) in a moment.")
        else:
            text.append("Not taken.\n", style="bold")
            said = str(exc)
            if " was not taken: " not in said:  # a sentence; otherwise it starts with the name of what was given
                said = said[:1].upper() + said[1:]
            text.append(said + ("" if said.endswith(".") else ".") + "\nNothing was added.")
        self.settle("done", text, "Esc close")

    def done_one(self, r: dict[str, Any]) -> None:
        self.result = r
        self.settle("done", result_text(r), "Enter open it in the Library · Esc close")

    def ask(self, count: dict[str, Any]) -> None:
        self.count = count
        text = Text()
        text.append(count["words"][:1].upper() + count["words"][1:] + ".\n", style="bold")
        for x in count["refused"][:4]:
            text.append(f"  not taken: {os.path.relpath(x['path'], count['folder'])}: {x['reason']}\n")
        if len(count["refused"]) > 4:
            text.append(f"  … and {len(count['refused']) - 4} more not taken\n")
        text.append(count["cost"][:1].upper() + count["cost"][1:] + ".\n")
        if count["files"]:
            text.append(f"Take {plural(count['files'], 'file')} into {self.brain}?", style="bold")
            self.settle("asking", text, "y yes, take them · n or Esc take nothing")
        else:
            text.append("Nothing was taken.")
            self.settle("done", text, "Esc close")

    def step(self, s: dict[str, Any]) -> None:
        if not self.is_attached:
            return
        last = s["last"]
        name = os.path.relpath(s["path"], (self.count or {}).get("folder") or os.path.dirname(s["path"]))
        said = short_outcome(last)
        self.progress = f"{s['done']} of {s['total']} · {name}: {said}"
        table = self.query_one("#run-items", DataTable)
        table.remove_class("off")
        key = f"r{s['done']}"
        self.rows[key] = last.get("item")
        table.add_row(Text(name), Text(said), key=key)
        table.move_cursor(row=table.row_count - 1, animate=False)
        self.tick()

    def done_folder(self, out: dict[str, Any]) -> None:
        self.result = out
        text = Text()
        text.append(out["words"][:1].upper() + out["words"][1:] + ".\n", style="bold")
        for x in out["refused"][:4]:
            text.append(f"  not taken: {os.path.relpath(x['path'], out['folder'])}: {x['reason']}\n")
        if len(out["refused"]) > 4:
            text.append(f"  … and {len(out['refused']) - 4} more not taken\n")
        table = self.query_one("#run-items", DataTable)
        if table.row_count:
            table.move_cursor(row=0, animate=False)
            self.set_focus(table)
        self.settle("done", text, "↑ ↓ choose a file · Enter open its item in the Library · Esc close")

    # ---- keys
    def item(self) -> str | None:
        if self.kind != "folder":
            return (self.result or {}).get("item")
        return self.rows.get(selected_key(self.query_one("#run-items", DataTable)) or "")

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if action == "open":
            return self.phase == "done" and bool(self.item())
        if action in ("yes", "no"):
            return self.phase == "asking"
        if action == "stop":
            return self.phase == "running" and self.kind == "folder" and not self._stop.is_set()
        return True

    def on_data_table_row_highlighted(self, _event: DataTable.RowHighlighted) -> None:
        self.refresh_bindings()

    def action_keys(self) -> None:
        keys = [(a.binding.key_display or self.app.get_key_display(a.binding), a.binding.description)
                for a in self.active_bindings.values() if a.binding.show and a.binding.action != "keys"]
        self.app.push_screen(Keys(f"Capture · {self.brain}", keys))

    def action_open(self) -> None:
        item = self.item()
        if item:
            self.dismiss(item)

    def action_yes(self) -> None:
        self.phase, self.started = "running", time.monotonic()
        self.tick()
        self.work_folder()

    def action_no(self) -> None:
        self.dismiss(None)

    def action_stop(self) -> None:
        self._stop.set()
        self.tick()

    def action_close(self) -> None:
        if self.phase == "running" and self.kind == "folder":
            self._stop.set()  # a folder is not left running behind a closed window: it stops, then says what it took
            self.tick()
            return
        if self.phase == "running":
            self.notify("The capture goes on in the Brain: it will show in the Library and in the Journal.", timeout=6)
        self.dismiss(None)


def short_outcome(r: dict[str, Any]) -> str:
    """One file of a folder, in a few words."""
    if "words" not in r:
        return f"not taken: {r['reason']}"
    if r["duplicate"]:
        return "already there"
    return f"filed in {r['place']}" if r["filed"] else "in the Inbox, not filed"


def result_text(r: dict[str, Any]) -> Text:
    """What happened to one capture: where the archivist put it and why, in its own words."""
    text = Text()
    if r["duplicate"]:
        text.append("Already in this Brain: nothing was added.\n", style="bold")
        rows = [("Item", f"« {r['title']} »"), ("It is in", r["place"]),
                ("Why", "the engine has read the same text before")]
    elif r["filed"]:
        text.append(f"Filed in {r['place']}{' (a new place)' if r['new_place'] else ''}\n", style="bold")
        rows = [("Item", f"« {r['title']} »"), ("Themes", ", ".join(r["themes"]) or "-"),
                ("The archivist says", r["receipt"] or "-")]
    else:
        text.append("Kept in the Inbox, not filed yet\n", style="bold")
        rows = [("Item", f"« {r['title']} »"), ("Why", r["reason"])]
        if "no model" in r["reason"]:
            rows.append(("To file it", "give this Brain a model key: tab 2, then k"))
    if r["original"] and not r["duplicate"]:
        rows.append(("Original kept in", r["original"]))
    if r["journal"]:
        rows.append(("Journal", " · ".join(f"{e['what']} by {'the archivist' if e['author'] == 'assistant' else 'you (owner)' if e['author'] == 'owner' else e['author']}"
                                           for e in r["journal"])))
    text.append_text(facts(rows, 19))
    return text


class Keys(ModalScreen[None]):
    """Every key of the screen underneath, for a terminal too narrow to show them all at the bottom."""

    BINDINGS = [Binding("escape", "close", "Close"), Binding("question_mark", "close", "Close", key_display="?"),
                Binding("enter", "close", show=False)]

    def __init__(self, name: str, keys: list[tuple[str, str]]) -> None:
        super().__init__()
        self.screen_name, self.keys = name, keys

    def compose(self) -> ComposeResult:
        text = Text()
        for key, what in self.keys:
            text.append(f"{key:>7}  ", style="bold")
            text.append(f"{what}\n")
        with VerticalScroll(classes="dialog"):
            yield Static(f"Keys · {self.screen_name}", classes="dialog-title")
            yield Static(text, id="keys-list")
        yield Footer()

    def action_close(self) -> None:
        self.dismiss(None)


class TokenOnce(ModalScreen[None]):
    """A new user's token, shown once with the block to copy. Nothing here is written anywhere by the panel."""

    BINDINGS = [Binding("l", "copy('claude')", "Copy: Claude"), Binding("x", "copy('codex')", "Codex"),
                Binding("c", "copy('block')", "block"), Binding("t", "copy('token')", "token"),
                Binding("enter", "done", "Done, I copied it"), Binding("escape", "leave", "Close")]

    def __init__(self, user: dict[str, Any], brain: str) -> None:
        super().__init__()
        self.user, self.brain = user, brain

    def compose(self) -> ComposeResult:
        u = self.user
        with VerticalScroll(classes="dialog wide"):
            yield Static(f"User « {u['name']} » created in {self.brain}", classes="dialog-title")
            how = "are filed at once, without your approval (trusted)" if u.get("trusted") else "wait for your approval"
            yield Static(f"It {LEVEL_WORDS[u['level']]}; its proposals {how}.\n"
                         "Its token is shown [b]once[/b], here. For Claude Code, run this in a shell (l copies it):")
            yield Static(Text(u["commands"]["claude"]), id="token-claude")
            yield Static("For Codex (x copies the two lines):")
            yield Static(Text(u["commands"]["codex"]), id="token-codex")
            yield Static("For another agent, put this block in its MCP configuration (c copies it):")
            yield Static(Text(u["configuration"]), id="token-block")
            yield Static("The key names differ from one agent to another; the address and the Authorization header do "
                         "not. A file that holds this token is a secret, and a shell keeps the lines typed in it. The panel keeps it nowhere: once this "
                         "window is closed, a lost token is replaced by revoking the user and creating another.",
                         classes="keys")
        yield Footer()

    def action_copy(self, what: str) -> None:
        self.app.copy_to_clipboard({"block": self.user["configuration"], "claude": self.user["commands"]["claude"],
                                    "codex": self.user["commands"]["codex"]}.get(what, self.user["token"]))
        self.notify("Sent to the terminal's clipboard. If your terminal does not allow it, select the text with "
                    "the mouse (Shift + drag in most terminals).", timeout=6)

    def action_done(self) -> None:
        self.dismiss(None)

    def action_leave(self) -> None:
        def answered(yes: bool | None) -> None:
            if yes:
                self.dismiss(None)
        self.app.push_screen(Confirm("Close this window? The token cannot be shown again."), answered)


# ---------------------------------------------------------------------- the base of every screen
class PanelScreen(Screen):
    """A top line, a body, the keys at the bottom; data brought by a worker thread, on a timer."""

    NAME = ""

    def __init__(self) -> None:
        super().__init__()
        self._loading = False
        self._timer = None
        self._last_error, self._last_error_at = "", 0.0
        self._keys: tuple[Any, ...] | None = None

    @property
    def manager(self) -> Manager:
        return self.app.manager  # type: ignore[attr-defined]

    def top(self) -> ComposeResult:
        with Horizontal(id="top"):
            yield Static(f"Archivist {VERSION} · {self.NAME}", id="top-left")
            yield Static(f"local only · {LOOPBACK}", id="top-right")

    def on_mount(self) -> None:
        self._timer = self.set_interval(self.app.refresh_s, self.reload)  # type: ignore[attr-defined]
        self.reload()

    def on_screen_resume(self) -> None:
        if self._timer is not None:
            self._timer.resume()
        self.reload()

    def on_screen_suspend(self) -> None:
        if self._timer is not None:
            self._timer.pause()

    def reload(self) -> None:
        if self._loading:  # the last read is still under way (a slow engine): do not pile another on it
            return
        self._loading = True
        self.before_read()
        self._read()

    def before_read(self) -> None:
        """What the worker needs from the widgets, taken on the screen's own thread."""

    @work(thread=True, group="read")
    def _read(self) -> None:
        data: Any = None
        error: Exception | None = None
        try:
            data = self.fetch()
        except Exception as exc:  # said on the screen, whatever it is: a read never ends the panel
            error = exc
        finally:
            self._loading = False
        self.from_thread(self.show if error is None else self.failed, data if error is None else error)

    def sync_keys(self) -> None:
        """Redraws the keys at the bottom only when the set of keys offered has changed: the footer rebuilds itself
        at each call, and a rebuild at every refresh makes it blink."""
        offered = tuple(self.check_action(*actions.parse(b.action)[1:]) for b in self.BINDINGS if isinstance(b, Binding))
        if offered != self._keys:
            self._keys = offered
            self.refresh_bindings()

    def from_thread(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        try:
            self.app.call_from_thread(fn, *args, **kwargs)
        except Exception:  # the panel is closing
            pass

    def fetch(self) -> Any:
        raise NotImplementedError

    def show(self, data: Any) -> None:
        raise NotImplementedError

    def failed(self, error: Exception) -> None:
        said = str(error) if isinstance(error, (ManagerError, EngineError)) else f"unexpected: {error!r}"
        if said != self._last_error or time.monotonic() - self._last_error_at > 30:  # once, not at every refresh
            self._last_error, self._last_error_at = said, time.monotonic()
            self.notify(said, severity="error", timeout=8)

    @work(thread=True, group="action")
    def act(self, fn: Callable[[], Any], done: Callable[[Any], None] | None = None, doing: str = "") -> None:
        """Runs one action of the manager off the screen's thread; says why when it cannot be done."""
        try:
            out = fn()
        except (ManagerError, EngineError) as exc:
            said = "the Brain is busy and did not answer in time: try again in a moment" \
                if isinstance(exc, EngineError) and exc.kind == "timeout" else str(exc)
            self.from_thread(self.notify, (f"{doing}: " if doing else "") + said, severity="error", timeout=10)
        else:
            if done is not None:
                self.from_thread(done, out)
        self.from_thread(self.reload)

    def state_cell(self, state: str) -> Text:
        colour = self.app.get_css_variables().get(STATE_COLOURS.get(state, ""), "")
        return Text(STATE_MARKS.get(state, state), style=colour if colour.startswith("#") else ("dim" if state == "stopped" else ""))

    def action_back(self) -> None:
        self.app.pop_screen()

    def action_keys(self) -> None:
        """All the keys this screen answers right now, in a window: the line at the bottom shows what fits."""
        keys = []
        for active in self.active_bindings.values():
            b = active.binding
            if b.show and b.action != "keys":
                keys.append((b.key_display or self.app.get_key_display(b), b.description))
        self.app.push_screen(Keys(self.NAME, keys))


ALL_KEYS = Binding("question_mark", "keys", "Keys", key_display="?")


# ---------------------------------------------------------------------- Brains: the home screen
class BrainsScreen(PanelScreen):
    NAME = "Brains"
    BINDINGS = [ALL_KEYS, Binding("n", "new", "New project"), Binding("enter", "open", "Open", priority=True),
                Binding("s", "start", "Start"), Binding("x", "stop", "Stop"), Binding("r", "remove", "Remove from list"),
                Binding("p", "proposals", "Proposals"), Binding("a", "adopt", "Adopt"),
                Binding("e", "environment", "Environment"), Binding("q", "quit", "Quit")]

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[dict[str, Any]] = []
        self.adoptable: str | None = None
        self.last: dict[str, dict[str, Any]] = {}  # the last figures read from each Brain: kept while it is busy

    def compose(self) -> ComposeResult:
        yield from self.top()
        with Horizontal(id="glance"):
            yield Static("", id="g-system", classes="card")
            yield Static("", id="g-ports", classes="card")
            yield Static("", id="g-archivist", classes="card")
            yield Static("", id="g-waiting", classes="card last")
        yield Static("", id="empty")
        yield Static("", id="month")
        table = DataTable(id="brains", cursor_type="row", zebra_stripes=True)
        # the widths add up to the 98 columns a terminal of 100 leaves: nine columns, none cut
        table.add_column("Brain", width=15, key="name")
        table.add_column("State", width=10, key="state")
        table.add_column("Address", width=14, key="address")
        table.add_column("Items", width=5, key="items")
        table.add_column("Inbox", width=5, key="inbox")
        table.add_column("Waiting", width=7, key="waiting")
        table.add_column("Estimate", width=10, key="month")  # of the month under way: the line above the table says so
        table.add_column("Memory", width=8, key="memory")
        table.add_column("Up", width=6, key="up")
        yield table
        yield Static("", id="detail")
        yield Footer()

    def fetch(self) -> dict[str, Any]:
        m = self.manager
        rows = [m.row(p) for p in m.projects()]
        adopt = m.adoptable()
        return {"rows": rows, "adoptable": str(adopt) if adopt else None, "model": m.model()}

    def show(self, data: dict[str, Any]) -> None:
        rows, model = data["rows"], data["model"]
        for r in rows:
            if r["items"] is not None:
                self.last[r["slug"]] = {k: r[k] for k in ("items", "inbox", "proposals_waiting", "model", "month_estimate_usd",
                                                          "ceiling_usd", "ceiling_level", "ceiling_percent")}
            elif r["state"] == "busy" and r["slug"] in self.last:
                r.update(self.last[r["slug"]])  # busy: its last figures stay on the screen
        self.rows, self.adoptable = rows, data["adoptable"]
        s = summary(rows, model)
        up = [r for r in rows if r["state"] in ("running", "busy", "starting")]
        system = "no Brain yet" if not rows else f"{s['up']} of {plural(s['brains'], 'Brain')} up"
        if s["failed"]:
            system = f"{s['up']} up · {s['failed']} failed"
        elif s["busy"]:
            system = f"{s['up']} up · {len(s['busy'])} busy"
        self.query_one("#g-system", Static).update(f"[b]System[/b]\n{system}\n{LOOPBACK} only")
        ports = ", ".join(str(r["port"]) for r in up) or "none listening"
        self.query_one("#g-ports", Static).update(f"[b]Ports[/b]\n{ports}\n" + ("one per Brain" if up else "start a Brain"))
        if s["archivist_can_file"]:
            can, more = "can file", ("stand-in model" if model["source"] == "stand-in" else "a model is set")
        else:
            can, more = "cannot file", "no model key: ⏎ 2 k"
        self.query_one("#g-archivist", Static).update(f"[b]Archivist[/b]\n{can}\n{more}")
        n = s["proposals_waiting"]
        waiting = f"{plural(n, 'proposal')} wait{'s' if n == 1 else ''}\n[b]p[/b] to see {'it' if n == 1 else 'them'}" if n else "nothing waits\n "
        self.query_one("#g-waiting", Static).update(f"[b]Waiting for you[/b]\n{waiting}")
        month = self.query_one("#month", Static)
        said = month_words(s)
        month.update(Text(said + (" · not an invoice" if said and not (s["over_ceiling"] or s["near_ceiling"]) else "")))
        month.set_classes(("shown " if said else "") + ("over" if s["over_ceiling"] else "warn" if s["near_ceiling"] else ""))
        table = self.query_one("#brains", DataTable)
        fill(table, [(r["slug"], [r["name"], self.state_cell(r["state"]), f"{r['address']}:{r['port']}", number(r["items"]),
                                  number(r["inbox"]), number(r["proposals_waiting"]), self.month_cell(r),
                                  human_bytes(r["memory_bytes"]) if r["memory_bytes"] else "-", duration(r["uptime_s"])])
                     for r in rows])
        empty = self.query_one("#empty", Static)
        self.query_one("#detail", Static).display = bool(rows)
        if rows:
            empty.remove_class("shown")
            table.display = True
        else:
            table.display = False
            text = ("[b]No project yet.[/b]\n\nA project is a Brain: its own data folder under the home, its own engine, "
                    f"its own port on {LOOPBACK}.\n\nPress [b]n[/b] to create your first one: it asks for a name, nothing else.")
            if self.adoptable:
                text += (f"\n\nAn existing Brain was found in {self.adoptable}.\nPress [b]a[/b] to adopt it as a project, "
                         "where it is: nothing is moved or copied.")
            empty.update(text)
            empty.add_class("shown")
        self.show_detail()
        self.sync_keys()

    def current(self) -> dict[str, Any] | None:
        key = selected_key(self.query_one("#brains", DataTable))
        return next((r for r in self.rows if r["slug"] == key), None)

    def month_cell(self, r: dict[str, Any]) -> Text:
        """The month's estimate of one Brain; marked when it is near (!) or over (!!) its ceiling."""
        if r.get("month_estimate_usd") is None:
            return Text("-")
        level = r.get("ceiling_level")
        colour = self.app.get_css_variables().get({"warning": "text-warning", "over": "text-error"}.get(level or "", ""), "")
        mark = {"warning": " !", "over": " !!"}.get(level or "", "")
        return Text(money(r["month_estimate_usd"]).replace("under ", "<") + mark, style=colour if colour.startswith("#") else "")

    def show_detail(self) -> None:
        r = self.current()
        detail = self.query_one("#detail", Static)
        if r is None:
            detail.update(f"An existing Brain waits in {self.adoptable}: press a to adopt it." if self.adoptable and self.rows else "")
            return
        lines = [f"{r['name']} · data in {r['folder']}" + (" (adopted where it was)" if r["adopted"] else "")]
        if r["state"] in ("running", "busy"):
            lines.append(f"Address for agents: {r['mcp_url']}   pid {r['pid']}")
        if r["reason"]:
            lines.append(f"Failed: {r['reason']}")
        if r["note"]:
            lines.append(f"Note: {r['note']}")
        if r["state"] in ("stopped", "failed") and not r["note"]:
            lines.append("Press s to start it." if r["state"] == "stopped" else "Press s to try again.")
        if r.get("month_estimate_usd") is not None:  # last: a note about the Brain's state comes before its month
            words = ceiling_words({"monthly_usd": r["ceiling_usd"], "percent": r["ceiling_percent"],
                                   "level": r["ceiling_level"], "warn_at": 80}, {"estimated_cost_usd": r["month_estimate_usd"]})
            lines.append(words[:1].upper() + words[1:])
        detail.update(Text("\n".join(lines)))

    def on_data_table_row_highlighted(self, _event: DataTable.RowHighlighted) -> None:
        self.show_detail()
        self.sync_keys()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        r = self.current() if self.is_mounted and self.query("#brains") else None
        if action == "adopt":
            return bool(self.adoptable)
        if action == "proposals":
            return any(x["proposals_waiting"] for x in self.rows)
        if action in ("open", "remove"):
            return r is not None
        if action == "start":
            return r is not None and r["state"] in ("stopped", "failed")
        if action == "stop":
            return r is not None and r["state"] in ("running", "busy", "starting")
        return True

    def action_new(self) -> None:
        def named(name: str | None) -> None:
            if name:
                self.notify(f"Creating {name} and starting its Brain…", timeout=2.5)
                self.act(lambda: self.manager.create(name), self.created, doing=f"Could not create {name}")
                self.set_timer(0.4, self.reload)
        self.app.push_screen(Ask("New project", "A project is a Brain with its own folder, engine and port.\nIts name:",
                                 placeholder="for example: Research"), named)

    def created(self, project: Any) -> None:
        self.notify(f"{project.name} is running on {project.url}", timeout=4)
        self.set_timer(0.2, lambda: self.select(project.slug))

    def select(self, slug: str) -> None:
        table = self.query_one("#brains", DataTable)
        keys = [r.value for r in table.rows]
        if slug in keys:
            table.move_cursor(row=keys.index(slug), animate=False)

    def action_adopt(self) -> None:
        def named(name: str | None) -> None:
            if name:
                self.act(lambda: self.manager.adopt(name), lambda p: self.notify(
                    f"{p.name} adopted where it is ({p.folder}). Press s to start it."), doing="Could not adopt")
        self.app.push_screen(Ask("Adopt the existing Brain", f"The Brain in {self.adoptable} becomes a project, where it "
                                 "is: nothing is moved, copied or opened until you start it.\nIts name:", value="My Brain"), named)

    def action_open(self) -> None:
        r = self.current()
        if r is not None:
            self.app.push_screen(BrainScreen(r["slug"], r["name"], known=r))

    def action_start(self) -> None:
        r = self.current()
        if r is not None:
            self.notify(f"Starting {r['name']}…", timeout=3)
            self.act(lambda: self.manager.start(r["slug"]), doing=f"Could not start {r['name']}")
            self.set_timer(0.4, self.reload)

    def action_stop(self) -> None:
        r = self.current()
        if r is None:
            return

        def answered(yes: bool | None) -> None:
            if yes:
                self.act(lambda: self.manager.stop(r["slug"]), lambda _o: self.notify(
                    f"{r['name']} stopped: its engine ended and port {r['port']} is free."), doing=f"Could not stop {r['name']}")
        self.app.push_screen(Confirm(f"Stop {r['name']}? Agents lose access until you start it again; its data stays."),
                             answered)

    def action_remove(self) -> None:
        r = self.current()
        if r is None:
            return

        def answered(yes: bool | None) -> None:
            if yes:
                self.act(lambda: self.manager.remove(r["slug"]), lambda o: self.notify(
                    f"{r['name']} is off the list. Its data was not deleted: {o['data_kept_in']}", timeout=10),
                    doing=f"Could not remove {r['name']}")
        self.app.push_screen(Confirm(f"Take {r['name']} off this list? Its data folder is kept, untouched."), answered)

    def action_proposals(self) -> None:
        r = self.current()
        if r is None or not r["proposals_waiting"]:
            r = next((x for x in self.rows if x["proposals_waiting"]), None)
        if r is not None:
            self.app.push_screen(ProposalsScreen(r["slug"], r["name"]))

    def action_environment(self) -> None:
        self.app.push_screen(EnvironmentScreen())

    def action_quit(self) -> None:
        self.app.exit()


# ---------------------------------------------------------------------- Environment
class EnvironmentScreen(PanelScreen):
    NAME = "Environment"
    BINDINGS = [ALL_KEYS, Binding("escape", "back", "Back")]

    def compose(self) -> ComposeResult:
        yield from self.top()
        yield Static("", id="env", classes="facts")
        yield Static("Ports", classes="caption")
        table = DataTable(id="ports", cursor_type="row", zebra_stripes=True)
        table.add_column("Port", width=7)
        table.add_column("Address", width=11)
        table.add_column("Brain", width=28)
        table.add_column("State", width=12)
        table.add_column("Listening", width=28)
        yield table
        yield Static("Engines keep running when this panel closes: agents still reach their Brains. "
                     "`archivist status` lists them without the panel.", classes="note")
        yield Footer()

    def on_mount(self) -> None:
        # what needs no engine and no walk of the disk is shown at once; the ports and the size follow
        self.show({**self.manager.environment(with_size=False, with_ports=False), "quick": True})
        super().on_mount()

    def fetch(self) -> dict[str, Any]:
        return self.manager.environment()

    def show(self, e: dict[str, Any]) -> None:
        import textual

        e = {**e, "textual": textual.__version__}
        model = e["model"]
        facts = [
            ("Python", e["python"]),
            ("Python executable", e["python_executable"]),
            ("Virtual environment", e["virtual_environment"] or "none: this Python is not in a virtual environment"),
            ("Archivist", f"{e['archivist']}  (interface: Textual {e['textual']})"),
            ("System", e["platform"]),
            ("Home", f"{e['home']}  ({'measuring…' if e.get('quick') else human_bytes(e['home_size_bytes']) + ' on disk'})" if e["home_exists"]
             else f"{e['home']}  (not created yet: the first project makes it)"),
            ("List of projects", e["registry"]),
            ("Owner tokens", "one per running engine, in a file only you can read; never shown here"),
            ("Address", f"{e['address']} only: every Brain answers this computer, nothing else"),
            ("Model key", {"stand-in": "not needed: the stand-in model is on (ARCHIVIST_ASSISTANT_PROVIDER=fake)",
                           "environment": "available, from the environment variable OPENAI_API_KEY",
                           "none": "none in this shell: give a Brain its own in its Archivist tab (2, then k)"}[model["source"]]),
            ("", "never shown here · a key saved in one Brain is that Brain's only: see its Archivist tab"),
        ]
        text = Text()
        for label, value in facts:
            text.append(f"{label:<21}", style="bold")
            text.append(f"{value}\n")
        self.query_one("#env", Static).update(text)
        if e.get("quick"):
            return
        fill(self.query_one("#ports", DataTable), [
            (p["slug"], [str(p["port"]), e["address"], p["project"], self.state_cell(p["state"]),
                         "yes" if p["state"] in ("running", "busy") else
                         ("yes, by another program" if p["listening"] else "no")]) for p in e["ports"]])


# ---------------------------------------------------------------------- inside a Brain
TABS = (("overview", "Overview"), ("archivist", "Archivist"), ("mcp", "MCP"), ("access", "Access"), ("journal", "Journal"),
        ("library", "Library"), ("data", "Data"), ("costs", "Costs"))
RESTORE_NOTE = ("r restores: what this Brain holds is replaced by what the backup held. The engine checks the backup, then "
                "keeps a safety copy of the present content (kind « before-restore »), which can be restored in turn. "
                "« Notes » counts everything written in a backup, the first-run guide and archived items included.")


def facts(rows: list[tuple[str, str]], width: int = 24) -> Text:
    text = Text()
    for label, value in rows:
        text.append(f"{label:<{width}}", style="bold")
        text.append(f"{value}\n")
    return text


def captured_row(i: dict[str, Any]) -> tuple[str, str] | None:
    """An item the owner captured says so, from its journal, in place of « proposed by nobody »."""
    if i.get("proposed_by"):
        return None
    first = next((e for e in i.get("history") or [] if e.get("author") == "owner" and e.get("what") == "created"), None)
    return ("Captured by", f"you, the owner · {when(first['at'])}") if first else None


def steps_text(st: dict[str, Any]) -> Text:
    """What a Brain that holds nothing lacks, and the keys that give it: a model, a user, an agent."""
    text = Text()
    text.append(f"{st['brain']} is a new Brain: it holds nothing yet.\n", style="bold")
    text.append(f"{st['note']}\nThree steps, in this order:\n\n")
    model = {"stand-in": "the stand-in model is on (no key needed)", "saved": "a key is saved in this Brain",
             "environment": "a key came with the environment"}.get(st["model_source"], "")
    rows = [(st["model"], "Give it a model key", "press 2, then k", model),
            (st["users"] > 0, "Create a user for your agent", "press 4, then n",
             plural(st["users"], "user") + " created"),
            (st["agent_connected"], f"Connect the agent to {st['address']}", "with that user's token",
             "an agent has called")]
    for n, (done, what, how, said) in enumerate(rows, 1):
        text.append(f" {n}. ", style="bold")
        if done:
            text.append(f"done · {said}\n", style="dim")
        else:
            text.append(what, style="bold")
            text.append(f" · {how}\n")
    text.append("\nWhat the agent proposes then appears here by itself.\n")
    text.append("Or give it something yourself", style="bold")
    text.append(" · press a: a note, a file, a folder, a web address")
    return text


def costs_text(c: dict[str, Any]) -> Text:
    """The Costs tab as text: what the range cost, the month against its ceiling, a bar per day, the kinds, the
    models, and what the estimate leaves out. Nothing here is wider than 78 characters. Every amount stands next
    to the word « estimate »."""
    r, t, m, ceiling = c["range"], c["total"], c["month"], c["ceiling"]
    span = dict(COST_PERIODS).get(r["days"], f"the last {r['days']} days")
    whole = t["estimated_cost_usd"]
    text = Text()
    text.append("Estimate, not an invoice", style="bold")
    short = {1: "today", 7: "7 days", 30: "30 days"}
    text.append(" · " + " · ".join(f"[{short[days]}]" if days == r["days"] else short[days] for days, _ in COST_PERIODS)
                + " · w changes the range\n")
    rows = [("Estimate", f"{money(whole)} for {span} · {plural(t['calls'], 'model call')}"),
            ("Tokens", f"{count(t['prompt_tokens'])} read · {count(t['completion_tokens'])} written")]
    if c["stand_in"] and not whole:
        rows.append(("", "the stand-in model: calls counted, no price applied"))
    rows.append(("Per item filed", f"estimate {money(c['per_item_usd'])} on average · {plural(c['items_filed'], 'item')} filed"
                 if c["items_filed"] else "no item filed in this range"))
    rows.append(("No price", f"{plural(t['unpriced'], 'call')}"
                 + (": their model is not in the price table, they add nothing" if t["unpriced"] else "")))
    if ceiling["monthly_usd"] is None:
        month = f"estimate {money(m['estimated_cost_usd'])} · no ceiling: g sets one"
    else:
        month = (f"estimate {money(m['estimated_cost_usd'])} of a {money(ceiling['monthly_usd'])} ceiling · "
                 f"{ceiling['percent']:.0f}% · g changes it")
    rows.append((f"Month {m['month']}", month))
    values, measure = bar_values(c["by_day"])
    wide = 1 if r["days"] > 14 else 3
    bars = "".join(ch * wide for ch in day_bars(c["by_day"]))
    if any(values):
        top = max(c["by_day"], key=lambda d: (d["estimated_cost_usd"], d["calls"]))
        tallest = f"estimate {money(top['estimated_cost_usd'])}" if measure == "estimate" else plural(top["calls"], "call")
        rows.append(("Per day", bars))
        rows.append(("", f"a bar a day, oldest first · tallest {top['day'][5:]}: {tallest}"))
    else:
        rows.append(("Per day", bars + "  no call in this range"))
    text.append_text(facts(rows, 16))

    def line(name: str, k: dict[str, Any], width: int, last: str) -> str:
        return (f"{name:<{width}}{count(k['calls']):>6}{count(k['prompt_tokens']):>11}{count(k['completion_tokens']):>9}"
                f"{money(k['estimated_cost_usd']).replace('under ', '<'):>10}{last:>7}\n")

    if c["by_kind"]:
        head = f"{'Calls':>6}{'Read':>11}{'Written':>9}{'Estimate':>10}{'Share':>7}\n"
        text.append(f"{'By kind of use':<24}" + head, style="bold")
        for k in c["by_kind"]:
            text.append(line(k["kind"], k, 24, share(k["estimated_cost_usd"], whole)))
        text.append(line("total", t, 24, share(whole, whole)), style="dim")
        text.append(f"{'By model':<24}" + head, style="bold")
        for k in c["by_model"]:
            text.append(line(k["model"][:23], k, 24, share(k["estimated_cost_usd"], whole) if k["priced"] else "no price"))
    else:
        text.append("No model call in this range: nothing to break down.\n")
    if c["can_file"] and not c["stand_in"]:
        text.append(f"Files, summarises and answers with {c['files_with']} (tab 2, m changes it).\n", style="dim")
    text.append(c["note"] + "\n" + c["models_note"] + "\n", style="dim")
    text.append(f"Prices read on {c['prices']['read']}, kept in {c['prices']['source']}.", style="dim")
    return text


class BrainScreen(PanelScreen):
    BINDINGS = [ALL_KEYS, Binding("escape", "back", "Back"),
                Binding("1", "tab('overview')", "Tabs", key_display="1-8"), Binding("2", "tab('archivist')", show=False),
                Binding("3", "tab('mcp')", show=False), Binding("4", "tab('access')", show=False),
                Binding("5", "tab('journal')", show=False), Binding("6", "tab('library')", show=False),
                Binding("7", "tab('data')", show=False), Binding("8", "tab('costs')", show=False),
                Binding("w", "period", "Today, 7 or 30 days"), Binding("g", "ceiling", "Monthly ceiling"),
                Binding("a", "capture", "Capture"), Binding("q", "talk", "Ask"),
                Binding("n", "new_user", "New user"), Binding("t", "trusted", "Trusted"),
                Binding("l", "level", "Level"), Binding("v", "revoke", "Revoke"),
                Binding("k", "key", "Model key"), Binding("c", "test_key", "Test key"),
                Binding("d", "remove_key", "Remove key"), Binding("m", "model", "Model"),
                Binding("enter", "open", "Open", priority=True), Binding("slash", "search", "Search", key_display="/"),
                Binding("i", "inbox", "Inbox"),
                Binding("left", "page(-1)", "Previous page", key_display="←", priority=True),
                Binding("right", "page(1)", "Next page", key_display="→", priority=True),
                Binding("b", "backup", "Back up now"), Binding("c", "verify", "Check"), Binding("r", "restore", "Restore"),
                Binding("p", "proposals", "Proposals"), Binding("s", "start", "Start"), Binding("x", "stop", "Stop")]

    def __init__(self, slug: str, name: str, known: dict[str, Any] | None = None) -> None:
        super().__init__()
        self.slug, self.NAME = slug, name
        self.known = known  # what the list of Brains just read: shown at once, before this screen's own first read
        self.state: dict[str, Any] = {"state": "stopped"}
        self.users: list[dict[str, Any]] = []
        self.waiting = 0
        self.read_at: dict[str, float] = {}
        self.key: dict[str, Any] = {}          # what the engine says about its model: never the key
        # where the Library is: places → items (of a place, or found by a search) → one item
        self.lib: dict[str, Any] = {"level": "places", "place": None, "page": 1, "pages": 1, "query": None, "item": None,
                                    "title": "", "group": ""}
        self.lib_shown: Any = None
        self.backups: list[dict[str, Any]] = []
        self.checked: dict[str, dict[str, Any]] = {}  # backups checked from this screen: id → {ok, problems, at}
        self.cost_days = 30                    # the range the Costs tab shows: today, 7 days or 30 days
        self.costs: dict[str, Any] = {}        # what the Costs tab last read
        self.talk: dict[str, Any] = {"exchanges": [], "thread": []}  # the conversation: kept while this screen lives

    def compose(self) -> ComposeResult:
        yield from self.top()
        yield Static("", id="banner")
        with TabbedContent(id="tabs"):
            with TabPane("Overview", id="overview"):
                with Horizontal(id="counts"):
                    for key in ("items", "inbox", "places", "links", "waiting"):
                        yield Static("", id=f"c-{key}", classes="count")
                yield Static("", id="overview-steps", classes="steps")
                with Horizontal(id="overview-body"):
                    with Vertical(id="places-side"):
                        yield Static("Places", classes="caption")
                        t = DataTable(id="places", cursor_type="row", zebra_stripes=True)
                        t.add_column("Place", width=19)
                        t.add_column("Kind", width=8)
                        t.add_column("Items", width=5)
                        yield t
                    with Vertical(id="items-side"):
                        yield Static("Latest items", classes="caption")
                        t = DataTable(id="recent", cursor_type="row", zebra_stripes=True)
                        t.add_column("Title", width=28)
                        t.add_column("Place", width=11)
                        t.add_column("Changed", width=10)
                        yield t
                        yield Static("Inbox", classes="caption", id="inbox-caption")
                        t = DataTable(id="inbox", cursor_type="row", zebra_stripes=True)
                        t.add_column("Title", width=28)
                        t.add_column("Type", width=11)
                        t.add_column("Changed", width=10)
                        yield t
            with TabPane("Archivist", id="archivist"):
                yield Static("", id="key-said")
                yield Static("", id="archivist-facts", classes="facts")
                yield Static("Latest filings and their receipts", classes="caption")
                t = DataTable(id="filings", cursor_type="row", zebra_stripes=True)
                t.add_column("When", width=10)
                t.add_column("From", width=14)
                t.add_column("Outcome", width=9)
                t.add_column("What", width=26)
                t.add_column("Receipt", width=28)
                yield t
                yield Static("", id="detail")
            with TabPane("MCP", id="mcp"):
                yield Static("", id="mcp-facts", classes="facts")
                yield Static("Latest calls, newest first (refreshed while you watch)", classes="caption")
                t = DataTable(id="calls", cursor_type="row", zebra_stripes=True)
                t.add_column("When", width=10)
                t.add_column("User", width=20)
                t.add_column("Tool", width=18)
                t.add_column("Took", width=9)
                t.add_column("Result", width=8)
                t.add_column("Answer", width=10)
                yield t
                yield Static(CALLS_NOTE, classes="note")
            with TabPane("Access", id="access"):
                yield Static("", id="access-facts", classes="facts")
                t = DataTable(id="users", cursor_type="row", zebra_stripes=True)
                t.add_column("User", width=22)
                t.add_column("May", width=32)
                t.add_column("Trusted", width=8)
                t.add_column("Calls", width=6)
                t.add_column("Last seen", width=17)
                yield t
                yield Static("A user is an MCP client: one agent, one token, one level. « Trusted » means its proposals "
                             "are filed without waiting for your approval. Tokens are shown once, when the user is "
                             "created; revoking refuses the token at once.", classes="note")
            with TabPane("Journal", id="journal"):
                yield Static("", id="journal-facts", classes="facts")
                t = DataTable(id="entries", cursor_type="row", zebra_stripes=True)
                t.add_column("When", width=17)
                t.add_column("Author", width=18)
                t.add_column("What", width=22)
                t.add_column("Item or reason", width=32)
                yield t
            with TabPane("Library", id="library"):
                yield Static("Library", id="library-path")
                yield Static("", id="library-note")
                yield Static("", id="library-steps", classes="steps")
                t = DataTable(id="lib-places", cursor_type="row", zebra_stripes=True)
                t.add_column("Kind", width=14)
                t.add_column("Place", width=30)
                t.add_column("Items", width=6)
                t.add_column("In the area", width=20)
                yield t
                t = DataTable(id="lib-items", cursor_type="row", zebra_stripes=True, classes="off")
                t.add_column("Title", width=38, key="title")
                t.add_column("Type", width=9, key="type")
                t.add_column("Changed", width=10, key="changed")
                t.add_column("More", width=34, key="more")
                yield t
                with VerticalScroll(id="item-view", classes="off"):
                    yield Static("", id="item-text")
                t = DataTable(id="item-links", cursor_type="row", zebra_stripes=True, classes="off")
                t.add_column("Linked and related items (Enter opens one)", width=52)
                t.add_column("How", width=22)
                yield t
            with TabPane("Data", id="data"):
                yield Static("", id="data-facts", classes="facts")
                yield Static("Backups, newest first", classes="caption", id="backups-caption")
                t = DataTable(id="backups", cursor_type="row", zebra_stripes=True)
                t.add_column("Made", width=17)
                t.add_column("Kind", width=15)
                t.add_column("Notes", width=6)
                t.add_column("Size", width=9)
                t.add_column("Checked", width=40)
                yield t
                yield Static(RESTORE_NOTE, classes="note")
            with TabPane("Costs", id="costs"):
                with VerticalScroll(id="costs-scroll"):
                    yield Static("", id="costs-done")
                    yield Static("", id="costs-said")
                    yield Static("", id="costs-text")
        yield Footer()

    def on_mount(self) -> None:
        if self.known is not None and self.known["state"] != "running":
            try:
                project = self.manager.project(self.slug)
            except ManagerError:
                project = None
            if project is not None:
                self.show({"project": project, "tab": "overview", "state": {
                    "state": self.known["state"], "reason": self.known.get("reason"), "note": self.known.get("note"),
                    "pid": self.known.get("pid"), "memory_bytes": self.known.get("memory_bytes")}})
        super().on_mount()

    # -------------------------------------------------------------- reading
    @property
    def tab(self) -> str:
        return self.query_one("#tabs", TabbedContent).active or "overview"

    def before_read(self) -> None:
        self._reading_tab = self.tab
        self._reading_lib = dict(self.lib)
        self._reading_days = self.cost_days

    def fetch(self) -> dict[str, Any]:
        m = self.manager
        project = m.project(self.slug)
        st = m.state(project)
        data: dict[str, Any] = {"project": project, "state": st, "tab": self._reading_tab}
        if st["state"] != "running":
            return data
        c = m.client(project)
        try:
            tab = data["tab"]
            if tab == "overview":
                data["overview"] = c.overview()
                if not data["overview"]["items"]:
                    data["steps"] = m.next_steps(self.slug)
            elif tab == "archivist":
                data.update(assistant=c.assistant_status(), key=m.key_status(self.slug), filing=c.filing(), usage=c.usage(),
                            proposals=m.proposals(self.slug, "all"), overview=c.overview())
            elif tab == "mcp":
                data.update(calls=c.calls(), status=c.mcp_status())
            elif tab == "access":
                data["users"] = m.users(self.slug)
            elif tab == "journal":
                data["journal"] = c.timeline(100)
            elif tab == "library":
                data["library"] = self.fetch_library(self._reading_lib)
            elif tab == "data":
                data["data"] = m.data(self.slug)
            elif tab == "costs":
                data["costs"] = m.costs(self.slug, self._reading_days)
            if tab == "mcp":
                data["waiting"] = data["status"]["pending"]
            elif tab in ("access", "journal", "library", "data", "costs"):
                data["waiting"] = c.mcp_status()["pending"]
        except EngineError as exc:
            if exc.kind != "timeout":
                raise
            st.update(state="busy", note="alive, not answering in time: the archivist is probably filing")
        return data

    def fetch_library(self, at: dict[str, Any]) -> dict[str, Any]:
        """One level of the Library, never more: the places, or one page of items, or one item."""
        m = self.manager
        out: dict[str, Any] = {"at": at}
        if at["level"] == "item":
            out["item"] = m.item(self.slug, at["item"])
        elif at["level"] == "items" and at["query"]:
            out["found"] = m.search(self.slug, at["query"])
        elif at["level"] == "items":
            out["items"] = m.items(self.slug, at["place"], at["page"])
        else:
            out["places"] = m.places(self.slug)
            if not out["places"]["items"]:
                out["steps"] = m.next_steps(self.slug)
        return out

    def show(self, data: dict[str, Any]) -> None:
        project, st = data["project"], data["state"]
        self.state, self.project = st, project
        right = f"{STATE_MARKS.get(st['state'], st['state'])} · {LOOPBACK}:{project.port}"
        if st["state"] in ("running", "busy"):
            right += f" · pid {st['pid']} · {human_bytes(st['memory_bytes'])}"
        self.query_one("#top-right", Static).update(right)
        banner = self.query_one("#banner", Static)
        banner.remove_class("error")
        if st["state"] == "running":
            banner.remove_class("shown")
        else:
            seen = self.read_at.get(data["tab"])
            kept = f" What is below was read at {time.strftime('%H:%M:%S', time.localtime(seen))}." if seen else ""
            said = {"busy": "Busy: this Brain is alive but does not answer in time (the archivist is probably filing)."
                            " It is not stopped." + kept,
                    "starting": "Starting…",
                    "stopped": "Stopped: agents cannot reach this Brain. Press s to start it." + kept,
                    "failed": f"Failed: {st['reason']}. Press s to try again."}[st["state"]]
            if st.get("note") and st["state"] == "stopped":
                said += f" ({st['note']})"
            banner.update(Text(said))
            banner.add_class("shown")
            if st["state"] == "failed":
                banner.add_class("error")
        if "waiting" in data:
            self.waiting = data["waiting"]
        shown = getattr(self, f"show_{data['tab']}")
        if st["state"] == "running" and data["tab"] == self.tab:
            shown(data)
            self.read_at[data["tab"]] = time.time()
        self.sync_keys()

    def show_steps(self, where: str, steps: dict[str, Any] | None, body: list[str]) -> None:
        """A Brain that holds nothing shows what to do next in place of its empty tables."""
        panel = self.query_one(f"#{where}", Static)
        if steps is None:
            panel.remove_class("shown")
        else:
            panel.update(steps_text(steps))
            panel.add_class("shown")
        for wid in body:
            self.query_one(f"#{wid}").set_class(steps is not None, "off")

    def show_overview(self, data: dict[str, Any]) -> None:
        o = data["overview"]
        self.waiting = o["proposals_waiting"]
        for key, label, value in (("items", "items", o["items"]), ("inbox", "in the Inbox", o["inbox"]),
                                  ("places", "places", len(o["places"])), ("links", "links", o["links"]),
                                  ("waiting", "waiting", o["proposals_waiting"])):
            self.query_one(f"#c-{key}", Static).update(f"[b]{value}[/b] {label}")
        self.show_steps("overview-steps", data.get("steps"), ["overview-body"])
        fill(self.query_one("#places", DataTable), [(p["id"], [p["name"], p["kind"], str(p["items"])]) for p in o["places"]])
        fill(self.query_one("#recent", DataTable), [(i["id"], [i["title"], i["place"], i["updated"]]) for i in o["recent"]])
        fill(self.query_one("#inbox", DataTable), [(i["id"], [i["title"], i["type"], i["updated"]]) for i in o["inbox_items"]])
        self.query_one("#inbox-caption", Static).update(
            f"Inbox: {plural(o['inbox'], 'item')} not filed yet" if o["inbox"] else "Inbox: empty, everything is filed")

    def show_archivist(self, data: dict[str, Any]) -> None:
        a, key, filing, usage, o = data["assistant"], data["key"], data["filing"], data["usage"], data["overview"]
        self.waiting, self.key = o["proposals_waiting"], key
        if filing.get("running"):
            now = f"filing {filing.get('done', 0) + 1} of {filing.get('total', 0)}"
        else:
            last = " ".join(str(filing.get("last") or "").split())
            now = "idle" + (f" · last: {last[:58]}{'…' if len(last) > 58 else ''}" if last else "")
        # every call of the day is counted, the vectors too: the filings are named apart, they are what one waits for
        cost = f"{plural((usage.get('by_kind') or {}).get('classify', 0), 'filing')} · {plural(usage['calls'], 'model call')} · " \
               f"{usage['prompt_tokens']} + {usage['completion_tokens']} tokens · estimated cost ${usage['estimated_cost_usd']:.4f}"
        if usage.get("unpriced"):
            cost += f" ({usage['unpriced']} without a known price)"
        rows = [("Archivist", "can file what agents propose" if key["can_file"] else
                 "cannot file: no model. Press k to give this Brain a model key."),
                ("Model from", key["words"])]
        if key["stored_in"]:
            rows += [("Kept in", key["stored_in"]), ("", KEY_KEPT_NOTE)]
        rows += [("Files with", "the stand-in: no model is called" if key["stand_in"]
                  else f"{a.get('assistant_classify_model') or '-'}  (m to change)"), ("Right now", now),
                 ("Waiting", f"{plural(o['proposals_waiting'], 'proposal')} for your approval"
                             + (" (press p)" if o["proposals_waiting"] else "") + f" · {plural(o['inbox'], 'item')} in the Inbox"),
                 (f"Today ({usage['day']} UTC)", cost), ("", COST_NOTE)]
        self.query_one("#archivist-facts", Static).update(facts(rows))
        done = [p for p in data["proposals"] if p["status"] != "pending"][:40]
        self.filings = {p["id"]: p for p in done}
        fill(self.query_one("#filings", DataTable), [
            (p["id"], [when(p["decided_at"] or p["created_at"]), p["who"] or "", p["status"] or "", p["what"] or "",
                       p["receipt"] or ""]) for p in done])
        self.show_filing()

    def show_filing(self) -> None:
        p = getattr(self, "filings", {}).get(selected_key(self.query_one("#filings", DataTable)) or "")
        self.query_one("#detail", Static).update(
            Text(f"{p['what']}\nReceipt: {p['receipt'] or '-'}" if p else
                 "No filing yet: receipts appear here when a proposal is approved, rejected or filed."))

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if event.data_table.id == "filings":
            self.show_filing()
        self.sync_keys()

    def show_mcp(self, data: dict[str, Any]) -> None:
        calls, status = data["calls"], data["status"]
        active = ", ".join(f"{a['client']} → {a['tool']}" for a in calls["active"]) or "none"
        self.query_one("#mcp-facts", Static).update(facts([
            ("Address for an agent", f"{self.project.mcp_url}   (POST, JSON; this computer only)"),
            ("Each agent needs", "its own token: create a user in the Access tab (key 4, then n)"),
            ("Seen in the last 5 min", ", ".join(status.get("connected") or []) or "nobody"),
            ("Calls under way", active),
            ("Kept", f"{plural(calls['kept'], 'call')} since {calls['complete_since'][:10]}, for {plural(calls['keep_days'], 'day')}"
                        + (f"; the latest {len(calls['calls'])} below" if calls["next"] else ""))]))
        fill(self.query_one("#calls", DataTable), [
            (f"{c['at']}-{i}", [when(c["at"]), c["client"], c["tool"], f"{c['ms']} ms", c["outcome"],
                                human_bytes(c["size"])]) for i, c in enumerate(calls["calls"])])

    def show_access(self, data: dict[str, Any]) -> None:
        self.users = data["users"]
        n = len(self.users)
        self.query_one("#access-facts", Static).update(
            f"[b]{plural(n, 'user')}[/b] of this Brain · address to give them: {self.project.mcp_url}"
            + ("" if n else "\nNo user yet: press [b]n[/b] to create one. Its token and the block to copy appear once."))
        fill(self.query_one("#users", DataTable), [
            (u["id"], [u["name"], LEVEL_WORDS.get(u["level"], u["level"]), "yes" if u["trusted"] else "no", str(u["calls"]),
                       when(u["last_seen"])]) for u in self.users])

    def show_journal(self, data: dict[str, Any]) -> None:
        j = data["journal"]
        entries = j["entries"]
        authors = ", ".join(j.get("authors") or []) or "nobody yet"
        self.query_one("#journal-facts", Static).update(
            f"[b]{plural(len(entries), 'change')}[/b] shown, newest first · authors: {authors}\n"
            "« owner » is you (what you captured), « assistant » the archivist, « mcp:<name> » a user.")
        rows = []
        for e in entries:
            if e["type"] == "point":
                rows.append((f"p{e['id']}", [when(e["at"]), e.get("author") or "", "restore point", e.get("name") or ""]))
            else:
                what = e["what"] + (" (undone)" if e.get("undone") else "")
                rows.append((f"a{e['id']}", [when(e["at"]), e["author"], what, e.get("title") or e.get("reason") or ""]))
        fill(self.query_one("#entries", DataTable), rows)

    # -------------------------------------------------------------- the Library
    def show_library(self, data: dict[str, Any]) -> None:
        lib = data["library"]
        at = lib["at"]
        if any(at[k] != self.lib[k] for k in ("level", "place", "page", "query", "item")):
            return  # read for a level the person has already left
        level = at["level"]
        for wid, levels in (("lib-places", ("places",)), ("lib-items", ("items",)), ("item-view", ("item",)),
                            ("item-links", ("item",))):
            self.query_one(f"#{wid}").set_class(level not in levels, "off")
        path, note = self.query_one("#library-path", Static), self.query_one("#library-note", Static)
        if level == "places":
            places = lib["places"]
            self.show_steps("library-steps", lib.get("steps"), ["lib-places"])
            rows = []
            if places["inbox"]:
                rows.append((places["inbox"]["id"], ["Inbox", places["inbox"]["name"], str(places["inbox"]["items"]), "not filed yet"]))
            self.lib_groups = {places["inbox"]["id"]: "Inbox"} if places["inbox"] else {}
            for g in places["groups"]:
                for n, pl in enumerate(g["places"]):
                    rows.append((pl["id"], [f"{g['label']} ({len(g['places'])})" if n == 0 else "", pl["name"], str(pl["items"]),
                                            pl["area"]]))
                    self.lib_groups[pl["id"]] = g["label"]
            fill(self.query_one("#lib-places", DataTable), rows)
            path.update(Text("Library"))
            note.update(Text(f"{plural(places['items'], 'item')} in {plural(places['places'], 'place')} and the Inbox · "
                             "read only · Enter opens a place · / searches"))
        elif level == "items":
            self.show_steps("library-steps", None, [])
            table = self.query_one("#lib-items", DataTable)
            if at["query"]:
                found = lib["found"]
                rows = [(r["id"], [r["title"], r["match"], r["updated"], f"{r['place']} · {r['snippet']}"]) for r in found["results"]]
                self.lib["pages"] = 1
                path.update(Text(f"Library › Search « {found['query']} » · {plural(len(rows), 'item')} found"))
                note.update(Text(found["note"][:1].upper() + found["note"][1:]))
                self.set_columns(table, "Found by", "Where")
            else:
                items = lib["items"]
                inbox = items["place"]["kind"] == "inbox"
                rows = [(i["id"], [i["title"], i["type"], i["updated"],
                                   (i.get("question") or "") if inbox else i.get("snippet") or ""]) for i in items["items"]]
                self.lib["pages"] = items["pages"]
                path.update(Text(f"Library › {at['group']}{' › ' + items['place']['name'] if not inbox else ''} · "
                                 f"{plural(items['total'], 'item')} · page {items['page']} of {items['pages']}"))
                waits = "Waiting for the archivist; its question is on the right · " if items["total"] else \
                    "The Inbox is empty: everything is filed · "
                note.update(Text((waits if inbox else "") + "Enter opens an item · Escape goes back"
                                 + (" · ← → change the page" if items["pages"] > 1 else "")))
                self.set_columns(table, "Type", "The archivist asks" if inbox else "Starts with")
            fill(table, rows)
        else:
            self.show_steps("library-steps", None, [])
            item = lib["item"]
            self.lib["title"] = item["title"]
            origin = f"Search « {at['query']} »" if at["query"] else (item["place"] or "Inbox")
            path.update(Text(f"Library › {origin} › {item['title']}"))
            note.update(Text("↑ ↓ scroll the text · Tab goes to the linked items · Escape goes back to the list"))
            if self.lib_shown != item:  # redrawn only when it changed: the place reached in a long text is kept
                self.lib_shown = item
                self.query_one("#item-text", Static).update(self.item_text(item))
                links = [(f"out:{x['id']}", [x["title"], "this item links to it"]) for x in item["links_out"]] + \
                        [(f"in:{x['id']}", [x["title"], "it links to this item"]) for x in item["links_in"]] + \
                        [(f"rel:{x['id']}", [x["title"], f"related ({x['score']:.2f})"]) for x in item["related"]]
                table = self.query_one("#item-links", DataTable)
                fill(table, links)
                table.set_class(not links, "off")

    def set_columns(self, table: DataTable, second: str, last: str) -> None:
        for key, label in (("type", second), ("more", last)):
            column = table.columns[key]
            if str(column.label) != label:
                column.label = Text(label)
                table.refresh()

    def item_text(self, i: dict[str, Any]) -> Text:
        text = Text()
        text.append(f"{i['title']}\n", style="bold")
        place = i["place"] or "-"
        rows = [("Place", place + ("" if i["filed"] else "  (not filed by the archivist)")), ("Type", str(i["type"] or "-")),
                ("Themes", ", ".join(i["themes"] or i["tags"]) or "-"),
                ("Origin", (i["origin"] or "-") + (f"  {i['origin_address']}" if i["origin_address"] else "")),
                captured_row(i) or
                ("Proposed by", f"{i['proposed_by']} · {when(i['proposed_at'])}" if i["proposed_by"]
                 else "nobody: it did not come through a proposal"),
                ("Created", f"{when(i['created_at'])} · changed {when(i['updated_at'])}")]
        if i.get("original"):
            rows.append(("Original kept in", i["original"]))
        if i["question"]:
            rows.append(("The archivist asks", i["question"]))
        if i["receipt"]:
            rows.append(("Receipt", i["receipt"]))
        if i["summary"]:
            rows.append(("Summary", i["summary"]))
        text.append_text(facts(rows, 20))
        text.append("─" * 20 + f" its text ({len(i['text'])} characters)\n", style="dim")
        text.append(i["text"] or "(no text)")
        return text

    def lib_go(self, **changes: Any) -> None:
        """Moves in the Library and reads the new level at once."""
        self.lib.update(changes)
        self.lib_shown = None
        self._loading = False
        self.reload()
        self.set_timer(0.05, self.focus_tab)

    def lib_back(self) -> bool:
        """One level up; False at the top, where Escape leaves the Brain."""
        if self.lib["level"] == "item":
            self.lib_go(level="items" if (self.lib["place"] or self.lib["query"]) else "places", item=None)
        elif self.lib["level"] == "items":
            self.lib_go(level="places", place=None, query=None, page=1, group="")
        else:
            return False
        return True

    # -------------------------------------------------------------- the Data
    def show_data(self, data: dict[str, Any]) -> None:
        d = data["data"]
        c = d["counts"]
        self.backups = d["backups"]
        self.query_one("#data-facts", Static).update(facts([
            ("Data folder", d["folder"]),
            ("Database", f"{d['database']['path']}"),
            ("", f"{human_bytes(d['database']['bytes'])} · schema version {d['schema_version']} · "
                 f"{human_bytes(d['disk_free_bytes'])} free on this disk"),
            ("Holds", f"{plural(c['items'], 'item')} ({c['inbox']} in the Inbox) · {plural(c['places'], 'place')} · "
                      f"{plural(c['links'], 'link')} · {plural(c['originals'], 'original file')} ({human_bytes(d['originals_bytes'])})"),
            ("Backups in", d["backups_folder"]),
            ("", "on the same disk as the data" if d["backups_on_the_same_disk"] else "on another disk than the data")], 14))
        n = len(self.backups)
        self.query_one("#backups-caption", Static).update(
            f"{plural(n, 'backup')}, newest first" if n else "No backup yet: press b to make one now")
        rows = []
        for b in self.backups:
            seen = self.checked.get(b["id"])
            if seen is None:
                said = "when written (c checks it again)"
            elif seen["ok"]:
                said = f"verified at {seen['at']}: it reads back"
            else:
                said = "DAMAGED: " + "; ".join(seen["problems"][:2])
            rows.append((b["id"], [when(b["created_at"]), b["kind"] or "", number(b["notes"]), human_bytes(b["bytes"]), said]))
        fill(self.query_one("#backups", DataTable), rows)

    def backup(self) -> dict[str, Any] | None:
        key = selected_key(self.query_one("#backups", DataTable))
        return next((b for b in self.backups if b["id"] == key), None)

    def mark_checked(self, b: dict[str, Any]) -> None:
        self.checked[b["id"]] = {"ok": b["verified"], "problems": b["problems"], "at": time.strftime("%H:%M:%S")}

    # -------------------------------------------------------------- the Costs
    def show_costs(self, data: dict[str, Any]) -> None:
        c = data["costs"]
        if c["range"]["days"] != self.cost_days:
            return  # read for a range the person has already left
        self.costs = c
        said = self.query_one("#costs-said", Static)
        level = c["ceiling"]["level"]
        if level in ("warning", "over"):
            said.update(Text(c["ceiling"]["words"] + ". g changes the ceiling."))
            said.set_classes("shown " + ("over" if level == "over" else ""))
        else:
            said.set_classes("")
        self.query_one("#costs-text", Static).update(costs_text(c))

    # -------------------------------------------------------------- keys
    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if not self.is_mounted:
            return True
        state = self.state.get("state")
        tab, running = self.tab, state == "running"
        if action in ("period", "ceiling"):
            return tab == "costs" and running
        if action in ("new_user", "trusted", "level", "revoke"):
            if tab != "access" or not running:
                return False
            return action == "new_user" or bool(self.users)
        if action in ("key", "test_key", "remove_key", "model"):
            if tab != "archivist" or not running or not self.key or self.key.get("stand_in"):
                return False
            return {"key": True, "model": True, "test_key": bool(self.key.get("can_file")),
                    "remove_key": bool(self.key.get("key_saved"))}[action]
        if action == "capture":
            return tab in ("overview", "library") and running
        if action == "talk":
            return running
        if action in ("search", "inbox"):
            return tab == "library" and running
        if action == "open":
            if tab != "library" or not running:
                return False
            focused = self.focused
            level = self.lib["level"]
            wanted = {"places": "lib-places", "items": "lib-items", "item": "item-links"}[level]
            return isinstance(focused, DataTable) and focused.id == wanted and bool(focused.row_count)
        if action == "page":
            if tab != "library" or not running or self.lib["level"] != "items" or self.lib["query"]:
                return False
            target = self.lib["page"] + int(parameters[0]) if parameters else 0
            return 1 <= target <= self.lib["pages"]
        if action in ("backup", "verify", "restore"):
            if tab != "data" or not running:
                return False
            return action == "backup" or bool(self.backups)
        if action == "proposals":
            return bool(self.waiting) and state in ("running", "busy")
        if action == "start":
            return state in ("stopped", "failed")
        if action == "stop":
            return state in ("running", "busy", "starting")
        return True

    def action_back(self) -> None:
        if self.tab == "library" and self.lib_back():
            return
        self.app.pop_screen()

    def action_tab(self, name: str) -> None:
        self.query_one("#tabs", TabbedContent).active = name

    def focus_tab(self) -> None:
        """The cursor goes to what the tab shows: its table, or the Library's table of the level it is at."""
        if self.tab == "library":
            wanted = {"places": "#lib-places", "items": "#lib-items", "item": "#item-view"}[self.lib["level"]]
            self.query_one(wanted).focus()
            return
        if self.tab == "costs":
            self.query_one("#costs-scroll").focus()  # ↑ ↓ scroll it in a short terminal
            return
        tables = self.query(f"#{self.tab} DataTable")
        if tables:
            tables.first().focus()

    def on_tabbed_content_tab_activated(self, _event: TabbedContent.TabActivated) -> None:
        self.focus_tab()
        self.sync_keys()
        self._loading = False
        self.reload()

    def on_descendant_focus(self, _event: Any) -> None:
        self.sync_keys()

    # ---- Access
    def user(self) -> dict[str, Any] | None:
        key = selected_key(self.query_one("#users", DataTable))
        return next((u for u in self.users if u["id"] == key), None)

    def action_new_user(self) -> None:
        def chosen(answer: tuple[str, str, bool] | None) -> None:
            if answer:
                name, level, trusted = answer
                self.act(lambda: self.manager.add_user(self.slug, name, level, trusted),
                         lambda user: self.app.push_screen(TokenOnce(user, self.NAME)), doing=f"Could not create {name}")
        self.app.push_screen(NewUser(), chosen)

    def action_trusted(self) -> None:
        u = self.user()
        if u is None:
            return
        if u["trusted"]:
            self.act(lambda: self.manager.set_user(self.slug, u["id"], trusted=False),
                     lambda _o: self.notify(f"{u['name']}: its proposals wait for your approval again."))
            return

        def answered(yes: bool | None) -> None:
            if yes:
                self.act(lambda: self.manager.set_user(self.slug, u["id"], trusted=True),
                         lambda _o: self.notify(f"{u['name']} is trusted: its proposals are filed without waiting."))
        self.app.push_screen(Confirm(f"Trust {u['name']}? Its proposals are then filed at once, without your approval."),
                             answered)

    def action_level(self) -> None:
        u = self.user()
        if u is None:
            return

        def chosen(level: str | None) -> None:
            if level and level != u["level"]:
                self.act(lambda: self.manager.set_user(self.slug, u["id"], level=level),
                         lambda _o: self.notify(f"{u['name']} now {LEVEL_WORDS[level]}."))
        self.app.push_screen(Choose(f"What may {u['name']} do?", [(k, f"{LEVEL_WORDS[k]}  ({k})") for k in LEVELS],
                                    u["level"]), chosen)

    def action_revoke(self) -> None:
        u = self.user()
        if u is None:
            return

        def answered(yes: bool | None) -> None:
            if yes:
                self.act(lambda: self.manager.revoke_user(self.slug, u["id"]),
                         lambda _o: self.notify(f"{u['name']} revoked: its token is refused from now on."))
        self.app.push_screen(Confirm(f"Revoke {u['name']}? Its token is refused at once, for good."), answered)

    # ---- Archivist: the model key
    def say_key(self, text: str, mood: str = "") -> None:
        """What the last key action answered, in one line at the top of the tab. Never the key."""
        line = self.query_one("#key-said", Static)
        line.update(Text(text))
        line.set_classes("shown " + mood)

    @work(thread=True, group="key")
    def key_action(self, fn: Callable[[], Any], said: Callable[[Any], tuple[str, str]], failed: str) -> None:
        try:
            out = fn()
        except (ManagerError, EngineError) as exc:
            reason = "the Brain is busy and did not answer in time: try again in a moment" \
                if isinstance(exc, EngineError) and exc.kind == "timeout" else str(exc)
            text = f"{failed}: {reason}" if failed else reason.replace(KEY_REFUSED, "refused, nothing saved: ")
            self.from_thread(self.say_key, text[:1].upper() + text[1:], "bad")
        else:
            self.from_thread(self.say_key, *said(out))
        self._loading = False
        self.from_thread(self.reload)

    def action_key(self) -> None:
        def typed(key: str | None) -> None:
            if not key:
                return
            self.say_key("Checking the key with the provider…")
            self.key_action(lambda: self.manager.set_key(self.slug, key),
                            lambda st: ("The provider accepted the key. It is saved in this Brain and will not be shown again."
                                        if st["tested"] else f"Saved, but the provider could not confirm it: {st['check']}",
                                        "good" if st["tested"] else ""), "")
        self.app.push_screen(AskKey(self.NAME, replacing=bool(self.key.get("key_saved"))), typed)

    def action_test_key(self) -> None:
        self.say_key("Asking the provider…")
        self.key_action(lambda: self.manager.test_key(self.slug),
                        lambda out: (("The provider accepts the key: " if out["ok"] else "The provider does not accept the key: ")
                                     + out["message"], "good" if out["ok"] else "bad"), "the key was not tested")

    def action_remove_key(self) -> None:
        def answered(yes: bool | None) -> None:
            if yes:
                self.key_action(lambda: self.manager.remove_key(self.slug),
                                lambda _o: ("The key saved in this Brain is removed.", ""), "the key was not removed")
        self.app.push_screen(Confirm(f"Remove the key saved in {self.NAME}? The archivist stops filing; proposals wait."),
                             answered)

    def action_model(self) -> None:
        current = self.key.get("model")

        def chosen(model: str | None) -> None:
            if model and model != current:
                self.act(lambda: self.manager.set_model(self.slug, model),
                         lambda st: self.notify(f"The archivist now files with {st['model']}."), doing="Could not change the model")
        self.app.push_screen(Choose("The model that files (those the engine has a price for)",
                                    [(k, k) for k in self.key.get("choices") or []], current), chosen)

    # ---- Costs: the range shown, and the monthly ceiling
    def action_period(self) -> None:
        days = [d for d, _ in COST_PERIODS]
        self.cost_days = days[(days.index(self.cost_days) + 1) % len(days)]
        self._loading = False
        self.reload()

    def say_cost(self, text: str, mood: str = "") -> None:
        """What the last change of the ceiling answered, in one line at the top of the tab."""
        line = self.query_one("#costs-done", Static)
        line.update(Text(text))
        line.set_classes("shown " + mood)

    @work(thread=True, group="ceiling")
    def ceiling_action(self, amount: str) -> None:
        try:
            out = self.manager.set_ceiling(self.slug, amount)
        except (ManagerError, EngineError) as exc:
            reason = "the Brain is busy and did not answer in time: try again in a moment" \
                if isinstance(exc, EngineError) and exc.kind == "timeout" else str(exc)
            self.from_thread(self.say_cost, f"The ceiling was not changed: {reason}", "bad")
        else:
            set_to = out["ceiling"]["monthly_usd"]
            self.from_thread(self.say_cost, ("The monthly ceiling is removed. " if set_to is None else
                                             f"The monthly ceiling is {money(set_to)}. ")
                             + "A ceiling warns at 80% and at 100% of the month's estimate; nothing is blocked.")
        self._loading = False
        self.from_thread(self.reload)

    def action_ceiling(self) -> None:
        now = (self.costs.get("ceiling") or {}).get("monthly_usd")

        def typed(amount: str | None) -> None:
            if amount:
                self.ceiling_action(amount)
        self.app.push_screen(Ask(f"Monthly ceiling for {self.NAME}",
                                 (f"Now: {money(now)} a month. " if now else "Now: no ceiling. ")
                                 + "Dollars for one calendar month, for example 5, then Enter. « none » removes it.\n"
                                 "The panel warns when the month's estimate passes 80% and 100% of it. "
                                 "A warning only: nothing is blocked.", placeholder="for example: 5"), typed)

    # ---- The conversation with the archivist
    def action_talk(self) -> None:
        def opened(item: str | None) -> None:
            if item:  # Enter on a source: the item, in the Library; q comes back to the thread
                self.action_tab("library")
                self.lib_go(level="item", item=item, place=None, query=None, page=1, group="")

        self.app.push_screen(ConversationScreen(self.slug, self.NAME, self.talk), opened)

    # ---- Capture: what the owner gives this Brain
    def action_capture(self) -> None:
        def captured(item: str | None) -> None:
            self._loading = False
            if item:  # Enter on the result: the item, in the Library
                self.action_tab("library")
                self.lib_go(level="item", item=item, place=None, query=None, page=1, group="")
            else:
                self.reload()

        def given(answer: tuple[str, dict[str, str]] | None) -> None:
            if answer:
                self.app.push_screen(CaptureRun(self.slug, self.NAME, *answer), captured)

        self.act(lambda: self.manager.capture_info(self.slug),
                 lambda info: self.app.push_screen(CaptureAsk(self.NAME, info), given), doing="Capture cannot open")

    # ---- Library
    def action_open(self) -> None:
        table = self.focused
        key = selected_key(table) if isinstance(table, DataTable) else None
        if not key:
            return
        if self.lib["level"] == "places":
            self.lib_go(level="items", place=key, page=1, query=None, group=getattr(self, "lib_groups", {}).get(key, ""))
        elif self.lib["level"] == "items":
            self.lib_go(level="item", item=key)
        else:
            self.lib_go(level="item", item=key.split(":", 1)[1])

    def action_search(self) -> None:
        def asked(words: str | None) -> None:
            if words:
                self.lib_go(level="items", query=words, place=None, page=1, item=None, group="")
        self.app.push_screen(Ask("Search this Brain", "Words to look for in the titles and the texts:",
                                 placeholder="for example: sourdough"), asked)

    def action_inbox(self) -> None:
        self.lib_go(level="items", place="inbox", page=1, query=None, item=None, group="Inbox")

    def action_page(self, step: int) -> None:
        self.lib_go(page=self.lib["page"] + step)

    # ---- Data
    def action_backup(self) -> None:
        self.notify("Making a backup and checking it…", timeout=3)

        def done(b: dict[str, Any]) -> None:
            self.mark_checked(b)
            self.notify(f"Backup made and verified: {human_bytes(b['bytes'])}, it reads back." if b["verified"]
                        else "The backup was made but does not read back: " + "; ".join(b["problems"][:2]),
                        severity="information" if b["verified"] else "error", timeout=8)
        self.act(lambda: self.manager.create_backup(self.slug), done, doing="Could not make a backup")

    def action_verify(self) -> None:
        b = self.backup()
        if b is None:
            return

        def done(out: dict[str, Any]) -> None:
            self.mark_checked(out)
            self.notify("Verified: this backup reads back in full." if out["verified"]
                        else "Damaged: " + "; ".join(out["problems"][:2]), severity="information" if out["verified"] else "error")
        self.act(lambda: self.manager.verify_backup(self.slug, b["id"]), done, doing="Could not check the backup")

    def action_restore(self) -> None:
        b = self.backup()
        if b is None:
            return

        def asked(q: dict[str, Any]) -> None:
            def answered(yes: bool | None) -> None:
                if yes:
                    self.notify("Restoring…", timeout=3)
                    self.act(lambda: self.manager.restore_backup(self.slug, b["id"]),
                             lambda out: self.notify(f"Restored: {self.NAME} holds {out['items_now']} items again. What it held "
                                                     f"just before is kept as the backup {out['safety_copy']}.", timeout=12),
                             doing="Could not restore")
            self.app.push_screen(Confirm(f"Restore backup {when(b['created_at'])}? It replaces {self.NAME}'s "
                                         f"{plural(q['items_now'], 'item')}; a safety copy is kept."), answered)
        self.act(lambda: self.manager.restore_question(self.slug, b["id"]), asked, doing="Could not read the backup")

    def action_proposals(self) -> None:
        self.app.push_screen(ProposalsScreen(self.slug, self.NAME))

    def action_start(self) -> None:
        self.notify(f"Starting {self.NAME}…", timeout=3)
        self.act(lambda: self.manager.start(self.slug), doing=f"Could not start {self.NAME}")

    def action_stop(self) -> None:
        def answered(yes: bool | None) -> None:
            if yes:
                self.act(lambda: self.manager.stop(self.slug), lambda _o: self.notify(f"{self.NAME} stopped."),
                         doing=f"Could not stop {self.NAME}")
        self.app.push_screen(Confirm(f"Stop {self.NAME}? Agents lose access until you start it again; its data stays."),
                             answered)


# ---------------------------------------------------------------------- proposals
# ---------------------------------------------------------------------- the conversation with the archivist
MATCH_WORDS = {"meaning": "by meaning", "words": "by words", "document": "in its document", "thread": "from before"}


class QuestionInput(Input):
    """The line a question is typed in. On an empty line « ? » lists the keys instead of being typed: a question
    ends with one, it never starts with one."""

    BINDINGS = [Binding("enter", "submit", "Send")]

    def check_consume_key(self, key: str, character: str | None) -> bool:
        if character == "?" and not self.value:
            return False
        return super().check_consume_key(key, character)

    async def _on_key(self, event: events.Key) -> None:
        if event.character == "?" and not self.value:
            event.stop()
            event.prevent_default()
            self.screen.action_keys()  # type: ignore[attr-defined]
            return
        await super()._on_key(event)


def exchange_text(ex: dict[str, Any], seconds: float = 0.0) -> Text:
    """One question and what came back: the answer (or why there is none), its sources numbered (* when the
    answer cites one), and one line on the model and the estimate. The answer is shown as text: square brackets in
    it are characters, never instructions for the screen."""
    text = Text()
    text.append("you › ", style="bold")
    text.append(ex["question"] + "\n")
    a = ex.get("answer")
    if ex.get("pending"):
        text.append("archivist › ", style="bold")
        text.append(f"thinking… {int(seconds)} s\n", style="italic")
        return text
    if ex.get("error"):
        text.append("archivist › ", style="bold")
        text.append(f"no answer: {ex['error']}\n", style="bold")
        return text
    text.append("archivist › ", style="bold")
    if a["answered"]:
        text.append(a["answer"] + "\n")
    if a["notice"]:
        text.append(a["notice"] + "\n", style="italic")
    for src in a["sources"]:
        text.append(f"{src['n']:>3}{'*' if src['cited'] else ' '} ", style="bold")
        text.append(f"{src['title'][:44]} · {src['place'][:26] or '-'} · {MATCH_WORDS.get(src['match'], src['match'])}\n")
    if a["answered"] and not a["sources"]:
        text.append("    no item of the Brain matched the question\n", style="dim")
    if a["answered"] and a["model"]:
        text.append(f"    {a['model']} · {plural(a['calls'], 'model call')} · estimate {money(a['estimated_cost_usd'])}"
                    " · nothing written\n", style="dim")
    return text


class ConversationScreen(PanelScreen):
    """A Brain's archivist answers questions from what the Brain holds. The thread belongs to the Brain's screen
    (`talk`), so that it is still there after a source was opened in the Library; nothing of it is kept elsewhere.
    The question runs in a worker thread; until it comes back the screen counts the seconds."""

    BINDINGS = [ALL_KEYS, Binding("f1", "keys", "Keys", show=False), Binding("escape", "back", "Back"),
                Binding("enter", "send", "Send", show=False),
                Binding("ctrl+o", "open", "Open the source"), Binding("ctrl+n", "new", "New thread"),
                Binding("pageup", "scroll(-1)", "Scroll up", show=False),
                Binding("pagedown", "scroll(1)", "Scroll down", show=False)]
    TYPING_KEYS = [("enter", "Send the question; on a source, open it in the Library"),
                   ("tab", "Between the question and the sources"),
                   ("↑ ↓", "Choose a source (on the sources)"),
                   ("pg↑ pg↓", "Scroll the thread (PgUp, PgDn)"),
                   ("? · f1", "These keys (? on an empty line; in a question it is typed)")]

    def __init__(self, slug: str, name: str, talk: dict[str, Any]) -> None:
        super().__init__()
        self.slug, self.NAME = slug, f"{name} · ask the archivist"
        self.brain_name = name
        self.talk = talk
        self.state: dict[str, Any] = {}
        self._ticker = None
        self._closed = False  # set when the screen is gone: an answer that arrives then is only kept in `talk`

    def compose(self) -> ComposeResult:
        yield from self.top()
        yield Static("", id="talk-head")
        scroll = VerticalScroll(id="talk-scroll")
        scroll.can_focus = False  # Tab goes between the question and the sources; PgUp and PgDn scroll the thread
        with scroll:
            yield Static("", id="talk-text")
        t = DataTable(id="talk-sources", cursor_type="row", zebra_stripes=True)
        t.add_column("#", width=3)
        t.add_column("Source of the last answer", width=30)
        t.add_column("Place", width=22)
        t.add_column("Found", width=12)
        yield t
        yield Static("", id="talk-thinking")
        yield QuestionInput(placeholder="Ask a question, then Enter  (? on an empty line: the keys)", id="talk-input",
                            max_length=QUESTION_MAX)
        yield Footer()

    def on_mount(self) -> None:
        super().on_mount()
        if self.pending:  # a question asked before Escape: its answer comes here
            self._ticker = self.set_interval(0.5, self.tick)
        self.draw()
        self.query_one("#talk-input", Input).focus()

    @property
    def pending(self) -> bool:
        return any(ex.get("pending") for ex in self.talk["exchanges"])

    # ---- reading: the state of the Brain and its model, on the timer
    def fetch(self) -> dict[str, Any]:
        m = self.manager
        st = m.state(m.project(self.slug))
        out: dict[str, Any] = {"state": st}
        if st["state"] == "running":
            try:
                out["key"] = m.key_status(self.slug)
            except EngineError as exc:
                if exc.kind != "timeout":
                    raise
        return out

    def show(self, data: dict[str, Any]) -> None:
        self.state = data
        st = data["state"]
        self.query_one("#top-right", Static).update(f"{STATE_MARKS.get(st['state'], st['state'])} · {LOOPBACK}")
        head = self.query_one("#talk-head", Static)
        key = data.get("key")
        head.remove_class("none")
        if st["state"] != "running" and not self.pending:
            head.add_class("none")
            head.update(f"{self.brain_name} is {st['state']}: Escape, then s starts it. The thread stays here.")
        elif key and not key["can_file"]:
            head.add_class("none")
            head.update("No model key: the archivist cannot write an answer; the search by words still shows what "
                        "it finds. Escape, 2, then k gives the Brain a key.")
        elif key:
            model = "the stand-in model" if key["stand_in"] else key["model"]
            head.update(f"Answers come from what {self.brain_name} holds, written by {model}. Nothing is kept: "
                        "closing the Brain's screen ends the thread. Each answer counts in Costs.")
        self.sync_keys()

    # ---- drawing
    def on_unmount(self) -> None:
        self._closed = True

    def draw(self) -> None:
        if self._closed:
            return
        pending = next((ex for ex in self.talk["exchanges"] if ex.get("pending")), None)
        seconds = time.monotonic() - pending["asked_at"] if pending else 0.0
        text = Text()
        if not self.talk["exchanges"]:
            text.append("Ask what the Brain holds: « what did I note about … », « which items speak of … ». The "
                        "archivist answers from the Brain's items and names the ones it rests on; a follow-up "
                        "question keeps the thread.", style="dim")
        for n, ex in enumerate(self.talk["exchanges"]):
            if n:
                text.append("\n")
            text.append_text(exchange_text(ex, seconds))
        self.query_one("#talk-text", Static).update(text)
        self.query_one("#talk-scroll", VerticalScroll).scroll_end(animate=False)
        last = next((ex["answer"] for ex in reversed(self.talk["exchanges"]) if ex.get("answer")), None)
        fill(self.query_one("#talk-sources", DataTable),
             [(s["id"], [str(s["n"]) + ("*" if s["cited"] else ""), s["title"], s["place"] or "-",
                         MATCH_WORDS.get(s["match"], s["match"])]) for s in (last or {}).get("sources", [])])
        thinking = self.query_one("#talk-thinking", Static)
        thinking.update(f"The archivist is thinking… {int(seconds)} s  (a search, then one model call)"
                        if self.pending else "")
        self.sync_keys()

    def tick(self) -> None:
        """Every half second while a question waits; once more when it came back (perhaps to a screen that was
        closed meanwhile: the answer is in `talk` all the same)."""
        self.draw()
        if not self.pending and self._ticker is not None:
            self._ticker.stop()
            self._ticker = None

    # ---- keys
    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if not self.is_mounted:
            return True
        if action == "open":
            return bool(self.query_one("#talk-sources", DataTable).row_count)
        if action == "new":
            return bool(self.talk["exchanges"]) and not self.pending
        return True

    def action_send(self) -> None:
        if isinstance(self.focused, DataTable):
            self.action_open()
            return
        field = self.query_one("#talk-input", Input)
        question = " ".join(field.value.split())
        if not question:
            return
        if self.pending:
            self.notify("The archivist is still answering the last question.", timeout=4)
            return
        st = (self.state.get("state") or {}).get("state")
        if st and st != "running":
            self.notify(f"{self.brain_name} is {st}: Escape, then s starts it.", severity="warning", timeout=6)
            return
        field.value = ""
        ex: dict[str, Any] = {"question": question, "pending": True, "asked_at": time.monotonic()}
        self.talk["exchanges"].append(ex)
        if self._ticker is None:
            self._ticker = self.set_interval(0.5, self.tick)
        self.draw()
        # a plain thread, not a worker of this screen: Escape while it runs must not lose the answer, which goes
        # into the thread kept by the Brain's screen, whichever conversation screen shows it then
        threading.Thread(target=self.ask, args=(self.app, self.manager, ex, list(self.talk["thread"])), daemon=True,
                         name="archivist-ask").start()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self.action_send()

    def ask(self, app: App, manager: Manager, ex: dict[str, Any], thread: list[dict[str, Any]]) -> None:
        """Off the screen's thread, with the app and the manager given: a thread of its own has no active app."""
        a, said = None, None
        try:
            a = manager.ask(self.slug, ex["question"], thread)
        except (ManagerError, EngineError) as exc:
            said = "the Brain is busy and did not answer in time: ask again in a moment" \
                if isinstance(exc, EngineError) and exc.kind == "timeout" else str(exc)
        except Exception as exc:  # said on the screen, whatever it is: a question never ends the panel
            said = f"unexpected: {exc!r}"
        try:
            app.call_from_thread(self.answered, ex, a, said)
        except Exception:  # the panel is closing
            pass

    def answered(self, ex: dict[str, Any], a: dict[str, Any] | None, error: str | None) -> None:
        """On the screen's thread. `ex` may belong to a thread that was started again (/new) meanwhile: it is then
        no longer shown, and nothing of it is kept."""
        ex.pop("pending", None)
        if a is None:
            ex["error"] = error
        else:
            ex["answer"] = a
            if a["answered"] and ex in self.talk["exchanges"]:
                self.talk["thread"][:] = (self.talk["thread"] + [a["turn"]])[-THREAD_KEPT:]
        self.draw()
        if not self._closed and self.is_current:
            self.query_one("#talk-input", Input).focus()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        event.stop()
        self.action_open()

    def action_open(self) -> None:
        key = selected_key(self.query_one("#talk-sources", DataTable))
        if key:
            self.dismiss(key)

    def action_scroll(self, way: int) -> None:
        scroll = self.query_one("#talk-scroll", VerticalScroll)
        (scroll.scroll_page_down if way > 0 else scroll.scroll_page_up)(animate=False)

    def action_keys(self) -> None:
        keys = list(self.TYPING_KEYS)
        for active in self.active_bindings.values():
            b = active.binding
            if b.show and b.action not in ("keys", "submit", "send"):
                keys.append((b.key_display or self.app.get_key_display(b), b.description))
        self.app.push_screen(Keys(self.NAME, keys))

    def action_new(self) -> None:
        self.talk["exchanges"].clear()
        self.talk["thread"].clear()
        self.draw()
        self.notify("A new thread: the next question starts afresh.", timeout=3)

    def action_back(self) -> None:
        self.dismiss(None)


class ProposalsScreen(PanelScreen):
    BINDINGS = [ALL_KEYS, Binding("escape", "back", "Back"), Binding("a", "approve", "Approve"), Binding("r", "reject", "Reject")]

    def __init__(self, slug: str, name: str) -> None:
        super().__init__()
        self.slug, self.NAME = slug, f"{name} · Proposals"
        self.waiting: list[dict[str, Any]] = []
        self.decided: list[str] = []          # what was decided on this screen, newest first
        self.receipts: dict[str, dict[str, Any]] = {}

    def compose(self) -> ComposeResult:
        yield from self.top()
        yield Static("", id="banner")
        yield Static("", id="proposals-facts", classes="facts")
        t = DataTable(id="waiting", cursor_type="row", zebra_stripes=True)
        t.add_column("When", width=10)
        t.add_column("From", width=18)
        t.add_column("What", width=34)
        t.add_column("Why", width=26)
        yield t
        yield Static("", id="proposal-detail")
        yield Static("", id="decided")
        yield Footer()

    def fetch(self) -> dict[str, Any]:
        m = self.manager
        project = m.project(self.slug)
        st = m.state(project)
        data: dict[str, Any] = {"state": st}
        if st["state"] == "running":
            try:
                data["all"] = m.proposals(self.slug, "all")
            except EngineError as exc:
                if exc.kind != "timeout":
                    raise
                st.update(state="busy")
        return data

    def show(self, data: dict[str, Any]) -> None:
        st = data["state"]
        self.query_one("#top-right", Static).update(f"{STATE_MARKS.get(st['state'], st['state'])} · {LOOPBACK}")
        banner = self.query_one("#banner", Static)
        if st["state"] == "running":
            banner.remove_class("shown")
        else:
            banner.update({"busy": "Busy: this Brain is alive but does not answer in time (the archivist is probably "
                                   "filing). The list below is the last one read.",
                           "stopped": "Stopped: start this Brain to see and decide its proposals."}.get(
                               st["state"], f"{st['state']}: {st.get('reason') or ''}"))
            banner.add_class("shown")
        if "all" not in data:
            return
        self.waiting = [p for p in data["all"] if p["status"] == "pending"]
        self.receipts = {p["id"]: p for p in data["all"] if p["id"] in self.decided}
        n = len(self.waiting)
        self.query_one("#proposals-facts", Static).update(
            f"[b]{plural(n, 'proposal')}[/b] wait{'s' if n == 1 else ''} for your approval. "
            "Approving creates the item and the archivist files it; rejecting creates nothing." if n else
            "[b]Nothing waits.[/b] A proposal from a user that is not trusted appears here by itself.")
        fill(self.query_one("#waiting", DataTable), [
            (p["id"], [when(p["created_at"]), p["who"] or "", p["what"] or "", p["why"]]) for p in self.waiting])
        self.show_detail()
        self.show_decided()
        self.sync_keys()

    def current(self) -> dict[str, Any] | None:
        key = selected_key(self.query_one("#waiting", DataTable))
        return next((p for p in self.waiting if p["id"] == key), None)

    def show_detail(self) -> None:
        p = self.current()
        detail = self.query_one("#proposal-detail", Static)
        if p is None:
            detail.update("")
            return
        text = Text()
        text.append(f"{p['who']} proposes: ", style="bold")
        text.append(f"{p['what']}\n")
        text.append("Why: ", style="bold")
        text.append(f"{p['why'] or '(no reason given)'}\n")
        body = " ".join((p["text"] or "").split())
        if body:
            text.append("Text: ", style="bold")
            text.append(body[:260] + ("…" if len(body) > 260 else ""))
        detail.update(text)

    def show_decided(self) -> None:
        text = Text()
        for pid in self.decided[:3]:
            p = self.receipts.get(pid)
            if p is None:
                continue
            text.append(f"{p['status']}: ", style="bold")
            text.append(f"{p['what']}\n   Receipt: {p['receipt'] or '-'}\n")
        self.query_one("#decided", Static).update(
            text if self.decided else Text("What you decide here appears below with its receipt.", style="dim"))

    def on_data_table_row_highlighted(self, _event: DataTable.RowHighlighted) -> None:
        self.show_detail()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if action in ("approve", "reject"):
            return bool(self.waiting)
        return True

    def decide(self, p: dict[str, Any], choice: str) -> None:
        def done(out: dict[str, Any]) -> None:
            self.decided.insert(0, p["id"])
            self.receipts[p["id"]] = {**p, "status": out["status"], "receipt": out["receipt"]}
            self.show_decided()
        self.act(lambda: self.manager.decide(self.slug, p["id"], choice), done, doing=f"Could not {choice}")

    def action_approve(self) -> None:
        p = self.current()
        if p is not None:
            self.decide(p, "approve")

    def action_reject(self) -> None:
        p = self.current()
        if p is None:
            return

        def answered(yes: bool | None) -> None:
            if yes:
                self.decide(p, "reject")
        self.app.push_screen(Confirm(f"Reject this proposal from {p['who']}? Nothing is created; its author is told."),
                             answered)


# ---------------------------------------------------------------------- the application
THEMES = ("textual-dark", "textual-light")


class Panel(App):
    TITLE = "Archivist"
    CSS = CSS
    ENABLE_COMMAND_PALETTE = False
    BINDINGS = [Binding("ctrl+t", "theme", "Theme")]

    def __init__(self, manager: Manager, refresh_s: float = 2.0, light: bool | None = None) -> None:
        """`light` forces a theme for this opening (the pictures); without it the panel opens with the theme chosen
        the last time, kept in the home."""
        super().__init__()
        self.manager, self.refresh_s, self._light = manager, refresh_s, light

    def on_mount(self) -> None:
        if self._light is None:
            kept = self.manager.preference("theme")
            self.theme = kept if kept in THEMES else THEMES[0]
        else:
            self.theme = THEMES[1] if self._light else THEMES[0]
        self.push_screen(BrainsScreen())

    def action_theme(self) -> None:
        self.theme = THEMES[1] if self.theme == THEMES[0] else THEMES[0]
        try:
            self.manager.set_preference("theme", self.theme)
        except (ManagerError, OSError) as exc:
            self.notify(f"The theme could not be remembered: {exc}", severity="warning")
