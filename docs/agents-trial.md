# Coding agents as MCP clients: the trial

Two real coding agents were connected to a local Archivist on 2026-11-30, from a clone of this repository at
commit `497cd67`, with the real model filing the item. Each agent ran headless, with the configuration block of
the README and its own token. Tokens and keys are replaced by `<token>` and `<key>`; local paths are shortened.

What it shows:

- **Claude Code 2.1.331** (level `propose_items`, trusted): looked at the store, proposed a piece of knowledge
  and read its receipt. The archivist filed it into a place it made.
- **After a restart of the engine, a second Claude Code session** with another token (level `read`) found the
  item by search and read it, with the name of the client that proposed it. It could not propose: at its level
  the tool is not even listed, and it said so rather than try another way.
- **Codex CLI 0.169.0**, with the read token given through an environment variable, found the same item.
- **The journal** names `mcp:claude-code` as the author of the item. The archivist's own filing has no author
  in the journal.

How each was configured:

```bash
# Claude Code: a JSON file with the block of the README, then
claude -p "<the request>" --mcp-config mcp.json --strict-mcp-config --allowedTools mcp__archivist__overview mcp__archivist__search …

# Codex: the address and the name of the variable that holds the token
ARCH_TOKEN=<token> codex exec --skip-git-repo-check \
  -c 'mcp_servers.archivist.url="http://127.0.0.1:8765/mcp"' \
  -c 'mcp_servers.archivist.bearer_token_env_var="ARCH_TOKEN"' "<the request>"
```

Not tried: Cursor, any agent in a browser, an agent that accepts only OAuth (it cannot connect), and these two
agents in their interactive mode.

## The transcript

```text
engine started (pid …)
=== agent 1 (Claude Code, headless) proposes
Tools called, in order: `overview`, `propose_item`, `my_proposals`. (I also ran ToolSearch first to load their schemas.)

The receipt, word for word:

"A note on SIGTERM and cleanup under uvicorn, filed in Resources › Python services. New place created."

The proposal (`p6c568c0eae`) has status "applied". The store was empty when I looked, so the archivist created the new "Python services" place for the note.
=== restart
engine started (pid …)
=== agent 2 (Claude Code, headless, another token, read level) looks for it
**The item**
- **Title:** "SIGTERM under uvicorn can skip finally blocks"
- **Filed under:** the "Python services" place. It is a note with the tags `python` and `service-shutdown`. The id is `92ef19d319c944b8`.
- **What it says:** when a service runs under uvicorn and gets SIGTERM, Python's default handler can end the process before the `finally` block runs. So do the cleanup in a signal handler instead of relying on `finally`. The note says it was found on 2026-11-30 while extracting an engine. It was proposed by claude-code, and it has no links in or out.

**The new note**
I couldn't try it, so the server never answered. `propose_item` isn't among the tools I have. I searched the deferred tools twice, once with the query "propose_item" and once with `select:mcp__archivist__propose_item`. Both returned "No matching deferred tools found". The archivist tools I do have are all read-only: search, get_item, list_items, overview, inbox, my_proposals and similar.

I didn't try to write the note another way. The server says writes only go through the archivist's propose door. "Checked on a second machine" is not saved anywhere.

Possible causes are that this session's access level doesn't allow proposing, or that the server doesn't expose the tool here. Once `propose_item` is enabled, I can retry and report the receipt.
=== agent 3 (Codex, headless) reads with the second token
Reading additional input from stdin...
OpenAI Codex v0.169.0
--------
workdir: <work folder>
model: gpt-6.1-terra
provider: openai
approval: never
sandbox: read-only
reasoning effort: high
reasoning summaries: none
session id: <id>
--------
user
Use the MCP server named archivist: call its search tool for 'SIGTERM cleanup' and tell me the title and the place of the first item. If the server is not available, say exactly what error you got.
warning: Codex could not find bubblewrap on PATH. Install bubblewrap with your OS package manager. See the sandbox prerequisites: https://developers.openai.com/codex/concepts/sandboxing#prerequisites. Codex will use the bundled bubblewrap in the meantime.
codex
I’ll search the archivist server and check the first result’s title and place.
mcp: archivist/search started
mcp: archivist/search (completed)
codex
The first item is **“SIGTERM under uvicorn can skip finally blocks”**, in **Python services**.
tokens used
4,504
The first item is **“SIGTERM under uvicorn can skip finally blocks”**, in **Python services**.
=== the journal: who is the author of what
   create_note | mcp:claude-code | SIGTERM under uvicorn can skip finally blocks
   classify | None | SIGTERM under uvicorn can skip finally blocks
   client ('claude-code', 'propose_items', 3, 1)
   client ('second-agent', 'read', 3, 1)
   proposal ('c567ec23210', 'item', 'applied', 'A note on SIGTERM and cleanup under uvicorn, filed in Resources › Python services. New place created.')
stopped, configuration files removed
```
