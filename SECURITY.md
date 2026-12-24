# Security

## Local only

Archivist is made to run on your own machine, for you. **Do not expose the engine on a
network.** It was not hardened for that, and it refuses the simple ways of doing it: it binds a
loopback address only (any other address stops the start), and `POST /mcp` answers this
computer only.

Do not put it behind a reverse proxy or a tunnel either. A proxy on the same machine makes every
caller look local, and what follows then protects very little.

Publishing this source exposes no engine: a clone listens on 127.0.0.1 of the machine that
starts it. Making the engine safe on a network is work that is planned and not done
([BACKLOG.md](BACKLOG.md), « Isolation and hardening »).

## What is known to be weak

Kept as found, and listed so that nobody is surprised. The same list is in
[ARCHITECTURE.md](ARCHITECTURE.md), « Known weaknesses »; the table at the end of
[docs/extraction-inventory.md](docs/extraction-inventory.md) says what must be closed before any
exposure.

- **Plain HTTP.** No TLS, no limit on failed attempts, no limit on the size of a request.
- **One owner token carries full rights**, including routes that read and write paths of the
  machine (import, backup settings, packs) and routes that destroy (restore, start fresh, behind
  a fixed word in the request).
- **Client tokens** are unsalted SHA-256 hashes without expiry; a copy in clear sits in the data
  folder for the relay, readable by the user only.
- **A trusted client needs no approval:** its proposals are filed at once. Trust is a flag the
  owner sets per client.
- **An issuer's token** is a bearer token like the others, an unsalted SHA-256 hash without
  expiry: whoever reads it can make clients up to its level and its limit until the owner revokes
  it. It reads nothing by itself, but a client it makes reads the Brain. A trusted issuer makes
  trusted clients.
- **`GET /health` answers without a token** and writes the service status to the database; the
  panel calls it every two seconds for each running Brain.
- **The owner token of an engine started by the manager is in that process's environment**,
  which the same user can read in `/proc`.
- **Brains are not isolated from each other.** Every engine runs as the same user and can read
  every folder of the home.
- **A trusted client's proposal is filed inside its request:** the model call runs on the
  server's event loop, with a write transaction open, and the engine answers nobody meanwhile.
- **The fetch of a web address** refuses a local or private host, but checks the first host
  only: a redirect is followed unchecked.
- **Paths are not confined.** A path given to the intake routes, or to a capture, is read with
  the user's rights, wherever it is.
- **The model key is a plain file** in the Brain's folder, readable by your user only; it is not encrypted.
  Until Loop 010 a key with an accent or a line break, refused by the engine, could be written in the engine's
  own log (`manager/logs/`): if you once pasted one so, look there and replace that key.
- **The journal of calls is a record, not a proof.** Each call of a client leaves a row in the Brain's
  database (who, which tool, when, how it ended), kept 90 days by default. Whoever can write that
  file, or holds the owner token, can change or shorten it; a restore brings back an older one; a
  request with a token that was never issued leaves no row. The limit on proposals is in memory.
- **What a Brain holds is sent to the model provider** when the archivist files an item, with
  your key. A captured page or a proposed item is data from outside: the engine marks it as data
  for the agents that read it, which does not make a model immune to what it says.
- **The supply chain:** packages are pinned and hash-checked by `uv.lock`; the actions of the CI
  are not pinned by commit, and no secret scanner runs in CI. `tools/check_public.py` looks for
  key-shaped strings in the tracked files and nothing more.

Search by meaning compares every vector in plain Python: slow on a large Brain
([docs/scale.md](docs/scale.md)). That is a limit, not a hole, on a local machine.

## Reporting a fault

Please report it privately, with GitHub's private vulnerability reporting: on the repository,
the « Security » tab, then « Report a vulnerability ». There is no e-mail address for this.

Say what you did, what happened, and on which commit. A way to reproduce it on a throwaway
Brain helps most. Please do not send a real key, a real token or the content of a real Brain.

What is listed above is known: an issue or a pull request is the right place for it. A fault
that is not on the list, or one that works against an engine used as this page says (local, not
exposed), is what the private report is for.

## What to expect

This is a small project, maintained by one person. A report is read and answered when that is
possible; no delay is promised. A fault that is confirmed is fixed in the open, with a test, and
the report is credited if you wish.

## Versions

There are no releases yet. Only the `main` branch is maintained.
