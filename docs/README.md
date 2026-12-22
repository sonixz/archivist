# Documents

What each file in this folder is. Three kinds: **guides** (how to do something), **reference**
(what exists, exactly) and **records** (what was done on a given day, kept as it happened).

Start with the [README](../README.md) at the root. The state of the project is in
[STATUS.md](../STATUS.md), its design in [ARCHITECTURE.md](../ARCHITECTURE.md).

## Guides

| Document | What it is |
|---|---|
| [capture.md](capture.md) | giving a Brain a note, a file, a folder or a web address yourself, and what the engine does with it |
| [mcp.md](mcp.md) | connecting an agent: the configuration block, the levels, the tools, the relay (also the reference of the MCP tools) |
| [going-public.md](going-public.md) | for the owner: the text for GitHub and the checklist of the day the repository is opened |
| [release-v0.1.0.md](release-v0.1.0.md) | for the owner: the notes of the first release, to paste on GitHub that day |

## Reference

| Document | What it is |
|---|---|
| [commands.md](commands.md) | every `archivist` command, with its options and exit codes |
| [panel.md](panel.md) | the control panel: screens, tabs, keys |
| [configuration.md](configuration.md) | environment variables, the home folder, its files and their permissions, the model |
| [model-key.md](model-key.md) | the model key: what it is used for, how to make one with the right permissions and models, how to give it to a Brain |
| [engine-api.md](engine-api.md) | one engine started by hand, the owner token, the HTTP routes by group, the journal of the agents' calls |
| [remote-assistant.md](remote-assistant.md) | not supported today: what one provider's documents ask of a remote MCP server, read before anything is designed |

## Records

These are kept as they were written. The long ones are transcripts of real runs: commands typed
in a terminal and what they answered. They are evidence, not guides; a later loop may have
changed what they show.

| Document | What it is |
|---|---|
| [extraction-inventory.md](extraction-inventory.md) | the frame of Loop 001: each file of the source engine with its verdict (kept, split, left out), and the list of what must be closed before any exposure on a network |
| [first-run-transcript.md](first-run-transcript.md) | Loop 001: a first run of one engine by hand, from a fresh clone, with curl (transcript) |
| [agents-trial.md](agents-trial.md) | Loop 002: two real coding agents, Claude Code and Codex, connected to a Brain, with their exact commands |
| [scale.md](scale.md) | Loop 002: measures on Brains of 1,000 to 10,000 synthetic items |
| [stop-and-restart.md](stop-and-restart.md) | Loop 002: what a stop in the middle of a filing does, and what a restart finds |
| [manager-first-run.md](manager-first-run.md) | Loop 003: a first run of the panel in a real terminal, key by key (transcript) |
| [manager-loop-004-run.md](manager-loop-004-run.md) | Loop 004: the model key, the Library and the Data tab in a real terminal (long transcript) |
| [manager-loop-005-run.md](manager-loop-005-run.md) | Loop 005: what each intake route of the engine does, then capture by commands and in the panel (long transcript) |
| [manager-loop-007-run.md](manager-loop-007-run.md) | Loop 007: every model call of the engine and what it records, then the costs by commands and in the panel, and a PDF, a DOCX and a picture captured (long transcript) |
| [manager-loop-008-run.md](manager-loop-008-run.md) | Loop 008: the conversation with the archivist, by `archivist ask`, `archivist chat` and in the panel, with a note that tries to give orders and a Brain with no model (long transcript) |

Elsewhere in the repository: `quality/results.md` is the record of the filing tried with a real
model on 26 cases; `loops/` holds the mission and the report of each loop
([loops/README.md](../loops/README.md)); the [devlog](../devlog/index.html) tells each loop with
pictures.
