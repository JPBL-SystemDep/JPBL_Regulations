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

## UI構成

- `templates/base.html` と `templates/components/`: 共通ヘッダー、モバイルナビ、カテゴリナビ、目次
- `templates/index.html`: トップページ
- `templates/all.html` / `templates/category.html`: 全規程・カテゴリ別全文
- `templates/regulation.html` / `templates/guide.html`: 個別規程・実務ガイド
- `assets/css/`: JPBL Plus の共通トークンを基にしたデザインシステム、部品、規程本文スタイル
- `assets/js/navigation.js`: モバイルドロワーと見出しURLコピーだけを担う最小限の JavaScript
