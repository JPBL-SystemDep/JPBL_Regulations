# REG-002E-BUGFIX 実装報告書

## 原因

Masonry用のCSS変数が単位なしで定義され、CSSのgap/calcとして無効だった。また横罫線が負のtopの疑似要素、規程padding、JS gapに分散し、実測する規程高さと視覚上の区切りが一致していなかった。

## 修正

- `--masonry-column-gap` を `32px`、規程末尾から次のborderまでのgapを `--masonry-before-gap: 12px`（モバイル10px）へ統一。
- 後続規程に実体の `border-top` と `padding-top:16px`（モバイル12px）を設定。疑似要素罫線を停止した。
- Masonryはクラス付与後に `offsetHeight` を測定するため、border/paddingを含めて次の座標を計算する。
- 集約ページ本文のh2〜h6、直後の本文・リスト・表、段落余白を役割別に正規化した。

規程原本・リンク・固定アンカー・Masonryの短い列を選ぶ順序は変更していない。実ブラウザのComputed Style実測とスクリーンショットは未実施。
