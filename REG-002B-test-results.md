# REG-002B テスト結果

実行日: 2026-12-12

```powershell
python -m unittest discover -s tests -v
python scripts/validator.py
python scripts/build.py --base-url /JPBL_Regulations
git diff --check
```

- 6件の自動テストに成功。
- 35規程、0ガイドの検証と生成に成功。
- 重複ID、内部リンク、固定アンカー、見出し階層、表ラッパー、SVG開閉操作、アセットハッシュURLを検査。
- 規程原本 `content/` のGit差分なし。

未実施: 1920〜320pxの実ブラウザ幅確認、`scrollWidth`実測、localStorageの実ブラウザ操作、配信後のキャッシュ確認、スクリーンショット、GitHub Pages公開確認。
