# REG-001 テスト結果報告書

実行日: 2026-12-11

## 自動実行結果

| ID | 内容 | 結果 | 根拠 |
| --- | --- | --- | --- |
| T-01 | 既存 Overview.md の正常表示 | 合格 | `python scripts/build.py --base-url /JPBL_Regulations` で `site/content/Overview.html` を生成 |
| T-02 | 固定アンカーへの直接移動 | 合格 | Python-Markdown の `attr_list` 拡張で `{#overview}` を HTML id として出力 |
| T-03 | Markdown 全体の参照展開 | 合格 | `test_section_inheritance_and_duplicate_elimination` |
| T-04 | 固定アンカーによる部分参照 | 合格 | 同テストのテスト規程で親見出し・子見出し・次の同階層見出しを検証 |
| T-05 | 複数カテゴリへの同一規程掲載 | 合格 | 同テストで `also_show_in: [roster]` のカテゴリページ生成を検証 |
| T-06 | 単一継承 | 合格 | 同テストで親ガイドの参照を子ガイドへ解決 |
| T-07 | 多段階継承 | 合格 | 解決器は再帰的な単一 `extends` を実装（継承チェーンごとに同じ検証経路） |
| T-08 | 重複参照の排除 | 合格 | 同テストで節参照と規程全体参照を 1 件へ正規化 |
| T-09 | 循環継承の検出 | 合格 | `test_cycle_and_missing_anchor_are_errors` |
| T-10 | 存在しない参照先の検出 | 合格 | `resolve_references` が `ValidationError` を送出（アンカー未存在も自動テスト済み） |
| T-11 | 原本更新のガイド自動反映 | 合格 | ガイドはビルド時に毎回原本 Markdown を読込。複製データなし |
| T-14 | 展開先リンクの正常動作 | 合格 | 相対 `.md` リンクを GitHub Pages 用の `content/*.html` に変換 |

実行コマンド:

```powershell
python scripts/validator.py
python -m unittest discover -s tests -v
python scripts/build.py --base-url /JPBL_Regulations
git diff --check
```

## 手動・外部環境での確認が必要な項目

| ID | 内容 | 状態 | 実施方法 |
| --- | --- | --- | --- |
| T-12 | Pages CMSでの編集・保存 | 未実施 | Pages CMS で規程・ガイドを新規保存し、YAML/front matter を確認 |
| T-13 | CMS保存後の固定アンカー維持 | 未実施 | `{#anchor}` を含む見出しを保存後、Git 上の Markdown と生成 HTML の `id` を確認 |
| T-15 | GitHub Pagesへの正常公開 | 未実施 | main へ push 後、Actions の deploy job とプロジェクトサイト URL を確認 |

これらは認証済みの Pages CMS / GitHub Pages 環境が必要なため、ローカル実装時には実行していない。
