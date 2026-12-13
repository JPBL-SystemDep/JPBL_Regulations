"""選手作成早見表の原本同期・表示用データを扱う。"""
from __future__ import annotations

import argparse
import hashlib
import re
from pathlib import Path

from resolver import ValidationError, extract_section, normalise_reference, load_yaml

HASH_VERSION = 2
_SHA256 = re.compile(r"[0-9a-f]{64}")
_TABLE_SEPARATOR = re.compile(r":?-{3,}:?")
_AUTOMATIC_FIELDS = {"star_slots", "extracted_tables"}


def normalise_hash_text(value: str) -> str:
    """表の装飾上の差だけを正規化し、意味を持ち得る Markdown は保持する。"""
    lines: list[str] = []
    for line in value.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line.strip().startswith("|"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if cells and all(_TABLE_SEPARATOR.fullmatch(cell) for cell in cells):
                cells = [(":" if cell.startswith(":") else "") + "---" + (":" if cell.endswith(":") else "") for cell in cells]
            lines.append("|" + "|".join(cells) + "|")
        else:
            lines.append(line.rstrip())
    return "\n".join(lines).rstrip("\n") + "\n"


def _reference_body(regulations: dict, reference: str, source: Path) -> str:
    ref = normalise_reference(reference, source)
    regulation = regulations.get(ref.path)
    if regulation is None:
        raise ValidationError(f"{source}: 早見表の出典が存在しません: {reference}")
    if ref.anchor and ref.anchor not in regulation.anchors:
        raise ValidationError(f"{source}: 早見表の出典アンカーが存在しません: {reference}")
    return extract_section(regulation, ref.anchor) if ref.anchor else regulation.body


def reference_hash(regulations: dict, reference: str, source: Path) -> str:
    return hashlib.sha256(normalise_hash_text(_reference_body(regulations, reference, source)).encode("utf-8")).hexdigest()


def extract_markdown_table(regulations: dict, reference: str, source: Path) -> list[list[str]]:
    rows = [line.strip() for line in _reference_body(regulations, reference, source).splitlines() if line.strip().startswith("|")]
    if len(rows) < 3:
        raise ValidationError(f"{source}: {reference} に抽出可能なMarkdown表がありません")
    data = []
    for row in rows:
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        if all(_TABLE_SEPARATOR.fullmatch(cell) for cell in cells):
            continue
        data.append(cells)
    if len(data) < 2 or len(data[0]) < 2 or any(len(row) != len(data[0]) for row in data):
        raise ValidationError(f"{source}: {reference} の表構造が不正です")
    return data


def _merge(common: dict, specific: dict) -> dict:
    result = {key: value for key, value in common.items() if key not in {"id", "extends", "_source"}}
    for key, value in specific.items():
        if key in {"id", "extends", "_source"}:
            continue
        if key == "source_hashes":
            result[key] = {**result.get(key, {}), **value}
        elif isinstance(value, list) and isinstance(result.get(key), list):
            result[key] = result[key] + value
        else:
            result[key] = value
    return result


def _references(value, automatic: bool = False) -> set[str]:
    """手動要約の source/sources を集める（自動抽出の source は除く）。"""
    found: set[str] = set()
    if isinstance(value, dict):
        if not automatic:
            if isinstance(value.get("source"), str):
                found.add(value["source"])
            sources = value.get("sources", [])
            if sources is not None:
                if not isinstance(sources, list) or not all(isinstance(item, str) for item in sources):
                    raise ValidationError("sources は文字列のリストで指定してください")
                found.update(sources)
        for key, item in value.items():
            if key in {"source", "sources", "source_hashes"}:
                continue
            found.update(_references(item, automatic=key in _AUTOMATIC_FIELDS))
    elif isinstance(value, list):
        for item in value:
            found.update(_references(item, automatic=automatic))
    return found


def _validate_automatic(value, regulations: dict, source: Path) -> None:
    slots = value.get("star_slots")
    if slots:
        if not isinstance(slots, dict) or not isinstance(slots.get("source"), str):
            raise ValidationError(f"{source}: star_slots の source は必須です")
        extract_markdown_table(regulations, slots["source"], source)
        if "match_source" in slots:
            if not isinstance(slots["match_source"], str):
                raise ValidationError(f"{source}: star_slots の match_source は文字列で指定してください")
            _reference_body(regulations, slots["match_source"], source)
    tables = value.get("extracted_tables", [])
    if tables is None or not isinstance(tables, list):
        raise ValidationError(f"{source}: extracted_tables はリストで指定してください")
    for table in tables:
        if not isinstance(table, dict) or not isinstance(table.get("source"), str):
            raise ValidationError(f"{source}: extracted_tables の source は必須です")
        extract_markdown_table(regulations, table["source"], source)


def _load_records(root: Path) -> dict[str, dict]:
    records: dict[str, dict] = {}
    directory = root / "data" / "quick-reference"
    if not directory.exists():
        return records
    for source in sorted(directory.glob("*.yml")):
        data = load_yaml(source)
        identifier = data.get("id")
        if not isinstance(identifier, str) or not identifier:
            raise ValidationError(f"{source}: 早見表IDは必須です")
        if identifier in records:
            raise ValidationError(f"{source}: 早見表ID '{identifier}' が重複しています")
        hashes = data.get("source_hashes", {})
        if hashes is not None and not isinstance(hashes, dict):
            raise ValidationError(f"{source}: source_hashes をマッピングで指定してください")
        if hashes:
            version = data.get("hash_version")
            label = "旧形式" if version is None else f"未知の hash_version {version!r}"
            if version != HASH_VERSION:
                raise ValidationError(f"{source}: {label} の source_hashes です。確認の上 hash_version: {HASH_VERSION} へ移行してください")
            for reference, expected in hashes.items():
                if not isinstance(reference, str) or not isinstance(expected, str) or not _SHA256.fullmatch(expected):
                    raise ValidationError(f"{source}: source_hashes の確認済みSHA-256が不正です")
        data["_source"] = source
        records[identifier] = data
    return records


def load_quick_references(root: Path, regulations: dict) -> dict[str, dict]:
    records = _load_records(root)
    resolved: dict[str, dict] = {}
    errors: list[str] = []
    warnings: list[str] = []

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
        combined["_source"] = record["_source"]
        resolved[identifier] = combined
        return combined

    for identifier in records:
        try:
            resolve(identifier)
        except ValidationError as exc:
            errors.append(str(exc))
    if errors:
        raise ValidationError("\n".join(errors))

    for identifier, combined in resolved.items():
        source = combined["_source"]
        try:
            _validate_automatic(combined, regulations, source)
            hashes = combined.get("source_hashes", {})
            required = _references(combined)
            for reference in sorted(required):
                if reference not in hashes:
                    errors.append(f"{source}: 要約の出典に確認済みSHA-256がありません: {reference}")
                    continue
                actual = reference_hash(regulations, reference, source)
                if actual != hashes[reference]:
                    errors.append(f"{source}: 要約 '{identifier}' の出典 {reference} が更新されています (期待値: {hashes[reference]}, 実際値: {actual})")
            for reference in sorted(set(hashes) - required):
                warnings.append(f"{source}: 要約 '{identifier}' で使用されない source_hashes があります: {reference}")
            slots = combined.get("star_slots")
            if isinstance(slots, dict) and isinstance(slots.get("source"), str):
                slots["rows"] = extract_markdown_table(regulations, slots["source"], source)
            for table in combined.get("extracted_tables", []):
                table["rows"] = extract_markdown_table(regulations, table["source"], source)
        except ValidationError as exc:
            errors.append(str(exc))
    if errors:
        raise ValidationError("\n".join(errors))
    for warning in warnings:
        print(f"WARNING: {warning}")
    return resolved


def _owner_for(records: dict[str, dict], guide: str, reference: str) -> tuple[dict, Path]:
    if guide not in records:
        raise ValidationError(f"早見表 '{guide}' がありません")
    chain, seen, current = [], set(), guide
    while current:
        if current in seen:
            raise ValidationError(f"早見表継承の循環を検出しました: {current}")
        seen.add(current)
        record = records.get(current)
        if record is None:
            raise ValidationError(f"存在しない早見表継承元 '{current}'")
        chain.append(record)
        current = record.get("extends")
    combined: dict = {}
    for record in reversed(chain):
        combined = _merge(combined, record)
    if reference not in _references(combined):
        raise ValidationError(f"{guide}: {reference} は手動要約の依存出典ではありません（自動抽出項目は更新対象外です）")
    for record in chain:
        if reference in record.get("source_hashes", {}):
            return record, record["_source"]
    raise ValidationError(f"{guide}: {reference} の確認済みSHA-256がありません")


def _replace_hash(path: Path, reference: str, value: str) -> None:
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(rf"^(\s*){re.escape(reference)}:\s*[^\r\n#]+(?P<comment>\s+#.*)?$", re.MULTILINE)
    updated, count = pattern.subn(lambda match: f"{match.group(1)}{reference}: {value}{match.group('comment') or ''}", text, count=1)
    if count != 1:
        raise ValidationError(f"{path}: {reference} のハッシュ行を安全に更新できません")
    path.write_text(updated, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="選手作成早見表の出典同期を確認します")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--check", action="store_true", help="読み取り専用で全早見表を確認する")
    parser.add_argument("--refresh-hashes", action="store_true", help="確認済みの一出典ハッシュだけを更新する")
    parser.add_argument("--guide", help="更新対象の早見表ID")
    parser.add_argument("--reference", help="更新対象の path#anchor")
    parser.add_argument("--yes", action="store_true", help="表示された一件の更新を承認する")
    args = parser.parse_args()
    if args.check and args.refresh_hashes:
        parser.error("--check と --refresh-hashes は同時に指定できません")
    root = args.root.resolve()
    try:
        from resolver import load_regulations
        regulations = load_regulations(root / "content", load_yaml(root / "data" / "categories.yml"))
        if args.refresh_hashes:
            if not args.guide or not args.reference:
                raise ValidationError("--refresh-hashes には --guide と --reference が必要です")
            owner, path = _owner_for(_load_records(root), args.guide, args.reference)
            old, new = owner["source_hashes"][args.reference], reference_hash(regulations, args.reference, path)
            print(f"原本: {args.reference}\n早見表: {args.guide}\n所有ファイル: {path}\n旧ハッシュ: {old}\n新ハッシュ: {new}")
            if not args.yes:
                print("未変更です。内容を確認後、同じ指定に --yes を加えて更新してください。")
                return 1
            _replace_hash(path, args.reference, new)
            print("更新しました。続けて python scripts/validator.py を実行してください。")
            return 0
        load_quick_references(root, regulations)
    except ValidationError as exc:
        print(f"ERROR: {exc}")
        return 1
    print("OK: quick references are synchronized")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
