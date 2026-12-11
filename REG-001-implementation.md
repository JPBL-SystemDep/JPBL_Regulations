# REG-001 実装内容報告書

## 実装概要

既存の Pages CMS 設定と `content/Overview.md` を維持したまま、Markdown 原本から GitHub Pages 用 HTML を生成する REG-001 基盤を追加した。規程本文は `content/` の Markdown のみを正本とし、`guides/` の YAML は参照関係だけを定義する。

## 追加した構成

- `data/categories.yml`: 大カテゴリの ID と表示名の唯一の定義。
- `scripts/resolver.py`: front matter、固定アンカー、規程参照、節抽出、重複排除、継承解決。
- `scripts/validator.py`: 公開前の検証コマンド。
- `scripts/build.py`: 検証成功時だけ `site/` に静的 HTML を生成するコマンド。
- `templates/`: 規程原本、ガイド、カテゴリ一覧の HTML テンプレート。
- `.github/workflows/pages.yml`: main への対象ファイル更新を契機に検証・生成・GitHub Pages へ配置するワークフロー。
- `tests/test_reg001.py`: 一時ディレクトリだけを使う自動テスト。正式規程は追加していない。

## 実装上の決定

- 参照キーは `content/` 配下の拡張子なし POSIX 相対パスとアンカーの組で正規化する。
- 同一規程全体とその節が同じガイドへ入る場合は、規程全体を 1 回だけ表示する。複数の節だけを指定した場合は、それぞれを 1 回ずつ表示する。
- 継承は親から子の順に参照を合成するだけであり、上書き、`exclude`、`override` は実装していない。
- ビルドは全検証後に一時出力を完成させてから `site/` を差し替える。検証エラー時は既存の `site/` を変更しない。
- GitHub Actions の build job が失敗すれば deploy job は実行されないため、検証エラーが公開内容を更新することはない。

## Pages CMS

`.pages.yml` に規程用の主カテゴリ・サブカテゴリ・複数の追加掲載カテゴリ、および実務ガイド用コレクションを追加した。固定アンカーを含む見出しは Markdown 構文（`## 見出し {#anchor}`）のまま保存される必要がある。リッチテキスト編集画面で属性記法が変形する場合は、当該ファイルを GitHub の Markdown 編集または Pages CMS の Markdown 直接編集に切り替える運用とする。CMS 実サービス上の保存試験は本リポジトリだけでは実行できないため、公開前に `REG-001-test-results.md` の手動項目を実施する。
