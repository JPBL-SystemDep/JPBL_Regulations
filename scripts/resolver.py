"""規程原本と実務ガイド定義を検証・解決するための共通処理。"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path, PurePosixPath
import re
from typing import Iterable

import yaml


class ValidationError(Exception):
    """公開を中止すべき定義エラー。"""


@dataclass(frozen=True)
class Reference:
    path: str
    anchor: str | None = None

    @property
    def key(self) -> tuple[str, str | None]:
        return self.path, self.anchor


@dataclass
class Regulation:
    path: str
    source: Path
    meta: dict
    body: str
    anchors: dict[str, int]


FRONT_MATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", re.DOTALL)
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)
ANCHOR = re.compile(r"\s*\{#([A-Za-z][A-Za-z0-9_:-]*)\}\s*$")


def load_yaml(path: Path) -> dict:
    try:
        value = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ValidationError(f"{path}: YAML を読み込めません: {exc}") from exc
    if not isinstance(value, dict):
        raise ValidationError(f"{path}: YAML の最上位はマッピングである必要があります")
    return value


def split_front_matter(text: str, source: Path) -> tuple[dict, str]:
    match = FRONT_MATTER.match(text)
    if not match:
        return {}, text
    try:
        meta = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as exc:
        raise ValidationError(f"{source}: front matter を読み込めません: {exc}") from exc
    if not isinstance(meta, dict):
        raise ValidationError(f"{source}: front matter はマッピングである必要があります")
    return meta, match.group(2)


def normalise_reference(value: str, source: Path) -> Reference:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{source}: include は空でない文字列で指定してください")
    raw_path, sep, raw_anchor = value.strip().partition("#")
    if not raw_path:
        raise ValidationError(f"{source}: 規程ファイルを省略した参照は使えません: {value}")
    candidate = PurePosixPath(raw_path.replace("\\", "/"))
    if candidate.is_absolute() or ".." in candidate.parts:
        raise ValidationError(f"{source}: content 外を指す参照は使えません: {value}")
    path = candidate.as_posix()
    if path.endswith(".md"):
        path = path[:-3]
    return Reference(path, raw_anchor if sep else None)


def extract_anchors(body: str, source: Path) -> dict[str, int]:
    anchors: dict[str, int] = {}
    for number, match in enumerate(HEADING.finditer(body), start=1):
        anchor_match = ANCHOR.search(match.group(2))
        if not anchor_match:
            continue
        anchor = anchor_match.group(1)
        if anchor in anchors:
            raise ValidationError(f"{source}: 固定アンカー #{anchor} が同一ファイル内で重複しています")
        anchors[anchor] = number
    return anchors


def load_regulations(content_dir: Path, categories: dict) -> dict[str, Regulation]:
    result: dict[str, Regulation] = {}
    for source in sorted(content_dir.rglob("*.md")):
        relative = source.relative_to(content_dir).as_posix()
        path = relative[:-3]
        meta, body = split_front_matter(source.read_text(encoding="utf-8"), source)
        for field in ("category",):
            category = meta.get(field)
            if category is not None and category not in categories:
                raise ValidationError(f"{source}: 未定義のカテゴリ '{category}' ({field})")
        additional = meta.get("also_show_in", [])
        if additional is None:
            additional = []
        if not isinstance(additional, list):
            raise ValidationError(f"{source}: also_show_in はリストで指定してください")
        for category in additional:
            if category not in categories:
                raise ValidationError(f"{source}: 未定義のカテゴリ '{category}' (also_show_in)")
        if "wide" in meta and not isinstance(meta["wide"], bool):
            raise ValidationError(f"{source}: wide は YAML の真偽値で指定してください")
        result[path] = Regulation(path, source, meta, body, extract_anchors(body, source))
    return result


def extract_section(regulation: Regulation, anchor: str) -> str:
    """固定アンカーの見出しから同階層以上の次見出し直前までを返す。"""
    matches = list(HEADING.finditer(regulation.body))
    target_index = next((i for i, item in enumerate(matches)
                         if ANCHOR.search(item.group(2)) and ANCHOR.search(item.group(2)).group(1) == anchor), None)
    if target_index is None:
        raise ValidationError(f"{regulation.source}: 存在しない固定アンカー #{anchor}")
    target = matches[target_index]
    level = len(target.group(1))
    end = len(regulation.body)
    for item in matches[target_index + 1:]:
        if len(item.group(1)) <= level:
            end = item.start()
            break
    return regulation.body[target.start():end].rstrip() + "\n"


def resolve_references(references: Iterable[Reference], regulations: dict[str, Regulation], source: Path) -> list[Reference]:
    resolved: list[Reference] = []
    covered_files: set[str] = set()
    seen: set[tuple[str, str | None]] = set()
    for ref in references:
        regulation = regulations.get(ref.path)
        if regulation is None:
            raise ValidationError(f"{source}: 存在しない規程を参照しています: {ref.path}")
        if ref.anchor and ref.anchor not in regulation.anchors:
            raise ValidationError(f"{source}: {ref.path} に固定アンカー #{ref.anchor} はありません")
        # ファイル全体があれば節は完全に含まれる。節が先でも後の全体参照へ置換する。
        if ref.path in covered_files:
            continue
        if ref.anchor is None:
            resolved = [item for item in resolved if item.path != ref.path]
            covered_files.add(ref.path)
        if ref.key not in seen:
            resolved.append(ref)
            seen.add(ref.key)
    return resolved


def load_guides(guides_dir: Path, regulations: dict[str, Regulation]) -> dict[str, dict]:
    guides: dict[str, dict] = {}
    if not guides_dir.exists():
        return guides
    for source in sorted(list(guides_dir.glob("*.yml")) + list(guides_dir.glob("*.yaml"))):
        data = load_yaml(source)
        guide_id = data.get("id")
        if not isinstance(guide_id, str) or not guide_id:
            raise ValidationError(f"{source}: ガイドID (id) は必須です")
        if guide_id in guides:
            raise ValidationError(f"{source}: ガイドID '{guide_id}' が {guides[guide_id]['_source']} と重複しています")
        include = data.get("include", [])
        if include is None:
            include = []
        if not isinstance(include, list):
            raise ValidationError(f"{source}: include はリストで指定してください")
        if "hidden" in data and not isinstance(data["hidden"], bool):
            raise ValidationError(f"{source}: hidden は YAML の真偽値で指定してください")
        data["_source"] = source
        data["_references"] = [normalise_reference(item, source) for item in include]
        guides[guide_id] = data

    for guide_id, guide in guides.items():
        parent = guide.get("extends")
        if parent is not None and (not isinstance(parent, str) or parent not in guides):
            raise ValidationError(f"{guide['_source']}: 存在しない継承元 '{parent}'")
        resolve_references(guide["_references"], regulations, guide["_source"])

    def chain(guide_id: str, visiting: list[str]) -> list[Reference]:
        if guide_id in visiting:
            cycle = " -> ".join(visiting + [guide_id])
            raise ValidationError(f"{guides[guide_id]['_source']}: 循環継承を検出しました: {cycle}")
        guide = guides[guide_id]
        inherited = chain(guide["extends"], visiting + [guide_id]) if guide.get("extends") else []
        return resolve_references(inherited + guide["_references"], regulations, guide["_source"])

    for guide_id, guide in guides.items():
        guide["_resolved"] = chain(guide_id, [])
        exclusions = guide.get("exclude", [])
        if exclusions is None:
            exclusions = []
        if not isinstance(exclusions, list):
            raise ValidationError(f"{guide['_source']}: exclude はリストで指定してください")
        excluded: set[tuple[str, str | None]] = set()
        for item in exclusions:
            if not isinstance(item, dict) or not isinstance(item.get("reference"), str) or not isinstance(item.get("reason"), str) or not item["reason"].strip():
                raise ValidationError(f"{guide['_source']}: exclude は reference と reason を持つ項目で指定してください")
            ref = normalise_reference(item["reference"], guide["_source"])
            if ref.key in excluded or ref.key not in {candidate.key for candidate in guide["_resolved"]}:
                raise ValidationError(f"{guide['_source']}: exclude の参照が収録対象にありません: {item['reference']}")
            excluded.add(ref.key)
        if excluded:
            guide["_resolved"] = [ref for ref in guide["_resolved"] if ref.key not in excluded]
        guide["_exclusions"] = exclusions
        sections = guide.get("sections")
        if sections is None:
            continue
        if not isinstance(sections, list) or not sections:
            raise ValidationError(f"{guide['_source']}: sections は空でないリストで指定してください")
        expected = {ref.key for ref in guide["_resolved"]}
        placed: set[tuple[str, str | None]] = set()
        resolved_sections = []
        section_ids: set[str] = set()
        for section in sections:
            if not isinstance(section, dict):
                raise ValidationError(f"{guide['_source']}: sections の各項目はマッピングで指定してください")
            section_id, title, include = section.get("id"), section.get("title"), section.get("include")
            if not isinstance(section_id, str) or not section_id or section_id in section_ids:
                raise ValidationError(f"{guide['_source']}: sections.id は重複しない非空文字列で指定してください")
            if not isinstance(title, str) or not title or not isinstance(include, list) or not include:
                raise ValidationError(f"{guide['_source']}: section '{section_id}' の title と include は必須です")
            section_ids.add(section_id)
            refs = [normalise_reference(item, guide["_source"]) for item in include]
            resolve_references(refs, regulations, guide["_source"])
            for ref in refs:
                if ref.key not in expected:
                    raise ValidationError(f"{guide['_source']}: section '{section_id}' の参照は収録対象外です: {ref.path}{'#' + ref.anchor if ref.anchor else ''}")
                if ref.key in placed:
                    raise ValidationError(f"{guide['_source']}: sections 内で参照が重複しています: {ref.path}{'#' + ref.anchor if ref.anchor else ''}")
                placed.add(ref.key)
            resolved_sections.append({"id": section_id, "title": title, "references": refs})
        missing = expected - placed
        if missing:
            labels = ", ".join(f"{path}{'#' + anchor if anchor else ''}" for path, anchor in sorted(missing))
            raise ValidationError(f"{guide['_source']}: sections に未配置の収録対象があります: {labels}")
        guide["_sections"] = resolved_sections
    return guides
