"""What the model calls cost: every call records a usage event with its kind, the sums over a range of days agree
with each other, the monthly ceiling is a setting that only warns, and a document is summarised with the model
chosen for filing. Offline: the stand-in model, priced here as the real one would be (`Priced`)."""
import json
import tempfile
import time
import unittest
from pathlib import Path

from archivist import brain, database
from archivist.assistant import llm, usage
from archivist.assistant.llm import FakeChat, LLMError
from archivist.brain import archivist as filing
from archivist.brain import meaning
from archivist.brain.seed import seed_all
from archivist.sources import core as sources
from tests.python.engine_process import EngineCase
from tests.python.test_folder_import import png

EMBED = "text-embedding-3-small"
DOC = ("Sourdough keeps for a week when it is fed with rye flour every second day.\n\n"
       "The starter doubles in six hours at twenty four degrees.\n\n" + "A detail about hydration. " * 60)


class Priced(FakeChat):
    """The stand-in model, counted as the real one: its tokens are priced with the table (nothing leaves here)."""
    provider = "replay"


class Refusing(Priced):
    """A provider whose project lacks one model: it answers 404 for it, as the real one does."""
    lacks = "gpt-6-sol"

    def complete(self, model, messages, **kwargs):
        if model == self.lacks:
            raise LLMError(f"OpenAI HTTP 404: The model `{model}` does not exist or you do not have access to it.")
        return super().complete(model, messages, **kwargs)


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.db = self.dir / "c.sqlite3"
        database.migrate(self.db)
        self.conn = database.connect(self.db)
        seed_all(self.conn)
        database.set_setting(self.conn, "embeddings_model", EMBED)
        self.client = Priced()

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def events(self, stage=None):
        rows = self.conn.execute("SELECT stage, details FROM system_events WHERE component = 'assistant' ORDER BY id").fetchall()
        out = [(r["stage"], json.loads(r["details"])) for r in rows if r["details"] and "usage" in json.loads(r["details"])]
        return [d for s, d in out if s == stage] if stage else out

    def file(self, name, text=DOC):
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return path

    def record(self, day, stage="classify", model="gpt-6-sol", tokens=(1000, 100), cost=0.003):
        database.record_event(self.conn, {"timestamp": f"{day}T10:00:00.000000Z", "component": "assistant", "stage": stage,
                                          "status": "ok", "message": "a call",
                                          "details": {"model": model, "usage": {"prompt_tokens": tokens[0],
                                                                                "completion_tokens": tokens[1]},
                                                      "estimated_cost_usd": cost}})


