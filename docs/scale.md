# A Brain of a real size: what the engine takes

**The answer first.** Brains of 1,000, 5,000 and 10,000 synthetic items were tried on 2026-11-30, with the fake
model. At 10,000 items the engine starts in 2.5 seconds, holds 76 MB of resident memory at rest and 87 MB at the
peak, answers a search in 64 to 82 ms (median) and a proposal in 328 ms (median, without the time of a real model
call), in a database of 50 MB. At 1,000 items: 55 MB at rest, a search in 8 to 20 ms, a proposal in 44 ms.

**What these figures do not hold:** the vectors are the fake model's, 64 numbers each. A real embeddings model
gives 1,536: the same search then costs about 440 ms at 10,000 items instead of 27 ms for the vector part (measured
apart, below), and each search reads 61 MB of vectors. And computing the related ideas of a new Brain grows with
the square of its size: 14 minutes at 10,000 items. Both are the engine's own code, not the provider's speed.

Larger than 10,000 items was not tried.

## The table

| | 1,000 items | 5,000 items | 10,000 items |
|---|---:|---:|---:|
| Items in the database | 1,000 | 5,000 | 10,000 |
| Vectors | 1,000 | 5,000 | 10,000 |
| Start: process start until `/health` answers (s) | 2.67 | 2.57 | 2.54 |
| Then, until the meaning worker had no vector left to compute (s) | 0.0 | 0.0 | 0.1 |
| Resident memory when `/health` first answers (MB) | 51.8 | 56.9 | 64.9 |
| Resident memory at rest, VmRSS (MB) | 55.2 | 64.0 | 76.3 |
| Resident memory at the peak, VmHWM (MB) | 63.1 | 72.7 | 86.6 |
| Search by words, the engine's function alone: median / worst (ms) | 0.5 / 12.3 | 2.0 / 4.0 | 3.6 / 7.0 |
| Search by one word over HTTP, `GET /brain/search`: median / worst (ms) | 8.3 / 10.0 | 30.6 / 56.4 | 64.0 / 98.0 |
| Search by a sentence over MCP, tool `search`: median / worst (ms) | 20.1 / 22.5 | 42.7 / 69.6 | 82.3 / 126.4 |
| Proposal over MCP, tool `propose_item`, fake model: median / worst (ms) | 43.6 / 116.5 | 99.4 / 1504.8 | 328.1 / 1258.5 |
| `overview` over MCP: median / worst (ms) | 16.2 / 31.1 | 30.3 / 46.0 | 51.6 / 71.8 |
| `get_item` over MCP: median / worst (ms) | 14.1 / 19.6 | 13.2 / 15.3 | 13.7 / 16.3 |
| Calls per figure | 20 | 20 | 20 |
| Database on disk (MB) | 5.4 | 25.4 | 50.3 |
| Data folder on disk (MB) | 10.8 | 50.8 | 100.5 |
| Stop: SIGTERM until the process ended (s) | 0.31 | 0.21 | 0.31 |

One run per size; the engine was alone on the machine while it was measured. The data folder is twice the
database because it holds one full backup: the first proposal of a client's session makes a restore point and a
copy of the whole database (`backups/…/snapshots/…-auto/brain.sqlite3`, 51 MB at 10,000 items), even with
`ARCHIVIST_BACKUPS=off`, which only turns off the daily one.

Machine: 12 CPUs (AMD Ryzen 5 5600G), 15.5 GB of RAM, Linux under WSL2 (kernel 6.6.87.2-microsoft-standard-WSL2),
Python 3.12.3, SQLite 3.45.1. The data folders were on the Linux file system (`/tmp`); the code was read from a
Windows drive mounted in WSL2 (9p), which is slow to import from: most of the 2.5 seconds of a start is
Python loading the packages, and it does not grow with the Brain.

## The commands

```bash
uv run python tools/make_synthetic_brain.py /tmp/scale/b1000 --items 1000 --seed 1
uv run python tools/make_synthetic_brain.py /tmp/scale/b5000 --items 5000 --seed 1
uv run python tools/make_synthetic_brain.py /tmp/scale/b10000 --items 10000 --seed 1
uv run python tools/measure_scale.py /tmp/scale/b1000 /tmp/scale/b5000 /tmp/scale/b10000 --calls 20
```

