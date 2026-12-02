"""The Costs tab (Loop 007), driven by real key presses on really started engines: key 8 in a Brain, the range
(today, 7 days, 30 days), the kinds and the models, the monthly ceiling set with one key and one number and its
warnings at 80 and 100 percent, the month on the list of Brains; and the same tab at 80 columns.

The engines of the first test are tools/engine_priced.py (the stand-in model, priced as the provider's models are,
so that the sums are not zeros); the second runs the stand-in alone. Every screen seen is searched for the owner
tokens."""
import re
import unittest
from pathlib import Path
from unittest import mock

from archivist.manager import core, engines
from archivist.manager.panel.app import Ask, BrainScreen, Keys
from tests.python.manager_support import wait_until
from tests.python.test_manager_capture import write
from tests.python.test_manager_costs import DOC
from tests.python.test_panel import SIZE, flat, squeezed
from tests.python.test_panel_capture import SMALL, WindowCase, inside
from tools import engine_priced


class CostsCase(WindowCase):
    def filled(self, name: str = "Ledger") -> None:
        m = self.manager
        project = m.create(name)
        slug = project.slug
        self.assertTrue(m.capture_note(slug, "Felt, battens and forty nails.", "Garden shed: the roof")["filed"])
        self.assertTrue(m.capture_file(slug, str(write(Path(self._tmp.name) / "files" / "starter.md", DOC)))["filed"])
        c = m.client(project, 15.0)
        wait_until(lambda: c.meaning_status().get("pending") == 0, 60, what="the vectors to be computed")

    async def open_costs(self, app, pilot, name: str = "Ledger") -> str:
        await self.see(app, pilot, name, "● running")
        await pilot.press("enter")
        await self.see(app, pilot, "Overview", "Costs")
        self.assertIsInstance(app.screen, BrainScreen)
        await pilot.press("8")
        return await self.see(app, pilot, "Estimate, not an invoice", "By model")

    async def ceiling(self, app, pilot, typed: str) -> None:
        await pilot.press("g")
        await self.see(app, pilot, "Monthly ceiling for", "nothing is blocked")
        self.assertIsInstance(app.screen, Ask)
        await self.type(pilot, typed)
        await pilot.press("enter")

    def no_token(self) -> None:
        self.assertTrue(self.owner_tokens)
        everything = squeezed("".join(self.screens))
        for token in self.owner_tokens:
            self.assertNotIn(token, everything)

    def fits(self, shown: str, size: tuple[int, int]) -> None:
        lines = shown.rstrip("\n").splitlines()
        self.assertEqual(len(lines), size[1])
        self.assertTrue(all(len(line) <= size[0] for line in lines))