class EveryCallTests(Case):
    def test_each_kind_of_call_records_one_event_with_its_tokens(self):
        src = sources.ingest_file(self.conn, self.client, str(self.file("starter.md")))      # a summary
        sources.embed_pending(self.conn, self.client, EMBED)                                   # the document's vectors
        filing.file_item(self.conn, self.client, src["note_id"])                              # the filing
        picture = self.dir / "diagram.png"
        picture.write_bytes(png(400, 300))
        sources.ingest_file(self.conn, self.client, str(picture))                              # a picture described
        meaning.embed_notes(self.conn, self.client, EMBED)                                     # the items' vectors
        seen = self.events()
        stages = [s for s, _ in seen]
        for stage in ("summarise_source", "embed", "classify", "describe_image"):
            self.assertIn(stage, stages)
        self.assertEqual(stages.count("summarise_source"), 1, "a picture's description is its summary: no second call")
        for stage, d in seen:
            self.assertGreater(d["usage"]["prompt_tokens"], 0, stage)
            self.assertTrue(d["model"], stage)
            self.assertIsNotNone(d["estimated_cost_usd"], stage)
        out = usage.costs(self.conn, 1)
        self.assertEqual({k["kind"] for k in out["by_kind"]}, {"filing", "summary", "picture", "vectors"})
        self.assertEqual(out["total"]["calls"], len(seen))
        self.assertEqual(out["items_filed"], 1)
        self.assertAlmostEqual(out["per_item_usd"], out["total"]["estimated_cost_usd"])

    def test_a_vector_call_has_tokens_and_a_price_and_changes_the_total(self):
        brain.create_note(self.conn, "Winter walks", "Forty minutes before breakfast, whatever the weather. " * 40)
        before = usage.costs(self.conn, 1)["total"]
        done = meaning.embed_notes(self.conn, self.client, EMBED)
        self.assertGreaterEqual(done["embedded"], 1)
        (event,) = self.events("embed")
        self.assertEqual(event["model"], EMBED)
        self.assertGreater(event["usage"]["prompt_tokens"], 100)
        self.assertEqual(event["usage"]["completion_tokens"], 0)
        self.assertAlmostEqual(event["estimated_cost_usd"], event["usage"]["prompt_tokens"] * 0.02 / 1e6, places=6)
        after = usage.costs(self.conn, 1)
        self.assertGreater(after["total"]["estimated_cost_usd"], before["estimated_cost_usd"])
        self.assertEqual(after["total"]["calls"], before["calls"] + 1)
        self.assertEqual([k["kind"] for k in after["by_kind"]], ["vectors"])
        self.assertEqual(after["total"]["unpriced"], 0)
        self.assertEqual(meaning.embed_notes(self.conn, self.client, EMBED), {"embedded": 0})
        self.assertEqual(len(self.events("embed")), 1, "nothing to compute: no call, no event")

    def test_the_background_worker_records_each_vector_call_once(self):
        self.conn.commit()
        brain.create_note(self.conn, "Paint", "Two coats of linseed paint, the second after a dry week.")
        self.conn.commit()
        worker = meaning.Worker(self.db, lambda: self.client)
        self.assertGreaterEqual(worker.tick()["notes"]["embedded"], 1)
        self.assertEqual(len(self.events("embed")), 1)
        worker.tick()
        self.assertEqual(len(self.events("embed")), 1, "a tick with nothing new calls nothing")

    def test_a_search_by_meaning_is_a_vector_call_too(self):
        brain.create_note(self.conn, "Sourdough", "flour water salt starter")
        meaning.embed_notes(self.conn, self.client, EMBED)
        meaning.search_notes(self.conn, self.client, "starter flour", 5)
        self.assertEqual(len(self.events("embed")), 2)

    def test_nothing_is_written_before_the_filing_call_so_the_database_is_not_held_while_the_model_answers(self):
        """The archivist searches for related items (one vector call) before it asks the model where to file. That
        call's usage event is recorded after the answer: written before, it would keep the database locked for
        the seconds a model takes, and every other writer would wait (a stop in the middle of a filing showed it)."""
        import sqlite3

        db, free = self.db, []

        class Watching(Priced):
            def complete(self, model, messages, **kwargs):
                other = sqlite3.connect(db, timeout=0)
                try:
                    other.execute("BEGIN IMMEDIATE")  # refused at once if the filing held the database
                    other.rollback()
                    free.append(True)
                finally:
                    other.close()
                return super().complete(model, messages, **kwargs)

        brain.create_note(self.conn, "Sourdough", "flour water salt starter")
        note = brain.create_note(self.conn, "Recipes: starter", "Feed the starter with rye flour.")
        meaning.embed_notes(self.conn, self.client, EMBED)
        self.conn.commit()
        before = len(self.events("embed"))
        out = filing.file_item(self.conn, Watching(), note["id"])
        self.assertIn("applied", out)
        self.assertEqual(free, [True], "another writer could take the database while the model was answering")
        stages = [s for s, _ in self.events()]
        self.assertEqual(len(self.events("embed")), before + 1, "the search's vector call is still counted, once")
        self.assertEqual(stages[-2:], ["embed", "classify"])

    def test_a_vector_model_with_no_price_counts_as_unpriced_and_the_stand_in_costs_nothing(self):
        database.set_setting(self.conn, "embeddings_model", "some-other-embedder")
        brain.create_note(self.conn, "Gutter", "The gutter goes on the north side.")
        meaning.embed_notes(self.conn, self.client, "some-other-embedder")
        out = usage.costs(self.conn, 1)
        self.assertEqual((out["total"]["unpriced"], out["total"]["estimated_cost_usd"]), (1, 0.0))
        self.assertEqual([(m["model"], m["priced"]) for m in out["by_model"]], [("some-other-embedder", False)])
        brain.create_note(self.conn, "Nails", "Forty nails for the battens.")
        meaning.embed_notes(self.conn, FakeChat(), "some-other-embedder")
        self.assertEqual(usage.costs(self.conn, 1)["total"]["unpriced"], 1, "the stand-in is not the provider: no price asked")

    def test_the_price_table_says_when_it_was_read(self):
        table = llm.price_table()
        self.assertRegex(table["read"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertEqual(table["source"], "archivist/assistant/llm.py")
        self.assertEqual(table["models"][EMBED], {"input": 0.02, "output": 0.0})
        self.assertEqual(set(table["models"]), set(llm.PRICES) | set(llm.EMBED_PRICES))
        self.assertEqual(usage.costs(self.conn, 1)["prices"], table)
        from archivist.sources import folder_import
        self.assertEqual(folder_import.EMBED_PRICE_PER_1M, llm.EMBED_PRICES[EMBED], "one price for the vector model")
        self.assertEqual(llm.estimate_cost(EMBED + "-2026-01-01", {"prompt_tokens": 1_000_000}), 0.02)


class RangeTests(Case):
    def test_a_range_is_the_sum_of_its_days_and_an_empty_day_is_a_zero(self):
        self.record("2026-03-01")                                                    # before the range
        self.record("2026-03-03")
        self.record("2026-03-03", "embed", EMBED, (5000, 0), 0.0001)
        self.record("2026-03-05", "summarise_source", "gpt-4o-mini", (2000, 300), 0.00048)
        self.record("2026-03-05", "classify", "gpt-6-sol-2026-01-15", (10, 10), 0.000001)
        self.record("2026-03-06", "classify", "a-model-with-no-price", (700, 70), None)
        self.record("2026-03-09", "describe_image", "gpt-4o-mini", (400, 60), 0.000096)
        self.record("2026-03-10")                                                    # after the range
        self.conn.execute("INSERT INTO system_events (timestamp, component, stage, status, message, details) VALUES"
                          " ('2026-03-04T00:00:00Z', 'assistant', 'model_fallback', 'warning', 'not a call', ?)",
                          (json.dumps({"model": "x", "fallback": "y"}),))
        self.conn.execute("INSERT INTO system_events (timestamp, component, stage, status, message, details) VALUES"
                          " ('2026-03-04T00:00:00Z', 'assistant', 'classify', 'ok', 'unreadable details', '{not json')")
        out = usage.costs(self.conn, 7, "2026-03-09")
        self.assertEqual(out["range"], {"first": "2026-03-03", "last": "2026-03-09", "days": 7, "clock": "UTC"})
        self.assertEqual([d["day"] for d in out["by_day"]], [f"2026-03-0{n}" for n in range(3, 10)])
        self.assertEqual([d["calls"] for d in out["by_day"]], [2, 0, 2, 1, 0, 0, 1])
        empty = out["by_day"][1]
        self.assertEqual((empty["prompt_tokens"], empty["completion_tokens"], empty["estimated_cost_usd"], empty["unpriced"]),
                         (0, 0, 0.0, 0))
        total = out["total"]
        self.assertEqual((total["calls"], total["prompt_tokens"], total["completion_tokens"], total["unpriced"]),
                         (6, 9110, 540, 1))
        self.assertEqual(total["estimated_cost_usd"], 0.003677)
        for part in ("by_day", "by_kind", "by_model"):
            for figure in ("calls", "prompt_tokens", "completion_tokens", "unpriced"):
                self.assertEqual(sum(x[figure] for x in out[part]), total[figure], f"{part} {figure}")
            self.assertEqual(round(sum(x["estimated_cost_usd"] for x in out[part]), 6), total["estimated_cost_usd"], part)
        self.assertEqual([(k["kind"], k["calls"]) for k in out["by_kind"]],
                         [("filing", 3), ("summary", 1), ("picture", 1), ("vectors", 1)])
        models = {m["model"]: m for m in out["by_model"]}
        self.assertEqual(out["by_model"][0]["model"], "gpt-6-sol", "the dearest first")
        self.assertEqual((models["a-model-with-no-price"]["unpriced"], models["a-model-with-no-price"]["priced"]), (1, False))
        self.assertTrue(models["gpt-6-sol-2026-01-15"]["priced"], "a dated name is priced as its model")
        one = usage.costs(self.conn, 1, "2026-03-04")
        self.assertEqual((one["total"]["calls"], len(one["by_day"]), one["by_kind"], one["by_model"]), (0, 1, [], []))
        self.assertIsNone(one["per_item_usd"])
        with self.assertRaises(ValueError):
            usage.costs(self.conn, 7, "yesterday")

    def test_the_items_filed_in_the_range_give_the_average(self):
        for note, day in (("note-a", "2026-03-03"), ("note-a", "2026-03-04"), ("note-b", "2026-03-05"),
                          ("note-c", "2026-03-20")):
            self.conn.execute("INSERT INTO assistant_actions (kind, note_id, reason, created_at) VALUES ('classify', ?, '', ?)",
                              (note, f"{day}T09:00:00Z"))
        self.record("2026-03-03", cost=0.004)
        out = usage.costs(self.conn, 7, "2026-03-09")
        self.assertEqual(out["items_filed"], 2, "an item filed twice is one item; the one of the 20th is outside")
        self.assertEqual(out["per_item_usd"], 0.002)

    def test_the_month_under_way_is_counted_whatever_the_range(self):
        today = time.strftime("%Y-%m-%d", time.gmtime())
        self.record(today[:8] + "01", cost=0.25)
        self.record(today, cost=0.5)
        out = usage.costs(self.conn, 1)
        self.assertEqual((out["month"]["month"], out["month"]["first"], out["month"]["last"]), (today[:7], today[:8] + "01", today))
        self.assertEqual(out["month"]["estimated_cost_usd"], 0.75)
        self.assertEqual(out["total"]["estimated_cost_usd"], 0.75 if today.endswith("-01") else 0.5, "the range is today")
        self.assertEqual(usage.costs(self.conn, 3, "2020-01-03")["month"], out["month"], "a range in the past: the same month")

    def test_ten_thousand_events_are_summed_in_one_query(self):
        today = time.strftime("%Y-%m-%d", time.gmtime())
        details = json.dumps({"model": "gpt-6-sol", "usage": {"prompt_tokens": 1000, "completion_tokens": 100},
                              "estimated_cost_usd": 0.003})
        self.conn.executemany(
            "INSERT INTO system_events (timestamp, component, stage, status, message, details) VALUES (?, 'assistant', ?, 'ok', 'm', ?)",
            [(f"{today}T{n % 24:02d}:{n % 60:02d}:00Z", ("classify", "embed", "summarise_source")[n % 3], details)
             for n in range(10_000)])
        statements: list[str] = []
        self.conn.set_trace_callback(statements.append)
        started = time.perf_counter()
        out = usage.costs(self.conn, 30)
        took = time.perf_counter() - started
        self.conn.set_trace_callback(None)
        self.assertEqual((out["total"]["calls"], out["total"]["estimated_cost_usd"]), (10_000, 30.0))
        self.assertEqual(len([s for s in statements if "system_events" in s]), 1, "one query for the range, not one per day")
        self.assertLess(took, 2.0, f"{took:.3f} s for 10,000 events")


class CeilingTests(Case):
    def test_set_shown_changed_removed_and_validated(self):
        self.assertEqual(usage.costs(self.conn, 1)["ceiling"], {"monthly_usd": None, "percent": None, "level": "none", "warn_at": 80})
        self.assertEqual(usage.set_ceiling(self.conn, 5), 5.0)
        self.assertEqual(usage.costs(self.conn, 1)["ceiling"], {"monthly_usd": 5.0, "percent": 0.0, "level": "ok", "warn_at": 80})
        self.assertEqual(usage.set_ceiling(self.conn, 12.5), 12.5)
        for bad in (0, -1, float("nan"), float("inf"), 100_000.01, True, "5"):
            with self.assertRaises(ValueError, msg=repr(bad)):
                usage.set_ceiling(self.conn, bad)
        self.assertEqual(usage.ceiling(self.conn), 12.5, "a refused amount changes nothing")
        self.assertIsNone(usage.set_ceiling(self.conn, None))
        self.assertEqual(usage.costs(self.conn, 1)["ceiling"]["level"], "none")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM application_settings WHERE key = ?",
                                           (usage.CEILING_KEY,)).fetchone()[0], 1, "kept in the settings table")

    def test_the_warning_starts_at_80_percent_and_says_over_at_100(self):
        today = time.strftime("%Y-%m-%d", time.gmtime())
        usage.set_ceiling(self.conn, 1)
        for cost, level, percent in ((0.79, "ok", 79.0), (0.01, "warning", 80.0), (0.19, "warning", 99.0),
                                     (0.01, "over", 100.0), (0.5, "over", 150.0)):
            self.record(today, cost=cost)
            state = usage.costs(self.conn, 1)["ceiling"]
            self.assertEqual((state["level"], state["percent"]), (level, percent))
        # passed, and nothing is blocked: the archivist still files
        note = brain.create_note(self.conn, "Recipes: soup", "Leeks, potatoes and stock.")
        self.assertIn("applied", filing.file_item(self.conn, self.client, note["id"]))