The last command printed the table above (the folders were under another temporary path). Making the Brains took
9 seconds, 3 minutes 49 seconds and 17 minutes 16 seconds (the two largest while other work ran on the machine;
the largest is over the ten minutes this loop allowed per size, and was left to finish); the measure of the three
took 39 seconds. The measure adds 20 items to each folder: make new folders to run it
again from the same state.

## The method

**The synthetic Brain** (`tools/make_synthetic_brain.py`): items invented from word lists, on twelve topics, half
in English and half in French, from one sentence to about 4,800 characters (940 characters on average), each with
one or two tags; about 3 % are recipes with typed fields, 16 % hold a `[[wikilink]]` to an earlier item, 6 % a
link like the archivist's. Twelve places (projects, areas, resources). 30 % of the items enter by the real door
(`proposals.propose` from a trusted client, filed by the fake archivist, journaled, with their row in
`mcp_proposals`); the others are written with `brain.create_note` and `archivist.save_meta`. Vectors are the fake
model's and are stored by the engine's `meaning.store_notes`, which also computes the related ideas. The same seed
gives the same Brain. The tool refuses a folder that already holds a database.

**The measure** (`tools/measure_scale.py`): for each folder it starts `python -m archivist` as its own process
(a free loopback port, the fake model, no automatic backup, a token made for the run) and reads:

- the start: from the creation of the process until `GET /health` answers 200, polled every 10 ms;
- memory at rest: `VmRSS` in `/proc/<pid>/status`, once the meaning worker reports nothing pending and two
  seconds have passed; memory at the peak: `VmHWM`, after all the calls;
