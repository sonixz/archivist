"""Internet access (2026-11-04): search, read a page, add it only when asked; web content stays data."""
import tempfile
import unittest
from pathlib import Path

from archivist import database
from archivist.assistant.llm import FakeChat, parse_web_search
from archivist.brain.seed import seed_if_empty

PAGE = "Offre: Analyste DevSecOps à Montréal. Azure, Sentinel, Bicep. Hybride, 2 jours au bureau. " * 8


class WebTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "w.sqlite3"
        database.migrate(self.db)
        self.conn = database.connect(self.db)
        seed_if_empty(self.conn)
        self.client = FakeChat()

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def test_openai_citations_become_clean_sources(self):
        data = {"output": [{"type": "message", "content": [{
            "text": "Astek recrute ([emplois.ca](https://www.emplois.ca/x?utm_source=openai)).",
            "annotations": [{"type": "url_citation", "url": "https://www.emplois.ca/x?utm_source=openai", "title": "Astek"}]}]}],
            "usage": {"input_tokens": 5, "output_tokens": 2}}
        out = parse_web_search(data, "gpt-4o-mini")
        self.assertEqual(out["text"], "Astek recrute.")
        self.assertEqual(out["sources"], [{"title": "Astek", "url": "https://www.emplois.ca/x"}])


if __name__ == "__main__":
    unittest.main()
