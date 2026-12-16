#!/usr/bin/env python3
"""サイトの集計値をJEPX公式CSVから独立に検算するツール。

本体（jepx パッケージ）とはコードを共有せず、標準ライブラリだけで集計する。
「表示された数字が本当か」を第三者の手で再現できるようにするためのもの。

使い方:
  python3 scripts/verify_counts.py spot_summary_2025.csv 2025-04-01 2026-03-31 東北 九州
  python3 scripts/verify_counts.py spot_summary_2025.csv 2025-04-01 2026-03-31 --all

出力: エリアごとの 0.01円コマ数 / 有効コマ数 / 割合（%）
"""

from __future__ import annotations

import argparse
import csv
import io
import sys
from decimal import Decimal, InvalidOperation

AREAS = ["システム", "北海道", "東北", "東京", "中部", "北陸", "関西", "中国", "四国", "九州"]
COLUMNS = {
    "システム": "システムプライス(円/kWh)",
    **{a: f"エリアプライス{a}(円/kWh)" for a in AREAS[1:]},
}
TARGET = Decimal("0.01")


def aggregate(csv_bytes: bytes, start: str, end: str, areas: list[str]) -> dict[str, tuple[int, int]]:
    """{エリア: (0.01円コマ数, 有効コマ数)} を返す。期間は両端含む。"""
    text = csv_bytes.decode("cp932")
    counts = {a: 0 for a in areas}
    valid = {a: 0 for a in areas}
    seen: set[tuple[str, str]] = set()
    for row in csv.DictReader(io.StringIO(text)):
        delivered = row["受渡日"].strip().replace("/", "-")
        if not (start <= delivered <= end):
            continue
        key = (delivered, row["時刻コード"].strip())
        if key in seen:
            raise ValueError(f"重複行: {key}")
        seen.add(key)
        for area in areas:
            raw = row[COLUMNS[area]].strip()
            if raw == "":
                continue
            valid[area] += 1
            try:
                price = Decimal(raw)
            except InvalidOperation as exc:
                raise ValueError(f"数値でない価格: {delivered} {area} {raw!r}") from exc
            if not price.is_finite():
                raise ValueError(f"有限値でない価格: {delivered} {area} {raw!r}")
            if price == TARGET:
                counts[area] += 1
    return {a: (counts[a], valid[a]) for a in areas}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv", help="JEPX spot_summary_YYYY.csv（cp932）")
    parser.add_argument("start", help="開始日 YYYY-MM-DD（含む）")
    parser.add_argument("end", help="終了日 YYYY-MM-DD（含む）")
    parser.add_argument("areas", nargs="*", help="エリア名（省略または --all で全10系列）")
    parser.add_argument("--all", action="store_true", help="全10系列を集計")
    args = parser.parse_args(argv)

    areas = AREAS if args.all or not args.areas else args.areas
    unknown = [a for a in areas if a not in COLUMNS]
    if unknown:
        parser.error(f"不明なエリア: {unknown}（選べるのは {AREAS}）")

    with open(args.csv, "rb") as fh:
        result = aggregate(fh.read(), args.start, args.end, areas)

    print(f"期間 {args.start} 〜 {args.end}")
    for area in areas:
        count, valid = result[area]
        ratio = f"{count / valid * 100:.2f}%" if valid else "-"
        print(f"  {area:5s} 0.01円={count:5d} コマ  有効={valid:6d} コマ  割合={ratio}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
