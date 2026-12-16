"""data.json の読み書きと整合性検証。

data.json は日次集計のスナップショットで、スキーマは docs/data-format.md を参照。
検証に失敗したら例外を投げ、ファイルには一切触らない。
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

from .areas import AREAS, JST, SLOTS_PER_DAY, fy_range

SOURCE_NOTE = "JEPX（日本卸電力取引所）スポット市場取引結果 spot_summary 年度別CSV"
_SERIES = len(AREAS)
DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data.json"


class StoreError(RuntimeError):
    """data.json の読み込み・検証・マージに失敗した。"""


def load_days(path: Path = DEFAULT_PATH) -> dict[str, list[int]]:
    """data.json を読み、{受渡日: 系列値} を返す。"""
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise StoreError(f"data.json を読めない: {exc}") from exc
    if doc.get("areas") != list(AREAS):
        raise StoreError("data.json のエリア定義が想定と違う")
    days: dict[str, list[int]] = {}
    for row in doc.get("days", []):
        if not isinstance(row, list) or len(row) != 1 + 2 * _SERIES:
            raise StoreError("data.json: days の行形式が異常")
        date_key = str(row[0])
        if date_key in days:
            raise StoreError(f"data.json: 日付が重複 {date_key}")
        values = row[1:]
        if not all(isinstance(v, int) and not isinstance(v, bool) for v in values):
            raise StoreError(f"data.json: {date_key} の値が整数でない")
        days[date_key] = values
    validate_days(days)
    return days


def validate_days(days: dict[str, list[int]]) -> list[str]:
    """日次データ全体の整合性を確認し、昇順の日付リストを返す。"""
    if not days:
        raise StoreError("日次データが空")
    dates = sorted(days)
    first, last = date.fromisoformat(dates[0]), date.fromisoformat(dates[-1])
    if (last - first).days + 1 != len(dates):
        raise StoreError(
            f"欠測日がある: {dates[0]}..{dates[-1]} で {len(dates)} 日"
        )
    for d in dates:
        rec = days[d]
        if len(rec) != 2 * _SERIES:
            raise StoreError(f"{d}: 列数異常 {len(rec)}")
        for i, area in enumerate(AREAS):
            count, valid = rec[i], rec[_SERIES + i]
            if not (0 <= count <= valid <= SLOTS_PER_DAY):
                raise StoreError(f"{d} {area}: コマ数異常 {count}/{valid}")
    return dates


def merge_fy(
    merged: dict[str, list[int]],
    fetched: dict[str, list[int]],
    fy: int,
) -> list[str]:
    """取得した1年度分を merged に取り込み、値が変わった日付を返す。

    取得日数が既存より少ない場合は切り捨て・形式変更を疑って中止する。
    """
    lo, hi = fy_range(fy)
    existing_in_fy = {d for d in merged if lo <= d <= hi}
    if len(fetched) < len(existing_in_fy):
        raise StoreError(
            f"FY{fy}: 取得 {len(fetched)} 日 < 既存 {len(existing_in_fy)} 日。縮小を防ぐため中止"
        )
    # 日数が同じでも「旧日が消えて新日が増えた」形の差し替えを検知する
    disappeared = sorted(existing_in_fy - set(fetched))
    if disappeared:
        raise StoreError(
            f"FY{fy}: 取得結果から日付が消えた 例={disappeared[:3]}"
        )
    changed: list[str] = []
    for d in sorted(fetched):
        if merged.get(d) != fetched[d]:
            changed.append(d)
        merged[d] = fetched[d]
    return changed


def build_document(days: dict[str, list[int]]) -> dict[str, object]:
    """data.json の文書を組み立てる（generated_at は現在時刻 JST）。"""
    dates = validate_days(days)
    return {
        "source": SOURCE_NOTE,
        "generated_at": datetime.now(JST).isoformat(timespec="seconds"),
        "first_date": dates[0],
        "last_date": dates[-1],
        "areas": list(AREAS),
        "missing_dates": [],
        # [date, 0.01コマ数×10系列, 有効コマ数×10系列]
        "days": [[d] + days[d] for d in dates],
    }


def write_document(days: dict[str, list[int]], path: Path = DEFAULT_PATH) -> dict[str, object]:
    """data.json をアトミックに書き換える（一時ファイル→rename）。書いた文書を返す。"""
    doc = build_document(days)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(doc, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    tmp.replace(path)
    return doc
