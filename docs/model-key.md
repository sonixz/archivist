# The model key

The archivist needs a model to file what arrives: what agents propose over MCP and what you
capture yourself. The key is yours, from your own account with the provider, one key per Brain.
Agents never see it: they connect with tokens of their own (see [mcp.md](mcp.md)).

Today there is one provider: OpenAI's API. Without a key nothing is lost: items are created, wait
in the Inbox, and are filed when a key arrives.

## What the key is used for

Read in the code of this repository (`archivist/assistant/llm.py`, `archivist/assistant/core.py`,
`archivist/sources/core.py`, `archivist/api/key_routes.py`):

| Use | When | Model | Call |
|---|---|---|---|
| File an item: place, themes, links | each proposal approved, each capture | `gpt-6-sol`, or the one you chose; `gpt-4o-mini` if that one fails | `POST /v1/chat/completions` |
| Summarise a document | each file or web page captured | `gpt-4o` (fixed today, whatever model you chose) | `POST /v1/chat/completions` |
| Vectors, for search by meaning and related items | each item, each document | `text-embedding-3-small` | `POST /v1/embeddings` |
| Describe a picture | a captured image | `gpt-4o-mini` | `POST /v1/chat/completions` |
| Check the key | when you save or test it | the filing model | `GET /v1/models/{model}` (free) |
| List the models the key may use | when you change the model | | `GET /v1/models` (free) |

Every call goes to `https://api.openai.com/v1`, from your machine, with your key. Nothing else
leaves, except the fetch of a web address you capture.

## Make a key

1. Sign in to the provider's console and open the page of API keys:
   <https://platform.openai.com/api-keys>. The account needs a payment method or credit: the
   check of a key is free, the filing is not.
2. Create a key. If you use projects, make one for Archivist: its usage and its limits then
   stand apart from the rest.
3. **If you restrict the key**, it must be allowed to:
   - write to the model endpoints it uses: chat completions and embeddings;
   - read the list of models (the check of the key and the choice of a model use it).

   A key restricted to something else is refused or half-works: the check passes and the
   filing fails, or the reverse.
4. **If the project limits which models may be used**, allow the four of the table:
   `gpt-6-sol`, `gpt-4o-mini`, `gpt-4o`, `text-embedding-3-small`. If you pick another filing
   model (below), allow that one too. A missing model shows as « the key works, but the model …
   is not available to this account (404) ».
5. Set a monthly limit on the project if the console offers one: a folder of many files is two
   model calls per file.

The names of the console's pages and options are the provider's and change; the steps above were
written from the calls the engine makes, not checked click by click.

## Give it to a Brain

In the panel: enter the Brain, `2` (Archivist), then `k`. The key shows as dots, the provider
checks it before it is kept, and nothing shows it again.

As a command, the key is read from the keyboard or from standard input, never from an argument:

```bash
uv run archivist key set research            # asks, without echo
uv run archivist key status research         # where the model comes from, never the key
uv run archivist key test research           # asks the provider again
uv run archivist key remove research
```

It is kept in a file of that Brain's folder that only your user can read
(`<home>/brains/<project>/secrets/`). The manager never opens that file. An engine can also take
the key from the environment variable `OPENAI_API_KEY`, set before it starts; a key saved in the
Brain wins.

What the answers mean:

| Answer | Meaning |
|---|---|
| accepted | the provider knows the key and the filing model |
| refused (401) | the key is wrong or was copied in part; nothing is saved |
| no access (403) | the key exists but its permissions do not cover the call; nothing is saved |
| model not available (404) | the key is good, the project does not allow the filing model |
| quota or rate limit (429) | billing or limits on the provider's side |
| could not reach the provider | the key is kept **unchecked**, and the panel says so |

## Choose the model that files

In the Archivist tab, `m`; or `uv run archivist key model research`. The choices offered are
`gpt-4o-mini`, `gpt-4o`, `gpt-6-luna`, `gpt-6-sol` and `gpt-6-astra`. The default, `gpt-6-sol`,
is the one the filing was measured with ([quality/results.md](../quality/results.md)).

This choice changes the filing only. Summaries of documents, vectors and pictures keep the models
of the table above.

## What it costs

By the engine's own price table and one measured run of 26 items: about half a cent per item
filed with `gpt-6-sol` ([quality/results.md](../quality/results.md)). A captured file or page
adds a summary and vectors. The Archivist tab shows the tokens used and an estimate; the
provider's invoice is the only exact figure, and the two were never compared.
