"""GitHub Pages 用の静的 HTML を生成する。検証失敗時には出力を変更しない。"""
from __future__ import annotations

import argparse
import html
from pathlib import Path, PurePosixPath
import re
import shutil
import tempfile

import markdown
from jinja2 import Environment, FileSystemLoader, select_autoescape

from resolver import ValidationError, extract_section
from validator import validate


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


def markdown_html(text: str, source_path: str, base_url: str) -> str:
    rendered = markdown.markdown(text, extensions=["extra", "attr_list", "sane_lists"])

    def replace(match: re.Match) -> str:
        target = match.group("target")
        # 外部 URL、絶対 URL、ページ内リンクは変更しない。
        if "://" in target or target.startswith(("/", "mailto:", "data:")):
            return match.group(0)
        clean, separator, query = target.partition("?")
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

    return MD_LINK.sub(replace, rendered)


def source_url(path: str, anchor: str | None, base_url: str) -> str:
    suffix = f"#{anchor}" if anchor else ""
    return f"{base_url}/content/{path}.html{suffix}"

def aggregate_entry(regulation, base_url: str) -> dict:
    prefix = "reg-" + regulation.path.encode("utf-8").hex()

    rendered = markdown_html(
        regulation.body,
        regulation.path,
        base_url,
    )

    # 規程ごとにアンカーの名前空間を分離
    rendered = re.sub(
        r'(\s)id="([^"]+)"',
        lambda m: f'{m.group(1)}id="{prefix}-{m.group(2)}"',
        rendered,
    )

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
    }

def write_page(template, destination: Path, **context) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(template.render(**context), encoding="utf-8")


def build(root: Path, output: Path, base_url: str = "") -> None:
    categories, regulations, guides = validate(root)  # 出力作成前に全検証
    base_url = base_prefix(base_url)
    env = Environment(loader=FileSystemLoader(root / "templates"), autoescape=select_autoescape(["html"]))
    regulation_template = env.get_template("regulation.html")
    guide_template = env.get_template("guide.html")
    category_template = env.get_template("category.html")
    all_template = env.get_template("all.html")

    # 既存の公開サイトを壊さないよう、一時ディレクトリに完成品を作ってから置換する。
    staging = Path(tempfile.mkdtemp(prefix="jpbl-regulations-", dir=root))
    try:
        for regulation in regulations.values():
            write_page(
                regulation_template, staging / "content" / f"{regulation.path}.html",
                title=regulation.meta.get("title", regulation.path),
                description=regulation.meta.get("description", ""),
                content=markdown_html(regulation.body, regulation.path, base_url),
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
            entries = []
            for ref in guide["_resolved"]:
                regulation = regulations[ref.path]
                body = extract_section(regulation, ref.anchor) if ref.anchor else regulation.body
                entries.append({
                    "title": regulation.meta.get("title", regulation.path),
                    "content": markdown_html(body, regulation.path, base_url),
                    "source_url": source_url(ref.path, ref.anchor, base_url),
                    "source_label": f"{ref.path}{'#' + ref.anchor if ref.anchor else ''}",
                })
            write_page(
                guide_template, staging / "guides" / f"{guide_id}.html",
                title=guide.get("title", guide_id), description=guide.get("description", ""),
                guide_id=guide_id, entries=entries, base_url=base_url,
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
                aggregate_entry(member, base_url)
                for member in members
            ]

            # カテゴリ別全文ページ
            write_page(
                category_template,
                staging / "categories" / f"{category_id}.html",
                title=category_name,
                members=members,
                entries=entries,
                base_url=base_url,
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
                    aggregate_entry(member, base_url)
                    for member in primary_members
                ],
            })

        # 全規程一覧ページ
        write_page(
            all_template,
            staging / "all.html",
            title="全規程一覧",
            groups=all_groups,
            base_url=base_url,
        )

        assets = root / "assets"
        if assets.exists():
            shutil.copytree(assets, staging / "assets")

        # 最小構成でも入口を用意する。
        homepage = regulations.get("index")
        if homepage:
            write_page(
                regulation_template,
                staging / "index.html",
                title=homepage.meta.get("title", "JPBL Regulations"),
                description=homepage.meta.get("description", ""),
                content=markdown.markdown(
                    homepage.body,
                    extensions=["extra", "attr_list", "sane_lists"]
                ),
                source_path="index",
                categories=categories,
                category=None,
                also_show_in=[],
                base_url=base_url,
            )
        else:
            raise ValidationError("content/index.md が存在しません")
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
