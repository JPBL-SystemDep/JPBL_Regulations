from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import build
from resolver import ValidationError
from validator import validate


class Reg001Tests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "content" / "players").mkdir(parents=True)
        (self.root / "guides").mkdir()
        (self.root / "data").mkdir()
        (self.root / "templates").mkdir()
        (self.root / "assets").mkdir()
        project = Path(__file__).resolve().parents[1]
        shutil.copytree(project / "templates", self.root / "templates", dirs_exist_ok=True)
        shutil.copytree(project / "assets", self.root / "assets", dirs_exist_ok=True)
        (self.root / "data" / "categories.yml").write_text("players: 選手\nroster: 編成\ndraft: ドラフト\n", encoding="utf-8")
        (self.root / "content" / "index.md").write_text("---\ntitle: テスト規程\n---\nテスト用トップページ。\n", encoding="utf-8")
        (self.root / "content" / "players" / "basic.md").write_text(
            "---\ntitle: 基礎能力\ncategory: players\nalso_show_in: [roster]\n---\n# 本文\n## S制限 {#rank-s}\n対象節\n![図](image.png)\n### 子節\n含む\n## 次節 {#next}\n含まない\n", encoding="utf-8")
        (self.root / "content" / "players" / "image.png").write_bytes(b"fixture")

    def tearDown(self):
        shutil.rmtree(self.root)

    def write_guide(self, name: str, text: str):
        (self.root / "guides" / name).write_text(text, encoding="utf-8")

    def test_section_inheritance_and_duplicate_elimination(self):
        self.write_guide("base.yml", "id: base\ntitle: 基底\ninclude: [players/basic#rank-s]\n")
        self.write_guide("child.yml", "id: child\ntitle: 子\nextends: base\ninclude: [players/basic#rank-s, players/basic]\n")
        self.write_guide("grandchild.yml", "id: grandchild\ntitle: 孫\nextends: child\n")
        self.write_guide("section.yml", "id: section\ntitle: 節\ninclude: [players/basic#rank-s]\n")
        _, _, guides = validate(self.root)
        self.assertEqual([(item.path, item.anchor) for item in guides["child"]["_resolved"]], [("players/basic", None)])
        self.assertEqual([(item.path, item.anchor) for item in guides["grandchild"]["_resolved"]], [("players/basic", None)])
        build(self.root, self.root / "site", "/repo")
        page = (self.root / "site" / "guides" / "child.html").read_text(encoding="utf-8")
        self.assertEqual(page.count('class="source-icon"'), 1)
        self.assertNotIn("正式規程からの引用", page)
        section_page = (self.root / "site" / "guides" / "section.html").read_text(encoding="utf-8")
        self.assertIn("対象節", section_page)
        self.assertIn("子節", section_page)
        self.assertNotIn("含まない", section_page)
        self.assertIn("players/basic.html#rank-s", section_page)
        self.assertIn('/repo/content/players/image.png', section_page)
        self.assertTrue((self.root / "site" / "content" / "players" / "image.png").exists())
        self.assertTrue((self.root / "site" / "categories" / "roster.html").exists())

    def test_cycle_and_missing_anchor_are_errors(self):
        self.write_guide("a.yml", "id: a\ntitle: A\nextends: b\n")
        self.write_guide("b.yml", "id: b\ntitle: B\nextends: a\n")
        with self.assertRaisesRegex(ValidationError, "循環継承"):
            validate(self.root)
        (self.root / "guides" / "a.yml").write_text("id: a\ntitle: A\ninclude: [players/basic#missing]\n", encoding="utf-8")
        (self.root / "guides" / "b.yml").unlink()
        with self.assertRaisesRegex(ValidationError, "固定アンカー"):
            validate(self.root)
        (self.root / "guides" / "a.yml").write_text("id: a\ntitle: A\ninclude: [players/missing]\n", encoding="utf-8")
        with self.assertRaisesRegex(ValidationError, "存在しない規程"):
            validate(self.root)


if __name__ == "__main__":
    unittest.main()
