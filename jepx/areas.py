"""系列（システムプライス＋9エリア）の定義と、日付まわりの小道具。"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

# 表示順はJEPX CSVの列順に合わせる。data.json の並びもこの順。
AREAS: tuple[str, ...] = (
    "システム",
    "北海道",
    "東北",
    "東京",
    "中部",
    "北陸",
    "関西",
    "中国",
    "四国",
    "九州",
)

# 0.01円/kWh のコマを数える対象列（CSVヘッダ名）。
PRICE_COLUMNS: tuple[str, ...] = (
    "システムプライス(円/kWh)",
    *(f"エリアプライス{area}(円/kWh)" for area in AREAS[1:]),
)

TARGET_PRICE = "0.01"  # 呼値の下限。文字列で保持して Decimal 比較に使う
SLOTS_PER_DAY = 48  # 30分コマ × 48
FIRST_FY = 2005  # JEPXスポット市場の取引開始年度

JST = timezone(timedelta(hours=9), "JST")


def current_fy(today: date | None = None) -> int:
    """現在の年度（4月始まり）を返す。"""
    d = today or datetime.now(JST).date()
    return d.year if d.month >= 4 else d.year - 1


def fy_range(fy: int) -> tuple[str, str]:
    """年度 fy の受渡日範囲（YYYY-MM-DD 文字列、両端含む）。"""
    return f"{fy}-04-01", f"{fy + 1}-03-31"


def in_fy(iso_date: str, fy: int) -> bool:
    lo, hi = fy_range(fy)
    return lo <= iso_date <= hi
