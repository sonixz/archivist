# An assistant that is not on this computer

**Not supported today, and nothing here was tried.** The engine answers local callers only, with bearer tokens
only ([mcp.md](mcp.md), [SECURITY.md](../SECURITY.md)). This page keeps what one provider's documents say, so that
a decision can be taken before anything is designed. Read on 2026-12-22.

## What ChatGPT accepts for a custom MCP server

From [Add custom MCP server](https://developers.openai.com/api/docs/guides/developer-mode) and
[Authentication](https://developers.openai.com/plugins/build/auth):

- Three choices: OAuth, no authentication, or a mix of the two. A fixed bearer token is not among them, and it
  cannot present a custom API key. So a token of this engine cannot be typed there.
- OAuth asks for a real authorization server: its metadata and the server's published at well-known addresses, PKCE
  with S256, a client registered in one of three ways, and a token checked for its audience and scopes at each call.
- The transports are SSE and streaming HTTP. The connection is a server's address or a « Secure MCP Tunnel ».

## What that tunnel is

From [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels):

- A program, `tunnel-client`, runs next to the private MCP server and only connects outward (HTTPS to the
  provider). It holds a key of the provider and a tunnel id, and passes each request on.
- It can call a server's address or **start a command that speaks MCP on standard input and output**.
- Limits: 600 requests a minute, 10 MiB a message, 120 seconds a request.
- Not said there: whether it can add a header to what it passes on, and which plans may use it.

## The ways that follow

| | What it asks of this engine | What it means |
|---|---|---|
| The tunnel starts the stdio relay (`python -m archivist.mcp.relay --client <id>`), with « no authentication » on the provider's side | likely nothing: the relay reads the client's token from the Brain's folder and calls 127.0.0.1 | the assistant is a user of its own, with its level, told apart in the journal of calls and revoked like any other. Whoever may use that tunnel in the provider's workspace has that user's rights: the provider's permissions are the only lock |
| OAuth in the engine | an authorization server, or one of a third party, and tokens with a scope and an end | each person signs in; a loop of its own, after the hardening |
| The engine behind a proxy or a public address | everything in the hardening list | today it would make every caller look local: refused |

What the assistant reads leaves this computer for the provider, in every case.

The first way is a hypothesis: the relay is tested with the MCP SDK, never with `tunnel-client`. It is the
smallest one to try, with a user of level `read`, once the owner says so.
