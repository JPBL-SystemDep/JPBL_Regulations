# REG-002 実装報告書

## 変更概要

REG-001 の Markdown 原本・参照解決・継承・検証を変更せず、静的サイトのテンプレート層、生成コンテキスト、CSS、限定的な JavaScript を刷新した。

## 主な変更ファイル

- `templates/base.html`、`templates/components/`: 共通の sticky ヘッダー、デスクトップナビ、モバイルドロワー、カテゴリサイドバー、ページ内目次。
- `templates/index.html`、`guides-index.html`: 専用トップページと空状態に対応したガイド一覧。
- `templates/regulation.html`、`category.html`、`all.html`、`guide.html`: 本文中心の閲覧UI。規程・カテゴリのタイトルそのものを遷移リンクとした。
- `assets/css/design-system.css`: Plus 由来の色、書体、1180px幅、62pxヘッダー、パネル、フォーカス表現。
- `assets/css/components.css`、`regulations.css`: 規程用の3カラム、本文・表・引用、集約ページ、レスポンシブ定義。
- `assets/js/navigation.js`: モバイルドロワーの開閉、Esc、背景クリック、フォーカス復帰・循環、スクロール抑止と、見出しURLコピーのみ。
- `scripts/build.py`: 共通ナビデータ、カテゴリ／サブカテゴリ別の安定したナビ、ビルド時目次、ガイド一覧、固定アンカーの共有リンクを生成。

## Plus由来と新規設計

`JPBL Plus/JPBL Viewer 2.0/Styles.html` の `--ink`、`--muted`、`--line`、`--surface`、`--canvas`、`--accent`、system-ui書体、1180px、62pxヘッダー、白い境界付きパネル、ナビ選択状態、3pxフォーカスを採用した。ロゴ、GAS構文、検索・統計・API通信は移植していない。本文の16px・約1.8行高、規程向けの3カラム、横スクロール可能な表、集約ページの名前空間付きアンカーは Regulations 向けの新規設計である。

## URL・アンカー保全

- 個別規程の URL と元の固定アンカー ID は維持する。
- 集約ページでは既存の `reg-<path>-<anchor>` 名前空間を維持し、同名アンカーの衝突を避ける。
- 集約ページの見出しコピーは、推測ではなく生成時に保持している `path` と元アンカーから個別原本 URL を作る。
- 規程タイトルは個別規程、全規程一覧のカテゴリタイトルはカテゴリ別全文へ遷移する。旧来の独立した「個別規程を開く」「カテゴリを開く」は廃止した。

## 仕様との差分・残課題

現時点でガイド定義は0件のため、ガイド一覧は空状態を生成する。実ブラウザでの画面幅ごとの確認、JavaScript無効環境、GitHub Pages公開はローカル生成では確認できない。規程原本、front matter、分類、順序、`resolver.py`、`validator.py` は変更していない。
