# Contributing

Issue・PR とも日本語/英語どちらでも歓迎します。

## 開発環境

- Python 3.10+（標準ライブラリのみ、`pip install` 不要）
- Node.js 18+（`build.mjs` 用、npm 依存なし）

```sh
python3 -m unittest discover -s tests -v   # テスト
node build.mjs                             # ビルド確認
node scripts/check_built.mjs               # 生成物の検品
python3 -m jepx --dry-run                  # 実データで検証（ネットワークあり）
```

- 行動規範: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- 脆弱性の報告は公開Issueに書かず [SECURITY.md](SECURITY.md) の手順で

## 変更のルール

- **集計定義を変えない**: 「ちょうど 0.01円/kWh のコマを数える」「空欄は分母から除外」は
  サイトの要。変える場合は Issue で理由を先に議論する
- **`data.json` を手で編集しない**: 日次自動更新の生成物。データの修正は
  `jepx/` のロジック修正＋再取得で行う
- **失敗時に書き込まない**: `jepx/` の検証・例外は「異常終了して前回データを残す」方針を保つ
- テストを追加する: 集計・検証の分岐を触ったら `tests/` にケースを足す
- コードは `jepx/` パッケージ側へ。ルート直下にスクリプトを増やさない

## コミットメッセージ

[Conventional Commits](https://www.conventionalcommits.org/ja/) に従う。

```
feat: エリア別ランキングに割合を表示
fix: 空欄セルを有効コマ数に含めていたのを修正
docs: data.json の形式を追記
test: 重複行の検出テストを追加
data: update JEPX daily counts (2026-12-17)   # Actions が自動コミット
```

## データ不整合の報告

「表示されたコマ数が公式CSVと合わない」場合は Issue テンプレート
「データ不整合」を使ってください。以下を添えてもらえると切り分けが早いです。

```sh
python3 scripts/verify_counts.py spot_summary_2025.csv 2025-04-01 2026-03-31 東北 九州
```

## ライセンス

PR を送ることで、変更が [MIT License](LICENSE) の下で提供されることに同意したものとみなします。
（`data.json` は JEPX 由来のため対象外。README「出所・利用条件」参照）