class SummaryModelTests(Case):
    def summary_models(self):
        return [d["model"] for d in self.events("summarise_source")]

    def test_a_document_is_summarised_with_the_model_chosen_for_filing(self):
        self.assertEqual(database.get_setting(self.conn, "assistant_classify_model"), None, "nothing chosen: the default")
        sources.ingest_file(self.conn, self.client, str(self.file("one.md")))
        self.assertEqual(self.summary_models(), ["gpt-6-sol"], "the default model for filing")
        database.set_setting(self.conn, "assistant_classify_model", "gpt-4o-mini")
        src = sources.ingest_file(self.conn, self.client, str(self.file("two.md", DOC.replace("rye", "spelt"))))
        self.assertEqual(self.summary_models(), ["gpt-6-sol", "gpt-4o-mini"], "the model was changed: the summary follows")
        filing.file_item(self.conn, self.client, src["note_id"])
        self.assertEqual([d["model"] for d in self.events("classify")], ["gpt-4o-mini"])
        self.assertEqual({m["model"] for m in usage.costs(self.conn, 1)["by_model"]}, {"gpt-6-sol", "gpt-4o-mini"})
        self.assertNotIn("gpt-4o", {m["model"] for m in usage.costs(self.conn, 1)["by_model"]}, "no fixed model any more")

    def test_the_fallback_is_kept_when_the_provider_refuses_the_chosen_model(self):
        src = sources.ingest_file(self.conn, Refusing(), str(self.file("three.md")))
        self.assertEqual(self.summary_models(), ["gpt-4o-mini"], "the fallback of the filing setting")
        self.assertEqual(src["summary"].get("summary"), "Résumé de test.")
        self.assertIsNotNone(database.get_setting(self.conn, "model_refused:gpt-6-sol"), "said once in the events")

    def test_a_summary_that_fails_leaves_the_document_usable(self):
        class Down(Priced):
            def complete(self, model, messages, **kwargs):
                raise LLMError("Cannot reach OpenAI: TimeoutError")

        src = sources.ingest_file(self.conn, Down(), str(self.file("four.md")))
        self.assertEqual((src["status"], src["summary"], self.summary_models()), ("ready", {}, []))
        self.assertIn("Sourdough keeps", brain.get_note(self.conn, src["note_id"])["body"])


