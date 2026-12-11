# REG-003 テスト結果

## 実施済み

| 確認 | 結果 |
| --- | --- |
| `python scripts/validator.py` | 成功（35規程、0ガイド） |
| `python scripts/build.py --base-url "/JPBL_Regulations"` | 成功 |
| `python -m unittest discover -s tests -v` | 成功（12 tests） |
| 検索JSONのスキーマ、ID一意性、URL・アンカー実在 | 自動テストで確認 |
| 対ピンチ、☆470、外国人、7月31日、無効試合の収録 | 自動テストで確認 |
| `node --check assets/js/search.js` | 成功 |

## 未実施

- ローカルHTTP上でのブラウザ検索、IME入力、戻る/進む、JSON取得失敗時の画面操作
- 画面幅別の目視確認とスクリーンショット
- 検索インデックス読込後のブラウザ実測性能

これらは公開前に実ブラウザで確認が必要である。
