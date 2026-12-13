# JPBL Regulations

JPBLの公式規程を Markdown 原本から GitHub Pages 用の静的サイトへ生成します。

## ローカル生成

```powershell
python -m pip install -r requirements.txt
python scripts/validator.py
python scripts/build.py --base-url "/JPBL_Regulations"
```

ルート配信を確認する場合は次を実行します。

```powershell
python scripts/build.py --base-url "" --output site-root-test
```

`content/` は規程原本、`guides/` は規程の参照・継承定義です。記法は [REG-001 管理者ガイド](REG-001-administrator-guide.md) を参照してください。

## 選手作成早見表の出典同期

早見表の手動要約は `data/quick-reference/*.yml` の `source_hashes`（`hash_version: 2`）で原本節と同期します。`source` は主出典、`sources` は追加の依存出典です。`star_slots` と `extracted_tables` は毎回原本から抽出するため、ハッシュではなく出典・アンカー・表構造を検証します。

通常の確認は読み取り専用です。

```powershell
python scripts/quick_reference.py --check
```

手動要約を原本に照らして確認した後だけ、対象を一件ずつ指定して更新します。最初は差分を表示するだけで、`--yes` を付けた場合に限り所有する YAML の該当ハッシュだけを書き換えます。

```powershell
python scripts/quick_reference.py --refresh-hashes --guide batter-creation --reference 'roster/special-limits#batter'
python scripts/quick_reference.py --refresh-hashes --guide batter-creation --reference 'roster/special-limits#batter' --yes
python scripts/validator.py
```

CI は確認・生成だけを行い、ハッシュを更新しません。エラーには早見表ID、参照、期待値、実際値が出るため、該当する要約と原本を確認してから上記手順で復旧してください。

## 実務ガイドの構成

`guides/*.yml` の `include` は収録対象、`sections` は公開ページでの分類・表示順です。Pages CMSでは「詳細規程の構成」でセクションと掲載順を編集できます。各参照は収録対象に一度だけ配置してください。

```powershell
python scripts/validator.py --guide-audit batter-creation
python scripts/validator.py
```

監査コマンドは読み取り専用です。セクションIDは目次リンクに使うため、公開後は変更せず、表示名や並び順の編集を優先してください。

## UI構成

- `templates/base.html` と `templates/components/`: 共通ヘッダー、モバイルナビ、カテゴリナビ、目次
- `templates/index.html`: トップページ
- `templates/all.html` / `templates/category.html`: 全規程・カテゴリ別全文
- `templates/regulation.html` / `templates/guide.html`: 個別規程・実務ガイド
- `assets/css/`: JPBL Plus の共通トークンを基にしたデザインシステム、部品、規程本文スタイル
- `assets/js/navigation.js`: モバイルドロワーと見出しURLコピーだけを担う最小限の JavaScript