class CostsRouteTests(EngineCase, unittest.TestCase):
    def test_the_routes_over_http(self):
        e = self.engine
        self.assertEqual(e.request("GET", "/assistant/costs")[0], 401)
        self.assertEqual(e.request("GET", "/assistant/costs", token="not-the-owner-token-0123456789")[0], 401)
        self.assertEqual(e.request("PUT", "/assistant/costs/ceiling", {"monthly_usd": 5})[0], 401)
        note = e.owner("POST", "/brain/notes", {"title": "Recipes: soup", "body": "Leeks, potatoes and stock.", "capture": True})
        e.owner("POST", f"/assistant/classify/{note['id']}")
        out = e.owner("GET", "/assistant/costs?days=7")
        self.assertEqual((out["estimate"], out["range"]["days"], len(out["by_day"])), (True, 7, 7))
        self.assertGreaterEqual(out["total"]["calls"], 1)
        self.assertEqual(out["items_filed"], 1)
        self.assertEqual(out["total"]["estimated_cost_usd"], 0.0, "the stand-in costs nothing")
        self.assertIn("not an invoice", out["note"])
        self.assertIn("not who caused the call", out["by_user"])
        day = e.owner("GET", "/assistant/usage")
        one = e.owner("GET", "/assistant/costs?days=1")
        self.assertLessEqual(day["calls"], one["total"]["calls"])  # the vectors' worker may add a call between the two
        for bad in ("days=0", "days=367", "days=x", "until=yesterday", "until=2026-13-40"):
            self.assertEqual(e.request("GET", f"/assistant/costs?{bad}", token=e.token)[0], 422, bad)
        for method in ("POST", "DELETE", "PATCH"):
            self.assertIn(e.request(method, "/assistant/costs", token=e.token)[0], (404, 405), "this route only reads")
        for bad in ({"monthly_usd": 0}, {"monthly_usd": -3}, {"monthly_usd": "five"}, {"monthly_usd": True}, {},
                    {"monthly_usd": 1e9}):
            self.assertEqual(e.request("PUT", "/assistant/costs/ceiling", bad, token=e.token)[0], 422, str(bad))
        self.assertEqual(e.owner("GET", "/assistant/costs?days=1")["ceiling"]["level"], "none")
        self.assertEqual(e.owner("PUT", "/assistant/costs/ceiling", {"monthly_usd": 5})["ceiling"]["monthly_usd"], 5.0)
        self.assertEqual(e.owner("PUT", "/assistant/costs/ceiling", {"monthly_usd": 7.5})["ceiling"],
                         {"monthly_usd": 7.5, "percent": 0.0, "level": "ok", "warn_at": 80})
        self.assertEqual(e.owner("GET", "/assistant/costs")["ceiling"]["monthly_usd"], 7.5)
        self.assertEqual(e.owner("PUT", "/assistant/costs/ceiling", {"monthly_usd": None})["ceiling"]["level"], "none")


if __name__ == "__main__":
    unittest.main()