- each time: 20 calls one after the other from one client, over HTTP with the standard library; the median and
  the worst are given. The searches use 20 different queries in both languages; over HTTP every search goes by
  meaning first (the query's vector against every vector of the Brain, in plain Python), then by words. The
  search by words alone is the engine's function `brain.search` (SQLite FTS5) called on the database after the
  engine is stopped, because no route gives the words without the vectors;
- a proposal: `propose_item` from a trusted client, which runs the checks (the title against every title and
  every earlier proposal), creates the item, has the fake archivist file it and journals both;
- the sizes on disk, after the engine is stopped.

## What the measure shows about the code

1. **Memory is not the limit at these sizes.** 21 MB more at rest for 9,000 more items. The engine keeps no
   index of its own in memory: every search reads the vectors from SQLite again.
2. **Search by words does not grow much** (FTS5): 3.6 ms at 10,000 items.
3. **Search by meaning grows with the number of vectors and with their length.** Every search unpacks every
   vector and multiplies it by the query's, in plain Python. With the fake's 64 numbers that is about 27 ms at
   10,000 items; with the 1,536 numbers of the default embeddings model it is about 440 ms, measured with the
   engine's own functions on random vectors:

   | Vectors | Numbers each | One search, vector part (median of 5) | Size of the vectors read at each search |
   |---:|---:|---:|---:|
   | 1,000 | 1,536 | 43 ms | 6 MB |
   | 5,000 | 1,536 | 231 ms | 31 MB |
   | 10,000 | 1,536 | 442 ms | 61 MB |
   | 10,000 | 64 | 27 ms | 3 MB |

   ```bash
   uv run python -c "
   import random, statistics, time
   from archivist.brain.meaning import dot, pack, unpack
   rng = random.Random(1)
   for n, dims in ((1000, 1536), (5000, 1536), (10000, 1536), (10000, 64)):
       blobs = [pack([rng.gauss(0, 1) for _ in range(dims)]) for _ in range(n)]
       q = unpack(pack([rng.gauss(0, 1) for _ in range(dims)]))
       ms = []
       for _ in range(5):
           t = time.perf_counter()
           vecs = [unpack(b) for b in blobs]                      # what meaning._vectors does at each search
           sorted((dot(q, v), i) for i, v in enumerate(vecs))     # what meaning.search does
           ms.append((time.perf_counter() - t) * 1000)
       print(n, dims, round(statistics.median(ms)), 'ms', round(n * dims * 4 / 1e6), 'MB')
   "
   ```

   So with real vectors a search at 10,000 items would take about half a second in the engine, plus the
   provider's call for the query's vector (not measured here), and would read 61 MB at each search: the memory
   at the peak would be well above the 87 MB of the table. That is the evidence asked for before replacing the
   vector search; this loop measured it and did not replace it.
4. **The related ideas of a new Brain cost the square of its size.** When a vector is stored, the engine
   compares it with every other one, and recomputes the neighbours whose closest item it may have become
   (`meaning.refresh_related`). Storing the vectors of a whole Brain took 6 seconds at 1,000 items, 179 seconds
   at 5,000 and 827 seconds at 10,000 (the generator's own count, which calls the same function as the engine's
   worker). An engine started on 1,000 items without vectors computed them itself in 7.2 seconds
   (`--vectors none`, then the measure). An import of 10,000 notes would keep the worker busy for about a quarter
   of an hour with vectors of 64 numbers, and much longer with real ones. One item at a time, as agents propose,
   it is one comparison with the whole Brain per item: about 0.15 seconds at 10,000 items here. The fake's
   vectors make almost every item « related » to five others (50,000 pairs at 10,000 items), which is the worst
   case for that code; real vectors relate fewer items.
5. **A proposal grows with the Brain:** 44 ms at 1,000 items, 328 ms at 10,000, without any model time. It reads
   every title (and, since this loop, the title of every earlier proposal) for the duplicate check, looks for
   candidates by meaning and by words, and looks for items whose text mentions the new title. With a real model,
   the model call (1.5 to 2.5 seconds, STATUS.md) still dominates at these sizes. The worst calls (1.3 to 1.5
   seconds at 5,000 and 10,000 items) were not looked into. Two things run in the same process at that moment
   and are the likely cause: the full backup that the client's first proposal starts (a copy of 25 or 50 MB), and
   the meaning worker computing the previous proposal's vector.
6. **A client's first proposal of a session copies the whole database.** Seen in the folder after the measure,
   not planned: the copy grows with the Brain, is made again when the same client writes after six hours of
   silence, and `ARCHIVIST_BACKUPS=off` does not stop it. Backups rotate (`archivist/backups.py`); the rotation was not tried at this size.
7. **The start does not depend on the size:** nothing is loaded at the start.

Also see `docs/stop-and-restart.md`: while a trusted client's proposal is filed, the engine answers nobody.

## What synthetic data and fake vectors do not show

- **The quality of the filing.** The fake archivist files by matching a word; these figures say what the engine
  takes, not whether a real archivist still files well among 10,000 items and hundreds of places. The prompt of
  a real filing lists every place with three example titles: with many more than twelve places it grows, and so
  do its tokens and its cost. Not measured.
- **The time and the cost of a real model:** no call left this machine. A real filing adds its 1.5 to 2.5
  seconds to every proposal; a real vector call adds a network round trip to every search by meaning and to
  every new item.
- **Real vectors:** see point 3. The 64 numbers of the fake make the vector part 16 times cheaper than it would
  be, and its memory 24 times smaller.
- **Real text.** The items are word salad from small vocabularies: the full-text index is smaller and its
  searches more uniform than with real notes; documents, web pages with pictures, originals kept on disk and OCR
  are absent, so the folder on disk is far smaller than a real Brain's.
- **Several clients at once.** One client, one call at a time. See `docs/stop-and-restart.md` for what a second
  caller meets.
- **A long life:** hours of running, backups (they were off), a journal of months.
- **Other machines.** One run per size, on a desktop under WSL2; a small cloud machine has a slower disk and
  one shared CPU.

## The journal of calls

Measured on 2026-12-22 (Loop 009), on the same machine with Python 3.13, by the engine's own functions on a
throwaway database, 20 times each: `uv run python tools/measure_calls.py`.

| 100,000 calls over 90 days | |
|---|---:|
| Size on disk (MB) | 11.5 |
| Bytes for one call | 115 |
| Write one row, with its commit: median / worst (ms) | 3.8 / 8.2 |
| A page of 50, the newest: median / worst (ms) | 2.7 / 3.6 |
| A page of 50, from the middle (ms) | 2.3 / 3.1 |
| A page of 50 of one client over 30 days (ms) | 6.6 / 7.0 |
| The figures of 30 days (ms) | 189.9 / 266.0 |
| The figures of 90 days (ms) | 559.2 / 634.4 |

The row is written in the transaction that already updated the client's total: a call commits once, as before. The
figures read every row of the range each time: ask for them on a page's opening, not every second.
