# MCP: connecting an agent

Reference: how an agent connects to a Brain over the Model Context Protocol, the tools it gets,
the levels, and the relay for agents that can only start a command. The record of two real
agents connected is [agents-trial.md](agents-trial.md).

## What an agent needs

The Brain's address and **its own token**: one user, one token, one level per agent. Create the
user in the panel (a Brain's Access tab, `n`) or with `archivist users add <project> <name>`.
Both print the token once, inside this block, with the address already in it and the name
`archivist-<project>`:

```json
{
  "mcpServers": {
    "archivist-research": {
      "type": "http",
      "url": "http://127.0.0.1:8765/mcp",
      "headers": { "Authorization": "Bearer <token>" }
    }
  }
}
```

For Claude Code and for Codex the panel and the command also print one line to paste in a shell,
with the address and the token already in it:

```bash
claude mcp add --transport http archivist-<project> http://127.0.0.1:8765/mcp \
  --header "Authorization: Bearer <token>"

export ARCHIVIST_TOKEN=<token>
codex mcp add archivist-<project> --url http://127.0.0.1:8765/mcp \
  --bearer-token-env-var ARCHIVIST_TOKEN
```

Both were run as written with Claude Code 2.1 and Codex CLI: the server is added, and Claude Code
reaches the engine. A shell keeps what is typed in its history: the token is in the first line of
each. Codex reads the token from the variable each time it starts, so the variable must be set in
the shell that runs it.

If the agent's configuration is a JSON file of MCP servers that speak Streamable HTTP with
headers, this is the whole configuration. The key names (`mcpServers`, `type`, `headers`) and
the file the block goes in differ from one agent to another: check the agent's own
documentation. What the engine needs does not differ: `POST` to `http://127.0.0.1:<port>/mcp`,
the header `Authorization: Bearer <token>`, answers in JSON (no event stream; `GET /mcp` answers
405). A file that holds a token is a secret: keep it out of a repository.

The server announces itself under the name `second-brain`, the name it has in the desktop app.

`/mcp` answers this computer only: a caller whose address is not local gets 403. A wrong or
revoked token gets 401.

## Levels

| Level | The agent can |
|---|---|
| `read` | read: the twelve tools below |
| `propose_items` | read, and propose an item to add (`propose_item`) |
| `propose_changes` | read, propose an item, and propose a change to an existing one (`propose_change`) |

A tool above the client's level is not listed to it, and calling it is refused.

**Trusted clients.** By default a proposal waits for the owner, who approves or rejects it (in
the panel, `p`; or `archivist proposals list`, `approve`, `reject`). A user marked trusted
(`direct` in the engine's API) has its proposals filed at once, without waiting. The engine
answers nobody else while it files a trusted client's proposal: the panel shows the Brain as
« busy » meanwhile.

**Without a model key** nothing is lost: a proposed item is created, stays in the Inbox with a
line that says so, and is filed once a key is saved.

## Tools that read

| Tool | Arguments | What it returns |
|---|---|---|
| `overview` | none | the Brain at a glance: places with item counts, main themes, item types, the 10 most recent additions, how many wait in the Inbox |
| `search` | `query` (required), `limit` (1 to 25, 10 by default) | items found by words and by meaning: id, title, place, type, a short snippet |
| `get_item` | `id` (required), `offset` | one item: title, place, type, fields, tags, links in and out, and its text (about 4,000 characters; `offset` for the rest) |
| `list_places` | none | areas, projects and resources with their item counts |
| `list_items` | `place` (required: id or name), `page` | the items of one place, newest first, 25 per page |
| `neighbours` | `id` (required) | what one item is linked to: its links, the related ideas found by meaning, its place |
| `path` | `from`, `to` (both required) | how two items connect: the shortest chain of links, related ideas, themes and places |
| `recent` | `page` | the items added or changed most recently, 25 per page |
| `inbox` | `page` | items waiting in the Inbox to be filed, 25 per page |
| `item_types` | none | typed items (recipe, and types agents defined) with their fields and counts |
| `table` | `type` (required), `query`, `page` | the items of one type as rows with their fields, 25 per page |
| `my_proposals` | `status` (`pending`, `applied`, `rejected`, `failed`, or empty) | this client's recent proposals and their receipts |

Answers are short and paged. What comes from the Brain is marked as the user's data, never as
instructions for the agent.

## Tools that propose

| Tool | Level | Arguments | What happens |
|---|---|---|---|
| `propose_item` | `propose_items` and above | `title`, `content`, `reason` (required); `source` (a web address or a file), `suggested_place`, `type` and `fields` for a typed item | the archivist files it by the owner's rules (the suggested place is a hint) and answers with a receipt; duplicates are refused |
| `propose_change` | `propose_changes` | `action` (`move`, `link`, `unlink`, `set_fields`, `trash`), `item`, `reason` (required); `target` (move: a place; link or unlink: another item), `fields`, `type`, `version` (the item's `updated` from `get_item`) | the archivist checks it and answers with a receipt; a change to an item edited since `version` is refused; nothing is ever erased, and the owner can undo |

The agent never writes directly: these two tools are the only door.

## Agents that can only start a command: the stdio relay

An agent that cannot speak HTTP uses the relay, a small program that speaks MCP on standard
input and output and calls the Brain's engine on 127.0.0.1. It needs no token in its
configuration: the relay reads the port and the user's token from the Brain's data folder (the
engine keeps a copy of each user's token there, in `<data folder>/mcp/<id>.token`, readable by
you only, removed when the user is revoked). Give it the user's `id`
(`archivist users list <project>`) and, as `ARCHIVIST_HOME`, the data folder of the Brain (shown
by `archivist status --json` as `folder`). Use absolute paths:

```json
{
  "mcpServers": {
    "archivist": {
      "command": "/absolute/path/to/archivist/.venv/bin/python",
      "args": ["-m", "archivist.mcp.relay", "--client", "<the client's id>"],
      "env": { "ARCHIVIST_HOME": "/absolute/path/to/the/data/folder" }
    }
  }
}
```

## Checking an address and a token by hand

```bash
curl -s -X POST http://127.0.0.1:8765/mcp -H "Authorization: Bearer $MCP_TOKEN" -H "Content-Type: application/json" -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

or with the official MCP Python SDK, which goes through every step a client makes (initialize,
the list of tools, three reads and, when the level allows, a proposal, its receipt and a change
that sends the trial item to the trash):

```bash
export ARCHIVIST_MCP_TOKEN=<token>
uv run python tools/mcp_client_trial.py --url http://127.0.0.1:8765/mcp
ARCHIVIST_HOME=<data folder> uv run python tools/mcp_client_trial.py --relay <the client's id>
```

## What was tried

The official MCP Python SDK (`mcp` 2.3.0), over HTTP and through the relay, by
`tests/python/test_sdk_client.py`; and two coding agents over HTTP, Claude Code 2.1.331 and
Codex CLI 0.169.0, with their exact commands in [agents-trial.md](agents-trial.md). Other agents
were not tried. An agent that accepts only OAuth for a remote server cannot connect: the engine
has bearer tokens only.
