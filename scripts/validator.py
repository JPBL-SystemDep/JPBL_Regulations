"""REG-001 の定義検証コマンド。"""
from __future__ import annotations
import argparse
from pathlib import Path
from resolver import ValidationError, load_guides, load_regulations, load_yaml
from quick_reference import load_quick_references


def validate(root: Path) -> tuple[dict, dict, dict]:
    categories = load_yaml(root / "data" / "categories.yml")
    regulations = load_regulations(root / "content", categories)
    guides = load_guides(root / "guides", regulations)
    quick_references = load_quick_references(root, regulations)
    for guide_id in quick_references:
        if guide_id not in guides:
            raise ValidationError(f"data/quick-reference: 対応するガイド '{guide_id}' がありません")
    return categories, regulations, guides


def main() -> int:
    parser = argparse.ArgumentParser(description="JPBL Regulations の参照定義を検証します")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        _, regulations, guides = validate(args.root.resolve())
    except ValidationError as exc:
        print(f"ERROR: {exc}")
        return 1
    print(f"OK: {len(regulations)} regulation(s), {len(guides)} guide(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
