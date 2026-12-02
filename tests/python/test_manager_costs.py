"""The costs, from the manager (Loop 007): what `Manager.costs` and `Manager.set_ceiling` return, what the list of
Brains says of the month, and the plain commands `archivist costs`. Real engines, real HTTP; the manager never
opens a database. The engines are tools/engine_priced.py: the stand-in model, priced as the provider's models are,
so that the sums are not zeros. No key and no call outside."""
import inspect
import json
import subprocess
import sys
import time
import unittest
from pathlib import Path

from archivist.assistant import usage
from archivist.manager import core
from archivist.manager.core import Manager
from archivist.manager.registry import ManagerError
from tests.python.engine_process import REPO
from tests.python.manager_support import ManagerCase, PricedCase, propose, wait_until
from tests.python.test_folder_import import png
from tests.python.test_manager_capture import write
from tests.python.test_manager_cli import CommandCase

DOC = ("Sourdough keeps for a week when it is fed with rye flour every second day.\n\n"
       "The starter doubles in six hours at twenty four degrees.\n\n" + "A detail about hydration. " * 60)
FIGURES = ("calls", "prompt_tokens", "completion_tokens", "unpriced")


def agree(test: unittest.TestCase, c: dict) -> None:
    """The days, the kinds and the models are three ways to cut the same total."""
    for part in ("by_day", "by_kind", "by_model"):
        for figure in FIGURES:
            test.assertEqual(sum(x[figure] for x in c[part]), c["total"][figure], f"{part} {figure}")
        test.assertEqual(round(sum(x["estimated_cost_usd"] for x in c[part]), 6), c["total"]["estimated_cost_usd"], part)


class WordsTests(unittest.TestCase):
    def test_the_bounds_are_the_engine_s(self):
        self.assertEqual((core.COSTS_MAX_DAYS, core.CEILING_MAX), (usage.MAX_DAYS, usage.CEILING_MAX))
        self.assertEqual([d for d, _ in core.COST_PERIODS], [1, 7, 30])

    def test_an_amount_has_no_more_digits_than_it_deserves(self):
        for value, said in ((None, "-"), (0, "$0.00"), (0.00001, "under $0.0001"), (0.0012, "$0.0012"), (0.25, "$0.2500"),
                            (1, "$1.00"), (12.3456, "$12.35"), (1234.5, "$1,234.50")):
            self.assertEqual(core.money(value), said)

    def test_what_a_person_types_for_a_ceiling(self):
        for typed, value in (("5", 5.0), (" $5.50 ", 5.5), ("5,5", 5.5), (7, 7.0), (0.5, 0.5), ("none", None), ("NONE", None),
                             ("off", None), ("", None), (None, None), ("0", None)):
            self.assertEqual(core.parse_amount(typed), value, repr(typed))
        for typed in ("five", "-3", "1e9", "nan", "inf", True, "1,000,000", -1, 0.0):
            with self.assertRaises(ManagerError, msg=repr(typed)) as refused:
                core.parse_amount(typed)
            self.assertIn("nothing was changed", str(refused.exception))

    def test_the_ceiling_in_words_always_says_estimate(self):
        month = {"estimated_cost_usd": 4.1}
        none = core.ceiling_words({"monthly_usd": None, "percent": None, "level": "none", "warn_at": 80}, month)
        ok = core.ceiling_words({"monthly_usd": 10.0, "percent": 41.0, "level": "ok", "warn_at": 80}, month)
        warn = core.ceiling_words({"monthly_usd": 5.0, "percent": 82.0, "level": "warning", "warn_at": 80}, month)
        over = core.ceiling_words({"monthly_usd": 4.0, "percent": 102.5, "level": "over", "warn_at": 80}, month)
        self.assertEqual(none, "no ceiling set; this month's estimate so far is $4.10")
        self.assertEqual(ok, "this month's estimate is $4.10, 41% of the $10.00 ceiling")
        self.assertTrue(warn.startswith("WARNING: this month's estimate is $4.10, 82% of the $5.00 ceiling"))
        self.assertTrue(over.startswith("OVER THE CEILING: this month's estimate is $4.10, 102% of the $4.00 ceiling"))
        for said in (none, ok, warn, over):
            self.assertIn("estimate", said)
        for said in (warn, over):
            self.assertIn("Nothing is blocked", said)

    def test_one_small_bar_per_day(self):
        def days(*costs, calls=None):
            return [{"estimated_cost_usd": c, "calls": (calls or [1 if c else 0] * len(costs))[n]} for n, c in enumerate(costs)]
        self.assertEqual(core.day_bars(days(0, 0, 0)), "···")
        self.assertEqual(core.day_bars(days(0, 0.5, 1.0, 0.001)), "·▄█▁", "a day with a call is never drawn as empty")
        self.assertEqual(core.day_bars(days(0, 0, 0, calls=[0, 4, 2])), "·█▄", "no estimate above zero: the calls are drawn")
        self.assertEqual(core.bar_values(days(0, 0, calls=[3, 0]))[1], "calls")
        self.assertEqual(len(core.day_bars(days(*([0.1] * 30)))), 30)

    def test_the_month_of_the_running_brains_in_one_line(self):
        rows = [{"state": "running", "port": 1, "slug": "a", "proposals_waiting": 0, "model": "set",
                 "month_estimate_usd": 1.25, "ceiling_level": "over"},
                {"state": "running", "port": 2, "slug": "b", "proposals_waiting": 0, "model": "set",
                 "month_estimate_usd": 0.5, "ceiling_level": "warning"},
                {"state": "stopped", "port": 3, "slug": "c", "proposals_waiting": None, "model": None,
                 "month_estimate_usd": None, "ceiling_level": None}]
        s = core.summary(rows, {"available": True})
        self.assertEqual((s["month_estimate_usd"], s["month_estimate_brains"], s["over_ceiling"], s["near_ceiling"]),
                         (1.75, 2, ["a"], ["b"]))
        self.assertEqual(core.month_words(s), "This month so far, estimate: $1.75 for 2 running Brains · OVER its ceiling: a "
                                              "· near its ceiling: b")
        self.assertEqual(core.month_words(core.summary(rows[2:], {"available": True})), "")


