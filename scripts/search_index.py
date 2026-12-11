"""正式規程の Markdown からクライアント検索用インデックスを作る。"""
from __future__ import annotations

from html.parser import HTMLParser
from typing import Any


class _SectionParser(HTMLParser):
    """Markdown の変換済み HTML を、見出し単位の安全なテキストに分解する。"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.sections: list[dict[str, Any]] = []
        self._intro: list[str] = []
        self._current: dict[str, Any] | None = None
        self._stack: list[tuple[int, str]] = []
        self._heading: tuple[int, str, list[str], str | None] | None = None
        self._in_ignored = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style"}:
            self._in_ignored += 1
            return
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            level = int(tag[1])
            anchor = dict(attrs).get("id")
            self._heading = (level, tag, [], anchor)
        elif tag == "br":
            self._append(" ")
        elif tag == "tr":
            self._append("\n")
        elif tag in {"td", "th"}:
            self._append(" | ")
        elif tag in {"p", "li", "blockquote", "pre", "div"}:
            self._append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"}:
            self._in_ignored = max(0, self._in_ignored - 1)
            return
        if self._heading and tag == self._heading[1]:
            level, _tag, parts, anchor = self._heading
            heading = _clean("".join(parts))
            while self._stack and self._stack[-1][0] >= level:
                self._stack.pop()
            path = [item[1] for item in self._stack] + ([heading] if heading else [])
            section = {"heading": heading, "heading_path": path, "anchor": anchor, "parts": []}
            self.sections.append(section)
            self._current = section
            if heading:
                self._stack.append((level, heading))
            self._heading = None
        elif tag in {"p", "li", "blockquote", "pre", "tr"}:
            self._append("\n")

    def handle_data(self, data: str) -> None:
        if self._in_ignored:
            return
        if self._heading:
            self._heading[2].append(data)
        else:
            self._append(data)

    def _append(self, text: str) -> None:
        if self._heading:
            self._heading[2].append(text)
        elif self._current is not None:
            self._current["parts"].append(text)
        else:
            self._intro.append(text)

    def result(self) -> tuple[str, list[dict[str, Any]]]:
        return _clean("".join(self._intro)), self.sections


def _clean(value: str) -> str:
    return " ".join(value.replace("\xa0", " ").split())


def make_search_index(regulations, categories: dict[str, str], render_markdown, source_url) -> dict[str, Any]:
    """Return deterministic, non-duplicated search records for official regulations."""
    records: list[dict[str, Any]] = []
    category_order = {category: index for index, category in enumerate(categories)}
    members = [item for item in regulations.values() if item.path != "index"]
    members.sort(key=lambda item: (category_order.get(item.meta.get("category"), len(categories)), item.meta.get("order", 999999), item.path))
    for regulation in members:
        parser = _SectionParser()
        parser.feed(render_markdown(regulation.body, regulation.path))
        intro, sections = parser.result()
        meta = regulation.meta
        category = meta.get("category", "")
        additional = list(meta.get("also_show_in") or [])
        labels = [categories[item] for item in [category, *additional] if item in categories]
        common = {
            "path": regulation.path,
            "title": str(meta.get("title", regulation.path)),
            "description": str(meta.get("description", "")),
            "category": category,
            "category_name": categories.get(category, category),
            "also_show_in": additional,
            "category_labels": labels,
            "subcategory": str(meta.get("subcategory", "")),
        }
        # 見出し前に本文があれば導入として残す。本文が空の場合もタイトル検索の代表を確保する。
        if intro or not sections:
            records.append({**common, "id": regulation.path, "heading": "", "heading_path": [], "anchor": None,
                            "text": intro, "url": source_url(regulation.path, None), "order": len(records)})
        for section in sections:
            anchor = section["anchor"]
            records.append({**common, "id": f"{regulation.path}#{anchor or 'section-' + str(len(records))}", "heading": section["heading"], "heading_path": section["heading_path"],
                            "anchor": anchor, "text": _clean("".join(section["parts"])),
                            "url": source_url(regulation.path, anchor), "order": len(records)})
    return {"schema_version": 1, "records": records}
