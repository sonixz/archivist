# Loop 007 in a real terminal: what the model calls cost

Every place where the engine calls the model and what each records (read in the code before anything was designed),
what changed in the engine, then the commands and the panel of Loop 007 used on 2026-12-02 (UTC) from the working
tree of that loop, on Linux (WSL2, uv, Python 3.13 in the repository's `.venv`). Everything in « the run » happened
in a real terminal emulator (tmux 3.4 on a server of its own, `TERM=xterm-256color`, 100 columns by 30 lines unless
said otherwise), driven by keys sent to that terminal, not by the tests' pilot. Each `console` block is a command
typed at the shell's prompt with what it printed and its exit code; each `text` block is the terminal's screen at
that moment (`tmux capture-pane`), runs of blank lines shortened. A small script typed the commands, pressed the
keys and waited for the screen between them.

The model is the stand-in everywhere (`ARCHIVIST_ASSISTANT_PROVIDER=fake`): **no real model was called, no real key
was used or looked for, and no address outside this computer was fetched.** So no amount in this document was ever
owed to anyone. In Home A every estimate is zero (the stand-in is not the provider: its calls are counted and no
price is applied). In Home B the stand-in's made-up token counts (100 read and 20 written for each call, about one
token for four characters of a vector call) are priced with the engine's table as a real model's would be: the
amounts are what the arithmetic gives, on calls that were never made. What the estimate is worth next to the
provider's own figures is the piloting session's trial with a real key.

Two homes under one scratch folder made for this run and removed afterwards, on a port the manager found free
above 8765; nothing outside that folder was read or written. In the captures the scratch folder is `<scratch>` and
the repository's folder is `<repository>` (a line of a screen that held one of them is shorter or longer than the
screen was). Before each capture was written it was searched for the engines' owner tokens (read from their private
files by the script, never printed) and for the token of the one user created: none was found in any of the
15 screens and 44 commands; a capture holding one would have stopped the run.

## Every model call of the engine, and what it records

Read in `archivist/` at the start of the loop. A « usage event » is a row of the engine's events (component
`assistant`) that holds the kind of call, the model, the tokens the provider's answer reported and an estimated
cost; `GET /assistant/usage` and now `GET /assistant/costs` sum them.

| Where the call is made | When | Model | Before this loop | Now |
|---|---|---|---|---|
| `brain/archivist.py: file_item` | an item is filed: a proposal approved, a capture, what waited in the Inbox | the one chosen for filing (`assistant_classify_model`, default `gpt-6-sol`), `gpt-4o-mini` if the provider refuses it | a usage event, kind `classify` | the same; shown as « filing » |
| `sources/core.py: _summarise`, called by `ingest` | a file or a web page is captured (not a picture) | **was `gpt-4o`, fixed**, whatever was chosen | a usage event, kind `summarise_source`, model `gpt-4o` | **the model chosen for filing**, with the same fallback; a usage event with the model really used; shown as « summary » |
| `sources/core.py: _summarise`, called by `reread_with_ai` | a scanned PDF is read again by the vision model (`POST /sources/{id}/reread`; no command of the manager calls it) | was the chat model (`assistant_chat_model`) | **no usage event** | the model chosen for filing; a usage event, kind `summarise_source` |
| `sources/core.py: describe_image` | a captured picture, a picture kept from a captured page | `assistant_vision_model`, default `gpt-4o-mini` (not the one chosen) | a usage event, kind `describe_image` | the same; shown as « picture » |
| `sources/core.py: read_scanned_pdf` | a PDF with no text layer, when no local reader can read it or the owner asked for the model | the same vision model | a usage event per page, kind `read_scanned_page` | the same; shown as « scanned page » |
| `brain/meaning.py: call_embed` then `store_notes` (the background worker, `embed_notes`) | the vectors of new or changed items, within seconds of a change | `embeddings_model`, default `text-embedding-3-small` | **no usage event, and no price in the table** | a usage event, kind `embed`, with the tokens and a price; recorded once, when the worker reopens the database after the call; shown as « vectors » |
| `sources/core.py: embed_pending` | the vectors of a captured document's passages, right after the capture | the same vector model | **no usage event** | a usage event, kind `embed` |
| `brain/meaning.py: search` | a search by meaning of the items: the search of the Library and of an agent, and the archivist looking for related items before it files | the same vector model, one call for the words searched | **no usage event** | a usage event, kind `embed` |
| `sources/core.py: semantic_search` | a search by meaning of the documents' passages | the same vector model | **no usage event** | a usage event, kind `embed` |
| `assistant/core.py: classify` | the filing of the desktop app the engine came from; no route of this repository calls it | the model chosen for filing | a usage event, kind `classify` | unchanged |
| `llm.py: transcribe`, `web_search` | nothing in this repository calls them (they came over with the client) | | nothing | nothing |
| `api/key_routes.py`: the check of a key, the list of models | a key is saved or tested | no model runs (`GET /v1/models…`, free) | nothing | nothing: not a model call |

What follows from it:

- **Filing, summaries and pictures were counted; vectors were not**, and vectors are the most frequent call: an
  item filed is one filing call and several vector calls (its own vectors, the words the archivist searches before
  it files, the vectors again once the filing has changed its title). They cost little each, and they are now
  counted.
- **The summary did not follow the owner's choice.** It does now. The picture and the vectors keep a model of
  their own: a filing model is not known to read pictures, and a vector model is another kind of model. The Costs
  tab and `archivist costs` say so in one line, and both show as their own lines by model.
- **A usage event does not say who caused the call** (which user's proposal, or the owner's capture): there is no
  sum by user, and the route says so (`by_user`).
- **With the stand-in model no price is applied** (`provider` is neither the real one nor a replay of it): every
  estimate is zero. `tools/engine_priced.py` prices it, for the tests, this run and the pictures.
- **A call that fails records nothing**: there is no answer to read tokens from. The estimate says it leaves them
  out.

## What changed in the engine

Each with a test (`tests/python/test_costs.py`); no migration changes.

1. **Vector calls record a usage event** (kind `embed`): `OpenAIChat.embed_with_usage` and the stand-in's return
   the vectors with the tokens read; `assistant/core.py: embed_recorded` makes the call and records it where a
   database connection is at hand; the background worker, which calls the provider without holding the database,
   hands the usage to `store_notes`, which records it once. `embed()` still answers what it answered. One
   place records later than it calls: the archivist searches for related items before it asks the model where to
   file, and that search's event is written after the model's answer. Written before, it kept the database
   locked for as long as the model took to answer, and the existing trial of a stop in the middle of a filing
   (`tools/stop_during_filing.py`) failed until this was moved; a test now takes the database from another
   connection while the model « answers ».
