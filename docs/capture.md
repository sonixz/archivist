# Capture

Guide: how the owner gives a Brain something to keep, without an agent, and what the engine does
with it. The records of the runs that tried it are [manager-loop-005-run.md](manager-loop-005-run.md)
and, for a PDF, a DOCX and a picture, [manager-loop-007-run.md](manager-loop-007-run.md).

![The result of a capture: where the archivist filed the note, and who the journal names](../devlog/img/loop-005-result-note.png)

## In the panel

In a Brain, on **Overview** or **Library**, `a` opens the dialog. One choice, one field:

| What | The field | What the engine does |
|---|---|---|
| **a note** | a title (optional: the first line is used) and the text; `Ctrl+S` gives it | makes the item with your text |
| **a file** | its path on this computer | reads it (`.md .txt .pdf .docx .html .csv .json` and a few more, pictures included; 15 MB at most; the dialog lists them), keeps a copy as the **original** under `<Brain's folder>/originals/`, makes an item |
| **a folder** | its path | the manager counts what it holds first and shows it; after `y`, every readable file is given one after the other, with a line each; `x` stops after the file under way, and what was taken stays |
| **a web address** | `http://` or `https://` | fetches the page (the one call of a capture that leaves your computer), keeps it as the original, makes an item with its title |

For a file or a folder the dialog says **which folder you are in**: the folder the panel was
started from, written in full (« You are in: … »; shortened in its middle with « … » when it is
longer than the window, its end kept). A path that is not whole (`notes/sourdough.md`,
`./notes`) is taken from there, and `~` is your home folder. The dialog makes the path whole
before anything is sent: the engine is another process, started in the Brain's own folder, and a
relative path would mean something else to it. The field starts empty, so that a whole path can
be typed or pasted as it is.

![The capture of a file: the dialog says which folder a relative path is taken from](../devlog/img/loop-007-capture-file.png)

Then the archivist files the item, exactly as it files what agents propose, and the window says
what happened: **filed** in which place (and whether the place is new), with which themes, in
the archivist's own sentence; or **kept in the Inbox** with the archivist's question, or because
the Brain has no model yet; or **already there** when the engine has read the same text before;
or **not taken**, in one line that says what was wrong. Enter opens the item in the Library.

## As commands

Each takes `--json`; the options and exit codes are in [commands.md](commands.md).

```bash
uv run archivist capture note research --title "Garden compost" --text "Compost needs air and water."
uv run archivist capture note research < draft.txt          # the text from standard input (a file, or a pipe)
uv run archivist capture file research ~/notes/sourdough.md
uv run archivist capture folder research ~/notes --dry-run  # the count, and what would not be taken; takes nothing
uv run archivist capture folder research ~/notes            # counts, asks, then one line per file (--yes: do not ask)
uv run archivist capture url research https://example.org/page
```

```text
$ uv run archivist capture note research --title "Garden compost" --text "Compost needs air and water."
Filed: « Garden compost » in Resources › Garden (a new place) · themes: garden
Receipt: « Garden compost » classé dans Ressources › Garden. Nouvelle place créée.
Journal: created by owner; filed by the archivist
Item: 5f0c2a9d4b7e4c11   (archivist items show research 5f0c2a9d4b7e4c11)
```

A relative path is taken from the folder the command is run in, as any command does, and `~`
is the home folder: `archivist capture file research notes/sourdough.md` and
`archivist capture folder research notes` send the engine the whole path. The answer names it in
full (`given` in `--json`).

That is the stand-in model's answer; a real model writes its own receipt. The archivist's
receipts are in French for now.

## What to know, as it is today

- **Your capture needs no approval.** Only agents propose. It still has an author: the journal
  says `created` by `owner`, then `filed` by the archivist, and the item says « Captured by
  you ».
- **The text of an item made from a file or a page is a summary** written by the model, with the
  address of the source; without a model it is the first 600 characters. Search still finds the
  words of the document itself (such a result says « document »), the original is kept byte for
  byte, and the item says where.
- **With no model, nothing is lost:** the capture stays in the Inbox and the window says why.
  When a key is saved it is filed, with no restart.
- **A duplicate is detected for files and pages** (the same text, whatever the name or the
  address), not for notes: the same note typed twice is two items.
- **A folder never starts by itself:** the count comes first (how many files, which ones would
  not be taken and why). Each file is two model calls with your key (a summary, then the
  filing, both with the model you chose) and a few vector calls; the count gives no estimate
  beforehand, the Costs tab and `archivist costs` say afterwards what they added up to. Hidden files and links are left out; a
  folder of more than 5,000 files is refused: give a subfolder.
- **Paths are not confined.** The engine reads any file you can read: that is your own act on
  your own machine, and one more reason not to expose the engine on a network.
- **Local and private addresses are refused** by the engine (`127.0.0.1`, `localhost`,
  `192.168.…`, a name that does not resolve): it fetches public addresses only. The first
  address is what is checked: a public page that redirects elsewhere is followed.
- **A long note that repeats the same words is slow to file** (a note of 150,000 characters made
  of one repeated sentence took 109 seconds with the stand-in model): the engine's search for
  related items is what takes the time. The window counts the seconds and stays usable
  meanwhile.

## What was tried, and what was not

The commands were run with the stand-in model and with the real model; the panel's dialog with
the stand-in only. The tests fetch pages served on the same computer, never an outside address.
A PDF with a text layer, a DOCX and a picture were given to `archivist capture file` with the
stand-in model in Loop 007, and each became an item
([manager-loop-007-run.md](manager-loop-007-run.md) says what each became). Not tried: what a
real model writes of them, a PDF whose pages are pictures, a large file, a folder of hundreds of
files. [STATUS.md](../STATUS.md) has the full list.
