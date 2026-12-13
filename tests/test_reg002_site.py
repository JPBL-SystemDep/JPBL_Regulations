from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "scripts"))
from build import build


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids: list[str] = []
        self.links: list[str] = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            self.ids.append(values["id"])
        if tag in ("a", "img", "link", "script"):
            value = values.get("href") or values.get("src")
            if value:
                self.links.append(value)


class Reg002GeneratedSiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.site = Path(cls.temp.name) / "site"
        build(PROJECT, cls.site, "/JPBL_Regulations")
        cls.pages = {}
        for page in cls.site.rglob("*.html"):
            parser = PageParser()
            parser.feed(page.read_text(encoding="utf-8"))
            cls.pages[page.relative_to(cls.site).as_posix()] = parser

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_no_duplicate_ids_and_internal_html_links_resolve(self):
        for relative, parser in self.pages.items():
            self.assertEqual(len(parser.ids), len(set(parser.ids)), relative)
            for link in parser.links:
                if link.startswith(("http:", "https:", "mailto:", "data:")):
                    continue
                target, _, fragment = link.partition("#")
                if target.startswith("/JPBL_Regulations/"):
                    target = target.removeprefix("/JPBL_Regulations/")
                elif not target:
                    target = relative
                else:
                    continue
                if not target.endswith(".html"):
                    continue
                self.assertIn(target, self.pages, f"{relative}: {link}")
                if fragment:
                    self.assertIn(fragment, self.pages[target].ids, f"{relative}: {link}")

    def test_required_pages_and_title_links_exist(self):
        for expected in ("index.html", "all.html", "guides/index.html", "categories/players.html", "content/players/basic-abilities.html"):
            self.assertIn(expected, self.pages)
        all_page = (self.site / "all.html").read_text(encoding="utf-8")
        self.assertNotIn("個別規程を開く", all_page)
        self.assertNotIn("カテゴリを開く", all_page)
        self.assertIn('href="/JPBL_Regulations/categories/players.html"', all_page)

    def test_aggregate_headings_tables_and_compact_controls(self):
        all_page = (self.site / "all.html").read_text(encoding="utf-8")
        category_page = (self.site / "categories" / "players.html").read_text(encoding="utf-8")
        self.assertIn('<h2><a href="/JPBL_Regulations/categories/players.html">', all_page)
        self.assertIn('<h3 class="regulation-title">', all_page)
        self.assertIn('<h4 id="reg-', all_page)
        self.assertIn('<h2 class="regulation-title">', category_page)
        self.assertIn('<h3 id="reg-', category_page)
        self.assertIn('class="table-scroll"', all_page)
        self.assertIn('data-view-switch', all_page)
        self.assertNotIn('<p class="eyebrow">', all_page)
        self.assertNotIn('>リンクをコピー<', all_page)

    def test_hashed_assets_and_sidebar_controls_exist(self):
        page = (self.site / "all.html").read_text(encoding="utf-8")
        self.assertRegex(page, r"assets/css/components\.css\?v=[0-9a-f]{12}")
        self.assertRegex(page, r"assets/js/navigation\.js\?v=[0-9a-f]{12}")
        self.assertIn('class="sidebar-container"', page)
        self.assertIn('data-view-switch', page)
        self.assertIn('<svg viewBox="0 0 16 16"', page)

    def test_document_layout_copy_svg_and_default_table_width(self):
        page = (self.site / "content" / "players" / "basic-abilities.html").read_text(encoding="utf-8")
        aggregate = (self.site / "all.html").read_text(encoding="utf-8")
        self.assertIn('site-main document-layout', page)
        self.assertIn('class="copy-link"', page)
        self.assertIn('<svg viewBox="0 0 16 16"', page)
        self.assertNotIn('requires-wide', aggregate)

    def test_shared_width_and_left_toc_layout(self):
        styles = (PROJECT / "assets" / "css" / "design-system.css").read_text(encoding="utf-8")
        components = (PROJECT / "assets" / "css" / "components.css").read_text(encoding="utf-8")
        page = (self.site / "content" / "players" / "basic-abilities.html").read_text(encoding="utf-8")
        guide = (self.site / "guides" / "batter-creation.html").read_text(encoding="utf-8")
        self.assertIn("--site-max-width:1600px", styles)
        self.assertIn("max-width:var(--site-max-width)", styles)
        self.assertIn("grid-template-columns:var(--site-sidebar-width) minmax(0,1fr)", components)
        self.assertIn('class="toc-panel panel"', page)
        self.assertIn('class="toc-panel panel"', guide)
        self.assertNotIn('page-toc', page)

    def test_masonry_hooks_preserve_single_dom_sequence(self):
        page = (self.site / "all.html").read_text(encoding="utf-8")
        script = (PROJECT / "assets" / "js" / "navigation.js").read_text(encoding="utf-8")
        self.assertIn('data-aggregate-grid', page)
        self.assertIn('masonry-active', script)
        self.assertIn('ResizeObserver', script)
        self.assertNotIn('column-count', script)

    def test_masonry_spacing_and_per_column_divider_hooks(self):
        script = (PROJECT / "assets" / "js" / "navigation.js").read_text(encoding="utf-8")
        styles = (PROJECT / "assets" / "css" / "regulations.css").read_text(encoding="utf-8")
        self.assertIn('--masonry-before-gap', script)
        self.assertIn('masonry-divider', script)
        self.assertNotIn('masonry-divider::before{position:absolute', styles)
        self.assertIn('.category-header + .aggregate-grid{margin-top:24px}', styles)
        self.assertIn('--masonry-column-gap:32px', styles)
        self.assertIn('.regulation-entry.masonry-divider{box-sizing:border-box;padding-top:16px;border-top:1px solid var(--line)}', styles)
        self.assertIn('.aggregate-page .aggregate-body h4{margin:12px 0 6px}', styles)


if __name__ == "__main__":
    unittest.main()
