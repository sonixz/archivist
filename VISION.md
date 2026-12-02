# Vision · Archivist

This page changes only when the owner says so. What the owner decided is marked *(owner)* with its
date; everything else is an assumption of the sessions that built the repository, and says so.

## Why it exists

Agents forget, and every tool keeps its own notes. Archivist is one place where what a person or a
team learns is kept, and where every agent reads the same thing. Agents do not write in it: they
propose, and an archivist files what they propose, by the same rule for every tool.

Its technology existed already, inside a desktop app, Second Brain GD. Archivist is that engine
with an identity and a repository of its own *(owner, 2026-11-30: a new repository for the engine,
named Archivist; extract the existing technology rather than rewrite it)*.

## For whom

- Someone who builds with coding agents and wants their knowledge to follow them from one agent
  to the next.
- A small team that wants what one of them learns to be known by every agent of the others
  *(assumption, from the owner's direction of 2026-11-18 on knowledge extended to a team)*.

## The promise

**What you learn is filed once, by one rule, and every agent you connect knows it.**

It makes four things mandatory:

- **One engine, one source of truth.** The desktop app and anything else built on it run this engine;
  there is no fork *(owner, 2026-11-30)*.
- **Open source, complete, self-hostable.** Clone it, start it, connect an agent, on your own
  machine and with your own model key. Nothing is held back to sell something else
  *(owner, 2026-11-30)*.
- **An interface of its own, in the terminal.** Whoever hosts the engine sees that it listens,
  what the archivist does and which clients are connected, without another product
  *(owner, 2026-11-30)*. It is a manager: projects, one Brain per project, the users of each
  Brain *(owner, 2026-11-30; first version built in Loop 003)*.
- **The archivist is the only door.** No agent writes directly; every change has an author and a
  receipt, and can be undone.

## What it will never be

- A fork that drifts from the engine the desktop app runs.
- A store that agents write into freely, or a pile of vectors with no one keeping order: the
  archivist designs and maintains the organisation of what is known *(owner, 2026-11-30)*.
- An engine exposed on a network before it was hardened for it *(owner, 2026-11-30: harden before
  any public exposure; no simple exposure of the local MCP)*.
- A repository that says more than what works today.
- The place where a commercial service is built or sold: no price, no account, no billing here
  *(owner, 2026-11-30)*.

## Principles that decide trade-offs

1. **Trust before speed.** A proposal that waits for approval is better than a wrong item filed
   fast.
2. **Extract, do not rewrite.** Behaviour and data stay; a Brain made yesterday opens today.
3. **Local first.** Everything works on one machine, in one folder, without an account.
4. **Say what was not checked.** Every loop lists what it did not run.

## How the vision changed

- 2026-11-30 · The terminal interface is a manager, local: one sees the environment, creates
  projects, each project has its Brain, each Brain its users; start simple *(owner)*.
- 2026-11-30 · Archivist, the engine, has its own interface, in the terminal, by default, in this
  repository. The desktop app keeps its own, and so does anything built outside this repository:
  several interfaces, one engine *(owner)*.
- 2026-11-30 · Two separate works: this open-source repository on one side; whatever is built
  around it on the other, outside this repository *(owner)*.
- 2026-11-30 · The engine leaves Second Brain GD for a repository of its own, open source and
  self-hostable; the desktop app becomes its client *(owner, recorded that day in the owner's
  Second Brain)*.
