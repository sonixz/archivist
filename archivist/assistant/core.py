"""Assistant logic over the second brain. Synchronous; called from API threads."""
from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

from archivist import brain, database
from archivist.brain import structure
from archivist.assistant.llm import LLMError, estimate_cost
from archivist.events import utc_now

DEFAULTS = {
    # Chat with tools: gpt-6-sol since 2026-11-04 (tools/assistant_bench.py, the owner's real failures replayed on a
    # throwaway brain): gpt-6-sol 12/12 in 4.0 s, gpt-4o 11/12 in 3.6 s. Falls back to gpt-4o.
    "assistant_chat_model": "gpt-6-sol",
    # Measured 2026-11-02 on 10 French captures (tools/model_bench.py): gpt-6-sol 10/10 in 1.45 s,
    # gpt-4o 9/10, gpt-4o-mini 7/10. Chat stays on gpt-4o: as correct with tools and faster (2.9 s vs 4.4 s).
    "assistant_classify_model": "gpt-6-sol",
    # Weekly review and deep syntheses: a reasoning model through the Responses API (Loop 6b).
    "assistant_review_model": "gpt-6-astra",
    # Measured 2026-11-03 (tools/model_bench.py --review): astra@low 10.6 s cites notes and links facts;
    # astra@medium 16.4 s barely deeper; gpt-4o 3.5 s but generic.
    "assistant_review_effort": "low",
    "assistant_voice": "marin",
    # The app's language (the FR / EN switch at the top): the agents' default language, the Live transcription,
    # the engine's own words. English is the product's language; the agents still answer in the language spoken.
    "ui_language": "en",
    "assistant_auto_classify": True,
    "assistant_min_confidence": 0.6,
    # Scanned PDFs: "local" reads page images on this machine (Windows OCR, Tesseract); "ai" uses the vision model.
    "ocr_mode": "local",
    # Internet access for the assistant (search with OpenAI's hosted web search, read pages from this machine).
    "web_access": True,
    "web_search_model": "gpt-4o-mini",
    # Sparring, the thinking partner (2026-11-04): fast enough to talk with, good at arguing.
    "sparring_chat_model": "gpt-6-sol",
    "builder_chat_model": "gpt-6-sol",
}
# When a user's OpenAI project lacks a configured model, the job falls back instead of failing.
FALLBACK_MODELS = {"assistant_classify_model": "gpt-4o-mini", "assistant_review_model": "gpt-4o",
                   "assistant_chat_model": "gpt-4o", "sparring_chat_model": "gpt-4o",
                   "builder_chat_model": "gpt-4o"}


def ui_language(conn: sqlite3.Connection) -> str:
    """'en' or 'fr': the app's language, chosen with the FR / EN switch (English by default)."""
    return "fr" if str(database.get_setting(conn, "ui_language", "en")) == "fr" else "en"


LANGUAGE_RULES = {
    "fr": ("\n- Langue: français québécois naturel par défaut (tutoiement); si l'utilisateur écrit ou parle dans une "
           "autre langue, réponds dans sa langue (synthèses, brouillons et instructions aussi)."),
    "en": ("\n- Langue: ANGLAIS par défaut (l'application de l'utilisateur est en anglais), même si ces consignes sont en "
           "français; si l'utilisateur écrit ou parle dans une autre langue (le français par exemple), réponds dans sa "
           "langue (synthèses, brouillons et instructions aussi)."),
}


def language_rule(conn: sqlite3.Connection) -> str:
    return LANGUAGE_RULES[ui_language(conn)]


def write_in(conn: sqlite3.Connection) -> str:
    """For texts nobody asked in a given language (the briefing, the weekly review): the app's language."""
    return " Écris en anglais." if ui_language(conn) == "en" else " Écris en français québécois naturel."


def said(conn: sqlite3.Connection, en: str, fr: str) -> str:
    """The engine's own words (fallbacks, notices), in the app's language."""
    return fr if ui_language(conn) == "fr" else en


def settings(conn: sqlite3.Connection) -> dict[str, Any]:
    return {k: database.get_setting(conn, k, v) for k, v in DEFAULTS.items()}


# --------------------------------------------------------------- journal
def _journal(conn: sqlite3.Connection, kind: str, note_id: str | None, before: Any, after: Any, reason: str) -> int:
    cur = conn.execute("INSERT INTO assistant_actions (kind, note_id, before, after, reason, created_at)"
                       " VALUES (?, ?, ?, ?, ?, ?)", (kind, note_id, json.dumps(before), json.dumps(after),
                                                    reason[:500], utc_now()))
    return int(cur.lastrowid)


