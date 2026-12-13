"""GitHub Pages 用の静的 HTML を生成する。検証失敗時には出力を変更しない。"""
from __future__ import annotations

import argparse
import copy
import hashlib
import html
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import tempfile

import markdown
from jinja2 import Environment, FileSystemLoader, select_autoescape

from resolver import ValidationError, extract_section, normalise_reference
from validator import validate
from quick_reference import load_quick_references
from search_index import make_search_index


MD_LINK = re.compile(r'(?P<attribute>href|src)="(?P<target>[^"#][^"]*?)(?P<fragment>#[^"]*)?"')


def base_prefix(value: str) -> str:
    value = value.strip()
    if not value or value == "/":
        return ""
    return "/" + value.strip("/")


def resolve_content_target(source_path: str, target: str) -> str | None:
    """content 内の相対参照を、公開先から辿れる論理パスにする。"""
    parts: list[str] = []
    for part in (PurePosixPath(source_path).parent / target).parts:
        if part in ("", "."):
            continue
        if part == "..":
            if parts:
                parts.pop()
            else:
                return None  # content の外へ出る参照は元のまま扱う
        else:
            parts.append(part)
    return "/".join(parts)


def flatten_toc(tokens: list[dict], result: list[dict] | None = None) -> list[dict]:
    result = result if result is not None else []
    for token in tokens:
        result.append({"id": token["id"], "name": token["name"], "level": token["level"]})
        flatten_toc(token.get("children", []), result)
    return result


def markdown_with_toc(text: str, source_path: str, base_url: str) -> tuple[str, list[dict]]:
    renderer = markdown.Markdown(extensions=["extra", "attr_list", "sane_lists", "toc"])
    rendered = renderer.convert(text)


    def replace(match: re.Match) -> str:
        target = match.group("target")
        # 外部 URL、絶対 URL、ページ内リンクは変更しない。
        if "://" in target or target.startswith(("/", "mailto:", "data:")):
            return match.group(0)
        clean, separator, query = target.partition("?")
        if source_path == "index":
            target = f"{base_url}/{clean}"
            if separator:
                target += separator + query
            return f'{match.group("attribute")}="{html.escape(target, quote=True)}{match.group("fragment") or ""}"'
        resolved = resolve_content_target(source_path, clean)
        if resolved is None:
            return match.group(0)
        if clean.endswith(".md"):
            target = f"{base_url}/content/{PurePosixPath(resolved).with_suffix('.html').as_posix()}"
        else:
            target = f"{base_url}/content/{resolved}"
        if separator:
            target += separator + query
        return f'{match.group("attribute")}="{html.escape(target, quote=True)}{match.group("fragment") or ""}"'

    rendered = MD_LINK.sub(replace, rendered)
    def normalise_cell(match: re.Match) -> str:
        attrs = re.sub(r'\s+align="[^"]*"', "", match.group(2) or "", flags=re.I)
        attrs = re.sub(r'\s+style="[^"]*text-align\s*:\s*[^;\"]+;?[^\"]*"', "", attrs, flags=re.I)
        return f"<{match.group(1)}{attrs} style=\"text-align: left;\">"
    rendered = re.sub(r"<(th|td)(\s[^>]*)?>", normalise_cell, rendered, flags=re.I)
    rendered = re.sub(r"(<table\b[^>]*>.*?</table>)", r'<div class="table-scroll" tabindex="0" role="region" aria-label="表（横スクロール可能）">\1</div>', rendered, flags=re.DOTALL)
    return rendered, flatten_toc(renderer.toc_tokens)


def markdown_html(text: str, source_path: str, base_url: str) -> str:
    return markdown_with_toc(text, source_path, base_url)[0]


def add_copy_links(rendered: str, path: str, base_url: str) -> str:
    pattern = re.compile(r'(<h([2-6]) id="([^"]+)">)(.*?)(</h\2>)', re.DOTALL)
    def add(match: re.Match) -> str:
        url = html.escape(source_url(path, match.group(3), base_url), quote=True)
        return f'{match.group(1)}{match.group(4)}<button class="copy-link" type="button" data-copy-link="{url}" aria-label="この見出しへのリンクをコピー" title="この見出しへのリンクをコピー"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M6.5 9.5 9.5 6.5M5 11H4a3 3 0 0 1 0-6h2M11 5h1a3 3 0 0 1 0 6h-2" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.5"/></svg><span class="sr-only">この見出しへのリンクをコピー</span></button>{match.group(5)}'
    return pattern.sub(add, rendered)


def source_url(path: str, anchor: str | None, base_url: str) -> str:
    suffix = f"#{anchor}" if anchor else ""
    return f"{base_url}/content/{path}.html{suffix}"