class CostsPanelTests(CostsCase):
    def setUp(self) -> None:
        super().setUp()
        patch = mock.patch.object(engines, "ENGINE_MODULE", engine_priced.ENGINE_MODULE)
        patch.start()
        self.addCleanup(patch.stop)

    async def test_the_tab_the_range_the_ceiling_and_the_list_of_brains(self):
        m = self.manager
        self.filled()
        c = m.costs("ledger", 30)
        spent = c["month"]["estimated_cost_usd"]
        self.assertGreater(spent, 0)
        app = self.panel()
        async with app.run_test(size=SIZE, notifications=True) as pilot:
            # ---- the list of Brains: the month's estimate of each running Brain, and the total
            shown = await self.see(app, pilot, "Ledger", "● running",
                                   f"This month so far, estimate: {core.money(spent)} for 1 running Brain · not an invoice")
            self.assertRegex(shown, r"Brain\s+State\s+Address\s+Items\s+Inbox\s+Waiting\s+Estimate\s+Memory")
            self.assertRegex(shown, r"Ledger\s+● running\s+127\.0\.0\.1:\d+\s+2\s+0\s+0\s+" + re.escape(core.money(spent)))
            self.assertIn(f"No ceiling set; this month's estimate so far is {core.money(spent)}", shown)
            # ---- key 8: the same figures as `archivist costs` (Manager.costs), each amount next to « estimate »
            shown = await self.open_costs(app, pilot)
            t = c["total"]
            for said in ("Estimate, not an invoice · today · 7 days · [30 days] · w changes the range",
                         f"Estimate        {core.money(t['estimated_cost_usd'])} for the last 30 days · {t['calls']} model calls",
                         f"Tokens          {t['prompt_tokens']:,} read · {t['completion_tokens']:,} written",
                         f"Per item filed  estimate {core.money(c['per_item_usd'])} on average · 2 items filed",
                         "No price        0 calls",
                         f"Month {c['month']['month']}   estimate {core.money(spent)} · no ceiling: g sets one",
                         "Per day         " + "·" * 29 + "█",
                         f"a bar a day, oldest first · tallest {c['by_day'][-1]['day'][5:]}: estimate {core.money(spent)}",
                         "By kind of use           Calls       Read  Written  Estimate  Share",
                         "By model                 Calls       Read  Written  Estimate  Share"):
                self.assertIn(said, shown)
            self.assertEqual([k["kind"] for k in c["by_kind"]], ["filing", "summary", "vectors"])
            for k in c["by_kind"] + [{**x, "kind": x["model"]} for x in c["by_model"]]:
                self.assertRegex(shown, rf"(?m)^\s*{re.escape(k['kind'])}\s+{k['calls']}\s+{k['prompt_tokens']:,}\s+"
                                        rf"{k['completion_tokens']:,}\s+<?\$[\d.]+\s+\d+%")
            self.assertRegex(shown, rf"(?m)^\s*total\s+{t['calls']}\s+{t['prompt_tokens']:,}\s+{t['completion_tokens']:,}\s+"
                                    + re.escape(core.money(t["estimated_cost_usd"])) + r"\s+100%")
            one = flat(shown)
            self.assertIn("An estimate, not an invoice: the tokens the provider's answers reported", one)
            self.assertIn("Left out: calls that failed before an answer, calls whose model has no price in the table", one)
            self.assertIn("Pictures are described by a small vision model and vectors are made by a vector model", one)
            self.assertIn(f"Prices read on {c['prices']['read']}, kept in archivist/assistant/llm.py.", one)
            for line in shown.splitlines():  # a dollar amount never stands on a line without the word, or under its column
                if "$" in line and "estimate" not in line.lower():
                    self.assertRegex(line, r"^\s*\S.*\s+[\d,]+\s+[\d,]+\s+[\d,]+\s+<?\$[\d.]+\s+\d+%", line)
            await self.keys(app, pilot, "w Today, 7 or 30 days", "g Monthly ceiling", "1-8 Tabs", absent=("a Capture", "k Model key"))
            # ---- w: today, then 7 days, then 30 days again
            await pilot.press("w")
            shown = await self.see(app, pilot, "· [today] · 7 days · 30 days ·", f"{core.money(spent)} for today")
            self.assertIn("Per day         ███", shown)
            await pilot.press("w")
            shown = await self.see(app, pilot, "· today · [7 days] · 30 days ·", "for the last 7 days")
            self.assertIn("Per day         " + "···" * 6 + "███", shown)
            # ---- g and one number: a ceiling the month's estimate is under
            await self.ceiling(app, pilot, "100")
            await self.see(app, pilot, "The monthly ceiling is $100.00. A ceiling warns at 80% and at 100% of the month's estimate; "
                                       "nothing is blocked.")
            shown = await self.see(app, pilot, f"estimate {core.money(spent)} of a $100.00 ceiling · 0% · g changes it")
            self.assertNotIn("WARNING", shown)
            # ---- changed: the estimate is past 80 percent of it
            near = f"{spent / 0.9:.6f}"
            await self.ceiling(app, pilot, near)
            shown = await self.see(app, pilot, f"WARNING: this month's estimate is {core.money(spent)}, 90% of the",
                                   "Nothing is blocked. g changes the ceiling.")
            self.assertIn("the warning starts at 80%", flat(shown))
            # ---- changed again: past 100 percent, and the archivist still files
            await pilot.press("g")
            await self.see(app, pilot, "Monthly ceiling for Ledger", f"Now: {core.money(float(near))} a month.")
            await self.type(pilot, f"{spent / 2:.6f}")
            await pilot.press("enter")
            await self.see(app, pilot, f"OVER THE CEILING: this month's estimate is {core.money(spent)}, 200% of the",
                           "Nothing is blocked: the archivist goes on filing. g changes the ceiling.")
            self.assertTrue(m.capture_note("ledger", "Two coats of linseed paint.", "Garden shed: paint")["filed"])
            await self.see(app, pilot, "3 items filed")  # the tab follows by itself: nothing was blocked
            # ---- what is not an amount changes nothing, and says so
            await self.ceiling(app, pilot, "five")
            await self.see(app, pilot, "The ceiling was not changed: 'five' is not an amount: give dollars for one month "
                                       "(for example 5), or none; nothing was changed")
            self.assertEqual(m.costs("ledger", 1)["ceiling"]["level"], "over")
            # ---- the list of Brains says it too
            await pilot.press("escape")
            shown = await self.see(app, pilot, "Brains", "· OVER its ceiling: ledger · not an invoice", "OVER THE CEILING: this month's estimate is")
            self.assertRegex(shown, r"Ledger\s+● running\s+\S+\s+3\s+0\s+0\s+<?\$[\d.]+ !!")
            m.set_ceiling("ledger", f"{m.costs('ledger', 1)['month']['estimated_cost_usd'] / 0.85:.6f}")
            shown = await self.see(app, pilot, "· near its ceiling: ledger · not an invoice", "WARNING: this month's estimate is")
            self.assertRegex(shown, r"Ledger\s+● running\s+\S+\s+3\s+0\s+0\s+<?\$[\d.]+ !\s")
            # ---- removed, from the tab
            await pilot.press("enter")
            await self.see(app, pilot, "Overview", "Costs")
            await pilot.press("8")
            await self.see(app, pilot, "WARNING: this month's estimate is")
            await self.ceiling(app, pilot, "none")
            await self.see(app, pilot, "The monthly ceiling is removed.")
            shown = await self.see(app, pilot, "· no ceiling: g sets one")
            self.assertNotIn("WARNING", shown)
            self.assertIsNone(m.costs("ledger", 1)["ceiling"]["monthly_usd"])
        self.no_token()