class CostsTests(PricedCase, unittest.TestCase):
    """A note, a file and a web page captured, one proposal approved, a picture: the calls of each kind, with their
    tokens, and sums that agree."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.p = cls.manager.create("Ledger")
        cls.files = Path(cls._tmp.name) / "files"

    def test_1_a_new_brain_has_filed_nothing(self):
        c = self.manager.client(self.p, 15.0)
        wait_until(lambda: c.meaning_status().get("pending") == 0, 60, what="the vectors of the first-run guide")
        c = self.manager.costs("ledger", 7)
        self.assertEqual([k["kind"] for k in c["by_kind"]], ["vectors"], "the guide a new Brain holds was read for search")
        self.assertEqual([k["model"] for k in c["by_model"]], ["text-embedding-3-small"])
        self.assertEqual((len(c["by_day"]), c["items_filed"], c["per_item_usd"]), (7, 0, None))
        self.assertTrue(c["ceiling"]["words"].startswith("no ceiling set; this month's estimate so far is "))
        self.assertEqual((c["estimate"], c["stand_in"], c["files_with"]), (True, True, "gpt-6-sol"))
        self.assertRegex(c["prices"]["read"], r"^\d{4}-\d{2}-\d{2}$")

    def test_2_each_kind_of_call_shows_with_its_tokens_and_the_sums_agree(self):
        m = self.manager
        self.assertTrue(m.capture_note("ledger", "Felt, battens and forty nails.", "Garden shed: the roof")["filed"])
        self.assertTrue(m.capture_file("ledger", str(write(self.files / "starter.md", DOC)))["filed"])
        self.assertTrue(m.capture_url("ledger", self.pages.url + "/pruning")["filed"])
        user = m.add_user("ledger", "Proposer", "propose_items")
        made = propose(self.p.mcp_url, user["token"], "Recipes: leek soup", content="Three leeks, four potatoes, stock.")
        decided = m.decide("ledger", made["proposal"], "approve")
        self.assertEqual(decided["status"], "applied")
        c = m.client(self.p, 15.0)
        wait_until(lambda: not c.filing().get("running") and c.item(decided["item"]).get("filed"), 60, what="the approved item to be filed")
        wait_until(lambda: c.meaning_status().get("pending") == 0, 60, what="the vectors to be computed")
        out = m.costs("ledger", 7)
        kinds = {k["kind"]: k for k in out["by_kind"]}
        self.assertEqual(set(kinds), {"filing", "summary", "vectors"})
        self.assertEqual((kinds["filing"]["calls"], kinds["summary"]["calls"]), (4, 2), "four items filed, two documents summarised")
        for kind in kinds.values():
            self.assertGreater(kind["prompt_tokens"], 0, kind["kind"])
            self.assertGreater(kind["estimated_cost_usd"], 0, kind["kind"])
        self.assertEqual(kinds["vectors"]["completion_tokens"], 0)
        agree(self, out)
        self.assertEqual({k["model"] for k in out["by_model"]}, {"gpt-6-sol", "text-embedding-3-small"})
        self.assertEqual(out["items_filed"], 4)
        self.assertAlmostEqual(out["per_item_usd"], out["total"]["estimated_cost_usd"] / 4)
        self.assertEqual(out["by_day"][-1]["day"], time.strftime("%Y-%m-%d", time.gmtime()))
        self.assertEqual([d["calls"] for d in out["by_day"][:-1]], [0] * 6, "the days before: zeros, not gaps")
        self.assertEqual(out["month"]["estimated_cost_usd"], out["total"]["estimated_cost_usd"])
        self.assertEqual(m.costs("ledger", 1)["total"], out["total"], "everything happened today")

    def test_3_a_picture_is_its_own_kind_with_its_own_model(self):
        picture = self.files / "diagram.png"
        picture.parent.mkdir(parents=True, exist_ok=True)
        picture.write_bytes(png(400, 300))
        self.manager.capture_file("ledger", str(picture))
        out = self.manager.costs("ledger", 1)
        kinds = {k["kind"]: k for k in out["by_kind"]}
        self.assertEqual((kinds["picture"]["calls"], kinds["summary"]["calls"]), (1, 2), "a picture's description is its summary")
        self.assertIn("gpt-4o-mini", {k["model"] for k in out["by_model"]}, "the vision model is not the one chosen: said in models_note")
        self.assertIn("Pictures are described by a small vision model", out["models_note"])
        agree(self, out)

    def test_4_the_model_chosen_for_filing_is_the_one_that_summarises(self):
        m = self.manager
        before = {k["model"]: k["calls"] for k in m.costs("ledger", 1)["by_model"]}
        self.assertNotIn("gpt-6-luna", before)
        m.set_model("ledger", "gpt-6-luna")
        try:
            self.assertTrue(m.capture_file("ledger", str(write(self.files / "rye.md", DOC.replace("rye", "spelt"))))["filed"])
            out = m.costs("ledger", 1)
            after = {k["model"]: k["calls"] for k in out["by_model"]}
            self.assertEqual(after["gpt-6-luna"], 2, "the summary and the filing, both with the model just chosen")
            self.assertEqual(after["gpt-6-sol"], before["gpt-6-sol"], "no more call with the model that was replaced")
            self.assertNotIn("gpt-4o", after, "no fixed summary model any more")
            self.assertEqual(out["files_with"], "gpt-6-luna")
        finally:
            m.set_model("ledger", "gpt-6-sol")

    def test_5_the_ceiling_is_set_shown_changed_removed_and_blocks_nothing(self):
        m = self.manager
        c = m.client(self.p, 15.0)
        wait_until(lambda: c.meaning_status().get("pending") == 0, 60, what="the vectors to be computed")
        spent = m.costs("ledger", 1)["month"]["estimated_cost_usd"]
        self.assertGreater(spent, 0)
        ok = m.set_ceiling("ledger", "100")
        self.assertEqual((ok["ceiling"]["monthly_usd"], ok["ceiling"]["level"], ok["nothing_is_blocked"]), (100.0, "ok", True))
        self.assertEqual(m.costs("ledger", 1)["ceiling"]["monthly_usd"], 100.0)
        self.assertEqual(m.row(m.project("ledger"))["ceiling_level"], "ok")
        near = m.set_ceiling("ledger", spent / 0.9)
        self.assertEqual(near["ceiling"]["level"], "warning")
        self.assertTrue(near["ceiling"]["words"].startswith("WARNING: this month's estimate is "))
        row = m.row(m.project("ledger"))
        self.assertEqual((row["ceiling_level"], row["month_estimate_usd"]), ("warning", spent))
        self.assertEqual(core.summary([row], m.model())["near_ceiling"], ["ledger"])
        over = m.set_ceiling("ledger", spent / 2)
        self.assertEqual((over["ceiling"]["level"], over["ceiling"]["percent"]), ("over", 200.0))
        self.assertIn("Nothing is blocked", over["ceiling"]["words"])
        st = m.status()
        self.assertEqual((st["summary"]["over_ceiling"], st["summary"]["month_estimate_usd"]), (["ledger"], spent))
        filed = m.capture_note("ledger", "Two coats of linseed paint.", "Garden shed: paint")
        self.assertTrue(filed["filed"], "over the ceiling, the archivist still files")
        for bad in ("five", "-2", 0.0, "1e9"):
            with self.assertRaises(ManagerError):
                m.set_ceiling("ledger", bad)
        self.assertEqual(m.costs("ledger", 1)["ceiling"]["level"], "over", "a refused amount changed nothing")
        gone = m.set_ceiling("ledger", "none")
        self.assertEqual((gone["ceiling"]["monthly_usd"], gone["ceiling"]["level"]), (None, "none"))
        self.assertEqual(m.row(m.project("ledger"))["ceiling_level"], "none")

    def test_6_what_is_asked_and_what_is_refused(self):
        m = self.manager
        for days in (0, 367, "week"):
            with self.assertRaises(ManagerError):
                m.costs("ledger", days)
        self.assertEqual(len(m.costs("ledger", 366)["by_day"]), 366)
        source = inspect.getsource(Manager.costs)
        for verb in ('"POST"', '"PUT"', '"PATCH"', '"DELETE"', ".call("):
            self.assertNotIn(verb, source, "Manager.costs only reads")
        token = m.registry.read_token("ledger")
        self.assertNotIn(token, json.dumps(m.costs("ledger", 30)) + json.dumps(m.set_ceiling("ledger", None)))

    def test_7_a_stopped_brain_says_so(self):
        m = self.manager
        m.create("Asleep", start=False)
        for call in (lambda: m.costs("asleep"), lambda: m.set_ceiling("asleep", 5)):
            with self.assertRaises(ManagerError) as stopped:
                call()
            self.assertIn("is stopped: start it first", str(stopped.exception))
        row = m.row(m.project("asleep"))
        self.assertEqual((row["month_estimate_usd"], row["ceiling_level"]), (None, None))


class StandInTests(ManagerCase, unittest.TestCase):
    def test_the_stand_in_alone_is_counted_and_not_priced(self):
        m = self.manager
        m.create("Plain")
        m.capture_note("plain", "Felt, battens and forty nails.", "Garden shed: the roof")
        out = m.costs("plain", 1)
        self.assertGreaterEqual(out["total"]["calls"], 1)
        self.assertEqual((out["total"]["estimated_cost_usd"], out["total"]["unpriced"], out["stand_in"]), (0.0, 0, True))
        self.assertEqual(core.bar_values(out["by_day"])[1], "calls")


COMMAND = [sys.executable, str(REPO / "tools" / "archivist_priced.py")]


class CostsCommandTests(CommandCase, unittest.TestCase):
    """`archivist costs`, each run as its own process, through tools/archivist_priced.py (the same command, with
    engines that price the stand-in model)."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        made = json.loads(cls.run_cli("projects", "create", "Ledger", "--json").stdout)
        cls.pids.add(made["pid"])
        doc = write(Path(cls._tmp.name) / "files" / "starter.md", DOC)
        assert cls.run_cli("capture", "note", "ledger", "--title", "Garden shed: the roof", "--text", "Felt and nails.").returncode == 0
        assert cls.run_cli("capture", "file", "ledger", str(doc)).returncode == 0

    @classmethod
    def run_cli(cls, *args: str, **more_env: str) -> subprocess.CompletedProcess:
        out = subprocess.run([*COMMAND, *args], cwd=str(cls.home.parent), env=cls.env(**more_env), capture_output=True,
                             text=True, timeout=120, stdin=subprocess.DEVNULL)
        cls.outputs += [out.stdout, out.stderr]
        return out

    def settled(self) -> dict:
        """The figures once the background vectors are done: two readings that agree."""
        last = self.js("costs", "ledger")
        for _ in range(40):
            time.sleep(0.5)
            now = self.js("costs", "ledger")
            if now["total"] == last["total"]:
                return now
            last = now
        self.fail("the figures never settled")

    def test_1_help(self):
        self.assertIn("costs", self.ok("--help"))
        text = " ".join(self.ok("costs", "--help").split())
        self.assertIn("usage: archivist costs [-h] [--json] [--days N] project [AMOUNT ...]", text)
        self.assertIn("as an estimate (never an invoice)", text)
        self.assertIn("blocks nothing", text)

    def test_2_the_text_and_the_json_hold_the_same_figures(self):
        c = self.settled()
        agree(self, c)
        text = self.ok("costs", "ledger")
        lines = text.splitlines()
        self.assertEqual(lines[0], "Costs of Ledger: an estimate, not an invoice")
        t = c["total"]
        self.assertEqual(lines[1], f"Estimate for the last 30 days ({c['range']['first']} to {c['range']['last']}, UTC days): "
                                   f"{core.money(t['estimated_cost_usd'])} · {t['calls']} model calls · "
                                   f"{t['prompt_tokens']:,} tokens read, {t['completion_tokens']:,} written")
        self.assertIn(f"Items filed: 2 · estimated average per item filed: {core.money(c['per_item_usd'])}", lines)
        self.assertIn("Calls with no price: 0", lines)
        for k in c["by_kind"]:
            self.assertRegex(text, rf"(?m)^{k['kind']}\s+{k['calls']}\s+{k['prompt_tokens']:,}\s+{k['completion_tokens']:,}\s+"
                                   + core.money(k["estimated_cost_usd"]).replace("$", r"\$"))
        for k in c["by_model"]:
            self.assertRegex(text, rf"(?m)^{k['model']}\s+{k['calls']}\s+{k['prompt_tokens']:,}\s")
        self.assertRegex(text, rf"(?m)^total\s+{t['calls']}\s")
        self.assertIn("Per day, oldest first: " + "·" * 29 + "█", lines)
        self.assertIn("  29 days with no call (each a zero, not shown in this table)", lines)
        self.assertIn(f"Prices read on {c['prices']['read']}, kept in archivist/assistant/llm.py. "
                      "Ceiling: archivist costs ceiling ledger AMOUNT|none", lines)
        for line in lines:  # an amount is never shown without the word
            if "$" in line and not line.startswith(("KIND", "MODEL", "DAY")) and not line[:1].islower() \
                    and not line[:4].isdigit() and not line.startswith(("gpt-", "text-", "total")):
                self.assertIn("estimate", line.lower(), line)
        for header in ("KIND     CALLS  TOKENS READ  WRITTEN  ESTIMATE", "DAY         CALLS  TOKENS READ  WRITTEN  ESTIMATE"):
            self.assertIn(header, text)
        self.assertRegex(text, r"(?m)^MODEL\s+CALLS\s+TOKENS READ\s+WRITTEN\s+ESTIMATE")
        week = self.js("costs", "ledger", "--days", "7")
        self.assertEqual((len(week["by_day"]), week["total"]), (7, c["total"]))
        self.assertIn("Estimate for today (", self.ok("costs", "ledger", "--days", "1"))

    def test_3_the_ceiling_by_the_command(self):
        spent = self.settled()["month"]["estimated_cost_usd"]
        self.assertEqual(self.ok("costs", "ceiling", "ledger"),
                         f"Ledger: no ceiling set; this month's estimate so far is {core.money(spent)}. An estimate, not an invoice.\n")
        text = self.ok("costs", "ceiling", "ledger", "5")
        self.assertEqual(text.splitlines()[0], f"Ledger: The monthly ceiling is $5.00. This month's estimate is {core.money(spent)}, "
                                               f"{spent / 5 * 100:.1f}% of the $5.00 ceiling.")
        self.assertIn("it blocks nothing", text)
        self.assertEqual(self.js("costs", "ceiling", "ledger")["ceiling"]["monthly_usd"], 5.0)
        over = self.js("costs", "ceiling", "ledger", str(spent / 2))
        self.assertEqual((over["ceiling"]["level"], over["nothing_is_blocked"]), ("over", True))
        self.assertIn("OVER THE CEILING", self.ok("costs", "ledger"))
        self.assertIn("OVER its ceiling: ledger", self.ok("status"))
        self.assertEqual(self.run_cli("capture", "note", "ledger", "--title", "Garden shed: paint", "--text", "Linseed.").returncode, 0,
                         "nothing is blocked")
        for bad in ("five", "-3"):
            said = self.fails("costs", "ceiling", "ledger", "--", bad) if bad.startswith("-") else self.fails("costs", "ceiling", "ledger", bad)
            self.assertIn("nothing was changed", said)
        self.assertEqual(self.js("costs", "ceiling", "ledger")["ceiling"]["level"], "over")
        self.assertIn("The monthly ceiling is removed", self.ok("costs", "ceiling", "ledger", "none"))
        self.assertEqual(self.js("costs", "ledger")["ceiling"]["monthly_usd"], None)

    def test_4_what_is_refused_is_one_line(self):
        for args in (("costs", "ledger", "--days", "0"), ("costs", "ledger", "5"), ("costs", "ceiling"),
                     ("costs", "ceiling", "ledger", "5", "6"), ("costs", "nobody")):
            said = self.fails(*args)
            self.assertTrue(said.startswith("archivist: ") and said.count("\n") == 1, said)
        self.assertEqual(self.run_cli("costs").returncode, 2)

    def test_5_no_token_in_any_output(self):
        token = (self.home / "manager" / "tokens" / "ledger.token").read_text().strip()
        self.assertTrue(token, "the owner token's file")
        self.assertNotIn(token, "".join(self.outputs))


if __name__ == "__main__":
    unittest.main()
