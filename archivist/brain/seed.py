"""First-run content. A new Brain starts almost empty (Loop 9): the Inbox and a short
Getting started guide. Its places and themes grow from what you put in it.

ARCHIVIST_SEED=none starts with the Inbox alone. The older demo seed (English welcome notes plus preset
areas such as Famille and Santé) is kept for the tests only: ARCHIVIST_SEED=demo, or seed_all() in tests.

The guide was in French and described the desktop app until 2026-12-23. A Brain that still holds that one
exactly as it was written gets the guide of today in its place, once (replace_french_guide).
"""
from __future__ import annotations

import sqlite3
import uuid

from archivist import brain, database, env
from archivist.events import utc_now

WELCOME = [
    ("Welcome to your Second Brain", "idea",
     "This is your space to think. Every note is a star in your graph.\n\n"
     "Start with [[Capture a thought]], then see how [[Links make constellations]].\n"
     "The engine underneath is visible any time in the [[Engine room]].\n\n#start"),
    ("Capture a thought", "note",
     "Type in the capture bar at the bottom and press Enter.\n"
     "The thought lands in your Inbox and appears in the graph. Sort it later.\n\n#start #capture"),
    ("Links make constellations", "note",
     "Write [[double brackets]] around the title of another note to link them.\n"
     "Write #tags to group ideas. Links and tags become lines in the graph.\n\n"
     "Back to [[Welcome to your Second Brain]].\n\n#start"),
    ("Engine room", "reference",
     "The System Console shows what really runs: the local API, the database,\n"
     "the Python environment and storage. Everything stays on this computer.\n\n#system"),
]


def seed_if_empty(conn: sqlite3.Connection) -> bool:
    brain.ensure_inbox(conn)
    if database.get_setting(conn, "seeded_v1"):
        return False
    if conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0] == 0:
        space = brain.create_space(conn, "Getting started", "resource", color="#ffd6a5", icon="spark")
        for title, kind, body in WELCOME:
            brain.create_note(conn, title, body, space["id"], kind=kind, source="seed")
    database.set_setting(conn, "seeded_v1", True)
    return True


def seed_all(conn: sqlite3.Connection) -> None:
    from archivist.brain.structure import seed_structure

    seed_if_empty(conn)
    seed_structure(conn)


GUIDE = [
    ("Welcome to this memory", "idea",
     "This memory is for your agents. They bring what they learn while they work; the archivist reads it, files it "
     "in the right place and links it to what is already here. You read, you ask, you decide.\n\n"
     "1. [[How an agent writes here]]\n2. [[Finding things again]]\n\n"
     "You can delete this guide whenever you want.\n\n#guide"),
    ("How an agent writes here", "note",
     "Each agent gets its own access: a name, a token, and a level — read only, propose items, or also propose "
     "changes. It connects over MCP with that token.\n\n"
     "An agent never writes directly. It proposes; the archivist files: it picks the place, creates one when none "
     "fits, sums up a long text, links the item to its neighbours by meaning, and gives a receipt. When it is not "
     "sure, the item stays in the Inbox.\n\n"
     "An access you trust is filed at once. Any other waits for you: approve or reject each proposal. An access can "
     "be revoked: its token stops working at once.\n\n"
     "Filing, summaries and links by meaning use your model key. Without one, what is proposed waits in the "
     "Inbox.\n\n"
     "Back to [[Welcome to this memory]].\n\n#guide"),
    ("Finding things again", "note",
     "Search by meaning: « the note about agents that… » finds it even when the words differ. With no model key, "
     "the search goes by words.\n\n"
     "Ask a question: with your model key, the answer is written from your notes, and names the ones it used.\n\n"
     "Places hold the items: projects, areas, resources, archives. The archivist creates projects, areas and "
     "resources as it goes, and the Inbox holds what it could not place. The graph shows the places, the items and "
     "their links.\n\n"
     "A Brain pack takes notes out, all of them or one place, and brings them into another Brain.\n\n"
     "Back to [[Welcome to this memory]].\n\n#guide"),
]