PRICED = ("openai", "record", "replay")  # the real model, also when a How-to guide records or replays it


def _usage_event(conn: sqlite3.Connection, what: str, model: str, usage: dict[str, Any], provider: str) -> float:
    cost = estimate_cost(model, usage) if provider in PRICED else 0.0
    price = f"≈ ${cost:.4f}" if cost is not None else "cost unknown (no price for this model)"
    database.record_event(conn, {"timestamp": utc_now(), "component": "assistant", "stage": what, "status": "ok",
                                 "message": f"{what}: {model}, {usage.get('prompt_tokens', 0)}+"
                                            f"{usage.get('completion_tokens', 0)} tokens, {price}",
                                 "details": {"model": model, "usage": usage, "estimated_cost_usd": cost}})
    return cost or 0.0


def embed_counted(client: Any, model: str, texts: list[str]) -> tuple[list[list[float]], dict[str, Any]]:
    """One vector call: the vectors and the tokens it read. A client that reports no usage counts as none."""
    counted = getattr(client, "embed_with_usage", None)
    if counted is not None:
        return counted(model, texts)
    return client.embed(model, texts), {}


def embed_recorded(conn: sqlite3.Connection, client: Any, model: str, texts: list[str]) -> list[list[float]]:
    """One vector call and its usage event, recorded here where the call is made: once."""
    vectors, usage = embed_counted(client, model, texts)
    _usage_event(conn, "embed", model, usage, getattr(client, "provider", ""))
    return vectors


def _snapshot(conn: sqlite3.Connection, note_id: str) -> dict[str, Any]:
    n = brain.get_note(conn, note_id)
    return {k: n[k] for k in ("title", "body", "space_id", "kind", "status", "due_date")}