2. **A price for the vector model** (`llm.EMBED_PRICES`, `text-embedding-3-small` at 0.02 dollars per million
   tokens: the figure the folder import's preview already used), and `llm.PRICES_READ`, the day the tables were
   read, returned with the costs. The figures were not read again at the provider's page in this loop.
3. **The summary of a captured document uses the model chosen for filing**, through the same function as the
   filing (`complete_with_fallback`): when the provider refuses the model, the fallback is used and said once in the
   events; when the call fails altogether, the document is kept without a summary, as before. The re-reading of a
   scanned PDF summarises the same way and now records its call.
4. **`GET /assistant/costs?days=N&until=YYYY-MM-DD`** (owner token, read only): one query reads the usage events
   of the range, grouped by day, kind and model; the route returns the total, every day (zeros for a day with no
   call), by kind, by model, the items filed in the range (from the journal of filings) and the average for one,
   the calls with no price, the calendar month under way, the ceiling and the price table. Amounts are summed as
   whole millionths of a dollar, so the parts always add up to the total. On 10,000 events of one day the sum took
   13 to 16 milliseconds on this machine.
5. **`PUT /assistant/costs/ceiling`** (owner token): `monthly_usd`, an amount above 0 and at most 100,000, or
   `null`. It is one row of the existing settings table. Nothing in the engine reads it to refuse a call: it is
   compared with the month's estimate, and the answer says `ok`, `warning` (from 80 percent) or `over` (from 100).
6. `GET /assistant/usage` (one day, the Archivist tab's line) is unchanged in shape; its sum now holds the vector
   calls too.

# The run

## Home A: the real command, the stand-in model

The shell of the run, then the commands as typed. With the stand-in model the calls are counted and no price is applied: every estimate of this home is zero, and the screens say why.

```console
$ env -i HOME=<scratch>/user PATH=<folder of uv>:/usr/bin:/bin LANG=C.UTF-8 TERM=xterm-256color ARCHIVIST_HOME=<scratch>/home-a ARCHIVIST_ASSISTANT_PROVIDER=fake bash --norc
$ cd <repository>
```

```console
$ uv run archivist projects create "Research"
Created Research (research): running on http://127.0.0.1:8767
Its Brain is in <scratch>/home-a/brains/research
MCP address for agents: http://127.0.0.1:8767/mcp
[exit 0]
$
```

A note, then the three kinds of file Loop 005 left untried: a PDF, a DOCX and a picture.

```console
$ uv run archivist capture note research --title "Garden compost" --text "Compost needs air and water. Turn the heap every two weeks in summer."
Filed: « Garden compost » in Resources › Garden (a new place) · themes: garden
Receipt: « Garden compost » classé dans Ressources › Garden. Nouvelle place créée.
Journal: created by owner; filed by the archivist
Item: 73b22d7738f44056   (archivist items show research 73b22d7738f44056)
[exit 0]
$
```

### A PDF, a DOCX and a picture

Three small real files made for this run in the scratch folder: a one-page PDF with a text layer (four lines about pruning apple trees, written by hand as PDF objects), a DOCX of four paragraphs (the parts Word writes, zipped), and a PNG of 320 x 200 (a gradient).

```console
$ uv run archivist capture file research <scratch>/files/orchard.pdf
Filed: « orchard » in Resources › Articles (a new place) · themes: orchard
Receipt: « orchard » classé dans Ressources › Articles. Nouvelle place créée.
Original kept: <scratch>/home-a/brains/research/originals/d2/d2613da66603eed2094fbc6b3546f4a731547f95b23fcb59dae16ade32fe3ad1.pdf
Journal: created by owner; filed by the archivist
Item: 78f9232d5c044bd7   (archivist items show research 78f9232d5c044bd7)
[exit 0]
$
```

```console
$ uv run archivist capture file research <scratch>/files/bread.docx
Filed: « bread » in Resources › Articles · themes: bread
Receipt: « bread » classé dans Ressources › Articles.
Original kept: <scratch>/home-a/brains/research/originals/7f/7f2c0c9a42e9b8e01ff6b1ac8eaa8721b2d9c4f7c20aece2304a7bcda2b644e6.docx
Journal: created by owner; filed by the archivist
Item: 45520f3f042c47c7   (archivist items show research 45520f3f042c47c7)
[exit 0]
$
```

```console
$ uv run archivist capture file research <scratch>/files/shed-plan.png
Filed: « shed-plan » in Resources › Articles · themes: shed-plan
Receipt: « shed-plan » classé dans Ressources › Articles.
Original kept: <scratch>/home-a/brains/research/originals/f0/f0cca9d36d48f9d7928a4fc433b7d2e2e4e46073a8517a2471863ca5a67f7436.png
Journal: created by owner; filed by the archivist
Item: 747d1113ecff4beb   (archivist items show research 747d1113ecff4beb)
[exit 0]
$
```

What the PDF became: an item whose text is the stand-in's summary, the original kept byte for byte.

```console
$ uv run archivist items show research 78f9232d5c044bd7
orchard
Place: Resources › Articles · type: note
Themes: orchard
Origin: file (<scratch>/files/orchard.pdf)
Captured by: the owner
Created: 2026-12-02T02:27:42 · changed: 2026-12-02T02:27:42
Original kept: <scratch>/home-a/brains/research/originals/d2/d2613da66603eed2094fbc6b3546f4a731547f95b23fcb59dae16ade32fe3ad1.pdf
Receipt: « orchard » classé dans Ressources › Articles. Nouvelle place créée.
Links to: Comment le Brain classe (184652d2582f495c)
Linked from: bread (45520f3f042c47c7)

Résumé de test.

- Point A

Source: <scratch>/files/orchard.pdf

#test-source

#orchard
[exit 0]
$
```

What the picture became: an item whose text is the description the (stand-in) vision model gave.

```console
$ uv run archivist items show research 747d1113ecff4beb
shed-plan
Place: Resources › Articles · type: note
Themes: shed-plan
Origin: file (<scratch>/files/shed-plan.png)
Captured by: the owner
Created: 2026-12-02T02:27:44 · changed: 2026-12-02T02:27:45
Original kept: <scratch>/home-a/brains/research/originals/f0/f0cca9d36d48f9d7928a4fc433b7d2e2e4e46073a8517a2471863ca5a67f7436.png
Receipt: « shed-plan » classé dans Ressources › Articles.
Links to: Comment le Brain classe (184652d2582f495c)

Image: shed-plan.png

Image de test: un schéma avec trois boîtes reliées.

Source: <scratch>/files/shed-plan.png

#shed-plan
[exit 0]
$
```

The words of the PDF and of the DOCX are found in what the engine read of them, not in the summary:

```console
$ uv run archivist items search research crossing branches
1 item for « crossing branches » (search by meaning is on: items close in meaning come first, then those that hold the words)
ID                TITLE    PLACE                 FOUND BY  WHERE
78f9232d5c044bd7  orchard  Resources › Articles  document  Orchard notes: winter pruning of apple trees Prune in late winter, bef
[exit 0]
$
```

```console
$ uv run archivist items search research rye flour
1 item for « rye flour » (search by meaning is on: items close in meaning come first, then those that hold the words)
ID                TITLE  PLACE                 FOUND BY  WHERE
45520f3f042c47c7  bread  Resources › Articles  document  …the rye starter Feed the starter with rye flour every second day; it
[exit 0]
$
```

The same PDF again is a duplicate (exit code 1, nothing added):

```console
$ uv run archivist capture file research <scratch>/files/orchard.pdf
Already in this Brain: « orchard », in Resources › Articles. The engine has read the same text before; nothing was added.
Original kept: <scratch>/home-a/brains/research/originals/d2/d2613da66603eed2094fbc6b3546f4a731547f95b23fcb59dae16ade32fe3ad1.pdf
Journal: created by owner; filed by the archivist
Item: 78f9232d5c044bd7   (archivist items show research 78f9232d5c044bd7)
[exit 1]
$
```

### A relative path

From another folder, with the installed command: the path is taken from the folder the command is run in.

```console
$ cd <scratch>/files/desk
[exit 0]
$
```

```console
$ <repository>/.venv/bin/archivist capture file research walks.md
Filed: « walks » in Resources › Articles · themes: walks
Receipt: « walks » classé dans Ressources › Articles.
Original kept: <scratch>/home-a/brains/research/originals/07/07714278a73c8d216c5ded430b911b8e8afeb45dd8e367a0572fd228779f321d.md
Journal: created by owner; filed by the archivist
Item: 7450b14a8c514aeb   (archivist items show research 7450b14a8c514aeb)
[exit 0]
$
```

```console
$ cd <repository>
[exit 0]
$
```

### The costs, with the stand-in alone

```console
$ uv run archivist costs research
Costs of Research: an estimate, not an invoice
Estimate for the last 30 days (2026-11-03 to 2026-12-02, UTC days): $0.00 · 33 model calls · 1,836 tokens read, 180 written
This Brain files with the stand-in model: its calls are counted, and no price is applied to them.
Items filed: 5 · estimated average per item filed: $0.00
Calls with no price: 0
Month 2026-12: no ceiling set; this month's estimate so far is $0.00.

KIND     CALLS  TOKENS READ  WRITTEN  ESTIMATE  SHARE  NO PRICE
filing   5      500          100      $0.00     -
summary  3      300          60       $0.00     -
picture  1      100          20       $0.00     -
vectors  24     936          0        $0.00     -
total    33     1,836        180      $0.00     -

MODEL                   CALLS  TOKENS READ  WRITTEN  ESTIMATE  SHARE  PRICE
text-embedding-3-small  24     936          0        $0.00     -      in the table
gpt-6-sol               8      800          160      $0.00     -      in the table
gpt-4o-mini             1      100          20       $0.00     -      in the table

Per day, oldest first: ·····························█
  one bar a day; the tallest is 2026-12-02: 33 calls (no estimate above zero: the bars count the calls)
DAY         CALLS  TOKENS READ  WRITTEN  ESTIMATE
2026-12-02  33     1,836        180      $0.00
  29 days with no call (each a zero, not shown in this table)

An estimate, not an invoice: the tokens the provider's answers reported, priced with a table kept in the code. Left out: calls that failed before an answer, calls whose model has no price in the table (counted apart), and what only the provider knows (its rounding, cached or discounted tokens, taxes).
The model you chose files and summarises. Pictures are described by a small vision model and vectors are made by a vector model, whatever the choice: they show as their own lines.
Prices read on 2026-11-06, kept in archivist/assistant/llm.py. Ceiling: archivist costs ceiling research AMOUNT|none
[exit 0]
$
```

```console
$ uv run archivist costs ceiling research 5
Research: The monthly ceiling is $5.00. This month's estimate is $0.00, 0.0% of the $5.00 ceiling.
A ceiling warns at 80 and 100 percent of the month's estimate; it blocks nothing.
[exit 0]
$
```

```console
$ uv run archivist costs ceiling research
Research: this month's estimate is $0.00, 0.0% of the $5.00 ceiling. An estimate, not an invoice.
[exit 0]
$
```

What is not an amount changes nothing (exit code 1):

```console
$ uv run archivist costs ceiling research five
archivist: 'five' is not an amount: give dollars for one month (for example 5), or none; nothing was changed
[exit 1]
$
```

```console
$ uv run archivist costs ceiling research none
Research: The monthly ceiling is removed. No ceiling set; this month's estimate so far is $0.00.
A ceiling warns at 80 and 100 percent of the month's estimate; it blocks nothing.
[exit 0]
$
```

```console
$ uv run archivist status
Archivist 0.1.0 · home <scratch>/home-a · local only (127.0.0.1)
Model: the stand-in model (ARCHIVIST_ASSISTANT_PROVIDER=fake): no key, no outside call
1 Brain, 1 up on port 8767 · the archivist can file · nothing waits for you
This month so far, estimate: $0.00 for 1 running Brain (an estimate, not an invoice: archivist costs <project>)

NAME      SLUG      STATE    ADDRESS         ITEMS  INBOX  WAITING  MEMORY   PID
Research  research  running  127.0.0.1:8767  5      0      0        57.1 MB  3674407
[exit 0]
$
```

```console
$ uv run archivist projects stop research
Research: stopped (pid 3674407). Port 8767 is free; its data stays in <scratch>/home-a/brains/research
[exit 0]
$
```

## Home B: the stand-in model, priced

The same command through `tools/archivist_priced.py`: its engines are `tools/engine_priced.py`, the stand-in model priced with the engine's table as the provider's models are, so that the sums are not zeros. **The amounts below are estimates of calls that were never made.** The web page is one of a server on this computer (`tools/local_pages.py`); these engines accept that one local address more.

```console
$ export ARCHIVIST_HOME=<scratch>/home-b LOCAL_PAGES_URL=http://127.0.0.1:56967
[exit 0]
$
```

```console
$ python3 -m tools.local_pages 56967 > /dev/null 2>&1 &
[1] 3674911
[exit 0]
$
```

```console
$ uv run python tools/archivist_priced.py projects create "Ledger"
Created Ledger (ledger): running on http://127.0.0.1:8767
Its Brain is in <scratch>/home-b/brains/ledger
MCP address for agents: http://127.0.0.1:8767/mcp
[exit 0]
$
```

### A note, a file, a web page, one proposal approved

```console
$ uv run python tools/archivist_priced.py capture note ledger --title "Garden shed: the roof" --text "Felt, battens and forty nails."
Filed: « Garden shed: the roof » in Resources › Garden (a new place) · themes: garden
Receipt: « Garden shed: the roof » classé dans Ressources › Garden. Nouvelle place créée.
Journal: created by owner; filed by the archivist
Item: 57c1b8b5b8a24de5   (archivist items show ledger 57c1b8b5b8a24de5)
[exit 0]
$
```

```console
$ uv run python tools/archivist_priced.py capture file ledger <scratch>/files/starter.md
Filed: « starter » in Resources › Articles (a new place) · themes: starter
Receipt: « starter » classé dans Ressources › Articles. Nouvelle place créée.
Original kept: <scratch>/home-b/brains/ledger/originals/45/45003e2f8d2b927116971cf6c07ec732b24f866cf23c2a8dc09e244111f65129.md
Journal: created by owner; filed by the archivist
Item: ac08f1a082ec4a61   (archivist items show ledger ac08f1a082ec4a61)
[exit 0]
$
```

```console
$ uv run python tools/archivist_priced.py capture url ledger http://127.0.0.1:56967/pruning
Filed: « Winter pruning of apple trees » in Resources › Articles · themes: winter
Receipt: « Winter pruning of apple trees » classé dans Ressources › Articles.
Original kept: <scratch>/home-b/brains/ledger/originals/79/7961b509627ed2040630d058424b81f5ab66e33f3d754d22393976a7c3e8a617.html
Journal: created by owner; filed by the archivist
Item: 699b0ffc4ed14964   (archivist items show ledger 699b0ffc4ed14964)
[exit 0]
$
```

A user named « Scout agent » was created and proposed one item over MCP, outside this terminal (its token is shown once and belongs in no document). The proposal waits; it is approved here.

```console
$ uv run python tools/archivist_priced.py proposals list ledger
p68e3c35b9f  pending  from Scout agent  2026-12-02T02:28:06
  what: + « Recipes: leek soup »
  why:  a recipe mentioned twice this week
[exit 0]
$
```

```console
$ uv run python tools/archivist_priced.py proposals approve ledger p68e3c35b9f
p68e3c35b9f: applied
receipt: added to the Inbox; the archivist is filing it
item: 521ed4f29e0545c7
[exit 0]
$
```

### The costs: calls of each kind, with their tokens

```console
$ uv run python tools/archivist_priced.py costs ledger --days 7
Costs of Ledger: an estimate, not an invoice
Estimate for the last 7 days (2026-11-26 to 2026-12-02, UTC days): $0.0024 · 21 model calls · 1,812 tokens read, 120 written
Items filed: 4 · estimated average per item filed: $0.0006
Calls with no price: 0
Month 2026-12: no ceiling set; this month's estimate so far is $0.0024.

KIND     CALLS  TOKENS READ  WRITTEN  ESTIMATE       SHARE  NO PRICE
filing   4      400          80       $0.0016        66%
summary  2      200          40       $0.0008        33%
vectors  15     1,212        0        under $0.0001  1%
total    21     1,812        120      $0.0024        100%

MODEL                   CALLS  TOKENS READ  WRITTEN  ESTIMATE       SHARE  PRICE
gpt-6-sol               6      600          120      $0.0024        99%    in the table
text-embedding-3-small  15     1,212        0        under $0.0001  1%     in the table

Per day, oldest first: ······█
  one bar a day; the tallest is 2026-12-02: $0.0024 estimated
DAY         CALLS  TOKENS READ  WRITTEN  ESTIMATE
2026-12-02  21     1,812        120      $0.0024
  6 days with no call (each a zero, not shown in this table)

An estimate, not an invoice: the tokens the provider's answers reported, priced with a table kept in the code. Left out: calls that failed before an answer, calls whose model has no price in the table (counted apart), and what only the provider knows (its rounding, cached or discounted tokens, taxes).
The model you chose files and summarises. Pictures are described by a small vision model and vectors are made by a vector model, whatever the choice: they show as their own lines.
Prices read on 2026-11-06, kept in archivist/assistant/llm.py. Ceiling: archivist costs ceiling ledger AMOUNT|none
[exit 0]
$
```

The sums by kind and by model equal the total, and the range equals the sum of its days (`--json`, read by a few lines of Python):

```console
$ uv run python tools/archivist_priced.py costs ledger --days 7 --json > <scratch>/costs.json
[exit 0]
$
```

```console
$ python3 -c "import json;c=json.load(open('<scratch>/costs.json'));t=c['total'];print('total', t['calls'], t['prompt_tokens'], t['completion_tokens'], t['estimated_cost_usd']);[print(p, sum(x['calls'] for x in c[p]), sum(x['prompt_tokens'] for x in c[p]), sum(x['completion_tokens'] for x in c[p]), round(sum(x['estimated_cost_usd'] for x in c[p]), 6)) for p in ('by_day','by_kind','by_model')];print('days', [d['calls'] for d in c['by_day']])"
total 21 1812 120 0.002425
by_day 21 1812 120 0.002425
by_kind 21 1812 120 0.002425
by_model 21 1812 120 0.002425
days [0, 0, 0, 0, 0, 0, 21]
[exit 0]
$
```

### The model chosen is the one that summarises

```console
$ uv run python tools/archivist_priced.py key model ledger gpt-6-luna
The archivist now files with gpt-6-luna.
[exit 0]
$
```

```console
$ uv run python tools/archivist_priced.py capture file ledger <scratch>/files/spelt.md
Filed: « spelt » in Resources › Articles · themes: spelt
Receipt: « spelt » classé dans Ressources › Articles.
Original kept: <scratch>/home-b/brains/ledger/originals/c0/c038867c959ee93fe1c32ee9a91eff6d72309e000f4afbaab30c5ddfc138dc6a.md
Journal: created by owner; filed by the archivist
Item: f2c0568f12244c41   (archivist items show ledger f2c0568f12244c41)
[exit 0]
$
```

Two calls with `gpt-6-luna`, the summary and the filing; no call more with `gpt-6-sol`, and no line for a fixed summary model:

```console
$ uv run python tools/archivist_priced.py costs ledger --days 1
Costs of Ledger: an estimate, not an invoice
Estimate for today (2026-12-02, a UTC day): $0.0025 · 27 model calls · 2,543 tokens read, 160 written
Items filed: 5 · estimated average per item filed: $0.0005
Calls with no price: 0
Month 2026-12: no ceiling set; this month's estimate so far is $0.0025.

KIND     CALLS  TOKENS READ  WRITTEN  ESTIMATE       SHARE  NO PRICE
filing   5      500          100      $0.0016        65%
summary  3      300          60       $0.0008        33%
vectors  19     1,743        0        under $0.0001  1%
total    27     2,543        160      $0.0025        100%

MODEL                   CALLS  TOKENS READ  WRITTEN  ESTIMATE       SHARE  PRICE
gpt-6-sol               6      600          120      $0.0024        97%    in the table
gpt-6-luna              2      200          40       under $0.0001  2%     in the table
text-embedding-3-small  19     1,743        0        under $0.0001  1%     in the table

Per day, oldest first: █
  one bar a day; the tallest is 2026-12-02: $0.0025 estimated
DAY         CALLS  TOKENS READ  WRITTEN  ESTIMATE
2026-12-02  27     2,543        160      $0.0025

An estimate, not an invoice: the tokens the provider's answers reported, priced with a table kept in the code. Left out: calls that failed before an answer, calls whose model has no price in the table (counted apart), and what only the provider knows (its rounding, cached or discounted tokens, taxes).
The model you chose files and summarises. Pictures are described by a small vision model and vectors are made by a vector model, whatever the choice: they show as their own lines.
Prices read on 2026-11-06, kept in archivist/assistant/llm.py. Ceiling: archivist costs ceiling ledger AMOUNT|none
[exit 0]
$
```

```console
$ uv run python tools/archivist_priced.py key model ledger gpt-6-sol
The archivist now files with gpt-6-sol.
[exit 0]
$
```

### The ceiling: set, shown, changed, removed

```console
$ uv run python tools/archivist_priced.py costs ceiling ledger 5
Ledger: The monthly ceiling is $5.00. This month's estimate is $0.0025, 0.0% of the $5.00 ceiling.
A ceiling warns at 80 and 100 percent of the month's estimate; it blocks nothing.
[exit 0]
$
```

Changed to an amount the month's estimate is at 90 percent of:

```console
$ uv run python tools/archivist_priced.py costs ceiling ledger 0.00275
Ledger: The monthly ceiling is $0.0027. WARNING: this month's estimate is $0.0025, 90% of the $0.0027 ceiling (the warning starts at 80%). Nothing is blocked.
A ceiling warns at 80 and 100 percent of the month's estimate; it blocks nothing.
[exit 0]
$
```

Changed again, below the month's estimate:

```console
$ uv run python tools/archivist_priced.py costs ceiling ledger 0.00198
Ledger: The monthly ceiling is $0.0020. OVER THE CEILING: this month's estimate is $0.0025, 125% of the $0.0020 ceiling. Nothing is blocked: the archivist goes on filing.
A ceiling warns at 80 and 100 percent of the month's estimate; it blocks nothing.
[exit 0]
$
```

```console
$ uv run python tools/archivist_priced.py status
Archivist 0.1.0 · home <scratch>/home-b · local only (127.0.0.1)
Model: the stand-in model (ARCHIVIST_ASSISTANT_PROVIDER=fake): no key, no outside call
1 Brain, 1 up on port 8767 · the archivist can file · nothing waits for you
This month so far, estimate: $0.0025 for 1 running Brain · OVER its ceiling: ledger (an estimate, not an invoice: archivist costs <project>)

NAME    SLUG    STATE    ADDRESS         ITEMS  INBOX  WAITING  MEMORY   PID
Ledger  ledger  running  127.0.0.1:8767  5      0      0        57.2 MB  3674966
[exit 0]
$
```

Over the ceiling, nothing is blocked: the archivist still files.

```console
$ uv run python tools/archivist_priced.py capture note ledger --title "Garden shed: paint" --text "Two coats of linseed paint."
Filed: « Garden shed: paint » in Resources › Garden · themes: garden
Receipt: « Garden shed: paint » classé dans Ressources › Garden.
Journal: created by owner; filed by the archivist
Item: 05113461dc474fe7   (archivist items show ledger 05113461dc474fe7)
[exit 0]
$
```

```console
$ uv run python tools/archivist_priced.py costs ceiling ledger none
Ledger: The monthly ceiling is removed. No ceiling set; this month's estimate so far is $0.0029.
A ceiling warns at 80 and 100 percent of the month's estimate; it blocks nothing.
[exit 0]
$
```

### The panel, 100 x 30

`uv run python tools/archivist_priced.py`, with no command, opens the panel. The keys were sent to the terminal; each block is its screen.

The list of Brains: the month's estimate of each running Brain, the total, and the ceiling's warning. Before the panel was opened the ceiling was set to 0.00275 again by the command (not shown); the note about the paint has since taken the month's estimate past it.

```text
 Archivist 0.1.0 · Brains                                                    local only · 127.0.0.1

 ╭─────────────────────╮ ╭──────────────────────╮ ╭──────────────────────╮ ╭──────────────────────╮
 │ System              │ │ Ports                │ │ Archivist            │ │ Waiting for you      │
 │ 1 of 1 Brain up     │ │ 8767                 │ │ can file             │ │ nothing waits        │
 │ 127.0.0.1 only      │ │ one per Brain        │ │ stand-in model       │ │                      │
 ╰─────────────────────╯ ╰──────────────────────╯ ╰──────────────────────╯ ╰──────────────────────╯

  This month so far, estimate: $0.0029 for 1 running Brain · OVER its ceiling: ledger

 Brain            State       Address         Items  Inbox  Waiting  Estimate    Memory    Up
 Ledger           ● running   127.0.0.1:8767  6      0      0        $0.0029 !!  57.3 MB   33 s

 ──────────────────────────────────────────────────────────────────────────────────────────────────
  Ledger · data in <scratch>/home-b/brains/ledger
  Address for agents: http://127.0.0.1:8767/mcp   pid 3674966
  OVER THE CEILING: this month's estimate is $0.0029, 104% of the $0.0027 ceiling. Nothing is
 ⏎ Open  ? Keys  n New project  x Stop  r Remove from list  e Environment  q Quit  ^t Theme
```

`Enter` opens the Brain:

```text
 Archivist 0.1.0 · Ledger                        ● running · 127.0.0.1:8767 · pid 3674966 · 57.3 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data  Costs
╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 ╭────────────────╮ ╭─────────────────╮ ╭────────────────╮ ╭─────────────────╮ ╭─────────────────╮
 │ 6 items        │ │ 0 in the Inbox  │ │ 5 places       │ │ 10 links        │ │ 0 waiting       │
 ╰────────────────╯ ╰─────────────────╯ ╰────────────────╯ ╰─────────────────╯ ╰─────────────────╯

 Places                                   Latest items
  Place                Kind      Items     Title                         Place        Changed
  Articles             resource  3         Garden shed: paint            Garden       2026-12-02
  Garden               resource  2         spelt                         Articles     2026-12-02
  Recipes              resource  1         Recipes: leek soup            Recipes      2026-12-02
  Getting started      resource  0         Winter pruning of apple tree  Articles     2026-12-02
  Inbox                inbox     0         starter                       Articles     2026-12-02
                                           Garden shed: the roof         Garden       2026-12-02

                                          Inbox: empty, everything is filed
                                           Title                         Type         Changed

 ? Keys  esc Back  1-8 Tabs  a Capture  x Stop  ^t Theme
```

`8`: the Costs tab, the last 30 days.

```text
 Archivist 0.1.0 · Ledger                        ● running · 127.0.0.1:8767 · pid 3674966 · 57.2 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data  Costs
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  OVER THE CEILING: this month's estimate is $0.0029, 104% of the $0.0027 ceiling. Nothing is
  blocked: the archivist goes on filing. g changes the ceiling.

 Estimate, not an invoice · today · 7 days · [30 days] · w changes the range
 Estimate        $0.0029 for the last 30 days · 31 model calls
 Tokens          2,679 read · 180 written
 Per item filed  estimate $0.0005 on average · 6 items filed
 No price        0 calls
 Month 2026-12   estimate $0.0029 of a $0.0027 ceiling · 104% · g changes it
 Per day         ·····························█
                 a bar a day, oldest first · tallest 12-02: estimate $0.0029
 By kind of use           Calls       Read  Written  Estimate  Share
 filing                       6        600      120   $0.0020    70%
 summary                      3        300       60   $0.0008    29%
 vectors                     22      1,779        0  <$0.0001     1%
 total                       31      2,679      180   $0.0029   100%
 By model                 Calls       Read  Written  Estimate  Share
 gpt-6-sol                    7        700      140   $0.0028    97%
 gpt-6-luna                   2        200       40  <$0.0001     1%
 text-embedding-3-small      22      1,779        0  <$0.0001     1%
 An estimate, not an invoice: the tokens the provider's answers reported, priced with a table
 kept in the code. Left out: calls that failed before an answer, calls whose model has no price
 in the table (counted apart), and what only the provider knows (its rounding, cached or
 discounted tokens, taxes).                                                                      ▆▆
 The model you chose files and summarises. Pictures are described by a small vision model and
 ? Keys  esc Back  1-8 Tabs  w Today, 7 or 30 days  g Monthly ceiling  x Stop  ^t Theme
```

`w`: today.

```text
 Archivist 0.1.0 · Ledger                        ● running · 127.0.0.1:8767 · pid 3674966 · 57.2 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data  Costs
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  OVER THE CEILING: this month's estimate is $0.0029, 104% of the $0.0027 ceiling. Nothing is
  blocked: the archivist goes on filing. g changes the ceiling.

 Estimate, not an invoice · [today] · 7 days · 30 days · w changes the range
 Estimate        $0.0029 for today · 31 model calls
 Tokens          2,679 read · 180 written
 Per item filed  estimate $0.0005 on average · 6 items filed
 No price        0 calls
 Month 2026-12   estimate $0.0029 of a $0.0027 ceiling · 104% · g changes it
 Per day         ███
                 a bar a day, oldest first · tallest 12-02: estimate $0.0029
 By kind of use           Calls       Read  Written  Estimate  Share
 filing                       6        600      120   $0.0020    70%
 summary                      3        300       60   $0.0008    29%
 vectors                     22      1,779        0  <$0.0001     1%
 total                       31      2,679      180   $0.0029   100%
 By model                 Calls       Read  Written  Estimate  Share
 gpt-6-sol                    7        700      140   $0.0028    97%
 gpt-6-luna                   2        200       40  <$0.0001     1%
 text-embedding-3-small      22      1,779        0  <$0.0001     1%
 An estimate, not an invoice: the tokens the provider's answers reported, priced with a table
 kept in the code. Left out: calls that failed before an answer, calls whose model has no price
 in the table (counted apart), and what only the provider knows (its rounding, cached or
 discounted tokens, taxes).                                                                      ▆▆
 The model you chose files and summarises. Pictures are described by a small vision model and
 ? Keys  esc Back  1-8 Tabs  w Today, 7 or 30 days  g Monthly ceiling  x Stop  ^t Theme
```

`w` again: the last 7 days.

```text
 Archivist 0.1.0 · Ledger                        ● running · 127.0.0.1:8767 · pid 3674966 · 57.2 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data  Costs
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  OVER THE CEILING: this month's estimate is $0.0029, 104% of the $0.0027 ceiling. Nothing is
  blocked: the archivist goes on filing. g changes the ceiling.

 Estimate, not an invoice · today · [7 days] · 30 days · w changes the range
 Estimate        $0.0029 for the last 7 days · 31 model calls
 Tokens          2,679 read · 180 written
 Per item filed  estimate $0.0005 on average · 6 items filed
 No price        0 calls
 Month 2026-12   estimate $0.0029 of a $0.0027 ceiling · 104% · g changes it
 Per day         ··················███
                 a bar a day, oldest first · tallest 12-02: estimate $0.0029
 By kind of use           Calls       Read  Written  Estimate  Share
 filing                       6        600      120   $0.0020    70%
 summary                      3        300       60   $0.0008    29%
 vectors                     22      1,779        0  <$0.0001     1%
 total                       31      2,679      180   $0.0029   100%
 By model                 Calls       Read  Written  Estimate  Share
 gpt-6-sol                    7        700      140   $0.0028    97%
 gpt-6-luna                   2        200       40  <$0.0001     1%
 text-embedding-3-small      22      1,779        0  <$0.0001     1%
 An estimate, not an invoice: the tokens the provider's answers reported, priced with a table
 kept in the code. Left out: calls that failed before an answer, calls whose model has no price
 in the table (counted apart), and what only the provider knows (its rounding, cached or
 discounted tokens, taxes).                                                                      ▆▆
 The model you chose files and summarises. Pictures are described by a small vision model and
 ? Keys  esc Back  1-8 Tabs  w Today, 7 or 30 days  g Monthly ceiling  x Stop  ^t Theme
```

`g`: the ceiling takes one number.

```text
 Archivist 0.1.0 · Ledger                        ● running · 127.0.0.1:8767 · pid 3674966 · 57.2 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data  Costs
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  OVER THE CEILING: this month's estimate is $0.0029, 104% of the $0.0027 ceiling. Nothing is
  blocked: the archivist goes on filing. g changes the ceiling.

 Estimate, n╭──────────────────────────────────────────────────────────────────────────╮
 Estimate   │                                                                          │
 Tokens     │  Monthly ceiling for Ledger                                              │
 Per item fi│                                                                          │
 No price   │  Now: $0.0027 a month. Dollars for one calendar month, for example 5,    │
 Month 2026-│  then Enter. « none » removes it.                                        │
 Per day    │  The panel warns when the month's estimate passes 80% and 100% of it. A  │
            │  warning only: nothing is blocked.                                       │
 By kind of │                                                                          │
 filing     │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
 summary    │  ▊  for example: 5                                                    ▎  │
 vectors    │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
 total      │                                                                          │
 By model   │                                                                          │
 gpt-6-sol  ╰──────────────────────────────────────────────────────────────────────────╯
 gpt-6-luna                   2        200       40  <$0.0001     1%
 text-embedding-3-small      22      1,779        0  <$0.0001     1%
 An estimate, not an invoice: the tokens the provider's answers reported, priced with a table
 kept in the code. Left out: calls that failed before an answer, calls whose model has no price
 in the table (counted apart), and what only the provider knows (its rounding, cached or
 discounted tokens, taxes).                                                                      ▆▆
 The model you chose files and summarises. Pictures are described by a small vision model and
 ⏎ Confirm  esc Cancel
```

`0.00198`, `Enter`: one line says what was set, the tab says the month is over it, and that nothing is blocked.

```text
 Archivist 0.1.0 · Ledger                        ● running · 127.0.0.1:8767 · pid 3674966 · 57.2 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data  Costs
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  The monthly ceiling is $0.0020. A ceiling warns at 80% and at 100% of the month's estimate;
  nothing is blocked.

  OVER THE CEILING: this month's estimate is $0.0029, 145% of the $0.0020 ceiling. Nothing is
  blocked: the archivist goes on filing. g changes the ceiling.

 Estimate, not an invoice · today · [7 days] · 30 days · w changes the range
 Estimate        $0.0029 for the last 7 days · 31 model calls
 Tokens          2,679 read · 180 written
 Per item filed  estimate $0.0005 on average · 6 items filed
 No price        0 calls
 Month 2026-12   estimate $0.0029 of a $0.0020 ceiling · 145% · g changes it
 Per day         ··················███
                 a bar a day, oldest first · tallest 12-02: estimate $0.0029
 By kind of use           Calls       Read  Written  Estimate  Share
 filing                       6        600      120   $0.0020    70%
 summary                      3        300       60   $0.0008    29%
 vectors                     22      1,779        0  <$0.0001     1%
 total                       31      2,679      180   $0.0029   100%
 By model                 Calls       Read  Written  Estimate  Share
 gpt-6-sol                    7        700      140   $0.0028    97%                             ▁▁
 gpt-6-luna                   2        200       40  <$0.0001     1%
 text-embedding-3-small      22      1,779        0  <$0.0001     1%
 An estimate, not an invoice: the tokens the provider's answers reported, priced with a table
 kept in the code. Left out: calls that failed before an answer, calls whose model has no price
 ? Keys  esc Back  1-8 Tabs  w Today, 7 or 30 days  g Monthly ceiling  x Stop  ^t Theme
```

`Esc`: the list of Brains says it too.

```text
 Archivist 0.1.0 · Brains                                                    local only · 127.0.0.1

 ╭─────────────────────╮ ╭──────────────────────╮ ╭──────────────────────╮ ╭──────────────────────╮
 │ System              │ │ Ports                │ │ Archivist            │ │ Waiting for you      │
 │ 1 of 1 Brain up     │ │ 8767                 │ │ can file             │ │ nothing waits        │
 │ 127.0.0.1 only      │ │ one per Brain        │ │ stand-in model       │ │                      │
 ╰─────────────────────╯ ╰──────────────────────╯ ╰──────────────────────╯ ╰──────────────────────╯

  This month so far, estimate: $0.0029 for 1 running Brain · OVER its ceiling: ledger

 Brain            State       Address         Items  Inbox  Waiting  Estimate    Memory    Up
 Ledger           ● running   127.0.0.1:8767  6      0      0        $0.0029 !!  57.2 MB   41 s

 ──────────────────────────────────────────────────────────────────────────────────────────────────
  Ledger · data in <scratch>/home-b/brains/ledger
  Address for agents: http://127.0.0.1:8767/mcp   pid 3674966
  OVER THE CEILING: this month's estimate is $0.0029, 145% of the $0.0020 ceiling. Nothing is
 ⏎ Open  ? Keys  n New project  x Stop  r Remove from list  e Environment  q Quit  ^t Theme
```

Back in the tab, `g` then `none`:

```text
 Archivist 0.1.0 · Ledger                        ● running · 127.0.0.1:8767 · pid 3674966 · 57.4 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data  Costs
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  OVER THE CEILING: this month's estimate is $0.0029, 145% of the $0.0020 ceiling. Nothing is
  blocked: the archivist goes on filing. g changes the ceiling.

 Estimate, n╭──────────────────────────────────────────────────────────────────────────╮
 Estimate   │                                                                          │
 Tokens     │  Monthly ceiling for Ledger                                              │
 Per item fi│                                                                          │
 No price   │  Now: $0.0020 a month. Dollars for one calendar month, for example 5,    │
 Month 2026-│  then Enter. « none » removes it.                                        │
 Per day    │  The panel warns when the month's estimate passes 80% and 100% of it. A  │
            │  warning only: nothing is blocked.                                       │
 By kind of │                                                                          │
 filing     │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
 summary    │  ▊  for example: 5                                                    ▎  │
 vectors    │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
 total      │                                                                          │
 By model   │                                                                          │
 gpt-6-sol  ╰──────────────────────────────────────────────────────────────────────────╯
 gpt-6-luna                   2        200       40  <$0.0001     1%
 text-embedding-3-small      22      1,779        0  <$0.0001     1%
 An estimate, not an invoice: the tokens the provider's answers reported, priced with a table
 kept in the code. Left out: calls that failed before an answer, calls whose model has no price
 in the table (counted apart), and what only the provider knows (its rounding, cached or
 discounted tokens, taxes).                                                                      ▆▆
 The model you chose files and summarises. Pictures are described by a small vision model and
 ⏎ Confirm  esc Cancel
```

```text
 Archivist 0.1.0 · Ledger                        ● running · 127.0.0.1:8767 · pid 3674966 · 57.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data  Costs
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  The monthly ceiling is removed. A ceiling warns at 80% and at 100% of the month's estimate;
  nothing is blocked.

 Estimate, not an invoice · today · 7 days · [30 days] · w changes the range
 Estimate        $0.0029 for the last 30 days · 31 model calls
 Tokens          2,679 read · 180 written
 Per item filed  estimate $0.0005 on average · 6 items filed
 No price        0 calls
 Month 2026-12   estimate $0.0029 · no ceiling: g sets one
 Per day         ·····························█
                 a bar a day, oldest first · tallest 12-02: estimate $0.0029
 By kind of use           Calls       Read  Written  Estimate  Share
 filing                       6        600      120   $0.0020    70%
 summary                      3        300       60   $0.0008    29%
 vectors                     22      1,779        0  <$0.0001     1%
 total                       31      2,679      180   $0.0029   100%
 By model                 Calls       Read  Written  Estimate  Share
 gpt-6-sol                    7        700      140   $0.0028    97%
 gpt-6-luna                   2        200       40  <$0.0001     1%
 text-embedding-3-small      22      1,779        0  <$0.0001     1%
 An estimate, not an invoice: the tokens the provider's answers reported, priced with a table
 kept in the code. Left out: calls that failed before an answer, calls whose model has no price
 in the table (counted apart), and what only the provider knows (its rounding, cached or
 discounted tokens, taxes).                                                                      ▆▆
 The model you chose files and summarises. Pictures are described by a small vision model and
 ? Keys  esc Back  1-8 Tabs  w Today, 7 or 30 days  g Monthly ceiling  x Stop  ^t Theme
```

### The panel, 80 x 24

The same tab in a terminal of 80 columns by 24 lines.

```text
 Archivist 0.1.0 · Ledger    ● running · 127.0.0.1:8767 · pid 3674966 · 57.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data  Costs
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━╺━━━━━━━━━━━━━━━

  The monthly ceiling is removed. A ceiling warns at 80% and at 100% of the
  month's estimate; nothing is blocked.

 Estimate, not an invoice · today · 7 days · [30 days] · w changes the range
 Estimate        $0.0029 for the last 30 days · 31 model calls
 Tokens          2,679 read · 180 written
 Per item filed  estimate $0.0005 on average · 6 items filed
 No price        0 calls
 Month 2026-12   estimate $0.0029 · no ceiling: g sets one
 Per day         ·····························█
                 a bar a day, oldest first · tallest 12-02: estimate $0.0029
 By kind of use           Calls       Read  Written  Estimate  Share
 filing                       6        600      120   $0.0020    70%         ▅▅
 summary                      3        300       60   $0.0008    29%
 vectors                     22      1,779        0  <$0.0001     1%
 total                       31      2,679      180   $0.0029   100%
 By model                 Calls       Read  Written  Estimate  Share
 gpt-6-sol                    7        700      140   $0.0028    97%
 gpt-6-luna                   2        200       40  <$0.0001     1%
 ? Keys  esc Back  1-8 Tabs  w Today, 7 or 30 days  g Monthly ceiling  x Stop  ^
```

`Page Down`: what the estimate leaves out, and the day the prices were read.

```text
 Archivist 0.1.0 · Ledger    ● running · 127.0.0.1:8767 · pid 3674966 · 57.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data  Costs
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━╺━━━━━━━━━━━━━━━
 Per day         ·····························█
                 a bar a day, oldest first · tallest 12-02: estimate $0.0029
 By kind of use           Calls       Read  Written  Estimate  Share
 filing                       6        600      120   $0.0020    70%
 summary                      3        300       60   $0.0008    29%
 vectors                     22      1,779        0  <$0.0001     1%
 total                       31      2,679      180   $0.0029   100%         ▃▃
 By model                 Calls       Read  Written  Estimate  Share
 gpt-6-sol                    7        700      140   $0.0028    97%
 gpt-6-luna                   2        200       40  <$0.0001     1%
 text-embedding-3-small      22      1,779        0  <$0.0001     1%
 An estimate, not an invoice: the tokens the provider's answers reported,
 priced with a table kept in the code. Left out: calls that failed before an
 answer, calls whose model has no price in the table (counted apart), and
 what only the provider knows (its rounding, cached or discounted tokens,
 taxes).
 The model you chose files and summarises. Pictures are described by a small
 vision model and vectors are made by a vector model, whatever the choice:
 they show as their own lines.
 Prices read on 2026-11-06, kept in archivist/assistant/llm.py.
 ? Keys  esc Back  1-8 Tabs  w Today, 7 or 30 days  g Monthly ceiling  x Stop  ^
```

`?` lists the keys the last line cannot hold.

```text
 Archivist 0.1.0 · Ledger    ● running · 127.0.0.1:8767 · pid 3674966 · 57.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data  Costs
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━╺━━━━━━━━━━━━━━━
 Per day         ·····························█
                 a bar a day, oldest first · tallest 12-02: estimate $0.0029
 B╭──────────────────────────────────────────────────────────────────────────╮
 f│                                                                          │
 s│  Keys · Ledger                                                           │
 v│                                                                          │
 t│      esc  Back                                                           │▃
 B│      1-8  Tabs                                                           │
 g│        w  Today, 7 or 30 days                                            │
 g│        g  Monthly ceiling                                                │
 t│        x  Stop                                                           │
 A│       ^t  Theme                                                          │
 p│                                                                          │
 a│                                                                          │
 w╰──────────────────────────────────────────────────────────────────────────╯
 taxes).
 The model you chose files and summarises. Pictures are described by a small
 vision model and vectors are made by a vector model, whatever the choice:
 they show as their own lines.
 Prices read on 2026-11-06, kept in archivist/assistant/llm.py.
 esc Close
```

`Esc`, `1`, `a`: capture.

```text
 Archivist 0.1.0 · Ledger    ● running · 127.0.0.1:8767 · pid 3674966 · 57.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data  Costs
╸━╭──────────────────────────────────────────────────────────────────────────╮━━
  │                                                                          │
 ╭│  Give something to Ledger                                                │
 ││                                                                          │
 ╰│  What is it? The archivist files it at once: your own capture needs no   │
  │  approval.                                                               │
 P│  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
  │  ▊ note    a note typed here                                          ▎  │
  │  ▊ file    a file of this computer, by its path                       ▎  │
  │  ▊ folder  a folder: every file it holds that the engine can read     ▎  │
  │  ▊ url     a web address: the engine fetches the page                 ▎  │
  │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
  │                                                                          │
  │                                                                          │
  │                                                                          │
  │  ↑ ↓ choose · Enter confirm · Esc close                                  │
  │                                                                          │
  ╰──────────────────────────────────────────────────────────────────────────╯

                                                                ▍
 esc Back, or close
```

A file: the dialog says which folder the panel is in.

```text
 Archivist 0.1.0 · Ledger    ● running · 127.0.0.1:8767 · pid 3674966 · 57.5 MB
 O╭──────────────────────────────────────────────────────────────────────────╮
╸━│                                                                          │━━
  │  Give something to Ledger                                                │
 ╭│                                                                          │
 ││  A file of this computer: its path, then Enter. The engine reads it and  │
 ╰│  keeps a copy as the original.                                           │
  │                                                                          │
 P│  You are in: <repository>                            │
  │  A path that is not whole is taken from there; ~ is your home folder.    │
  │                                                                          │
  │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
  │  ▊  for example: ~/notes/sourdough.md                                 ▎  │
  │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
  │                                                                          │
  │                                                                          │
  │                                                                          │
  │  The engine reads: .csv .docx .gif .htm .html .jpeg .jpg .json .log      │
  │  .markdown .md .org .pdf .png .rst .txt .webp · 15 MB at most.           │
  │  Enter confirm · Esc back to the choice                                  │
  │                                                                          │
  ╰──────────────────────────────────────────────────────────────────────────╯
                                                                ▍
 esc Back, or close
```

### The end

```console
$ uv run python tools/archivist_priced.py projects stop ledger
Ledger: stopped (pid 3674966). Port 8767 is free; its data stays in <scratch>/home-b/brains/ledger
[exit 0]
$
```

The local page server:

```console
$ kill %1
[exit 0]
$
```

## What the PDF, the DOCX and the picture became

All three were taken by `archivist capture file` with the stand-in model, on the first try; nothing had to be fixed.

| Given | What the engine did | The item | Found again by |
|---|---|---|---|
| a PDF of one page with a text layer | read its text with the PDF library of the lock file, kept the file as the original (byte for byte, under `originals/`), asked the model for a summary, computed vectors | « orchard » (the file's name: the stand-in keeps titles), filed in Resources › Articles; its text is the summary, the address of the source and the themes | the words of the PDF itself (« crossing branches »): a result that says « document » |
| a DOCX of four paragraphs | read `word/document.xml` (the engine's own reader, no library), kept the original, summary, vectors | « bread », filed in Resources › Articles; its text is the summary | the words of the document (« rye flour ») |
| a PNG of 320 x 200 | kept the original, asked the vision model for a description (one call, kind « picture », model `gpt-4o-mini`), no summary call: the description is the item's text | « shed-plan », filed in Resources › Articles; its text is « Image: shed-plan.png » and the description | |

What this trial does not show, because the stand-in cannot: what a real model writes as a summary or sees in a
picture (the stand-in answers the same sentence for every picture); a PDF with no text layer (pages that are
pictures: the engine then needs a local reader such as Tesseract, or the vision model, one call per page); a large
PDF; a DOCX with tables, footnotes or pictures (the reader takes the paragraphs' text only); a `.doc`, which the
engine does not read. The sentences the engine itself writes in a picture's item (its first line, and the line that
stands for a description when there is no model) are in French.

## What the run showed

- With the stand-in alone the tab and the command say « the stand-in model: calls counted, no price applied » and
  draw the days from the numbers of calls, so that a Brain without a real key does not show an empty screen.
- A file captured is one summary, one filing, and five to eight vector calls with the stand-in (its passages, the
  item, the words searched before the filing, the item again after it). The vectors are 1 to 2 percent of the
  estimate here; with a real model the proportions are the provider's.
- After the model was changed to `gpt-6-luna`, the next file gave exactly two calls with that model (the summary
  and the filing) and none more with `gpt-6-sol`.
- Over the ceiling, a note was captured and filed as usual.
- At 80 columns the top of the tab (the estimate, the month, the bars, the table by kind) is on the first screen;
  the table by model and the note are one `Page Down` away.
