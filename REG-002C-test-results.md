# REG-002C テスト結果

実行済み:

```powershell
python -m unittest discover -s tests -v
python scripts/validator.py
python scripts/build.py --base-url /JPBL_Regulations
git diff --check
```

7件の自動テスト、35規程の検証・生成に成功。個別規程の `document-layout`、SVGコピー操作、既定の全幅指定不在、リンク・アンカー・アセットハッシュを確認した。`content/` に差分はない。

未実施: 指定幅でのブラウザ表示、ページ横スクロール実測、実際のコピー操作、モバイル・GitHub Pages確認、スクリーンショット。