def undo(conn: sqlite3.Connection, action_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM assistant_actions WHERE id = ?", (action_id,)).fetchone()
    if row is None:
        raise brain.NotFound(f"action {action_id}")
    if row["undone_at"]:
        return {"undone": False, "reason": "already undone"}
    kind = row["kind"]
    before = json.loads(row["before"]) if row["before"] else None
    after = json.loads(row["after"]) if row["after"] else {}
    result: dict[str, Any] = {"undone": True, "kind": kind, "note_id": row["note_id"]}
    if kind == "to_checklist":
        for item_id in after.get("item_ids", []):
            structure.delete_item(conn, int(item_id))
        if before:  # a capture had been turned into list items: bring the note back
            restored = brain.create_note(conn, before["title"], before["body"], before["space_id"], before["kind"],
                                         source=before.get("source") if before.get("source") in ("typed", "voice") else "typed")
            result["note_id"] = restored["id"]
    elif kind == "remove_place":
        brain.restore_space(conn, row["note_id"], (before or {}).get("note_ids", []), (before or {}).get("children", []))
    elif kind in ("link", "unlink"):
        from archivist.assistant.actions import undo_link_action

        undo_link_action(conn, kind, row["note_id"], before, after)
    elif kind == "mission_saved":  # an approved mission: all its items at once (Loop 32)
        _undo_mission_saved(conn, after)
    elif kind == "create_project":
        conn.execute("UPDATE spaces SET archived_at = ? WHERE id = ?", (utc_now(), row["note_id"]))
    elif kind in ("create_note", "add_task"):
        try:
            brain.delete_note(conn, row["note_id"])
        except brain.NotFound:
            pass
    elif before:  # classify, update_note, complete_task: restore the previous state
        try:
            brain.update_note(conn, row["note_id"], **{k: v for k, v in before.items() if k != "due_date"})
            conn.execute("UPDATE notes SET due_date = ? WHERE id = ?", (before.get("due_date"), row["note_id"]))
        except brain.NotFound:
            pass
        conn.execute("DELETE FROM links WHERE from_note = ? AND created_by = 'assistant' AND created_at >= ?",
                     (row["note_id"], row["created_at"]))
        created = after.get("created_space")
        if created and not conn.execute("SELECT 1 FROM notes WHERE space_id = ?", (created,)).fetchone():
            conn.execute("UPDATE spaces SET archived_at = ? WHERE id = ?", (utc_now(), created))
        conn.execute("UPDATE item_meta SET filed = 0 WHERE note_id = ?", (row["note_id"],))
    conn.execute("UPDATE assistant_actions SET undone_at = ? WHERE id = ?", (utc_now(), action_id))
    return result


def _undo_mission_saved(conn: sqlite3.Connection, after: dict[str, Any]) -> None:
    """Undo of an approved mission: its items go, and the place it created if nothing else is in it.

    Missions are not part of Archivist, but a Brain made by Second Brain GD can hold `mission_saved` actions in its
    journal: this is `missions.undo_saved` of the source, carried over as it was so that they can still be undone."""
    for nid in after.get("note_ids") or []:
        try:
            brain.delete_note(conn, nid)
        except brain.NotFound:
            pass
    created = after.get("created_space")
    if created and not conn.execute("SELECT 1 FROM notes WHERE space_id = ?", (created,)).fetchone():
        conn.execute("UPDATE spaces SET archived_at = ? WHERE id = ?", (utc_now(), created))


# ---------------------------------------------------------- classification
def classify(conn: sqlite3.Connection, client: Any, note_id: str) -> dict[str, Any]:
    """Proposes space, title, kind, tags and links for a note, and applies them when confident."""
    s = settings(conn)
    note = brain.get_note(conn, note_id)
    spaces = []
    all_spaces = brain.list_spaces(conn)
    names = {sp["id"]: sp["name"] for sp in all_spaces}
    for sp in all_spaces:
        titles = [r["title"] for r in conn.execute(
            "SELECT title FROM notes WHERE space_id = ? AND id != ? ORDER BY updated_at DESC LIMIT 5", (sp["id"], note_id))]
        entry = {"id": sp["id"], "name": sp["name"], "kind": sp["kind"], "examples": titles}
        for k in ("goal", "why"):
            if sp.get(k):
                entry[k] = sp[k]
        if sp.get("area_id"):
            entry["area"] = names.get(sp["area_id"], "")
        spaces.append(entry)
    words = " ".join(re.findall(r"[\w-]{4,}", note["title"] + " " + note["body"])[:8])
    candidates = [{"id": r["id"], "title": r["title"]} for r in brain.search(conn, words, 8) if r["id"] != note_id][:6] if words else []
    checklists = [{"id": c["id"], "name": c["name"]} for c in structure.list_checklists(conn)]
    ctx = {"note": {"title": note["title"], "body": note["body"][:2000]}, "spaces": spaces, "candidates": candidates,
           "checklists": checklists}
    system = ("Tu ranges les notes d'un second cerveau. Si la note n'est qu'une liste d'articles à ajouter à une liste "
              "existante (ex. épicerie: « acheter lait et pain »), réponds {\"target\": \"checklist\", \"checklist_id\": id, "
              "\"items\": [articles courts], \"confidence\": 0-1, \"reason\": phrase}. Sinon réponds en JSON avec les clés: "
              "space_id (l'espace le plus précis: un projet si la note le concerne, sinon le domaine de vie qui "
              "correspond (kind=area: famille, santé, maison, travail/vision); 'inbox' seulement si rien ne colle "
              "vraiment; une idée sur une app ou un produit va dans le projet de ce produit), title (titre court et clair, dans la langue de la note, "
              "garde le sens), kind (note|idea|task|journal|reference), tags (0 à 2 mots-clés courts en minuscules, sans #; plusieurs mots reliés par un tiret, ex. mode-nuit), "
              "link_ids (0 à 2 ids parmi candidates vraiment liés), confidence (0 à 1), reason (une phrase courte en français).")
    res = complete_with_fallback(conn, client, "assistant_classify_model",
                                 [{"role": "system", "content": system},
                                  {"role": "user", "content": json.dumps(ctx, ensure_ascii=False)}],
                                 json_mode=True, temperature=0.1)
    _usage_event(conn, "classify", res["model"], res["usage"], client.provider)
    try:
        prop = json.loads(res["message"]["content"] or "{}")
    except ValueError:
        return {"applied": False, "reason": "unreadable proposal"}
    if prop.get("target") == "checklist":
        return _file_to_checklist(conn, note, prop, checklists, float(s["assistant_min_confidence"]))
    valid_spaces = {sp["id"] for sp in spaces}
    space_id = prop.get("space_id") if prop.get("space_id") in valid_spaces else note["space_id"]
    confidence = float(prop.get("confidence") or 0)
    proposal = {"space_id": space_id, "space_name": next((sp["name"] for sp in spaces if sp["id"] == space_id), ""),
                "title": str(prop.get("title") or note["title"]).strip()[:120] or note["title"],
                "kind": prop.get("kind") if prop.get("kind") in brain.KINDS else note["kind"],
                "tags": [re.sub(r"[^\w/-]", "", str(t).lower())[:30] for t in (prop.get("tags") or [])][:2],
                "link_ids": [i for i in (prop.get("link_ids") or []) if i in {c["id"] for c in candidates}][:2],
                "confidence": confidence, "reason": str(prop.get("reason") or "")[:300]}
    if confidence < float(s["assistant_min_confidence"]):
        return {"applied": False, "proposal": proposal, "reason": "not confident enough; left in place"}
    before = _snapshot(conn, note_id)
    body = note["body"]
    new_tags = [t for t in proposal["tags"] if t and t not in note["tags"]]
    if new_tags:
        body = (body.rstrip() + "\n\n" if body.strip() else "") + " ".join("#" + t for t in new_tags)
    brain.update_note(conn, note_id, title=proposal["title"], space_id=space_id, kind=proposal["kind"], body=body)
    now = utc_now()
    for target in proposal["link_ids"]:
        conn.execute("INSERT OR IGNORE INTO links (from_note, to_note, kind, created_by, created_at)"
                     " VALUES (?, ?, 'related', 'assistant', ?)", (note_id, target, now))
    action_id = _journal(conn, "classify", note_id, before, _snapshot(conn, note_id), proposal["reason"])
    return {"applied": True, "action_id": action_id, "proposal": proposal}


def _file_to_checklist(conn: sqlite3.Connection, note: dict[str, Any], prop: dict[str, Any],
                       checklists: list[dict[str, Any]], min_conf: float) -> dict[str, Any]:
    cid = prop.get("checklist_id")
    items = [str(i).strip()[:200] for i in (prop.get("items") or []) if str(i).strip()][:30]
    target = next((c for c in checklists if c["id"] == cid), None)
    confidence = float(prop.get("confidence") or 0)
    proposal = {"target": "checklist", "checklist_id": cid, "checklist_name": target["name"] if target else "",
                "items": items, "confidence": confidence, "reason": str(prop.get("reason") or "")[:300]}
    if not target or not items or confidence < min_conf:
        return {"applied": False, "proposal": proposal, "reason": "not confident enough; left in place"}
    before_ids = {i["id"] for i in structure.get_checklist(conn, cid)["items"]}
    structure.add_items(conn, cid, items, source="agent")
    added = [i["id"] for i in structure.get_checklist(conn, cid)["items"] if i["id"] not in before_ids]
    snapshot = {k: note[k] for k in ("title", "body", "space_id", "kind", "source", "created_at")}
    brain.delete_note(conn, note["id"])
    action_id = _journal(conn, "to_checklist", note["id"], snapshot, {"checklist_id": cid, "item_ids": added},
                         proposal["reason"])
    return {"applied": True, "action_id": action_id, "proposal": proposal}


def _model_refused(exc: Exception) -> bool:
    msg = str(exc).lower()
    return ("http 403" in msg or "http 404" in msg) and "model" in msg


def complete_with_fallback(conn: sqlite3.Connection, client: Any, setting: str, messages: list[dict[str, Any]],
                           **kwargs: Any) -> dict[str, Any]:
    """Calls the model chosen in `setting`; if the user's project lacks it, uses the fallback and says so once."""
    s = settings(conn)
    model = str(s[setting])
    try:
        return client.complete(model, messages, **kwargs)
    except LLMError as exc:
        fallback = FALLBACK_MODELS.get(setting, s["assistant_chat_model"])
        if not _model_refused(exc) or fallback == model:
            raise
        if database.get_setting(conn, f"model_refused:{model}") is None:
            database.set_setting(conn, f"model_refused:{model}", utc_now())
            database.record_event(conn, {"timestamp": utc_now(), "component": "assistant", "stage": "model_fallback",
                                         "status": "warning",
                                         "message": f"{model} is not available on this OpenAI project; using {fallback}",
                                         "details": {"model": model, "fallback": fallback}})
        kwargs.pop("effort", None)
        return client.complete(fallback, messages, **kwargs)
