from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "scripts"))
from build import build
from quick_reference import load_quick_references
from resolver import ValidationError, load_regulations, load_yaml
from validator import validate


class IdParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.links = [], []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            self.ids.append(values["id"])
        if tag == "a" and "href" in values:
            self.links.append(values["href"])


class Reg004GuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.site = Path(cls.temp.name) / "site"
        build(PROJECT, cls.site, "/JPBL_Regulations")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_hidden_parent_is_resolved_but_not_published(self):
        _, _, guides = validate(PROJECT)
        self.assertTrue(guides["player-creation-common"]["hidden"])
        self.assertFalse((self.site / "guides" / "player-creation-common.html").exists())
        index = (self.site / "guides" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("選手作成共通規程", index)
        self.assertIn("選手作成（野手）", index)
        self.assertIn("選手作成（投手）", index)

    def test_quick_reference_and_guide_ids_are_valid(self):
        _, _, guides = validate(PROJECT)
        for guide in ("batter-creation", "pitcher-creation"):
            page = (self.site / "guides" / f"{guide}.html").read_text(encoding="utf-8")
            parser = IdParser()
            parser.feed(page)
            self.assertEqual(len(parser.ids), len(set(parser.ids)))
            self.assertIn('class="star-slots"', page)
            self.assertIn("選手作成早見表", page)
            self.assertIn("<details", page)
            self.assertIn("guide-", page)
            self.assertNotIn('type="checkbox"', page)
            self.assertFalse(any(ref.path.startswith("draft/") for ref in guides[guide]["_resolved"]))
            for link in parser.links:
                if link.startswith("#guide-"):
                    self.assertIn(link[1:], parser.ids)

    def test_summary_hash_mismatch_is_an_error(self):
        temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temp)
        shutil.copytree(PROJECT / "data" / "quick-reference", temp / "data" / "quick-reference")
        common = temp / "data" / "quick-reference" / "player-common.yml"
        common.write_text(common.read_text(encoding="utf-8").replace("0c44ba3e6bd92bbcea8a1869ba45522a105550f60d124c4fe5895d284babf302", "f" * 64), encoding="utf-8")
        regulations = load_regulations(PROJECT / "content", load_yaml(PROJECT / "data" / "categories.yml"))
        with self.assertRaisesRegex(ValidationError, "更新されています"):
            load_quick_references(temp, regulations)


if __name__ == "__main__":
    unittest.main()
