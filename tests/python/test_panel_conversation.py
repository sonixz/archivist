"""The conversation with the archivist in the panel (Loop 008), driven by real key presses on really started
engines: q in a Brain, a question typed and sent with Enter, the thinking state with its seconds, the answer and
its numbered sources, a follow-up that keeps the thread, a source opened in the Library and the thread found again
with q, a new thread, the keys listed by ? on an empty line; and, at 80 columns, a Brain with no model that says
why there is no answer and still shows what the search by words found. Every screen seen is searched for the owner
tokens."""
import unittest

from archivist.manager.panel.app import BrainScreen, ConversationScreen, Keys
from tests.python.test_panel import SIZE, squeezed
from tests.python.test_panel_capture import SMALL, WindowCase

STARTER = "Feed the sourdough starter with rye flour every second day. It doubles in six hours at 24 degrees."


class ConversationCase(WindowCase):
    async def type(self, pilot, text: str) -> None:
        await pilot.press(*[{" ": "space", "?": "question_mark"}.get(ch, ch) for ch in text])

    async def open_talk(self, app, pilot, name: str) -> str:
        await self.see(app, pilot, name, "● running")
        await pilot.press("enter")
        await self.see(app, pilot, "Overview", "Library")
        self.assertIsInstance(app.screen, BrainScreen)
        await pilot.press("q")
        shown = await self.see(app, pilot, "ask the archivist", "Ask a question, then Enter")
        self.assertIsInstance(app.screen, ConversationScreen)
        return shown

    def no_token(self) -> None:
        self.assertTrue(self.owner_tokens)
        everything = squeezed("".join(self.screens))
        for token in self.owner_tokens:
            self.assertNotIn(token, everything)

    def fits(self, shown: str, size: tuple[int, int]) -> None:
        lines = shown.rstrip("\n").splitlines()
        self.assertEqual(len(lines), size[1])
        self.assertTrue(all(len(line) <= size[0] for line in lines))


class ConversationPanelTests(ConversationCase):
    EXTRA_ENV = {"ARCHIVIST_FAKE_DELAY_MS": "1500"}  # a model takes seconds: the thinking state must be seen

    async def test_a_question_the_thinking_state_the_answer_a_follow_up_a_source_and_the_thread_kept(self):
        m = self.manager
        m.create("Pantry")
        note = m.capture_note("pantry", STARTER, "Sourdough starter")
        self.assertTrue(note["filed"])
        app = self.panel()
        async with app.run_test(size=SIZE, notifications=True) as pilot:
            await self.open_talk(app, pilot, "Pantry")
            await self.see(app, pilot, "Answers come from what Pantry holds, written by the stand-in model",
                           "Nothing is kept")
            await self.keys(app, pilot, "? Keys", "esc Back", "⏎ Send")
            # ---- ? on an empty line lists the keys; typed in a question it is a character
            await pilot.press("question_mark")
            shown = await self.see(app, pilot, "Keys · Pantry · ask the archivist", "Send the question",
                                   "on an empty line")
            self.assertNotIn("New thread", shown, "no thread yet: nothing to start again")
            self.assertIsInstance(app.screen, Keys)
            await pilot.press("escape")
            await self.see(app, pilot, "Ask a question, then Enter")
            self.assertIsInstance(app.screen, ConversationScreen)
            # ---- a question: Enter sends it, the screen counts the seconds, then the answer and its sources
            await self.type(pilot, "How often do I feed the sourdough starter?")
            await pilot.press("enter")
            shown = await self.see(app, pilot, "you › How often do I feed the sourdough starter?",
                                   "The archivist is thinking…", "archivist › thinking…")
            shown = await self.see(app, pilot, "archivist › From what the Brain holds, [[Sourdough starter]]",
                                   f"1* Sourdough starter · {note['place']}", "estimate $0.00 · nothing written",
                                   "Source of the last answer", timeout=30)
            self.assertNotIn("thinking", shown)
            # ---- a follow-up keeps the thread
            await self.type(pilot, "and how long to double?")
            await pilot.press("enter")
            await self.see(app, pilot, "(follow-up, question 2 of this thread)", timeout=30)
            # ---- Tab to the sources, Enter opens one in the Library; q finds the thread again
            await pilot.press("tab")
            await pilot.pause(0.2)
            await pilot.press("enter")
            shown = await self.see(app, pilot, "Sourdough starter", "its text", STARTER[:40])
            self.assertIsInstance(app.screen, BrainScreen)
            self.assertEqual(app.screen.tab, "library")
            await pilot.press("q")
            await self.see(app, pilot, "you › How often do I feed the sourdough starter?",
                           "(follow-up, question 2 of this thread)")
            self.assertIsInstance(app.screen, ConversationScreen)
            # ---- a new thread forgets the earlier questions
            await pilot.press("ctrl+n")
            shown = await self.gone(app, pilot, "you › How often")
            await self.see(app, pilot, "Ask what the Brain holds")
            await self.type(pilot, "sourdough starter")
            await pilot.press("enter")
            shown = await self.see(app, pilot, "archivist › From what the Brain holds", timeout=30)
            self.assertNotIn("follow-up", shown)
            # ---- Escape while the archivist is thinking: the answer is not lost, q finds it
            await self.type(pilot, "rye flour")
            await pilot.press("enter")
            await self.see(app, pilot, "you › rye flour", "The archivist is thinking…")
            await pilot.press("escape")
            await self.see(app, pilot, "Overview", "Library")
            self.assertIsInstance(app.screen, BrainScreen)
            await pilot.press("q")
            shown = await self.see(app, pilot, "you › rye flour", "(follow-up, question 2 of this thread)", timeout=30)
            self.assertNotIn("thinking", shown)
            # ---- Escape goes back to the Brain
            await pilot.press("escape")
            await self.see(app, pilot, "Overview", "Library")
            self.assertIsInstance(app.screen, BrainScreen)
        self.no_token()


class ConversationWithoutModelTests(ConversationCase):
    EXTRA_ENV = {"ARCHIVIST_ASSISTANT_PROVIDER": ""}  # no stand-in and no key: this Brain has no model

    async def test_at_80_columns_no_model_says_why_and_shows_what_the_words_found(self):
        m = self.manager
        m.create("Shed")
        m.capture_note("shed", "The gutter goes on the north side of the shed.", "Gutter repair")
        app = self.panel()
        async with app.run_test(size=SMALL, notifications=True) as pilot:
            shown = await self.open_talk(app, pilot, "Shed")
            await self.see(app, pilot, "No model key: the archivist cannot write an answer", "Escape, 2, then k")
            await self.type(pilot, "gutter shed")
            await pilot.press("enter")
            shown = await self.see(app, pilot, "This Brain has no model key", "1  Gutter repair · Inbox · by words",
                                   timeout=30)
            self.fits(shown, SMALL)
            self.assertNotIn("Traceback", shown)
            await pilot.press("question_mark")
            shown = await self.see(app, pilot, "Keys · Shed · ask the archivist", "Send the question",
                                   "Open the source", "New thread", "Back")
            self.fits(shown, SMALL)
        self.no_token()


if __name__ == "__main__":
    unittest.main()