def promote_aggregate_headings(rendered: str, offset: int) -> str:
    """集約ページの文脈に合わせ、本文見出しを安全な範囲で一段ずつ下げる。"""
    def replace(match: re.Match) -> str:
        level = min(6, int(match.group(2)) + offset)
        return f"<{match.group(1)}h{level}{match.group(3)}>"
    return re.sub(r"<(/?)h([1-6])(\b[^>]*)>", replace, rendered)


def aggregate_entry(regulation, base_url: str, heading_offset: int) -> dict:
    prefix = "reg-" + regulation.path.encode("utf-8").hex()

    rendered = add_copy_links(markdown_html(
        regulation.body,
        regulation.path,
        base_url,
    ), regulation.path, base_url)

    # 規程ごとにアンカーの名前空間を分離
    rendered = re.sub(
        r'(\s)id="([^"]+)"',
        lambda m: f'{m.group(1)}id="{prefix}-{m.group(2)}"',
        rendered,
    )
    rendered = promote_aggregate_headings(rendered, heading_offset)

    # ページ内リンクも対応するアンカーへ変更
    rendered = re.sub(
        r'(\s)href="#([^"]+)"',
        lambda m: f'{m.group(1)}href="#{prefix}-{m.group(2)}"',
        rendered,
    )

    return {
        "id": prefix,
        "title": regulation.meta.get("title", regulation.path),
        "description": regulation.meta.get("description", ""),
        "subcategory": regulation.meta.get("subcategory", ""),
        "source_url": source_url(regulation.path, None, base_url),
        "content": rendered,
        "has_table": "<table" in rendered,
        "requires_wide": regulation.meta.get("wide", False) is True,
    }


def guide_entry_prefix(path: str, anchor: str | None) -> str:
    return f"guide-{path.encode('utf-8').hex()}-{anchor or 'all'}"


def guide_entry_id(path: str, anchor: str | None) -> str:
    return guide_entry_prefix(path, anchor) + "-section"


def guide_entries(guide, regulations, base_url: str, references=None) -> list[dict]:
    references = references or guide["_resolved"]
    all_references = guide["_resolved"]

    def matching_reference(path: str, anchor: str | None):
        for ref in all_references:
            if ref.path != path:
                continue
            if ref.anchor is None or ref.anchor == anchor:
                return ref
        return None

    entries = []
    for ref in references:
        regulation = regulations[ref.path]
        body = extract_section(regulation, ref.anchor) if ref.anchor else regulation.body
        prefix = guide_entry_prefix(ref.path, ref.anchor)
        rendered = markdown_html(body, regulation.path, base_url)
        rendered = promote_aggregate_headings(rendered, 3)
        rendered = re.sub(r'(\s)id="([^"]+)"', lambda item: f'{item.group(1)}id="{prefix}-{item.group(2)}"', rendered)

        def local_link(match: re.Match) -> str:
            anchor = match.group(2)
            target = matching_reference(ref.path, anchor)
            if target is None:
                return match.group(0)
            return f'{match.group(1)}href="#{guide_entry_prefix(target.path, target.anchor)}-{anchor}"'

        rendered = re.sub(r'(\s)href="#([^"]+)"', local_link, rendered)
        content_link = re.compile(r'(\s)href="' + re.escape(f'{base_url}/content/') + r'([^"#]+)\.html#([^"]+)"')

        def content_target(match: re.Match) -> str:
            target = matching_reference(match.group(2), match.group(3))
            if target is None:
                return match.group(0)
            return f'{match.group(1)}href="#{guide_entry_prefix(target.path, target.anchor)}-{match.group(3)}"'

        rendered = content_link.sub(content_target, rendered)
        entries.append({
            "id": guide_entry_id(ref.path, ref.anchor),
            "title": regulation.meta.get("title", regulation.path),
            "content": rendered,
            "source_url": source_url(ref.path, ref.anchor, base_url),
            "source_label": regulation.meta.get("title", ref.path),
        })
    return entries


def prepare_quick_reference(reference: dict, regulations: dict, base_url: str) -> dict:
    result = copy.deepcopy(reference)

    def visit(value):
        if isinstance(value, dict):
            if isinstance(value.get("source"), str):
                source = normalise_reference(value["source"], Path("quick-reference"))
                value["url"] = source_url(source.path, source.anchor, base_url)
                references = [value["source"]] + [item for item in value.get("sources", []) if isinstance(item, str)]
                seen = set()
                value["source_links"] = []
                for reference in references:
                    if reference in seen:
                        continue
                    seen.add(reference)
                    item = normalise_reference(reference, Path("quick-reference"))
                    regulation = regulations[item.path]
                    label = regulation.meta.get("title", item.path)
                    if item.anchor:
                        heading = re.search(r"^#+\s+(.+?)(?:\s+\{#[^}]+\})?\s*$", extract_section(regulation, item.anchor), re.MULTILINE)
                        if heading:
                            label += f" — {heading.group(1)}"
                    value["source_links"].append({"label": label, "url": source_url(item.path, item.anchor, base_url)})
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(result)
    slots = result.get("star_slots")
    if slots and isinstance(slots.get("match_source"), str):
        source = normalise_reference(slots["match_source"], Path("quick-reference"))
        slots["match_url"] = source_url(source.path, source.anchor, base_url)
    return result

