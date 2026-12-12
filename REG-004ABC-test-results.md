# REG-004A～C テスト結果

## 自動確認

- `python -m unittest discover -s tests -v`
- `python scripts/validator.py`
- `python scripts/build.py --base-url /JPBL_Regulations`
- `git diff --check`

15件の自動テストが成功した。`test_reg004_guides.py` は、非公開継承元が生成されないこと、野手・投手ページの早見表・詳細要素・ID一意性、ドラフト参照の非混入、要約ハッシュの不一致による検証停止を確認する。

## 手動確認

ローカルChromeのヘッドレス実行を試行したが、この実行環境ではスクリーンショットを出力できなかった。このため、実ブラウザによる1920／1440／1280／820／390pxでのスクリーンショット、キーボード操作、GitHub Pagesの公開版キャッシュ確認は未実施である。ビルド成功をこれらのUI受入確認の代替とはしていない。
