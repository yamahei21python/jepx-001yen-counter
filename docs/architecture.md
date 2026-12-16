# アーキテクチャ

## 全体像

```
JEPX公式 site (jepx.jp/_download.php)
   │  spot_summary_YYYY.csv（cp932・1年度分）
   ▼
jepx パッケージ（GitHub Actions が毎日 17:30 JST に `python3 -m jepx` で実行）
   │  jepx/fetch.py     … 年度別CSV取得（Referer必須・サイズ下限・指数バックオフ再試行）
   │  jepx/aggregate.py … 0.01円コマ数と有効コマ数へ日次集計
   │  jepx/store.py     … data.json へのマージ・検証・アトミック書き込み
   ▼
data.json（日次集計のスナップショット、1行JSON）
   │  Actions が差分があれば自動コミット
   ▼
Vercel ビルド: `node build.mjs`
   │  site/index.html に style.css・app.js・data.json をインライン化
   │  （app.js の __JEPX_DATA_JSON__ を data.json に置換）
   │  site/ogp.png → dist/ogp.png として同梱
   ▼
dist/index.html（単一HTML・ビルド成果物はコミットしない）
   ▼
本番 https://jepx-001yen-counter.vercel.app
```

## 壊れないための設計

毎日無人で走るため、失敗時に「サイトが前回の正しいデータを表示し続ける」ことを優先する。

| 仕組み | 場所 | 挙動 |
|---|---|---|
| 失敗したら何も書かない | `jepx/__main__.py` | 例外は stderr に出して exit 1。`data.json` は書き換えない |
| サイズ下限 | `jepx/fetch.py` | 10KB 未満は取得失敗（Referer 無しの0バイト応答を検知） |
| 一時失敗の再試行 | `jepx/fetch.py` | 失敗時 1秒→2秒 待って最大3回。全滅なら例外 |
| 形式チェック | `jepx/aggregate.py` | 列欠落・重複行・年度外日付・数値でない価格で中止 |
| 縮小防止 | `jepx/store.py: merge_fy` | 取得日数が既存より少なければ中止（切り捨て取得を防ぐ） |
| 全体整合性 | `jepx/store.py: validate_days` | 欠測日・`0 ≤ 0.01円コマ数 ≤ 有効コマ数 ≤ 48` を検証 |
| 無変更なら触らない | `jepx/__main__.py` | 変化0日なら `data.json` を書き換えない＝無駄なコミットを作らない |
| アトミック書き込み | `jepx/store.py: write_document` | 一時ファイル→rename |
| 失敗の可視化 | `.github/workflows/update-data.yml` | 失敗時にIssueを自動作成（openの既存Issueがあれば重複起票しない） |

## site/ の構成

`dist/index.html` は配信を単純にするため CSS・JS・データをすべてインライン化した単一HTML。
ソースは `site/` に分けて置き、`build.mjs` が `site/index.html` の
`<link rel="stylesheet" href="style.css">` と `<script src="app.js"></script>` を
`<style>` / `<script>` に展開する。`site/` のままでは配信できない。

## 取得対象

- 既定: 当年度と前年度（年度替わり・遡及修正の取り込み）
- `--all`: 2005年度〜当年度の全年度
- `--from-dir DIR`: 取得せず `DIR/spot_summary_YYYY.csv` を使う（オフライン検証・テスト用）
- `--dry-run`: 検証だけして書き込まない

## ローカル検証の流れ

```sh
python3 -m unittest discover -s tests -v   # 単体・CLIテスト
python3 -m jepx --dry-run                  # 実際にJEPXから取得して検証のみ
node build.mjs                             # dist/index.html を生成
node scripts/check_built.mjs               # 生成物の検品（title・DATA・JS構文）
python3 scripts/verify_counts.py spot_summary_2025.csv 2025-04-01 2026-03-31 東北 九州
```