def write_page(template, destination: Path, **context) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(template.render(**context), encoding="utf-8")


def build_navigation(categories, regulations) -> list[dict]:
    navigation = []
    for category_id, title in categories.items():
        members = [item for item in regulations.values() if item.path != "index" and
                   (item.meta.get("category") == category_id or category_id in (item.meta.get("also_show_in") or []))]
        members.sort(key=lambda item: (item.meta.get("order", 999999), item.path))
        groups: list[dict] = []
        by_label: dict[str, list] = {}
        for item in members:
            label = item.meta.get("subcategory") or ""
            by_label.setdefault(label, []).append(item)
        for label, items in by_label.items():
            groups.append({"label": label, "items": [{"path": x.path, "title": x.meta.get("title", x.path)} for x in items]})
        navigation.append({"id": category_id, "title": title, "groups": groups, "count": len(members)})
    return navigation


def build(root: Path, output: Path, base_url: str = "") -> None:
    categories, regulations, guides = validate(root)  # 出力作成前に全検証
    base_url = base_prefix(base_url)
    env = Environment(loader=FileSystemLoader(root / "templates"), autoescape=select_autoescape(["html"]))
    env.globals["asset_versions"] = {path: hashlib.sha256((root / "assets" / path).read_bytes()).hexdigest()[:12]
                                     for path in ("css/design-system.css", "css/components.css", "css/regulations.css", "css/guides.css", "css/search.css", "js/navigation.js", "js/search.js")}
    regulation_template = env.get_template("regulation.html")
    guide_template = env.get_template("guide.html")
    category_template = env.get_template("category.html")
    all_template = env.get_template("all.html")
    index_template = env.get_template("index.html")
    guides_index_template = env.get_template("guides-index.html")
    search_template = env.get_template("search.html")
    navigation = build_navigation(categories, regulations)
    guide_summaries = [{"id": guide_id, "title": guide.get("title", guide_id), "description": guide.get("description", "")} for guide_id, guide in guides.items() if guide.get("hidden") is not True]
    quick_references = load_quick_references(root, regulations)

    # 既存の公開サイトを壊さないよう、一時ディレクトリに完成品を作ってから置換する。
    staging = Path(tempfile.mkdtemp(prefix="jpbl-regulations-", dir=root))
    try:
        for regulation in regulations.values():
            if regulation.path == "index":
                continue
            content, toc = markdown_with_toc(regulation.body, regulation.path, base_url)
            content = add_copy_links(content, regulation.path, base_url)
            write_page(
                regulation_template, staging / "content" / f"{regulation.path}.html",
                title=regulation.meta.get("title", regulation.path),
                description=regulation.meta.get("description", ""),
                content=content, toc=toc, navigation=navigation, current_path=regulation.path, current_category=regulation.meta.get("category"),
                layout="document-layout", page_kind="regulation",
                source_path=regulation.path,
                categories=categories,
                category=regulation.meta.get("category"),
                also_show_in=regulation.meta.get("also_show_in", []),
                base_url=base_url,
            )

        # 規程と同じ content ツリーにある画像・添付ファイルは、原本ページと
        # ガイドの双方から参照できるように同じ公開パスへコピーする。
        for asset in root.joinpath("content").rglob("*"):
            if asset.is_file() and asset.suffix.lower() != ".md":
                destination = staging / "content" / asset.relative_to(root / "content")
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(asset, destination)

        for guide_id, guide in guides.items():
            if guide.get("hidden") is True:
                continue
            sections = []
            if guide.get("_sections"):
                for section in guide["_sections"]:
                    sections.append({**section, "entries": guide_entries(guide, regulations, base_url, section["references"])})
            entries = guide_entries(guide, regulations, base_url)
            sibling_guides = [item for item in guide_summaries if item["id"] in {"batter-creation", "pitcher-creation"}]
            write_page(
                guide_template, staging / "guides" / f"{guide_id}.html",
                title=guide.get("title", guide_id), description=guide.get("description", ""),
                guide_id=guide_id, entries=entries, base_url=base_url, navigation=navigation,
                sibling_guides=sibling_guides, quick_reference=prepare_quick_reference(quick_references[guide_id], regulations, base_url) if guide_id in quick_references else None,
                sections=sections,
                current_path="", current_category="", layout="document-layout", page_kind="guide",
                toc=([{"id": "quick-reference-title", "name": "選手作成早見表", "level": 2}] if guide_id in quick_references else []) + [{"id": "guide-details", "name": "詳細規程", "level": 2}] + [{"id": f"guide-section-{section['id']}", "name": section["title"], "level": 3} for section in sections],
            )

        all_groups = []

        for category_id, category_name in categories.items():

            members = [
                regulation
                for regulation in regulations.values()
                if regulation.path != "index"
                and (
                    regulation.meta.get("category") == category_id
                    or category_id in (
                        regulation.meta.get("also_show_in") or []
                    )
                )
            ]

            members.sort(
                key=lambda item: (
                    item.meta.get("order", 999999),
                    item.path
                )
            )

            entries = [
                aggregate_entry(member, base_url, 1)
                for member in members
            ]

            # カテゴリ別全文ページ
            write_page(
                category_template,
                staging / "categories" / f"{category_id}.html",
                title=category_name, description=f"{category_name}の規程",
                members=members,
                entries=entries,
                base_url=base_url, navigation=navigation, current_path="", current_category=category_id, show_view_switch=True, layout="aggregate-layout", page_kind="category",
                toc=[{"id": entry["id"], "name": entry["title"], "level": 2} for entry in entries],
            )

            # 全規程一覧では主カテゴリのみ掲載
            primary_members = [
                member for member in members
                if member.meta.get("category") == category_id
            ]

            all_groups.append({
                "id": category_id,
                "title": category_name,
                "entries": [
                    aggregate_entry(member, base_url, 2)
                    for member in primary_members
                ],
            })

        # 全規程一覧ページ
        write_page(
            all_template,
            staging / "all.html",
            title="全規程一覧",
            groups=all_groups,
            base_url=base_url, navigation=navigation, current_path="", current_category="", show_view_switch=True, layout="aggregate-layout", page_kind="all",
            toc=[{"id": f"category-{group['id']}", "name": group["title"], "level": 2} for group in all_groups],
        )

        assets = root / "assets"
        if assets.exists():
            shutil.copytree(assets, staging / "assets")

        # 個別規程と同じ Markdown 変換結果を用い、公開物の置換前に検索データを完成させる。
        search_index = make_search_index(
            regulations, categories,
            lambda body, path: markdown_with_toc(body, path, base_url)[0],
            lambda path, anchor: source_url(path, anchor, base_url),
        )
        index_data = json.dumps(search_index, ensure_ascii=False, separators=(",", ":"))
        index_version = hashlib.sha256(index_data.encode("utf-8")).hexdigest()[:12]
        index_path = staging / "assets" / "data" / "search-index.json"
        index_path.parent.mkdir(parents=True, exist_ok=True)
        index_path.write_text(index_data, encoding="utf-8")
        write_page(search_template, staging / "search.html", title="規程検索", description="JPBL Regulations の全文検索",
                   base_url=base_url, navigation=navigation, current_path="", current_category="", layout="search-layout", page_kind="search",
                   categories=categories, search_index_version=index_version, show_view_switch=False, sidebar_toc=None)

        # 最小構成でも入口を用意する。
        homepage = regulations.get("index")
        if homepage:
            # トップ原本の導入文を保持し、規程・ガイドの導線は生成データへ一本化する。
            # これにより原本内の旧一覧とUIカードが二重に表示されない。
            intro_source = re.split(r"^##\s+", homepage.body, maxsplit=1, flags=re.MULTILINE)[0]
            index_content, _ = markdown_with_toc(intro_source, "index", base_url)
            for destination in (staging / "index.html", staging / "content" / "index.html"):
                write_page(index_template, destination, title=homepage.meta.get("title", "JPBL Regulations"),
                           description=homepage.meta.get("description", ""), content=index_content,
                           base_url=base_url, navigation=navigation, guides=guide_summaries,
                           layout="home", page_kind="home", current_path="", current_category="", show_view_switch=False, sidebar_toc=None)
        else:
            raise ValidationError("content/index.md が存在しません")
        write_page(guides_index_template, staging / "guides" / "index.html", title="実務ガイド",
                   description="", guides=guide_summaries, base_url=base_url, navigation=navigation,
                   layout="home", page_kind="guides", current_path="", current_category="", show_view_switch=False, sidebar_toc=None)
        if output.exists():
            shutil.rmtree(output)
        # pathlib.replace は Windows のディレクトリで失敗する場合があるため、
        # 同じ完成済み staging を shutil.move で公開先へ移動する。
        shutil.move(str(staging), str(output))
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description="JPBL Regulations を HTML に生成します")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--base-url", default="", help="GitHub Pages のプロジェクトパス。例: /JPBL_Regulations")
    args = parser.parse_args()
    root = args.root.resolve()
    output = args.output.resolve() if args.output else root / "site"
    try:
        build(root, output, args.base_url)
    except ValidationError as exc:
        print(f"ERROR: {exc}")
        return 1
    print(f"Generated: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