# The guide of before, kept word for word: only a Brain that holds exactly this gets the new one.
FRENCH_GUIDE = [
    ("Bienvenue dans ton Second Brain", "idea",
     "Ton Brain prend tout ce que tu lui donnes, le comprend, le classe et le relie.\n\n"
     "1. [[Capturer n'importe quoi]]\n2. [[Comment le Brain classe]]\n3. [[Retrouver et explorer]]\n"
     "4. [[Tout faire à la voix]]\n\nTu peux effacer ce guide quand tu veux.\n\n#guide"),
    ("Capturer n'importe quoi", "note",
     "Écris ou colle dans la barre du bas, puis Entrée: une idée, un texte, un lien web.\n"
     "Glisse un PDF, un Word ou un Markdown sur la fenêtre. Ou parle (F8).\n"
     "Tout arrive dans l'Inbox, puis l'archiviste s'en occupe en quelques secondes.\n\n#guide"),
    ("Comment le Brain classe", "note",
     "Méthode CODE: Capturer, Organiser, Distiller, Exprimer. Classement PARA:\n"
     "- Projets: un résultat avec une échéance\n- Domaines: une responsabilité permanente\n"
     "- Ressources: un sujet d'intérêt\n- Archives: ce qui n'est plus actif\n\n"
     "Ton Brain part vide: l'archiviste crée les places et les thèmes au fur et à mesure, "
     "résume les longs documents, relie les éléments par le sens et te donne un reçu. "
     "S'il n'est pas sûr, il laisse l'élément dans l'Inbox et te pose une question. Tout est annulable.\n\n"
     "« Je veux structurer le projet X » classe les prochains éléments dans ce projet.\n\n#guide"),
    ("Retrouver et explorer", "note",
     "Cherche par le sens (« l'article sur les agents qui… »), même entre le français et l'anglais.\n"
     "Le graphe montre tes places, tes éléments et leurs liens. L'onglet Captures montre tout ce qui est entré.\n\n#guide"),
    ("Tout faire à la voix", "note",
     "Maintiens F8 et parle, relâche pour envoyer. F9 ouvre une conversation en direct.\n"
     "Exemples: « ajoute ça au Brain », « cherche l'article sur… », « ouvre les captures », "
     "« relis-moi ça », « parle plus vite », « annule ça ».\n\n#guide"),
]


def seed_brain(conn: sqlite3.Connection) -> bool:
    """What a real install starts with: the Inbox and the Getting started guide. Runs once."""
    brain.ensure_inbox(conn)
    if database.get_setting(conn, "seeded_v1") or database.get_setting(conn, "seeded_v2"):
        return False
    if conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0] == 0:
        space = brain.create_space(conn, "Getting started", "resource", color="#ffd6a5", icon="spark")
        for title, kind, body in GUIDE:
            brain.create_note(conn, title, body, space["id"], kind=kind, source="seed")
    database.set_setting(conn, "seeded_v2", True)
    return True


def replace_french_guide(conn: sqlite3.Connection) -> bool:
    """The French guide gives its place to the guide of today when it is exactly as it was written: its five notes,
    all of them, in one place, neither edited, pinned nor in the trash, with nothing else of the Brain linked to
    them. Otherwise nothing is touched. Done once, recorded by a setting. The rows are written here and not with
    brain.create_note, which also looks for the titles in the user's own items: nothing of theirs moves."""
    if database.get_setting(conn, "guide_replaced_at"):
        return False
    rows = conn.execute("SELECT id, space_id, title, kind, body, status, pinned FROM notes WHERE source = 'seed'").fetchall()
    if sorted((r["title"], r["kind"], r["body"]) for r in rows) != sorted(FRENCH_GUIDE):
        return False
    if len({r["space_id"] for r in rows}) != 1 or any(r["status"] != "active" or r["pinned"] for r in rows):
        return False
    old = [r["id"] for r in rows]
    five = ",".join("?" * len(old))
    if conn.execute(f"SELECT 1 FROM links WHERE (from_note IN ({five})) != (to_note IN ({five})) LIMIT 1", old + old).fetchone():
        return False
    if conn.execute(f"SELECT 1 FROM sources WHERE note_id IN ({five}) LIMIT 1", old).fetchone():
        return False
    now = utc_now()
    new = {title: uuid.uuid4().hex[:16] for title, _, _ in GUIDE}
    for title, kind, body in GUIDE:
        conn.execute("INSERT INTO notes (id, space_id, title, body, kind, source, created_at, updated_at)"
                     " VALUES (?, ?, ?, ?, ?, 'seed', ?, ?)", (new[title], rows[0]["space_id"], title, body, kind, now, now))
    if conn.execute("SELECT 1 FROM tags WHERE name = 'guide'").fetchone() is None:
        conn.execute("INSERT INTO tags (name) VALUES ('guide')")
    for title, _, body in GUIDE:
        conn.execute("INSERT INTO note_tags (note_id, tag_id) SELECT ?, id FROM tags WHERE name = 'guide'", (new[title],))
        for target in {m.group(1).strip() for m in brain.WIKILINK.finditer(body)}:
            conn.execute("INSERT INTO links (from_note, to_note, kind, created_by, created_at)"
                         " VALUES (?, ?, 'wikilink', 'user', ?)", (new[title], new[target], now))
    conn.execute(f"DELETE FROM notes WHERE id IN ({five})", old)  # their links, themes and vectors go with them
    database.set_setting(conn, "guide_replaced_at", now)
    return True


def seed_for_app(conn: sqlite3.Connection) -> None:
    """The start: a fresh Brain gets the guide, the demo content (ARCHIVIST_SEED=demo: tests) or, with
    ARCHIVIST_SEED=none, its Inbox alone, and keeps it so. An untouched French guide is replaced."""
    choice = (env.get("SEED") or "").strip().lower()
    if choice == "demo":
        seed_all(conn)
    elif choice == "none":
        brain.ensure_inbox(conn)
        if not database.get_setting(conn, "seeded_v1"):
            database.set_setting(conn, "seeded_v2", True)
    elif not seed_brain(conn):
        replace_french_guide(conn)
