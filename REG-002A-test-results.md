# REG-002A テスト結果

実行日: 2026-12-12

## 実行コマンド

```powershell
python -m unittest discover -s tests -v
python scripts/validator.py
python scripts/build.py --base-url /JPBL_Regulations
python scripts/build.py --base-url "" --output site-root-test
git diff --check
```

## 結果

| 確認項目 | 結果 |
| --- | --- |
| 規程・ガイド検証 | 成功（35規程、0ガイド） |
| REG-001の参照、節抽出、継承、重複排除 | 成功 |
| HTMLの重複ID、内部リンク、固定アンカー | 成功 |
| 全規程／カテゴリ別全文の見出し階層 | 成功（自動テスト） |
| 表ラッパー、表示切替、旧コピー文字ボタン不在 | 成功（自動テスト） |
| プロジェクトサイト・ルート配信の両生成 | 成功 |
| 規程原本のGit差分 | なし |

## 未実施

- 320、360、390、768、1024、1200、1440、1600、1920pxでの実ブラウザの `scrollWidth`／`clientWidth` 計測
- 画面幅ごとの改修前後スクリーンショット、モバイル実機またはChromiumエミュレーション
- localStorageを含む切替の実ブラウザ操作、JS無効化、キーボード操作の実機確認
- GitHub Pages公開環境での確認
- 旧スプレッドシート書式に基づく太字復元

未実施項目はローカルの静的HTML生成・構造検査だけでは検証できず、ブラウザまたは旧シートへのアクセスを要する。
