# 規程・実務ガイド管理者向け記述ガイド

## 規程原本

規程は `content/` 配下に UTF-8 の Markdown として保存する。従来の `title`、`description`、`order` はそのまま使える。

```yaml
---
title: 基礎能力制限
description: 選手の基礎能力に関する規程
order: 20
category: players
subcategory: basic-abilities
also_show_in:
  - roster
---
```

`category`、`subcategory`、`also_show_in` は任意である。カテゴリ ID は `data/categories.yml` に定義されたものだけを使う。`also_show_in` は複数指定でき、原本のコピーを作る必要はない。

### 固定アンカー

見出し末尾に `{#...}` を付けると、安定したリンク先になる。

```markdown
## Sランクの共存制限 {#rank-s}

Sランクの能力は最大2種類までとする。
```

英数字、`_`、`-`、`:` を使い、先頭は英字にする。同じ Markdown 内で同じアンカーを二度使うことはできない。固定アンカーが必要な箇所だけに付ければよく、すべての見出しに条文番号を付ける必要はない。

## 実務ガイド

実務ガイドは `guides/*.yml` に作成する。

```yaml
id: player-creation
title: 選手作成ガイド
description: 作成時に確認する正式規程
include:
  - players/profile
  - players/basic-abilities#rank-s
```

- `.md` は省略できる。
- `#rank-s` を付けると、その見出しから次の同階層以上の見出し直前まで（子見出しを含む）を引用する。
- HTML には引用であることと原本への出典リンクが表示される。

### 継承

親ガイドの引用を先に表示し、その後に子の `include` を追加する。継承元はガイド ID で 1 件だけ指定する。

```yaml
id: draft-creation
title: ドラフト選手作成ガイド
extends: player-creation
include:
  - draft/submission
```

多段階に継承できる。子が親の引用を上書きすることはない。同じ規程・節の重複は除去され、規程全体を指定した場合はその規程の節指定も 1 回の表示にまとめられる。

## 公開前の確認

```powershell
python -m pip install -r requirements.txt
python scripts/validator.py
python scripts/build.py --base-url /JPBL_Regulations
```

検証が失敗した場合は、表示されたファイル名と参照名を直してから再実行する。存在しない規程・アンカー・継承元、循環継承、ガイド ID 重複、アンカー重複、未定義カテゴリは公開を停止するエラーとなる。
