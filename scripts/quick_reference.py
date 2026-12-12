"""選手作成早見表の原本同期・表示用データを扱う。"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from resolver import ValidationError, extract_section, normalise_reference, load_yaml


def normalise_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def reference_hash(regulations: dict, reference: str, source: Path) -> str:
    ref = normalise_reference(reference, source)
    regulation = regulations.get(ref.path)
    if regulation is None:
        raise ValidationError(f"{source}: 早見表の出典が存在しません: {reference}")
    if ref.anchor and ref.anchor not in regulation.anchors:
        raise ValidationError(f"{source}: 早見表の出典アンカーが存在しません: {reference}")
    body = extract_section(regulation, ref.anchor) if ref.anchor else regulation.body
    return hashlib.sha256(normalise_text(body).encode("utf-8")).hexdigest()


def extract_markdown_table(regulations: dict, reference: str, source: Path) -> list[list[str]]:
    ref = normalise_reference(reference, source)
    regulation = regulations.get(ref.path)
    if regulation is None:
        raise ValidationError(f"{source}: 早見表の表出典が存在しません: {reference}")
    body = extract_section(regulation, ref.anchor) if ref.anchor else regulation.body
    rows = [line.strip() for line in body.splitlines() if line.strip().startswith("|")]
    if len(rows) < 3:
        raise ValidationError(f"{source}: {reference} に抽出可能なMarkdown表がありません")
    data = []
    for row in rows:
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
            continue
        data.append(cells)
    if len(data) < 2 or len(data[0]) < 2 or any(len(row) != len(data[0]) for row in data):
        raise ValidationError(f"{source}: {reference} の表構造が不正です")
    return data


def _merge(common: dict, specific: dict) -> dict:
    result = {key: value for key, value in common.items() if key not in {"id", "extends"}}
    for key, value in specific.items():
        if key in {"id", "extends"}:
            continue
        if key == "source_hashes":
            result[key] = {**result.get(key, {}), **value}
            continue
        if isinstance(value, list) and isinstance(result.get(key), list):
            result[key] = result[key] + value
        else:
            result[key] = value
    return result


def load_quick_references(root: Path, regulations: dict) -> dict[str, dict]:
    directory = root / "data" / "quick-reference"
    if not directory.exists():
        return {}
    records: dict[str, dict] = {}
    for source in sorted(directory.glob("*.yml")):
        data = load_yaml(source)
        identifier = data.get("id")
        if not isinstance(identifier, str) or not identifier:
            raise ValidationError(f"{source}: 早見表IDは必須です")
        if identifier in records:
            raise ValidationError(f"{source}: 早見表ID '{identifier}' が重複しています")
        hashes = data.get("source_hashes", {})
        if not isinstance(hashes, dict) or not hashes:
            raise ValidationError(f"{source}: source_hashes をマッピングで指定してください")
        for reference, expected in hashes.items():
            if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
                raise ValidationError(f"{source}: {reference} の確認済みSHA-256が不正です")
            actual = reference_hash(regulations, reference, source)
            if actual != expected:
                raise ValidationError(
                    f"{source}: 要約の出典 {reference} が更新されています。"
                    f"内容を再確認してSHA-256を更新してください"
                )
        records[identifier] = {**data, "_source": source}

    resolved: dict[str, dict] = {}

    def sources_in(value) -> set[str]:
        if isinstance(value, dict):
            found = {value["source"]} if isinstance(value.get("source"), str) else set()
            for item in value.values():
                found.update(sources_in(item))
            return found
        if isinstance(value, list):
            return set().union(*(sources_in(item) for item in value)) if value else set()
        return set()

    def resolve(identifier: str, visiting: list[str] | None = None) -> dict:
        if identifier in resolved:
            return resolved[identifier]
        visiting = visiting or []
        if identifier in visiting:
            raise ValidationError(f"{records[identifier]['_source']}: 早見表継承の循環を検出しました")
        record = records[identifier]
        parent = record.get("extends")
        if parent is not None and (not isinstance(parent, str) or parent not in records):
            raise ValidationError(f"{record['_source']}: 存在しない早見表継承元 '{parent}'")
        combined = _merge(resolve(parent, visiting + [identifier]), record) if parent else _merge({}, record)
        missing_hashes = sources_in(combined) - set(combined.get("source_hashes", {}))
        if missing_hashes:
            raise ValidationError(f"{record['_source']}: 要約の出典に確認済みSHA-256がありません: {', '.join(sorted(missing_hashes))}")
        slots = combined.get("star_slots")
        if slots:
            if not isinstance(slots, dict) or not isinstance(slots.get("source"), str):
                raise ValidationError(f"{record['_source']}: star_slots の source は必須です")
            slots["rows"] = extract_markdown_table(regulations, slots["source"], record["_source"])
        for table in combined.get("extracted_tables", []):
            if not isinstance(table, dict) or not isinstance(table.get("source"), str):
                raise ValidationError(f"{record['_source']}: extracted_tables の source は必須です")
            table["rows"] = extract_markdown_table(regulations, table["source"], record["_source"])
        resolved[identifier] = combined
        return combined

    for identifier in records:
        resolve(identifier)
    return resolved
