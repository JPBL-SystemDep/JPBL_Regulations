# REG-002E テスト結果

```powershell
python -m unittest discover -s tests -v
python scripts/validator.py
python scripts/build.py --base-url /JPBL_Regulations
git diff --check
```

自動テストではMasonryの単一DOM順、行・列gap変数、列別区切り線フック、既存リンク・アンカーを検査する。実ブラウザでの余白、縦罫線、wide規程、画面幅別表示、スクリーンショットは未実施である。
