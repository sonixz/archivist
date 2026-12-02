# A stop in the middle of a filing

**In short:** an engine stopped with SIGTERM while the archivist was filing lost nothing and applied nothing
twice, in every run made here. What the stop interrupts is left in the Inbox, and the next start files it without
being asked. One thing to know before a deployment: while a trusted client's proposal is being filed, the engine
answers nobody, `GET /health` included.

Tried on 2026-11-30 with the fake model, slowed down so that a filing can be interrupted
(`ARCHIVIST_FAKE_DELAY_MS`). No real model was used: a real filing takes 1.5 to 2.5 seconds per item (STATUS.md),
which is why the second run below uses 2,000 ms.

## The trial

```bash
uv run python tools/stop_during_filing.py
uv run python tools/stop_during_filing.py --delay-ms 2000 --after 3 --approved 4 --direct 4
```

The tool starts its own engine on a temporary folder and:

1. a client that waits for approval proposes items; the owner approves them all (`POST /mcp/proposals/all/approve`):
   the items exist at once, and the archivist files them one by one in a background thread;
2. at the same time a trusted (`direct`) client proposes items one after the other: each is filed inside its own
   request, before its receipt comes back;
3. after a delay the engine's process receives SIGTERM, in the middle of both;
4. the folder is opened once by an engine without any model (to read what the stop left, with nothing able to
   file), then the engine is started again with the fake model;
5. every proposal is read back: status, receipt, item, place, and how many times the journal says the item was
   created and filed.

`tests/python/test_stop_and_restart.py` runs the first command in the default test suite and checks the verdict.

## What was found

| | Run 1: 400 ms per answer, 8 approved, 4 direct, SIGTERM after 1.0 s | Run 2: 2,000 ms per answer, 4 approved, 4 direct, SIGTERM after 3.0 s |
|---|---|---|
| Process ended after SIGTERM | 0.47 s | 1.27 s |
| Restart until `/health` answers | 2.19 s | 2.13 s |
| Approved items filed when the engine stopped | 0 of 8 | 1 of 4 |
| Approved items left in the Inbox by the stop, filed by the restart | 8 | 3 |
| Direct proposals answered (before the signal, or in their request when it came) | 3, each applied and filed | 2, each applied and filed |
| Direct proposals with no answer (connection refused) | 1: no proposal, no item | 2: no proposal, no item |
| Lost | 0 | 0 |
| Applied twice | 0 | 0 |
| Stuck after the restart | 0 | 0 |
| `GET /health` while a direct proposal was being filed | 200 after 694 ms | 200 after 3,910 ms |

Every figure is printed by the tool; the times change a little from one run to the next.

### The state of each kind of proposal

- **Approved, already filed when the stop came:** applied, item in its place, one `create_note` and one `classify`
  in the journal. The restart does not touch it.
- **Approved, not yet filed (the background thread had not reached it, or was in the middle of its model call):**
  the proposal is `applied`, the item exists in the Inbox, its receipt says « added to the Inbox; the archivist is
  filing it ». The thread is a daemon thread: it dies with the process, and a filing cut in the middle is one
  uncommitted transaction, which SQLite discards. **Before this loop these items stayed there for good**: nothing
  filed them later (seen by reading the code of Loop 001, where the only caller of the background filing was the
  approval route; not observed in a run, because that code had no way to slow the fake down). **Now** the start
  of the engine takes them (`proposals.file_inbox`, at most 25 per start, in the order they were proposed), files
  each once and replaces the receipt. The event « Filing N item(s) left in the Inbox (start) » is recorded.
- **Direct, answered before the stop:** applied and filed; the client has its receipt.
- **Direct, in its request when SIGTERM came:** the request finishes first (the stop waits for it: see below), the
  client gets its receipt, the item is filed. Run 2 shows it: the process ended 1.27 s after the signal.
- **Direct, sent after the signal:** the connection is refused. Nothing was written: no proposal, no item. The
  client can send it again; it will not be a duplicate.
- **Pending (never approved):** not touched by a stop; still pending after the restart.

A proposal is never half applied: a proposal, its item and its journal entries are written in one transaction, and
the filing of an approved item is another one.

## What the trial also showed

1. **While a direct proposal is filed, the engine answers nobody.** `POST /mcp` is handled on the server's event
   loop and the model call is made there, synchronously: until the receipt is ready no other request is served,
   not even `GET /health` (3.9 s in run 2, with two proposals of 2 s in a row). With a real model that is 1.5 to
   2.5 s per proposal. On a platform that checks health with a short timeout, a client proposing in a row can make
   the engine look dead. Not changed in this loop: moving the work off the event loop would let two proposals
   write at once, and each holds its write transaction during its model call (next point), so the change needs a
   design of its own.
2. **A write transaction stays open during the model call.** A direct proposal inserts its row, creates the item,
   calls the model and only then commits. The background filing of approved items needs the same write lock: in
   run 1 it filed none of its 8 items in one second while three direct proposals went through, and in run 2 one of
   4 in three seconds. SQLite waits 5 seconds for a lock (`busy_timeout`), then gives up: with a slow model and a
   client proposing without a pause, a background filing can fail with « database is locked ». The item is then
   left in the Inbox (never lost) and is filed at the next start. Not seen failing here; the starvation was.
3. **A SIGTERM during a model call is not acted on until the call returns** (same cause as 1). With a model that
   takes long to answer, the stop takes as long, plus up to 3 seconds of grace for open connections.
4. **The limit of 60 proposals a minute lives in memory:** a restart clears it.

## Not tried

- A real model, a real network failure in the middle of a call.
- SIGKILL or a power cut. SQLite's write-ahead log is made for it, but it was not tried here.
- Several engines on the same folder: the guard against filing twice is inside one process.
- More than 25 items interrupted at once in this tool (the bound itself is covered by
  `tests/python/test_inbox_filing.py`: 27 waiting items, 25 filed by the first start, 2 by the next).
