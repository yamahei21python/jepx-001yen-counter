# Security Policy

## 報告方法

脆弱性を見つけたら、**公開の Issue には書かず**、GitHub の
「Security」タブ →「Report a vulnerability」（Private vulnerability reporting）から
メンテナー（[@yamahei21python](https://github.com/yamahei21python)）へ連絡してください。

- 対象: このリポジトリのコード（`jepx/`・`site/`・`build.mjs`・`scripts/`・workflows）と
  本番サイト https://jepx-001yen-counter.vercel.app
- 任意で添えると助かるもの: 再現手順、影響範囲、PoC（ローカルで再現できる最小限のもの）
- 受領後、確認でき次第この Issue 上で対応方針を返します

## 対象外

- JEPX 公式サイト・JEPX が提供する CSV 自体の不具合（JEPX へ連絡してください）
- データの数値が公式と合わないという報告（[データ不整合テンプレート](.github/ISSUE_TEMPLATE/data_discrepancy.yml) を使用）
- 依存のない静的サイトのため、サーバ側の脆弱性は対象外

## 仕組み上の注意

- サイトはビルド済みの単一HTMLを配信するだけで、ユーザー入力の送信・保存は行いません
- `data.json` は GitHub Actions が JEPX 公式CSVから生成します。外部からの書き込み経路はありません
- トークン・認証情報はリポジトリに含めず、GitHub Actions では `GITHUB_TOKEN` のみを使用します
