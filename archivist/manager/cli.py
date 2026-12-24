"""The `archivist` command.

    archivist                         the control panel (needs a terminal of 80 x 24 or more)
    archivist status                  the environment in short and every Brain
    archivist projects list | create NAME | adopt [NAME] | start NAME | stop NAME | remove NAME
    archivist users list PROJECT | add PROJECT NAME | set PROJECT USER | revoke PROJECT USER
    archivist issuers list PROJECT | add PROJECT NAME | revoke PROJECT ISSUER
                                      a token for a program that starts agents: it can only make users, and revoke its own
    archivist proposals list PROJECT | approve PROJECT ID | reject PROJECT ID
    archivist key status PROJECT | set PROJECT | test PROJECT | remove PROJECT | model PROJECT [NAME]
    archivist places PROJECT          the places of a Brain by kind (projects, areas, resources, archives)
    archivist items list PROJECT [--place NAME] [--page N] | show PROJECT ID | search PROJECT WORDS
    archivist ask PROJECT "QUESTION"  one question to the archivist, answered from what the Brain holds
    archivist chat PROJECT            a conversation with the archivist in this terminal
    archivist capture note PROJECT [--title T] [--text TEXT] | file PROJECT PATH | folder PROJECT PATH | url PROJECT ADDRESS
    archivist costs PROJECT [--days N] | ceiling PROJECT [AMOUNT|none]
                                      what a Brain's model calls cost, as an estimate; its monthly ceiling
    archivist data PROJECT            where a Brain's data is, its size, its counts
    archivist backups list PROJECT | create PROJECT | verify PROJECT ID | restore PROJECT ID
    archivist serve                   one engine in the foreground, configured by ARCHIVIST_* variables

Every command but `serve` and the panel takes `--json`. Exit codes: 0 done, 1 it could not be done (one line on
the error output says why), 2 the command was not understood or the panel cannot open here.

`archivist capture` gives a Brain something to keep, as its owner: the archivist files it at once (no approval),
and the command says where it went or why it stays in the Inbox. The text of a note comes from standard input, or
from `--text`. A folder is counted first (`--dry-run` stops there) and taken only after a yes (`--yes` where there
is no terminal to ask in); Ctrl+C stops it after the file under way. Its exit code is 0 when the thing was added,
1 when it was not (refused, or already in the Brain); for a folder, 1 when a file was refused or the run stopped.

`archivist costs` prints an estimate, never an invoice: the engine's own count of the tokens of each model call,
priced with a table in the code. `archivist costs ceiling PROJECT 5` sets a monthly ceiling of five dollars,
`none` removes it, and without an amount it shows the one that is set. A ceiling warns at 80 and at 100 percent;
it blocks nothing.

`archivist ask` and `archivist chat` read the Brain and write nothing to it: the archivist answers from what the
Brain holds, with the model chosen for filing, and names the items it rests on. Without a model key there is no
answer, a sentence says why, and the items the search by words found are listed. `ask` exits 0 when answered, 1
when not. In `chat`, /open N shows a source, /new starts a new thread, /quit or Ctrl+D ends it; the thread is not
kept anywhere.

`archivist key set` reads the model key from a prompt that does not show it, or from standard input when that is
a pipe or a file. It is never an argument (an argument stays in the shell's history and in the list of processes),
and no command prints it.

There is no option for the address: every engine binds 127.0.0.1. The panel's library is imported only when the
panel opens; `serve` and the plain commands never load it.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from typing import Any

from archivist import VERSION
from archivist.manager.client import EngineError
from archivist.manager.core import (ISSUER_LIMIT, ISSUER_LIMIT_MAX, KEY_KEPT_NOTE, LEVEL_WORDS, LEVELS, THREAD_KEPT, Manager, bar_values, count,
                                    day_bars, human_bytes, money, month_words, share)
from archivist.manager.registry import LOOPBACK, ManagerError

MIN_COLUMNS, MIN_LINES = 80, 24
NO_PANEL_HINT = "use the plain commands instead: archivist status, archivist projects list (archivist --help lists them)"


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if not argv:
        return open_panel()
    if argv[0] == "serve":
        from archivist.api.server import main as serve  # the engine, exactly as `archivist` started it before
        return serve(argv[1:])
    if argv[:2] == ["key", "set"] and len([a for a in argv[2:] if not a.startswith("-")]) > 1:
        # said here, before the parser: its own message would repeat the argument, which may be a key
        print("archivist: the key is never given as an argument (it would stay in the shell's history and in the list "
              "of processes): run `archivist key set PROJECT` and type it at the prompt, or send it on standard input",
              file=sys.stderr)
        return 2
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "run", None):
        try:
            parser.parse_args(argv + ["--help"])  # `archivist projects` alone: say what it takes
        except SystemExit:
            pass
        return 2
    try:
        return int(args.run(Manager(), args) or 0)
    except (ManagerError, EngineError) as exc:
        print(f"archivist: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


def open_panel() -> int:
    """The panel, when this is a terminal that can show it; otherwise one line and the plain commands."""
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print(f"archivist: the control panel needs a terminal (this is a pipe or a file); {NO_PANEL_HINT}", file=sys.stderr)
        return 2
    size = shutil.get_terminal_size()
    if size.columns < MIN_COLUMNS or size.lines < MIN_LINES:
        print(f"archivist: the control panel needs a terminal of {MIN_COLUMNS} x {MIN_LINES} or more (this one is "
              f"{size.columns} x {size.lines}); {NO_PANEL_HINT}", file=sys.stderr)
        return 2
    try:
        from archivist.manager.panel import run
    except ImportError as exc:
        print(f"archivist: the control panel cannot load ({exc}); {NO_PANEL_HINT}", file=sys.stderr)
        return 2
    try:
        return int(run(Manager()) or 0)
    except ManagerError as exc:
        print(f"archivist: {exc}", file=sys.stderr)
        return 1


# ---------------------------------------------------------------------- the parser
def build_parser() -> argparse.ArgumentParser:
    out = argparse.ArgumentParser(add_help=False)
    out.add_argument("--json", action="store_true", help="machine output: one JSON document")
    parser = argparse.ArgumentParser(
        prog="archivist", formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Archivist: Brains on this machine, each with its own engine on 127.0.0.1.\n"
                    "With no command, opens the control panel in the terminal.",
        epilog="archivist serve    runs one engine in the foreground, configured by ARCHIVIST_* environment\n"
               "                   variables (see .env.example): what the bare `archivist` did before the panel.")
    parser.add_argument("--version", action="version", version=f"archivist {VERSION}")
    groups = parser.add_subparsers(metavar="command")

    def leaf(group, name: str, run, help_: str, *arguments: tuple[tuple, dict]):
        p = group.add_parser(name, help=help_, description=help_, parents=[out])
        for flags, options in arguments:
            p.add_argument(*flags, **options)
        p.set_defaults(run=run)
        return p

    project = (("project",), {"help": "the project's name or slug"})
    leaf(groups, "status", cmd_status, "The environment in short and the state of every Brain.")

    projects = groups.add_parser("projects", help="list, create, adopt, start, stop, remove").add_subparsers(metavar="action")
    leaf(projects, "list", cmd_status, "Every project with its state, address and counts.")
    leaf(projects, "create", cmd_create, "Create a project: a Brain in its own folder, on its own port; start it.",
         (("name",), {"help": "the project's name"}),
         (("--no-start",), {"action": "store_true", "help": "create without starting its engine"}))
    leaf(projects, "adopt", cmd_adopt, "Take the single Brain found in the home as a project, where it is.",
         (("name",), {"nargs": "?", "default": "", "help": "the name to give it (default: My Brain)"}),
         (("--start",), {"action": "store_true", "help": "start its engine now"}))
    leaf(projects, "start", cmd_start, "Start a project's engine on its port.", project,
         (("--new-port",), {"action": "store_true", "help": "take another free port (when its own is used by another program)"}))
    leaf(projects, "stop", cmd_stop, "Stop a project's engine. Its data stays.", project)
    leaf(projects, "remove", cmd_remove, "Take a stopped project off the list. Its data folder is kept, untouched.", project)

    users = groups.add_parser("users", help="list, add, set, revoke (a user is an MCP client)").add_subparsers(metavar="action")
    level = (("--level",), {"choices": LEVELS, "help": "; ".join(f"{k}: {v}" for k, v in LEVEL_WORDS.items())})
    leaf(users, "list", cmd_users, "The users of a Brain.", project)
    leaf(users, "add", cmd_add_user, "Create a user. Its token is printed once, with the configuration block.", project,
         (("name",), {"help": "the user's name (the agent it is for)"}),
         (level[0], {**level[1], "default": "propose_items"}),
         (("--trusted",), {"action": "store_true", "help": "its proposals are filed without waiting for approval"}))
    leaf(users, "set", cmd_set_user, "Change a user's level or whether it is trusted.", project,
         (("user",), {"help": "the user's name or id"}), level,
         (("--trusted",), {"action": "store_true", "default": None, "help": "file its proposals without approval"}),
         (("--untrusted",), {"dest": "trusted", "action": "store_false", "help": "its proposals wait for approval"}))
    leaf(users, "revoke", cmd_revoke, "Revoke a user: its token is refused at once. This cannot be undone.", project,
         (("user",), {"help": "the user's name or id"}))

    issuers = groups.add_parser("issuers", help="list, add, revoke (an issuer can only make users, and revoke its own)"
                                ).add_subparsers(metavar="action")
    leaf(issuers, "list", cmd_issuers, "The issuers of a Brain: their bounds, the users each made and has live.", project)
    leaf(issuers, "add", cmd_add_issuer, "Create an issuer. Its token is printed once.", project,
         (("name",), {"help": "the issuer's name (the program it is for)"}),
         (("--level",), {"choices": LEVELS, "default": "propose_items",
                         "help": "the widest level of a user it may make (default: propose_items)"}),
         (("--trusted",), {"action": "store_true",
                           "help": "the proposals of the users it makes are filed without waiting for approval"}),
         (("--limit",), {"type": int, "default": ISSUER_LIMIT, "metavar": "N",
                         "help": f"how many of its users may be live at once (default {ISSUER_LIMIT}, at most {ISSUER_LIMIT_MAX})"}))
    leaf(issuers, "revoke", cmd_revoke_issuer,
         "Revoke an issuer: its token is refused at once, and the users it made with it. This cannot be undone.", project,
         (("issuer",), {"help": "the issuer's name or id"}),
         (("--keep-users",), {"action": "store_true", "help": "the users it made stay as they are"}))

    proposals = groups.add_parser("proposals", help="list, approve, reject").add_subparsers(metavar="action")
    leaf(proposals, "list", cmd_proposals, "What waits for approval in a Brain.", project,
         (("--all",), {"action": "store_true", "help": "also what was applied, rejected or failed"}))
    leaf(proposals, "approve", cmd_decide, "Approve a waiting proposal: the item is created and the archivist files it.",
         project, (("id",), {"help": "the proposal's id"})).set_defaults(choice="approve")
    leaf(proposals, "reject", cmd_decide, "Reject a waiting proposal: nothing is created.",
         project, (("id",), {"help": "the proposal's id"})).set_defaults(choice="reject")

    key = groups.add_parser("key", help="status, set, test, remove, model (the model key of one Brain)").add_subparsers(metavar="action")
    leaf(key, "status", cmd_key_status, "Whether a Brain's archivist can file, and where its model comes from. Never the key.", project)
    leaf(key, "set", cmd_key_set, "Give a Brain its model key: typed at a prompt that does not show it, or read from "
         "standard input. The provider checks it before it is kept; it is never an argument and never printed.", project)
    leaf(key, "test", cmd_key_test, "Ask the provider whether the key this Brain uses is accepted.", project)
    leaf(key, "remove", cmd_key_remove, "Remove the key saved in a Brain. What agents propose then waits in the Inbox.", project)
    leaf(key, "model", cmd_key_model, "Show or change the model the archivist files with.", project,
         (("name",), {"nargs": "?", "default": "", "help": "the model's name (without it: the current one and the choices)"}))

    leaf(groups, "places", cmd_places, "The places of a Brain by kind, with their number of items.", project)

    items = groups.add_parser("items", help="list, show, search (read only)").add_subparsers(metavar="action")
    leaf(items, "list", cmd_items, "The items of one place, a page at a time, newest first.", project,
         (("--place",), {"default": "inbox", "help": "the place's name or id (default: the Inbox)"}),
         (("--page",), {"type": int, "default": 1, "help": "the page (25 items each)"}))
    leaf(items, "show", cmd_item, "One item in full: text, place, themes, links, origin, who proposed it.", project,
         (("id",), {"help": "the item's id"}))
    leaf(items, "search", cmd_search, "Items found for some words (by meaning too when the Brain has a model).", project,
         (("words",), {"nargs": "+", "help": "the words to look for"}))

    leaf(groups, "ask", cmd_ask, "One question to the archivist: it answers from what the Brain holds, with the "
         "model chosen for filing, and lists the items it rests on. Reads only.", project,
         (("question",), {"nargs": "+", "help": "the question (quote it, or give it as words)"}))
    leaf(groups, "chat", cmd_chat, "A conversation with the archivist in this terminal: questions on standard input, "
         "one per line; follow-ups keep the thread. /open N shows a source, /new starts again, /quit or Ctrl+D ends. "
         "Reads only; the thread is not kept.", project)

    capture = groups.add_parser("capture", help="note, file, folder, url (give a Brain something to keep)").add_subparsers(metavar="what")
    leaf(capture, "note", cmd_capture_note, "A note: its text from standard input, or from --text. The archivist files it.",
         project, (("--title",), {"default": "", "help": "its title (without it: the first line of the text)"}),
         (("--text",), {"default": None, "help": "the text (without it: read from standard input)"}))
    leaf(capture, "file", cmd_capture_file, "A file of this computer, by its path: the engine reads it, keeps a copy "
         "as the original, and the archivist files the item.", project, (("path",), {"help": "the file's path"}))
    leaf(capture, "folder", cmd_capture_folder, "Every file of a folder the engine can read, one after the other. "
         "Counts first and asks before it takes anything.", project, (("path",), {"help": "the folder's path"}),
         (("--dry-run",), {"action": "store_true", "help": "count what would be taken and what would not; take nothing"}),
         (("--yes",), {"action": "store_true", "help": "do not ask (needed when there is no terminal to ask in)"}))
    leaf(capture, "url", cmd_capture_url, "A web address: the engine fetches the page (the one call that leaves this "
         "computer) and the archivist files it. Local and private addresses are refused.", project,
         (("address",), {"help": "the address, starting with http:// or https://"}))

    leaf(groups, "costs", cmd_costs, "What a Brain's model calls cost, as an estimate (never an invoice): the total of "
         "a range of days, by kind of use, by model, per day, the average per item filed, the month under way and "
         "its ceiling. `archivist costs ceiling PROJECT AMOUNT|none` sets or removes the monthly ceiling, which "
         "warns at 80 and 100 percent and blocks nothing.",
         (("project",), {"help": "the project's name or slug; or the word ceiling, followed by the project"}),
         (("more",), {"nargs": "*", "metavar": "AMOUNT", "help": "after `ceiling PROJECT`: dollars for one month "
                      "(for example 5), or none to remove it; nothing to show the one that is set"}),
         (("--days",), {"type": int, "default": 30, "metavar": "N", "help": "the range: the last N days, today "
                        "included, in UTC days (default 30; the panel shows 1, 7 and 30)"}))

    leaf(groups, "data", cmd_data, "Where a Brain's data is: folder, database, size, counts, schema version.", project)

    backups = groups.add_parser("backups", help="list, create, verify, restore").add_subparsers(metavar="action")
    leaf(backups, "list", cmd_backups, "The backups of a Brain, newest first.", project,
         (("--verify",), {"action": "store_true", "help": "reopen and check each one now"}))
    leaf(backups, "create", cmd_backup_create, "Make a backup now and check that it reads back.", project)
    leaf(backups, "verify", cmd_backup_verify, "Reopen one backup and check it in full.", project,
         (("id",), {"help": "the backup's id, or latest"}))
    leaf(backups, "restore", cmd_backup_restore, "Replace what a Brain holds by what a backup held. Asks first; a "
         "safety copy of the present content is made before anything is replaced.", project,
         (("id",), {"help": "the backup's id, or latest"}),
         (("--yes",), {"action": "store_true", "help": "do not ask (needed when there is no terminal to ask in)"}))
    return parser


# ---------------------------------------------------------------------- output
def emit(args: argparse.Namespace, data: Any, text: str) -> int:
    print(json.dumps(data, indent=2, ensure_ascii=False) if args.json else text)
    return 0


def table(headers: list[str], rows: list[list[Any]]) -> str:
    cells = [headers] + [["-" if c is None else str(c) for c in r] for r in rows]
    widths = [max(len(r[i]) for r in cells) for i in range(len(headers))]
    return "\n".join("  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip() for r in cells)


def summary_line(s: dict[str, Any]) -> str:
    if not s["brains"]:
        return "No project yet: archivist projects create <name>"
    parts = [f"{s['brains']} Brain{'s' if s['brains'] != 1 else ''}, {s['up']} up"
             + (f" on port{'s' if len(s['ports']) != 1 else ''} {', '.join(map(str, s['ports']))}" if s["ports"] else "")]
    if s["failed"]:
        parts.append(f"{s['failed']} failed")
    if s["busy"]:
        parts.append(f"busy: {', '.join(s['busy'])}")
    parts.append("the archivist can file" if s["archivist_can_file"] else "no model: proposed items wait in the Inbox")
    n = s["proposals_waiting"]
    parts.append(f"{n} proposal{'s' if n != 1 else ''} wait{'s' if n == 1 else ''} for you" if n else "nothing waits for you")
    return " · ".join(parts)



# ---------------------------------------------------------------------- commands
def cmd_status(m: Manager, args: argparse.Namespace) -> int:
    st = m.status()
    lines = [f"Archivist {st['version']} · home {st['home']} · local only ({LOOPBACK})",
             f"Model: {st['model']['words']}", summary_line(st["summary"])]
    if month_words(st["summary"]):
        lines.append(month_words(st["summary"]) + " (an estimate, not an invoice: archivist costs <project>)")
    if st["projects"]:
        lines += ["", table(["NAME", "SLUG", "STATE", "ADDRESS", "ITEMS", "INBOX", "WAITING", "MEMORY", "PID"],
                            [[r["name"], r["slug"], r["state"], f"{r['address']}:{r['port']}", r["items"], r["inbox"],
                              r["proposals_waiting"], human_bytes(r["memory_bytes"]) if r["memory_bytes"] else None,
                              r["pid"]] for r in st["projects"]])]
        for r in st["projects"]:
            for label, said in (("failed", r["reason"]), ("note", r["note"])):
                if said:
                    lines.append(f"{r['slug']}: {label}: {said}")
    if st["adoptable"]:
        lines += ["", f"An existing Brain was found in {st['adoptable']}: archivist projects adopt [name] takes it as "
                      "a project, where it is."]
    return emit(args, st, "\n".join(lines))


def cmd_create(m: Manager, args: argparse.Namespace) -> int:
    p = m.create(args.name, start=not args.no_start)
    row = m.row(p)
    return emit(args, row, f"Created {p.name} ({p.slug}): {row['state']} on {p.url}\n"
                           f"Its Brain is in {p.folder}\nMCP address for agents: {p.mcp_url}")


def cmd_adopt(m: Manager, args: argparse.Namespace) -> int:
    p = m.adopt(args.name, start=args.start)
    row = m.row(p)
    return emit(args, row, f"Adopted the Brain in {p.folder} as {p.name} ({p.slug}), where it is: nothing was moved or "
                           f"copied.\nState: {row['state']} (port {p.port})"
                           + ("" if args.start else f"\nStart it with: archivist projects start {p.slug}"))


def cmd_start(m: Manager, args: argparse.Namespace) -> int:
    m.start(args.project, new_port=args.new_port)
    p = m.project(args.project)
    row = m.row(p)
    return emit(args, row, f"{p.name}: {row['state']} on {p.url} (pid {row['pid']})")


def cmd_stop(m: Manager, args: argparse.Namespace) -> int:
    p = m.project(args.project)
    out = {"slug": p.slug, **m.stop(args.project)}
    if not out["stopped"]:
        text = f"{p.name} was not running."
    else:
        text = f"{p.name}: stopped (pid {out['pid']}{', forced after no answer' if out['forced'] else ''}). Port {p.port} is free; its data stays in {p.folder}"
    return emit(args, out, text)


def cmd_remove(m: Manager, args: argparse.Namespace) -> int:
    out = m.remove(args.project)
    return emit(args, out, f"Removed {out['removed']} from the list. Its data was not deleted: it is still in "
                           f"{out['data_kept_in']}")


def cmd_users(m: Manager, args: argparse.Namespace) -> int:
    users = m.users(args.project)
    text = table(["NAME", "ID", "LEVEL", "TRUSTED", "CALLS", "LAST SEEN"],
                 [[u["name"], u["id"], u["level"], "yes" if u["trusted"] else "no", u["calls"],
                   (u["last_seen"] or "never")[:19]] for u in users]) if users else "No user yet: archivist users add <project> <name>"
    return emit(args, users, text)


def cmd_add_user(m: Manager, args: argparse.Namespace) -> int:
    u = m.add_user(args.project, args.name, args.level, args.trusted)
    how = "filed without waiting for approval" if u["trusted"] else "wait for your approval"
    return emit(args, u, f"User {u['name']} ({u['id']}) created: {LEVEL_WORDS[u['level']]}; its proposals {how}.\n\n"
                         f"Its token, shown once (this command keeps it nowhere):\n\n  {u['token']}\n\n"
                         f"For Claude Code, in a shell:\n\n  {u['commands']['claude']}\n\n"
                         f"For Codex, in a shell:\n\n  " + u['commands']['codex'].replace("\n", "\n  ") + "\n\n"
                         f"For another MCP client, its configuration block (a file that holds it is a secret, and a "
                         f"shell keeps the lines typed in it):\n\n{u['configuration']}")


def cmd_set_user(m: Manager, args: argparse.Namespace) -> int:
    if args.level is None and args.trusted is None:
        raise ManagerError("nothing to change: give --level, --trusted or --untrusted")
    u = m.set_user(args.project, args.user, args.level, args.trusted)
    return emit(args, u, f"{u['name']}: level {u['level']}, {'trusted' if u['trusted'] else 'not trusted'}")


def cmd_revoke(m: Manager, args: argparse.Namespace) -> int:
    out = m.revoke_user(args.project, args.user)
    return emit(args, out, f"Revoked {out['name']} ({out['revoked']}): its token is refused from now on.")


def cmd_issuers(m: Manager, args: argparse.Namespace) -> int:
    rows = m.issuers(args.project)
    text = table(["NAME", "ID", "UP TO", "TRUSTED", "LIVE", "LIMIT", "MADE", "REFUSED", "LAST USED"],
                 [[i["name"], i["id"], i["level"], "yes" if i["trusted"] else "no", i["live"], i["limit"], i["made"],
                   i["refused"], (i["last_used"] or "never")[:19]] for i in rows]) if rows else (
        "No issuer yet: archivist issuers add <project> <name>")
    return emit(args, rows, text)


def cmd_add_issuer(m: Manager, args: argparse.Namespace) -> int:
    i = m.add_issuer(args.project, args.name, args.level, args.trusted, args.limit)
    how = "filed without waiting for approval" if i["trusted"] else "wait for your approval"
    return emit(args, i, f"Issuer {i['name']} ({i['id']}) created. With its token a program can make users of this "
                         f"Brain up to the level {i['level']} ({LEVEL_WORDS[i['level']]}), at most {i['limit']} live at "
                         f"once, and revoke the users it made. Their proposals {how}. It can do nothing else: it reads "
                         f"no item and lists no user.\n\n"
                         f"Its token, shown once (this command keeps it nowhere):\n\n  {i['token']}\n\n"
                         f"The program sends it as a bearer token to this engine:\n\n"
                         f"  POST   {i['url']}/mcp/clients        {{\"name\": \"...\", \"level\": \"{i['level']}\"}}\n"
                         f"  DELETE {i['url']}/mcp/clients/<id>")


def cmd_revoke_issuer(m: Manager, args: argparse.Namespace) -> int:
    out = m.revoke_issuer(args.project, args.issuer, args.keep_users)
    users = (f"the users it made stay as they are ({len(out['users_kept'])} live)" if args.keep_users
             else f"the users it made are revoked with it ({len(out['users_revoked'])} were live)")
    return emit(args, out, f"Revoked {out['name']} ({out['revoked']}): its token is refused from now on; {users}.")


def cmd_proposals(m: Manager, args: argparse.Namespace) -> int:
    rows = m.proposals(args.project, "all" if args.all else "pending")
    if not rows:
        return emit(args, rows, "Nothing waits." if not args.all else "No proposal yet.")
    blocks = []
    for p in rows:
        block = f"{p['id']}  {p['status']}  from {p['who']}  {(p['created_at'] or '')[:19]}\n  what: {p['what']}"
        if p["why"]:
            block += f"\n  why:  {p['why']}"
        if p["receipt"]:
            block += f"\n  receipt: {p['receipt']}"
        blocks.append(block)
    return emit(args, rows, "\n".join(blocks))


def cmd_decide(m: Manager, args: argparse.Namespace) -> int:
    out = m.decide(args.project, args.id, args.choice)
    return emit(args, out, f"{out['proposal']}: {out['status']}\nreceipt: {out['receipt']}"
                           + (f"\nitem: {out['item']}" if out.get("item") else ""))


# ---------------------------------------------------------------------- the model key
def read_key(name: str) -> str:
    """The key, from a prompt that does not show it (a terminal) or from the first line of standard input (a pipe,
    a file). It goes to the manager and nowhere else: not to the output, not to a variable of the environment."""
    if sys.stdin.isatty():
        import getpass

        return getpass.getpass(f"Model key for {name} (not shown as you type): ").strip()
    return sys.stdin.readline().strip()


def key_lines(st: dict[str, Any]) -> list[str]:
    lines = ["The archivist can file." if st["can_file"] else "The archivist cannot file: no model.",
             f"Model from: {st['words']}"]
    if st["stored_in"]:
        lines.append(f"Kept in: {st['stored_in']} ({KEY_KEPT_NOTE})")
    lines.append(f"Files with: {'the stand-in (no model is called)' if st['stand_in'] else st['model']}")
    return lines


def cmd_key_status(m: Manager, args: argparse.Namespace) -> int:
    st = m.key_status(args.project)
    return emit(args, st, "\n".join(key_lines(st) + ([] if st["can_file"] else [f"Give it one: archivist key set {args.project}"])))


def cmd_key_set(m: Manager, args: argparse.Namespace) -> int:
    p = m.project(args.project)
    m.key_status(p.slug)  # a Brain that is stopped is said before anything is typed
    key = read_key(p.name)
    if not key:
        raise ManagerError("no key was given: nothing was saved")
    st = m.set_key(p.slug, key)
    del key
    first = ("The provider accepted the key; it is saved in this Brain." if st["tested"] else
             f"The key is saved in this Brain, but the provider could not confirm it: {st['check']}")
    return emit(args, st, "\n".join([first, "It will not be shown again, by this command or by the panel."] + key_lines(st)))


def cmd_key_test(m: Manager, args: argparse.Namespace) -> int:
    out = m.test_key(args.project)
    emit(args, out, ("The provider accepts the key. " if out["ok"] else "The provider does not accept the key: ") + out["message"])
    return 0 if out["ok"] else 1


def cmd_key_remove(m: Manager, args: argparse.Namespace) -> int:
    st = m.remove_key(args.project)
    return emit(args, st, "\n".join(["The key saved in this Brain is removed."] + key_lines(st)))


def cmd_key_model(m: Manager, args: argparse.Namespace) -> int:
    if not args.name:
        st = m.key_status(args.project)
        return emit(args, {"model": st["model"], "choices": st["choices"]},
                    f"Files with: {st['model']}\nModels the engine has a price for: {', '.join(st['choices'])}")
    st = m.set_model(args.project, args.name)
    return emit(args, st, f"The archivist now files with {st['model']}." + (
        "" if st["priced"] else " The engine has no price for it: its calls will not count in the cost estimate."))


# ---------------------------------------------------------------------- the library
def cmd_places(m: Manager, args: argparse.Namespace) -> int:
    out = m.places(args.project)
    rows = [["Inbox", out["inbox"]["name"], out["inbox"]["items"], "", out["inbox"]["id"]]] if out["inbox"] else []
    for g in out["groups"]:
        rows += [[g["label"], p["name"], p["items"], p["area"], p["id"]] for p in g["places"]]
    text = table(["KIND", "PLACE", "ITEMS", "AREA", "ID"], rows)
    if not out["places"]:
        text += "\nNo place yet: the archivist makes them as it files what agents propose."
    return emit(args, out, text)


def cmd_items(m: Manager, args: argparse.Namespace) -> int:
    out = m.items(args.project, args.place, args.page)
    head = f"{out['place']['name']}: {out['total']} item{'s' if out['total'] != 1 else ''}, page {out['page']} of {out['pages']}"
    if not out["items"]:
        return emit(args, out, head + ("\nNothing here." if out["total"] == 0 else "\nNo such page."))
    inbox = out["place"]["kind"] == "inbox"
    text = table(["ID", "TITLE", "TYPE", "CHANGED"] + (["THE ARCHIVIST ASKS"] if inbox else []),
                 [[i["id"], i["title"][:60], i["type"], i["updated"]] + ([i.get("question") or ""] if inbox else [])
                  for i in out["items"]])
    return emit(args, out, f"{head}\n{text}")


def cmd_item(m: Manager, args: argparse.Namespace) -> int:
    i = m.item(args.project, args.id)
    lines = [i["title"], f"Place: {i['place'] or '-'}{'' if i['filed'] else ' (not filed by the archivist)'} · type: {i['type']}",
             f"Themes: {', '.join(i['themes'] or i['tags']) or '-'}",
             f"Origin: {i['origin'] or '-'}" + (f" ({i['origin_address']})" if i["origin_address"] else ""),
             ("Captured by: the owner" if not i["proposed_by"] and any(
                 e.get("author") == "owner" and e.get("what") == "created" for e in i["history"])
              else f"Proposed by: {i['proposed_by'] or 'nobody (not through a proposal)'}"),
             f"Created: {(i['created_at'] or '')[:19]} · changed: {(i['updated_at'] or '')[:19]}"]
    if i.get("original"):
        lines.append(f"Original kept: {i['original']}")
    if i["question"]:
        lines.append(f"The archivist asks: {i['question']}")
    if i["receipt"]:
        lines.append(f"Receipt: {i['receipt']}")
    for label, rows in (("Links to", i["links_out"]), ("Linked from", i["links_in"]), ("Related", i["related"])):
        if rows:
            lines.append(f"{label}: " + "; ".join(f"{r['title']} ({r['id']})" for r in rows))
    return emit(args, i, "\n".join(lines) + "\n\n" + i["text"])


def cmd_search(m: Manager, args: argparse.Namespace) -> int:
    out = m.search(args.project, " ".join(args.words))
    n = len(out["results"])
    head = f"{n} item{'s' if n != 1 else ''} for « {out['query']} » ({out['note']})"
    if not n:
        return emit(args, out, head)
    return emit(args, out, head + "\n" + table(["ID", "TITLE", "PLACE", "FOUND BY", "WHERE"],
                                               [[r["id"], r["title"][:50], r["place"], r["match"], r["snippet"][:70]]
                                                for r in out["results"]]))


# ---------------------------------------------------------------------- the conversation
MATCH_WORDS = {"meaning": "by meaning", "words": "by its words", "document": "in its document", "thread": "from before"}
CHAT_HELP = ("Ask a question and press Enter. /open N shows source N of the last answer, /new starts a new thread, "
             "/help shows this, /quit or Ctrl+D ends.")


def wrap(text: str, indent: str = "") -> str:
    import textwrap

    width = max(40, min(shutil.get_terminal_size((100, 24)).columns, 100) - 1)
    return "\n".join(textwrap.fill(p, width, initial_indent=indent, subsequent_indent=indent) if p.strip() else ""
                     for p in str(text).splitlines())


def answer_lines(a: dict[str, Any], lead: str = "") -> list[str]:
    """An answer as the terminal shows it: the answer (or why there is none), its sources numbered with how each
    was found (* when the answer cites it), and one line on the model and the estimate. `lead` starts the first
    line (« archivist › » in a conversation) and is wrapped with it."""
    lines = [wrap(lead + a["answer"])] if a["answered"] else []
    if a["notice"]:
        lines.append(wrap(("" if lines else lead) + a["notice"]))
    if a["sources"]:
        lines += ["", "Sources" + (" (* cited in the answer)" if any(s["cited"] for s in a["sources"]) else "") + ":"]
        for s in a["sources"]:
            lines.append(f"{s['n']:>3}{'*' if s['cited'] else ' '} {s['title'][:60]} · {s['place'] or '-'} · "
                         f"{MATCH_WORDS.get(s['match'], s['match'])} · {s['id']}")
    elif a["answered"]:
        lines += ["", "No item of the Brain matched the question."]
    if a["answered"] and a["model"]:
        lines.append(f"{a['model']} · {a['calls']} model call{'s' if a['calls'] != 1 else ''} · "
                     f"estimate {money(a['estimated_cost_usd'])} · nothing was written to the Brain")
    return lines


def cmd_ask(m: Manager, args: argparse.Namespace) -> int:
    a = m.ask(args.project, " ".join(args.question))
    emit(args, a, "\n".join(answer_lines(a)))
    return 0 if a["answered"] else 1


def show_source(m: Manager, project: str, last: dict[str, Any] | None, which: str) -> str:
    if not last or not last["sources"]:
        return "No source to open: ask a question first."
    if not which.isdigit() or not 1 <= int(which) <= len(last["sources"]):
        return f"/open takes the number of a source, 1 to {len(last['sources'])}."
    i = m.item(project, last["sources"][int(which) - 1]["id"])
    return "\n".join([f"{i['title']}", f"Place: {i['place'] or '-'} · type: {i['type']} · id {i['id']}",
                      f"Themes: {', '.join(i['themes'] or i['tags']) or '-'}", "", wrap(i["text"] or "(no text)")])


def cmd_chat(m: Manager, args: argparse.Namespace) -> int:
    """Questions from standard input, one a line, until /quit or the end of the input. A terminal gets a prompt
    and a line that says the archivist is thinking; a pipe gets each question repeated, so the output reads as a
    conversation."""
    from archivist.manager.core import NOT_KEPT_NOTE

    project = m.project(args.project)
    tty = sys.stdin.isatty() and sys.stdout.isatty()
    thread: list[dict[str, Any]] = []
    last: dict[str, Any] | None = None
    if not args.json:
        print(f"A conversation with the archivist of {project.name}. {CHAT_HELP}\n{NOT_KEPT_NOTE}")
    while True:
        try:
            if tty:
                line = input("\nyou › ")
            else:
                line = sys.stdin.readline()
                if not line:
                    raise EOFError
                line = line.rstrip("\n")
                if not args.json and line.strip():
                    print(f"\nyou › {line}")
        except (EOFError, KeyboardInterrupt):
            if not args.json:
                print("\nThe conversation ends here; nothing of it was kept.")
            return 0
        text = line.strip()
        if not text:
            continue
        if text.startswith("/"):
            word, _, rest = text[1:].partition(" ")
            word = word.lower()
            if word in ("quit", "exit", "q"):
                if not args.json:
                    print("The conversation ends here; nothing of it was kept.")
                return 0
            if word == "new":
                thread, last = [], None
                said = "A new thread: the next question starts afresh."
            elif word == "open":
                try:
                    said = show_source(m, args.project, last, rest.strip())
                except (ManagerError, EngineError) as exc:
                    said = f"That source could not be opened: {exc}"
            else:
                said = CHAT_HELP
            print(json.dumps({"said": said}, ensure_ascii=False) if args.json else said)
            continue
        if tty:
            print("… the archivist is thinking", end="\r", flush=True)
        try:
            a = m.ask(args.project, text, thread)
        except (ManagerError, EngineError) as exc:
            said = "the Brain is busy and did not answer in time: ask again in a moment" \
                if isinstance(exc, EngineError) and exc.kind == "timeout" else str(exc)
            print((" " * 30 + "\r") if tty else "", end="")
            print(json.dumps({"error": said}, ensure_ascii=False) if args.json else f"No answer: {said}")
            continue
        if tty:
            print(" " * 30, end="\r")
        last = a
        if a["answered"]:
            thread = (thread + [a["turn"]])[-THREAD_KEPT:]
        print(json.dumps(a, ensure_ascii=False) if args.json else "\n" + "\n".join(answer_lines(a, "archivist › ")))


# ---------------------------------------------------------------------- capture
def capture_lines(r: dict[str, Any], project: str) -> list[str]:
    lines = [r["words"]]
    if r["receipt"] and not r["duplicate"]:
        lines.append(f"Receipt: {r['receipt']}")
    if r["original"]:
        lines.append(f"Original kept: {r['original']}")
    if r["journal"]:
        lines.append("Journal: " + "; ".join(
            f"{e['what']} by {'the archivist' if e['author'] == 'assistant' else e['author']}" for e in r["journal"]))
    lines.append(f"Item: {r['item']}   (archivist items show {project} {r['item']})")
    return lines


def emit_capture(args: argparse.Namespace, r: dict[str, Any]) -> int:
    emit(args, r, "\n".join(capture_lines(r, args.project)))
    return 1 if r["duplicate"] else 0


def cmd_capture_note(m: Manager, args: argparse.Namespace) -> int:
    text = args.text
    if text is None:
        m.key_status(args.project)  # a Brain that is stopped is said before anything is typed
        if sys.stdin.isatty():
            print("Type the note; end with Ctrl+D on an empty line.", file=sys.stderr)
        text = sys.stdin.read()
    return emit_capture(args, m.capture_note(args.project, text, args.title))


def cmd_capture_file(m: Manager, args: argparse.Namespace) -> int:
    return emit_capture(args, m.capture_file(args.project, args.path))


def cmd_capture_url(m: Manager, args: argparse.Namespace) -> int:
    return emit_capture(args, m.capture_url(args.project, args.address))


def refused_lines(folder: str, refused: list[dict[str, Any]], limit: int = 20) -> list[str]:
    import os

    lines = [f"  not taken: {os.path.relpath(x['path'], folder)}: {x['reason']}" for x in refused[:limit]]
    if len(refused) > limit:
        lines.append(f"  … and {len(refused) - limit} more not taken")
    return lines


def cmd_capture_folder(m: Manager, args: argparse.Namespace) -> int:
    import os
    import signal

    count = m.folder_count(args.project, args.path)
    lines = [count["words"] + ".", *refused_lines(count["folder"], count["refused"]), count["cost"][:1].upper() + count["cost"][1:] + "."]
    if args.dry_run:
        return emit(args, {**count, "dry_run": True}, "\n".join(lines + ["Nothing was taken (--dry-run)."]))
    if not count["files"]:
        raise ManagerError(count["words"])
    if not args.yes:
        if not sys.stdin.isatty():
            raise ManagerError(f"{count['words']}: give --yes to take them without a terminal to ask in (or --dry-run "
                               "to see the count)")
        print("\n".join(lines))
        if input(f"Take {count['files']} file{'s' if count['files'] != 1 else ''} into {args.project}? [y/N] ").strip().lower() not in ("y", "yes"):
            raise ManagerError("nothing was taken")
    asked_to_stop: list[bool] = []

    def on_interrupt(_signal, _frame) -> None:  # Ctrl+C: the file under way ends, nothing more is taken
        if asked_to_stop:
            raise KeyboardInterrupt
        asked_to_stop.append(True)
        print("Stopping after the file under way (Ctrl+C again to leave now)…", file=sys.stderr)

    def progress(step: dict[str, Any]) -> None:
        if not args.json:
            last = step["last"]
            said = last["words"] if "words" in last else f"not taken: {last['reason']}"
            print(f"[{step['done']}/{step['total']}] {os.path.relpath(step['path'], count['folder'])}: {said}", flush=True)

    before = signal.signal(signal.SIGINT, on_interrupt)
    try:
        out = m.capture_folder(args.project, args.path, on_progress=progress, should_stop=lambda: bool(asked_to_stop))
    finally:
        signal.signal(signal.SIGINT, before)
    emit(args, out, "\n".join([out["words"] + ".", *refused_lines(out["folder"], out["refused"])]))
    return 1 if out["refused"] or out["stopped"] or out["interrupted"] else 0


# ---------------------------------------------------------------------- the costs
def costs_lines(c: dict[str, Any]) -> list[str]:
    """The figures of the Costs tab as plain lines. The word « estimate » is on every line that holds an amount."""
    r, t, m = c["range"], c["total"], c["month"]
    span = f"today ({r['last']}, a UTC day)" if r["days"] == 1 else \
        f"the last {r['days']} days ({r['first']} to {r['last']}, UTC days)"
    lines = [f"Costs of {c['name']}: an estimate, not an invoice",
             f"Estimate for {span}: {money(t['estimated_cost_usd'])} · "
             f"{count(t['calls'])} model call{'s' if t['calls'] != 1 else ''} · {count(t['prompt_tokens'])} tokens read, "
             f"{count(t['completion_tokens'])} written"]
    if c["stand_in"] and not t["estimated_cost_usd"]:
        lines.append("This Brain files with the stand-in model: its calls are counted, and no price is applied to them.")
    per_item = (f"estimated average per item filed: {money(c['per_item_usd'])}" if c["items_filed"]
                else "no item filed in this range, so no average per item")
    lines.append(f"Items filed: {c['items_filed']} · {per_item}")
    lines.append(f"Calls with no price: {t['unpriced']}" + (
        " (their model is not in the price table: they add nothing to the estimate)" if t["unpriced"] else ""))
    lines.append(f"Month {m['month']}: {c['ceiling']['words']}.")
    whole = t["estimated_cost_usd"]
    if c["by_kind"]:
        lines += ["", table(["KIND", "CALLS", "TOKENS READ", "WRITTEN", "ESTIMATE", "SHARE", "NO PRICE"],
                            [[k["kind"], count(k["calls"]), count(k["prompt_tokens"]), count(k["completion_tokens"]),
                              money(k["estimated_cost_usd"]), share(k["estimated_cost_usd"], whole), k["unpriced"] or ""]
                             for k in c["by_kind"]]
                            + [["total", count(t["calls"]), count(t["prompt_tokens"]), count(t["completion_tokens"]),
                                money(whole), share(whole, whole), t["unpriced"] or ""]])]
        lines += ["", table(["MODEL", "CALLS", "TOKENS READ", "WRITTEN", "ESTIMATE", "SHARE", "PRICE"],
                            [[k["model"], count(k["calls"]), count(k["prompt_tokens"]), count(k["completion_tokens"]),
                              money(k["estimated_cost_usd"]), share(k["estimated_cost_usd"], whole),
                              "in the table" if k["priced"] else "none: not counted"] for k in c["by_model"]])]
    else:
        lines += ["", "No model call in this range."]
    values, measure = bar_values(c["by_day"])
    if any(values):
        bars = day_bars(c["by_day"])
        top = max(c["by_day"], key=lambda d: (d["estimated_cost_usd"], d["calls"]))
        tallest = (f"{money(top['estimated_cost_usd'])} estimated" if measure == "estimate"
                   else f"{count(top['calls'])} calls (no estimate above zero: the bars count the calls)")
        lines += ["", f"Per day, oldest first: {bars}", f"  one bar a day; the tallest is {top['day']}: {tallest}"]
        busy = [d for d in c["by_day"] if d["calls"]]
        lines.append(table(["DAY", "CALLS", "TOKENS READ", "WRITTEN", "ESTIMATE"],
                           [[d["day"], count(d["calls"]), count(d["prompt_tokens"]), count(d["completion_tokens"]),
                             money(d["estimated_cost_usd"])] for d in busy]))
        quiet = len(c["by_day"]) - len(busy)
        if quiet:
            lines.append(f"  {quiet} day{'s' if quiet != 1 else ''} with no call (each a zero, not shown in this table)")
    lines += ["", c["note"], c["models_note"],
              f"Prices read on {c['prices']['read']}, kept in {c['prices']['source']}. "
              f"Ceiling: archivist costs ceiling {c['brain']} AMOUNT|none"]
    return lines


def cmd_costs(m: Manager, args: argparse.Namespace) -> int:
    if args.project == "ceiling":
        if not 1 <= len(args.more) <= 2:
            raise ManagerError("archivist costs ceiling PROJECT [AMOUNT|none]: the project, then dollars for one month "
                               "(for example 5) or none")
        if len(args.more) == 1:
            c = m.costs(args.more[0], 1)
            return emit(args, {"brain": c["brain"], "name": c["name"], "ceiling": c["ceiling"], "month": c["month"]},
                        f"{c['name']}: {c['ceiling']['words']}. An estimate, not an invoice.")
        out = m.set_ceiling(args.more[0], args.more[1])
        said = "The monthly ceiling is removed" if out["ceiling"]["monthly_usd"] is None else \
            f"The monthly ceiling is {money(out['ceiling']['monthly_usd'])}"
        return emit(args, out, f"{out['name']}: {said}. {out['ceiling']['words'][:1].upper() + out['ceiling']['words'][1:]}.\n"
                               "A ceiling warns at 80 and 100 percent of the month's estimate; it blocks nothing.")
    if args.more:
        raise ManagerError("archivist costs PROJECT [--days N], or archivist costs ceiling PROJECT [AMOUNT|none]")
    c = m.costs(args.project, args.days)
    return emit(args, c, "\n".join(costs_lines(c)))


# ---------------------------------------------------------------------- the data
def backup_table(rows: list[dict[str, Any]]) -> str:
    return table(["ID", "MADE", "KIND", "NOTES", "SIZE", "CHECKED"],
                 [[b["id"], (b["created_at"] or "")[:19], b["kind"], b["notes"], human_bytes(b["bytes"]),
                   {True: "verified now", False: "DAMAGED: " + "; ".join(b["problems"][:2]), None: "when written"}[b["verified"]]]
                  for b in rows])


def cmd_data(m: Manager, args: argparse.Namespace) -> int:
    d = m.data(args.project)
    c = d["counts"]
    lines = [f"Data folder: {d['folder']}",
             f"Database: {d['database']['path']} ({human_bytes(d['database']['bytes'])}, schema version {d['schema_version']})",
             f"Holds: {c['items']} items ({c['inbox']} in the Inbox), {c['places']} places, {c['links']} links, "
             f"{c['originals']} original files ({human_bytes(d['originals_bytes'])})",
             f"Free on this disk: {human_bytes(d['disk_free_bytes'])}",
             f"Backups: {len(d['backups'])} in {d['backups_folder']}"
             + (" (the same disk as the data)" if d["backups_on_the_same_disk"] else "")
             + (f"; the last one {d['last_backup']}" if d["last_backup"] else "; none yet: archivist backups create " + args.project)]
    return emit(args, d, "\n".join(lines))


def cmd_backups(m: Manager, args: argparse.Namespace) -> int:
    out = m.backups(args.project, verify=args.verify)
    if not out["backups"]:
        return emit(args, out, f"No backup yet: archivist backups create {args.project}")
    return emit(args, out, f"Backups in {out['backups_folder']}\n" + backup_table(out["backups"]))


def cmd_backup_create(m: Manager, args: argparse.Namespace) -> int:
    b = m.create_backup(args.project)
    emit(args, b, f"Backup {b['id']} made in {b['seconds']} s: {b['notes']} notes (the guide and archived items "
                  f"included), {human_bytes(b['bytes'])}\n{b['path']}\n"
                  + ("Checked again in full: it reads back." if b["verified"] else "It does NOT read back: " + "; ".join(b["problems"][:3])))
    return 0 if b["verified"] else 1


def cmd_backup_verify(m: Manager, args: argparse.Namespace) -> int:
    b = m.verify_backup(args.project, args.id)
    emit(args, b, f"{b['id']}: " + ("verified, it reads back in full." if b["verified"] else "DAMAGED: " + "; ".join(b["problems"][:5])))
    return 0 if b["verified"] else 1


def cmd_backup_restore(m: Manager, args: argparse.Namespace) -> int:
    asked = m.restore_question(args.project, args.id)
    if not args.yes:
        if not sys.stdin.isatty():
            raise ManagerError("a restore replaces what the Brain holds: give --yes to do it without a terminal to ask in. "
                               + asked["question"])
        if input(asked["question"] + " [y/N] ").strip().lower() not in ("y", "yes"):
            raise ManagerError("nothing was restored")
    out = m.restore_backup(args.project, asked["backup"]["id"])
    return emit(args, out, f"Restored the backup of {out['created_at']}: the Brain holds {out['items_now']} items again.\n"
                           f"What it held just before is kept as the backup {out['safety_copy']}.")


if __name__ == "__main__":
    sys.exit(main())
