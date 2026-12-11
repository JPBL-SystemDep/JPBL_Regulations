from __future__ import annotations

from html.parser import HTMLParser
import json
from pathlib import Path
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "scripts"))
from build import build


class _Ids(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids: set[str] = set()

    def handle_starttag(self, tag, attrs):
        value = dict(attrs).get("id")
        if value:
            self.ids.add(value)


class Reg003SearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.site = Path(cls.temp.name) / "site"
        build(PROJECT, cls.site, "/JPBL_Regulations")
        cls.index = json.loads((cls.site / "assets/data/search-index.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_schema_unique_records_and_generated_destinations(self):
        self.assertEqual(self.index["schema_version"], 1)
        records = self.index["records"]
        self.assertTrue(records)
        self.assertEqual(len(records), len({record["id"] for record in records}))
        for record in records:
            self.assertIsInstance(record["text"], str)
            self.assertNotIn("<", record["text"])
            target, _, anchor = record["url"].removeprefix("/JPBL_Regulations/").partition("#")
            page = self.site / target
            self.assertTrue(page.exists(), record["url"])
            if anchor:
                parser = _Ids()
                parser.feed(page.read_text(encoding="utf-8"))
                self.assertIn(anchor, parser.ids, record["url"])

    def test_required_terms_are_present_in_sections_or_tables(self):
        haystacks = [" ".join(str(record[key]) for key in ("title", "heading", "text", "description", "subcategory"))
                     for record in self.index["records"]]
        for term in ("対ピンチ", "☆470", "外国人", "7月31日", "無効試合"):
            self.assertTrue(any(term in value for value in haystacks), term)

    def test_search_page_references_hashed_index_and_assets(self):
        page = (self.site / "search.html").read_text(encoding="utf-8")
        self.assertRegex(page, r"search-index\.json\?v=[0-9a-f]{12}")
        self.assertRegex(page, r"assets/css/search\.css\?v=[0-9a-f]{12}")
        self.assertRegex(page, r"assets/js/search\.js\?v=[0-9a-f]{12}")
        self.assertIn('aria-live="polite"', page)
        self.assertIn('href="/JPBL_Regulations/search.html"', page)


if __name__ == "__main__":
    unittest.main()
