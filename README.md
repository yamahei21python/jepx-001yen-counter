# JEPX 0.01円コマ数カウンター

[![CI](https://github.com/yamahei21python/jepx-001yen-counter/actions/workflows/ci.yml/badge.svg)](https://github.com/yamahei21python/jepx-001yen-counter/actions/workflows/ci.yml)
[![Update JEPX data](https://github.com/yamahei21python/jepx-001yen-counter/actions/workflows/update-data.yml/badge.svg)](https://github.com/yamahei21python/jepx-001yen-counter/actions/workflows/update-data.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

JEPX（日本卸電力取引所）スポット市場で、エリアプライスが **0.01円/kWh** になった
30分コマ数を、期間（受渡日・両端含む）とエリア（システム＋9エリア、複数選択）で
集計・比較できる静的サイト。

**本番**: https://jepx-001yen-counter.vercel.app

![スクリーンショット](docs/screenshot.png)

## 特徴

- 期間・エリアを指定して 0.01円/kWh のコマ数、割合、時間換算、1日平均を比較
- 月別（期間が3年超なら年別）推移グラフと、エリア別ランキング
- データは 2005-04-02 以降の全期間。毎日 17:30 JST に JEPX 公式CSVから自動更新
- サーバ不要の単一HTML（`dist/index.html`）を Vercel が配信
- 集計ロジックは標準ライブラリのみのPython。独立検算ツール付き

## 仕組み

```
JEPX公式 spot_summary 年度別CSV
  └─ python3 -m jepx（GitHub Actions が毎日 17:30 JST に実行）
       └─ data.json（日次集計: 日 × 10系列の0.01円コマ数と有効コマ数）
            └─ node build.mjs が site/ を単一HTMLにインライン化 → Vercel が配信
```

詳細: [docs/architecture.md](docs/architecture.md) ／ データ形式: [docs/data-format.md](docs/data-format.md)

## ファイル構成

| パス | 役割 |
|---|---|
| `jepx/` | 取得・集計・保存のパッケージ（`python3 -m jepx` の実体） |
| `tests/` | 単体・CLIテスト（`unittest`、追加依存なし） |
| `scripts/verify_counts.py` | 公式CSVから独立に再集計して表示値を検算するツール |
| `scripts/check_built.mjs` | 生成物の検品（title・埋め込みデータ・JS構文） |
| `site/` | サイトのソース（`index.html` / `style.css` / `app.js`） |
| `build.mjs` | `site/` + `data.json` → `dist/index.html`（CSS・JS・データをインライン化） |
| `data.json` | 日次集計データ（自動更新の生成物。手で編集しない） |
| `docs/` | アーキテクチャ・データ形式・調査メモ・OGP画像 |
| `.github/workflows/` | `update-data.yml`（毎日のデータ更新） / `ci.yml`（テストとビルド） |

## ローカルで動かす

Python 3.10+ と Node.js 18+ があれば動く。追加の依存パッケージは無い。

```sh
python3 -m jepx --dry-run      # JEPXから取得して検証だけ（書き込まない）
python3 -m jepx               # 当年度・前年度を取得して data.json を更新
python3 -m jepx --all         # 全年度を再取得
python3 -m jepx --from-dir DIR # 取得せず DIR/spot_summary_YYYY.csv を使う
node build.mjs                # dist/index.html を生成
node scripts/check_built.mjs  # 生成物の検品
```

テスト:

```sh
python3 -m unittest discover -s tests -v
```

## Forkして自分で公開する

自分のアカウントで同じサイトを動かしたい場合の手順。

1. このリポジトリを **Fork**
2. [Vercel](https://vercel.com/new) で Fork したリポジトリを **Import**
   - `vercel.json` に `buildCommand: "node build.mjs"` / `outputDirectory: "dist"` が
     入っているので、フレームワーク設定は追加不要
3. Fork 先の **Settings → Actions → General → Workflow permissions** を
   **Read and write permissions** に変更
   （`update-data.yml` が `data.json` をコミット・push するために必要）
4. **Actions → Update JEPX data → Run workflow** を1回実行して動作確認
   - Fork 時点で `data.json` は全期間の最新データを引き継いでいる
   - ワークフローが取得するのは既定で当年度・前年度。全年度を取り直したい場合は
     ローカルで `python3 -m jepx --all` を実行して `data.json` を push する
5. 以降は毎日 17:30 JST に自動更新され、push のたびに Vercel が自動デプロイする

データ更新に失敗すると Actions が自動で Issue を作成する（open の失敗Issueが
ある間は重複起票しない）。サイトは前回のデータを表示し続ける。

## データだけ使いたい場合

集計済みの日次データは静的JSONとして配信している。形式は [docs/data-format.md](docs/data-format.md) を参照。

- 本番: https://jepx-001yen-counter.vercel.app/data.json
- 例: `jq '.days[-1]' data.json` で最新日の `[受渡日, 0.01円コマ数×10系列, 有効コマ数×10系列]`

再利用時は下記「出所・利用条件」に従うこと（コードのMITとは扱いが別）。

## 検算

表示された数字は、JEPX公式CSVを落として `scripts/verify_counts.py` に渡せば
別コードで再現できる。

```sh
python3 scripts/verify_counts.py spot_summary_2025.csv 2025-04-01 2026-03-31 東北 九州
#   東北    0.01円=  501 コマ  有効= 17520 コマ  割合=2.86%
#   九州    0.01円=  983 コマ  有効= 17520 コマ  割合=5.61%
```

## 定義・注記

- 数えているのは価格が **ちょうど 0.01円/kWh** だったコマ。0.01円は呼値の単位で、事実上の下限価格
- 割合の分母は有効コマ数。エリアプライスが空欄のコマ（2011年の東京、2018年の北海道など）は除外
- 価格が 0.01円であることと、再エネの出力制御が実施されたことは同じではない
- 日付は受渡日。生成時点の翌日受渡分を含む

## 出所・利用条件

出所: [一般社団法人 日本卸電力取引所（JEPX）](https://www.jepx.jp/) スポット市場取引結果（年度別CSV）。
集計は本サイトによる。データの利用条件はJEPXの免責事項・著作権の定めに従うこと。
「商業的利用は契約が必要」という文面の現行所在は未確定のため、商用利用の前にJEPXへの確認を推奨する。

## セキュリティ・行動規範

- 脆弱性の報告: [SECURITY.md](SECURITY.md)
- コミュニティの行動規範: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)

## ライセンス

- コード（`jepx/`・`tests/`・`scripts/`・`site/`・`build.mjs` など）: [MIT License](LICENSE)
- `data.json` および `dist/` に埋め込まれる集計データ: JEPX の提供データに由来するため、
  上記の「出所・利用条件」に従う（MITライセンスの対象外）
