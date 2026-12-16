"""store（data.json 読み書き・検証・マージ）のテスト。"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from jepx.areas import AREAS
from jepx.store import (
    StoreError,
    build_document,
    load_days,
    merge_fy,
    validate_days,
    write_document,
)

SERIES = len(AREAS)
ZERO = [0] * (2 * SERIES)


def day(count: int = 0, valid: int = 48) -> list[int]:
    rec = [0] * (2 * SERIES)
    for i in range(SERIES):
        rec[i] = count
        rec[SERIES + i] = valid
    return rec


class ValidateTest(unittest.TestCase):
    def test_contiguous_days_ok(self) -> None:
        days = {"2025-04-01": day(), "2025-04-02": day()}
        self.assertEqual(validate_days(days), ["2025-04-01", "2025-04-02"])

    def test_gap_raises(self) -> None:
        days = {"2025-04-01": day(), "2025-04-03": day()}
        with self.assertRaises(StoreError):
            validate_days(days)

    def test_count_over_valid_raises(self) -> None:
        days = {"2025-04-01": day(count=10, valid=9)}
        with self.assertRaises(StoreError):
            validate_days(days)

    def test_valid_over_48_raises(self) -> None:
        days = {"2025-04-01": day(count=0, valid=49)}
        with self.assertRaises(StoreError):
            validate_days(days)


class RoundtripTest(unittest.TestCase):
    def test_write_then_load(self) -> None:
        days = {"2025-04-01": day(count=3, valid=48), "2025-04-02": day()}
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "data.json"
            doc = write_document(days, path)
            self.assertEqual(doc["first_date"], "2025-04-01")
            self.assertEqual(doc["last_date"], "2025-04-02")
            raw = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(raw["areas"], list(AREAS))
            self.assertEqual(load_days(path), days)
            # 一時ファイルは残さない
            self.assertFalse(path.with_suffix(".json.tmp").exists())

    def test_load_rejects_wrong_areas(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "data.json"
            path.write_text(
                json.dumps({"areas": ["北海道"], "days": []}), encoding="utf-8"
            )
            with self.assertRaises(StoreError):
                load_days(path)

    def _write_doc(self, days: list[list[object]]) -> Path:
        path = Path(tempfile.mkdtemp()) / "data.json"
        path.write_text(
            json.dumps(
                {"areas": list(AREAS), "days": days}, ensure_ascii=False
            ),
            encoding="utf-8",
        )
        return path

    def test_load_rejects_duplicate_dates(self) -> None:
        path = self._write_doc(
            [["2025-04-01"] + day(), ["2025-04-01"] + day()]
        )
        with self.assertRaises(StoreError):
            load_days(path)

    def test_load_rejects_non_integer_values(self) -> None:
        float_row = [1.5] + day()[1:]
        path = self._write_doc([["2025-04-01"] + float_row])
        with self.assertRaises(StoreError):
            load_days(path)


class MergeTest(unittest.TestCase):
    def test_returns_changed_dates(self) -> None:
        merged = {"2025-04-01": day(), "2025-04-02": day()}
        fetched = {"2025-04-01": day(), "2025-04-02": day(count=5)}
        changed = merge_fy(merged, fetched, 2025)
        self.assertEqual(changed, ["2025-04-02"])
        self.assertEqual(merged["2025-04-02"][0], 5)

    def test_shrink_guard_raises(self) -> None:
        merged = {"2025-04-01": day(), "2025-04-02": day()}
        fetched = {"2025-04-01": day()}
        with self.assertRaises(StoreError):
            merge_fy(merged, fetched, 2025)

    def test_other_year_untouched(self) -> None:
        merged = {"2024-03-31": day(), "2025-04-01": day()}
        fetched = {"2025-04-01": day(count=1)}
        merge_fy(merged, fetched, 2025)
        self.assertEqual(merged["2024-03-31"], day())

    def test_same_count_but_missing_day_raises(self) -> None:
        # 日数は同じでも日付が入れ替わる取得は拒否する
        merged = {"2025-04-01": day(), "2025-04-02": day()}
        fetched = {"2025-04-02": day(), "2025-04-03": day()}
        with self.assertRaises(StoreError):
            merge_fy(merged, fetched, 2025)


class BuildDocumentTest(unittest.TestCase):
    def test_schema(self) -> None:
        doc = build_document({"2025-04-01": day(count=2, valid=48)})
        self.assertEqual(
            list(doc),
            ["source", "generated_at", "first_date", "last_date", "areas", "missing_dates", "days"],
        )
        self.assertEqual(doc["days"], [["2025-04-01"] + day(count=2, valid=48)])


if __name__ == "__main__":
    unittest.main()
