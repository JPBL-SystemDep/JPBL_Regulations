# REG-002E-BUGFIX テスト結果

```powershell
python -m unittest discover -s tests -v
python scripts/validator.py
python scripts/build.py --base-url /JPBL_Regulations
git diff --check
```

自動テスト、静的生成、規程定義検証を実施する。実ブラウザでの受入値（12px/16px等）の矩形測定、幅別の表示、スクリーンショット、公開版キャッシュ確認は未実施であり、合格扱いにしていない。
