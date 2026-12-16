"""JEPX spot_summary CSV（1年度分）を日次のコマ数に集計する。

集計定義:
- 数えるのは価格がちょうど 0.01 円/kWh のコマ（0.01 は呼値の下限）。
- エリアプライスが空欄のコマ（2011年の東京、2018年の北海道など）は
  その系列の分母（有効コマ数）から除外し、0円として数えない。

出力は {受渡日(YYYY-MM-DD): [0.01コマ数×10系列, 有効コマ数×10系列]}。
"""

from __future__ import annotations

import csv
import io
from decimal import Decimal, InvalidOperation

from .areas import AREAS, PRICE_COLUMNS, SLOTS_PER_DAY, TARGET_PRICE, in_fy

_TARGET = Decimal(TARGET_PRICE)
_SERIES = len(AREAS)
_EXPECTED_SLOTS = [str(i) for i in range(1, SLOTS_PER_DAY + 1)]


class AggregationError(RuntimeError):
    """CSV形式・内容が想定と違う。書き込み前に止まるための例外。"""


def aggregate_fy_csv(body: bytes, fy: int) -> dict[str, list[int]]:
    """1年度分のCSV body を集計して返す。"""
    try:
        text = body.decode("cp932")
    except UnicodeDecodeError as exc:
        raise AggregationError(f"FY{fy}: cp932として読めない {exc}") from exc

    days: dict[str, list[int]] = {}
    slots_by_day: dict[str, list[str]] = {}
    seen: set[tuple[str, str]] = set()

    for row in csv.DictReader(io.StringIO(text)):
        if row.get("受渡日") is None or row.get("時刻コード") is None:
            raise AggregationError(f"FY{fy}: 受渡日/時刻コード列が無い")
        missing = [c for c in PRICE_COLUMNS if row.get(c) is None]
        if missing:
            raise AggregationError(
                f"FY{fy}: 列が欠けた行がある（切り捨て・形式変更の疑い）: {missing[:2]}"
            )

        delivered = row["受渡日"].strip().replace("/", "-")
        slot = row["時刻コード"].strip()
        key = (delivered, slot)
        if key in seen:
            raise AggregationError(f"FY{fy}: 重複行 {key}")
        seen.add(key)
        slots_by_day.setdefault(delivered, []).append(slot)

        rec = days.setdefault(delivered, [0] * (2 * _SERIES))
        for i, column in enumerate(PRICE_COLUMNS):
            raw = row[column].strip()
            if raw == "":
                continue
            rec[_SERIES + i] += 1  # 有効コマ数
            if _is_target_price(raw, fy, delivered, column):
                rec[i] += 1

    if not days:
        raise AggregationError(f"FY{fy}: 行が無い")

    # 1日は時刻コード1..48がちょうど1回ずつ。途中で切れたCSVを黙って
    # 少ないコマ数として保存しないよう止まる
    expected_slots = set(_EXPECTED_SLOTS)
    incomplete = sorted(
        d
        for d, slots in slots_by_day.items()
        if len(slots) != SLOTS_PER_DAY or set(slots) != expected_slots
    )
    if incomplete:
        raise AggregationError(
            f"FY{fy}: 48コマ揃わない日がある 例={incomplete[:3]}"
        )

    outside = sorted(d for d in days if not in_fy(d, fy))
    if outside:
        raise AggregationError(
            f"FY{fy}: 年度範囲外の日付 {outside[:3]}"
        )
    return days


def _is_target_price(raw: str, fy: int, delivered: str, column: str) -> bool:
    try:
        value = Decimal(raw)
    except InvalidOperation as exc:
        raise AggregationError(
            f"FY{fy}: 価格が数値でない {delivered} {column}={raw!r}"
        ) from exc
    # Decimal("NaN") 等は例外を出さず比較が False になる。分母を汚さないよう拒否する
    if not value.is_finite():
        raise AggregationError(
            f"FY{fy}: 価格が有限値でない {delivered} {column}={raw!r}"
        )
    return value == _TARGET
