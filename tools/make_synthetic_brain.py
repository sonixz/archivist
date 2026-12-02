#!/usr/bin/env python3
"""Makes a synthetic Brain of N items in a NEW data folder, for measures of scale (tools/measure_scale.py).

    uv run python tools/make_synthetic_brain.py /tmp/brain-1000 --items 1000 --seed 1

The items are invented here from word lists: twelve topics, English and French, from one sentence to about 4,000
characters, some typed (recipes with fields, about 3 %), some linked ([[wikilinks]] and links like the archivist's), each with
its tags. No owner data, no network, no model: the same seed gives the same Brain (ids and dates apart).

Everything is written with the engine's own functions, so the data is what the engine would write:
- the folder and the schema by `archivist.api.server.prepare` (the twenty migrations);
- places by `brain.create_space`, items by `brain.create_note`, typed fields by `types.set_props`, what the
  archivist records by `archivist.save_meta`;
- a share of the items (`--proposed`, 30 % by default) enters by the real door instead: `proposals.propose` from a
  trusted client, filed by the fake model, journaled; the duplicate check of a proposal reads those rows;
- vectors come from the fake model (`FakeChat.embed`: 64 numbers, a bag of words). With `--vectors engine` (default)
  they are stored by `meaning.store_notes`, which also computes each item's related ideas, as the engine's worker
  does; with `--vectors direct` they are written with `meaning.pack` and the same SQL statement, without the related
  ideas (much faster on a large Brain: say so when you publish a figure); with `--vectors none` the engine computes
  them itself at its first start.

It refuses a folder that already holds a database, and never touches another one.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

# topic: (place name, kind of place, language, words)
TOPICS = [
    ("Postgres", "resource", "en", "index vacuum replica query planner connection pool transaction lock migration "
     "partition backup latency schema constraint deadlock checkpoint"),
    ("Deployments", "area", "en", "release rollback canary pipeline container image registry health probe secret "
     "region volume restart timeout capacity budget"),
    ("Observability", "resource", "en", "metric trace log alert dashboard sampling cardinality histogram latency "
     "error budget incident pager threshold retention"),
    ("Onboarding guide", "project", "en", "newcomer checklist laptop access mentor first week repository review "
     "glossary handbook questions feedback schedule"),
    ("Security", "area", "en", "token rotation audit permission least privilege secret scanner dependency patch "
     "threat boundary encryption session expiry"),
    ("Search quality", "project", "en", "ranking recall precision embedding synonym stemming snippet relevance "
     "judgment query intent evaluation baseline"),
    ("Cuisine", "area", "fr", "recette four cuisson légumes sauce pâte farine beurre épices mijoter saison marché "
     "dessert bouillon portion"),
    ("Jardin", "area", "fr", "semis tomates compost arrosage taille paillis récolte serre sol engrais printemps "
     "automne graines rangs ombre"),
    ("Finances", "area", "fr", "budget facture impôt épargne dépense trimestre remboursement taux échéance compte "
     "prévision assurance loyer"),
    ("Voyage au Portugal", "project", "fr", "billets train hébergement itinéraire valise musée plage réservation "
     "passeport quartier marché départ retour"),
    ("Lectures", "resource", "fr", "livre chapitre auteur citation résumé idée essai roman bibliothèque notes "
     "relecture thèse argument"),
    ("Atelier vélo", "resource", "fr", "chaîne dérailleur freins pneu roue graisse clé réglage câble selle "
     "éclairage entretien crevaison"),
]
OPENERS = {"en": ["A note on", "What we learned about", "Decision:", "Checklist for", "Why we changed", "How to handle",
                  "Meeting notes:", "Reminder about", "Open question on", "Postmortem:"],
           "fr": ["Note sur", "Ce qu'on a appris sur", "Décision :", "Liste pour", "Pourquoi on a changé", "Comment gérer",
                  "Notes de réunion :", "Rappel sur", "Question ouverte sur", "Bilan :"]}
FILLERS = {"en": "the team agreed that we should keep it simple because every change must be measured before and after "
                 "and nobody wants to repeat last quarter when it took two days to find out what went wrong".split(),
           "fr": "on a convenu de garder ça simple parce que chaque changement doit être mesuré avant et après et "
                 "personne ne veut revivre le trimestre dernier où il a fallu deux jours pour comprendre".split()}
LENGTHS = [(0.45, (8, 40)), (0.35, (60, 200)), (0.15, (250, 450)), (0.05, (550, 700))]  # share, words


def sentence(rng: random.Random, words: list[str], filler: list[str], n: int) -> str:
    out = [rng.choice(words) if rng.random() < 0.35 else rng.choice(filler) for _ in range(n)]
    return " ".join(out).capitalize() + "."


def make_item(rng: random.Random, i: int) -> dict:
    place, kind, lang, vocab = TOPICS[rng.randrange(len(TOPICS))]
    words, filler = vocab.split(), FILLERS[lang]
    title = f"{rng.choice(OPENERS[lang])} {rng.choice(words)} {rng.choice(words)} {i:05d}"
    r, total = rng.random(), 0.0
    span = LENGTHS[-1][1]
    for share, s in LENGTHS:
        total += share
        if r < total:
            span = s
            break
    left = rng.randint(*span)
    paragraphs = []
    while left > 0:
        n = min(left, rng.randint(6, 22))
        paragraphs.append(sentence(rng, words, filler, n))
        left -= n
    body = ""
    for k, s in enumerate(paragraphs):
        body += s + ("\n\n" if (k + 1) % 4 == 0 else " ")
    return {"title": title, "body": body.strip(), "place": place, "kind": kind, "lang": lang,
            "tags": [words[rng.randrange(len(words))].lower() for _ in range(rng.randint(1, 2))]}


def build(home: Path, items: int, seed: int, proposed: float, vectors: str, progress: bool = True) -> dict:
    os.environ["ARCHIVIST_ASSISTANT_PROVIDER"] = "fake"   # FakeChat everywhere: nothing here can reach a network
    os.environ.pop("ARCHIVIST_FAKE_TITLES", None)
    from archivist import brain, database
    from archivist.api.server import prepare
    from archivist.assistant.llm import FakeChat
    from archivist.brain import archivist, meaning, types
    from archivist.events import utc_now
    from archivist.mcp import proposals, server
    from archivist.paths import Layout
    from archivist.sources.core import embeddings_model

    layout = Layout(home)
    if layout.database.exists():
        raise SystemExit(f"make_synthetic_brain: {layout.database} already exists: give a new folder "
                         "(this tool never writes into an existing Brain)")
    if home.exists() and any(home.iterdir()):
        raise SystemExit(f"make_synthetic_brain: {home} is not empty: give a new folder")
    rng = random.Random(seed)
    fake = FakeChat()
    t0 = time.monotonic()
    prepare(layout)
    conn = database.connect(layout.database)
    counts = {"items": 0, "proposed": 0, "typed": 0, "wikilinks": 0, "links": 0, "en": 0, "fr": 0}
    times: dict[str, float] = {}
    try:
        brain.ensure_inbox(conn)
        database.set_setting(conn, "ui_language", "en")
        places = {name: brain.create_space(conn, name, kind)["id"] for name, kind, _, _ in TOPICS}
        client = server.create_client(conn, "synthetic agent", "propose_items")
        conn.execute("UPDATE mcp_clients SET direct = 1 WHERE id = ?", (client["id"],))
        conn.commit()
        made: list[tuple[str, str]] = []  # (id, title)
        for i in range(items):
            it = make_item(rng, i)
            body = it["body"]
            if made and rng.random() < 0.15:  # a wikilink to an earlier item: the engine turns it into a link
                body += f"\n\nSee [[{made[rng.randrange(len(made))][1]}]]."
                counts["wikilinks"] += 1
            body += "\n\n" + " ".join("#" + t for t in dict.fromkeys(it["tags"]))
            typed = it["place"] == "Cuisine" and rng.random() < 0.4  # recipes: about 3 % of the Brain
            fields = {"servings": rng.randint(2, 8), "ingredients": [f"{rng.randint(1, 500)} g de {w}" for w in
                                                                   rng.sample(TOPICS[6][3].split(), 3)]} if typed else None
            if rng.random() < proposed:
                # the real door: a trusted client proposes, the fake archivist files it (the place's name is in the
                # text, so the fake picks that place), the journal and the proposal row are written
                proposals._recent.clear()  # the limit of 60 a minute is for clients on the wire, not for this tool
                args = {"title": it["title"], "content": f"{body}\n\n({it['place']})", "reason": "synthetic data",
                        "source": f"https://example.com/synthetic/{i}"}
                if typed:
                    args.update(type="recipe", fields=fields)
                out = proposals.propose(conn, client, "item", args, fake)
                if out["status"] != "applied":
                    raise SystemExit(f"make_synthetic_brain: item {i} was not applied: {out}")
                note_id = out["item"]
                counts["proposed"] += 1
            else:
                note = brain.create_note(conn, it["title"], body, places[it["place"]], kind="note",
                                         source="typed" if rng.random() < 0.7 else "import")
                note_id = note["id"]
                archivist.save_meta(conn, note_id, item_type="note", language=it["lang"], themes=it["tags"], filed=1,
                                    confidence=0.9, key_points=[], entities={},
                                    receipt=f"“{it['title']}” filed in {it['place']}.")
                if typed:
                    types.set_props(conn, note_id, "recipe", fields, merge=False)
                if made and rng.random() < 0.10:  # a link like the archivist's
                    conn.execute("INSERT OR IGNORE INTO links (from_note, to_note, kind, created_by, created_at)"
                                 " VALUES (?, ?, 'related', 'assistant', ?)",
                                 (note_id, made[rng.randrange(len(made))][0], utc_now()))
                    counts["links"] += 1
            counts["typed"] += 1 if typed else 0
            counts[it["lang"]] += 1
            counts["items"] += 1
            made.append((note_id, it["title"]))
            if (i + 1) % 200 == 0:
                conn.commit()
                if progress:
                    print(f"  {i + 1} items, {time.monotonic() - t0:.0f} s", file=sys.stderr, flush=True)
        conn.commit()
        times["items_s"] = round(time.monotonic() - t0, 1)

        t1 = time.monotonic()
        model = embeddings_model(conn)
        if vectors != "none":
            done = 0
            while True:
                rows = [dict(r) for r in meaning.pending_notes(conn, model, 64)]
                if not rows:
                    break
                vecs, error = meaning.call_embed(fake, model, rows)
                if vectors == "engine":
                    meaning.store_notes(conn, model, rows, vecs, error)
                else:  # the statement of meaning.store_notes, without refresh_related
                    now = utc_now()
                    for r, v in zip(rows, vecs or []):
                        conn.execute("INSERT INTO note_embeddings (note_id, model, content_hash, embedding, updated_at)"
                                     " VALUES (?, ?, ?, ?, ?) ON CONFLICT (note_id) DO UPDATE SET model = excluded.model,"
                                     " content_hash = excluded.content_hash, embedding = excluded.embedding,"
                                     " updated_at = excluded.updated_at",
                                     (r["id"], model, meaning._hash(r["title"], r["body"]), meaning.pack(v), now))
                    database.set_setting(conn, "embeddings_status", {"available": True, "model": model, "checked_at": now})
                conn.commit()
                done += len(rows)
                if progress and done % 640 == 0:
                    print(f"  {done} vectors, {time.monotonic() - t1:.0f} s", file=sys.stderr, flush=True)
        times["vectors_s"] = round(time.monotonic() - t1, 1)
        summary = {"folder": str(home), "seed": seed, "vectors": vectors, **counts,
                   "places": len(places), "notes_in_database": conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0],
                   "links_in_database": conn.execute("SELECT COUNT(*) FROM links").fetchone()[0],
                   "vectors_in_database": conn.execute("SELECT COUNT(*) FROM note_embeddings").fetchone()[0],
                   "related_pairs": conn.execute("SELECT COUNT(*) FROM note_related").fetchone()[0],
                   "characters": conn.execute("SELECT COALESCE(SUM(LENGTH(body)), 0) FROM notes").fetchone()[0],
                   "longest": conn.execute("SELECT COALESCE(MAX(LENGTH(body)), 0) FROM notes").fetchone()[0],
                   **times, "total_s": round(time.monotonic() - t0, 1)}
    finally:
        conn.close()
    (home / "synthetic.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Make a synthetic Brain in a new data folder.")
    parser.add_argument("folder", type=Path, help="a NEW data folder (what ARCHIVIST_HOME will point at)")
    parser.add_argument("--items", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--proposed", type=float, default=0.3,
                        help="share of the items that enter by proposals.propose and the fake archivist (default 0.3)")
    parser.add_argument("--vectors", choices=("engine", "direct", "none"), default="engine",
                        help="engine: meaning.store_notes (with related ideas); direct: vectors only; none")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    if args.items < 1 or not 0 <= args.proposed <= 1:
        parser.error("--items must be at least 1 and --proposed between 0 and 1")
    summary = build(args.folder.resolve(), args.items, args.seed, args.proposed, args.vectors, progress=not args.quiet)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