class CostsSmallTests(CostsCase):
    async def test_at_80_columns_the_tab_reads_whole_and_the_keys_window_lists_its_keys(self):
        self.filled()  # the stand-in alone: counted, and no price applied
        c = self.manager.costs("ledger", 30)
        self.assertEqual(c["total"]["estimated_cost_usd"], 0.0)
        app = self.panel()
        async with app.run_test(size=SMALL, notifications=True) as pilot:
            shown = await self.see(app, pilot, "Ledger", "● running", "This month so far, estimate: $0.00 for 1 running Brain · not an invoice")
            self.fits(shown, SMALL)
            self.assertIn("No ceiling set; this month's estimate so far is $0.00", shown)
            shown = await self.open_costs(app, pilot)
            self.fits(shown, SMALL)
            t = c["total"]
            for said in ("Overview  Archivist  MCP  Access  Journal  Library  Data  Costs",
                         "Estimate, not an invoice · today · 7 days · [30 days] · w changes the range",
                         f"Estimate        $0.00 for the last 30 days · {t['calls']} model calls",
                         "the stand-in model: calls counted, no price applied",
                         "Per item filed  estimate $0.00 on average · 2 items filed",
                         "Month " + c["month"]["month"] + "   estimate $0.00 · no ceiling: g sets one",
                         "Per day         " + "·" * 29 + "█",
                         f"tallest {c['by_day'][-1]['day'][5:]}: {t['calls']} calls",
                         "By kind of use           Calls       Read  Written  Estimate  Share",
                         "By model                 Calls       Read  Written  Estimate  Share"):
                self.assertIn(said, shown)  # each of these lines is whole: nothing is cut at 80 columns
            for k in c["by_kind"]:
                self.assertRegex(shown, rf"(?m)^\s*{k['kind']}\s+{k['calls']}\s+{k['prompt_tokens']:,}\s+{k['completion_tokens']:,}\s+\$0\.00\s+-")
            # ---- the rest is one scroll away: the cursor is in the tab, ↓ moves it
            await pilot.press("pagedown")
            shown = await self.see(app, pilot, "Prices read on")
            self.fits(shown, SMALL)
            self.assertIn("An estimate, not an invoice: the tokens the provider's answers reported", flat(shown))
            # ---- ? lists the keys the narrow line at the bottom cannot show
            await pilot.press("question_mark")
            shown = await self.see(app, pilot, "Keys · Ledger")
            self.assertIsInstance(app.screen, Keys)
            self.fits(shown, SMALL)
            window = inside(shown)
            for key in ("1-8 Tabs", "w Today, 7 or 30 days", "g Monthly ceiling", "esc Back", "x Stop"):
                self.assertIn(key, window)
            await pilot.press("escape")
            # ---- the ceiling's window fits too, and one number is enough
            await pilot.press("g")
            shown = await self.see(app, pilot, "Monthly ceiling for Ledger", "Now: no ceiling.", "A warning only: nothing is blocked.")
            self.fits(shown, SMALL)
            await self.type(pilot, "5")
            await pilot.press("enter")
            await pilot.press("home")
            shown = await self.see(app, pilot, "estimate $0.00 of a $5.00 ceiling · 0% · g changes it")
            self.fits(shown, SMALL)
            self.assertEqual(self.manager.costs("ledger", 1)["ceiling"]["monthly_usd"], 5.0)
        self.no_token()


if __name__ == "__main__":
    unittest.main()
