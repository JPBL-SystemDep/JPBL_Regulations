# REG-002D テスト結果

実行コマンド:

```powershell
python -m unittest discover -s tests -v
python scripts/validator.py
python scripts/build.py --base-url /JPBL_Regulations
git diff --check
```

構造テストでMasonry用フック、ResizeObserver、DOM単一系列を確認する。ブラウザでの高さ配置、wide、リサイズ、スクリーンショットは未実施のため、成功扱いにはしていない。
