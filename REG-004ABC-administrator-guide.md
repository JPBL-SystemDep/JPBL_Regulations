# 選手作成ガイド・早見表の管理

`guides/player-creation-common.yml` は野手・投手ガイドの非公開の継承元です。`hidden: true` の定義は検証・継承には利用されますが、HTML、一覧、トップページへのリンクは生成されません。

## ガイド定義

- `batter-creation.yml` と `pitcher-creation.yml` は共通定義を `extends` します。
- `include` は `content/` からの相対パスで、拡張子は不要です。節を指定する場合は `#固定アンカー` を付けます。
- `draft/` の規程は、これら3定義に追加しません。ドラフト外入団は `roster/entry#outside-draft` を使用します。
- `hidden` は真偽値だけを指定します。文字列の `"true"` は無効です。

## 早見表データと原本更新

早見表は `data/quick-reference/` のYAMLで管理します。各表示項目には `source: path#anchor` を付け、要約に利用する全出典は `source_hashes` に正規化済み本文のSHA-256を登録します。☆別保有枠は `roster/star-limits#limits` のMarkdown表を直接抽出します。

原本を変更した後は、次の手順で更新します。

1. `python scripts/validator.py` を実行します。要約の出典が変わると、対象の出典を含むエラーで停止します。
2. 正式規程との差分をレビューし、早見表の要約・条件・単位・例外を更新します。曖昧な解釈や旧値へのフォールバックは行いません。
3. `scripts/quick_reference.py` の `reference_hash` と同じ正規化で新しいSHA-256を算出し、該当YAMLの `source_hashes` を更新します。
4. `python -m unittest discover -s tests -v`、`python scripts/build.py --base-url /JPBL_Regulations` を実行します。

表の列数・行構造が変わって抽出不能になった場合も検証エラーになります。原本にない例外は「正式規程・要確認」と表示し、自動判定を追加しません。
