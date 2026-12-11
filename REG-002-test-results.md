# REG-002 テスト結果

実行日: 2026-12-12

## 実行済み

```powershell
python scripts/validator.py
python -m unittest discover -s tests -v
python scripts/build.py --base-url /JPBL_Regulations
python scripts/build.py --base-url "" --output site-root-test
git diff --check
```

| 確認項目 | 結果 |
| --- | --- |
| 規程・ガイド定義の検証 | 成功（35規程、0ガイド） |
| 既存REG-001の参照・節抽出・継承・重複排除テスト | 成功 |
| プロジェクトサイト／ルート配信の両ベースパス生成 | 成功 |
| 全HTMLの重複ID | `test_reg002_site.py` で検査 |
| 内部HTMLリンクとアンカー | `test_reg002_site.py` で検査 |
| 必須ページ、規程・カテゴリタイトルリンク、旧独立リンクの不在 | `test_reg002_site.py` で検査 |
| Git差分の空白エラー | 成功 |

## 未実施

- 1440px、1024px、768px、390px、320pxの実ブラウザ目視確認とスクリーンショット
- ブラウザコンソール、JS無効化、実機キーボード操作の確認
- GitHub Actions／GitHub Pagesへの実デプロイ

これらはブラウザまたは公開環境を必要とするため、ローカルの静的生成・HTML検査とは分離している。公開環境への反映成功は確認していない。
