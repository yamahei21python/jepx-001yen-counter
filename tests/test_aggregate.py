"""aggregate_fy_csv のテスト。"""

from __future__ import annotations

import unittest
from pathlib import Path

from jepx.aggregate import AggregationError, aggregate_fy_csv
from jepx.areas import AREAS

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "spot_summary_2025_sample.csv"
SERIES = len(AREAS)
I = {a: i for i, a in enumerate(AREAS)}


def load_fixture() -> bytes:
    return FIXTURE.read_bytes()


class AggregateSampleTest(unittest.TestCase):
    def setUp(self) -> None:
        self.days = aggregate_fy_csv(load_fixture(), 2025)

    def test_dates_normalized_to_iso(self) -> None:
        self.assertEqual(sorted(self.days), ["2025-04-01", "2025-04-02"])

    def test_counts_and_valid_slots(self) -> None:
        # 東北: 0.01, 0.02, 空欄, 0.01 -> count 2 / valid 3
        self.assertEqual(self.days["2025-04-01"][I["東北"]], 1)
        self.assertEqual(self.days["2025-04-02"][I["東北"]], 1)
        rec = [a + b for a, b in zip(self.days["2025-04-01"], self.days["2025-04-02"])]
        self.assertEqual(rec[I["東北"]], 2)
        self.assertEqual(rec[SERIES + I["東北"]], 95)

    def test_blank_is_excluded_from_denominator(self) -> None:
        # 九州: 0.01, 0.01, "0.010", 15.00×93 -> count 3 / valid 96
        rec = [a + b for a, b in zip(self.days["2025-04-01"], self.days["2025-04-02"])]
        self.assertEqual(rec[I["九州"]], 3)
        self.assertEqual(rec[SERIES + I["九州"]], 96)

    def test_decimal_string_0_010_counts_as_0_01(self) -> None:
        self.assertEqual(self.days["2025-04-02"][I["九州"]], 1)

    def test_blank_cell_not_counted_as_zero_yen(self) -> None:
        # システム: 0.01, 空欄, 0.01, 0.01 -> count 3 / valid 95 (空欄1コマを除外)
        rec = [a + b for a, b in zip(self.days["2025-04-01"], self.days["2025-04-02"])]
        self.assertEqual(rec[I["システム"]], 3)
        self.assertEqual(rec[SERIES + I["システム"]], 95)

    def test_non_target_price_not_counted(self) -> None:
        # 北海道は全コマ15.00 -> count 0 / valid 96
        rec = [a + b for a, b in zip(self.days["2025-04-01"], self.days["2025-04-02"])]
        self.assertEqual(rec[I["北海道"]], 0)
        self.assertEqual(rec[SERIES + I["北海道"]], 96)


class AggregateErrorTest(unittest.TestCase):
    def test_duplicate_row_raises(self) -> None:
        body = load_fixture()
        lines = body.split(b"\r\n") if b"\r\n" in body else body.split(b"\n")
        duplicated = b"\n".join(lines[:2] + [lines[1]] + lines[2:])
        with self.assertRaises(AggregationError):
            aggregate_fy_csv(duplicated, 2025)

    def test_out_of_fiscal_year_raises(self) -> None:
        with self.assertRaises(AggregationError):
            aggregate_fy_csv(load_fixture(), 2024)

    def test_missing_column_raises(self) -> None:
        body = load_fixture()
        head, rest = body.split(b"\n", 1)
        with self.assertRaises(AggregationError):
            aggregate_fy_csv(head + b"\n" + rest.split(b",", 1)[0], 2025)

    def test_non_numeric_price_raises(self) -> None:
        body = load_fixture().replace(b"15.00", b"abc", 1)
        # ヘッダではなくデータ行の値が壊れている場合だけ検出する
        if b"abc" in body.split(b"\n", 1)[0]:
            self.skipTest("ヘッダを置換してしまった")
        with self.assertRaises(AggregationError):
            aggregate_fy_csv(body, 2025)

    def test_not_cp932_raises(self) -> None:
        with self.assertRaises(AggregationError):
            aggregate_fy_csv(b"\x81\x00,\n", 2025)

    def test_truncated_day_raises(self) -> None:
        # 48コマ未満の日は途中切断の疑いとして中止（黙って過少計上しない）
        lines = load_fixture().rstrip(b"\n").split(b"\n")
        truncated = b"\n".join(lines[:-1])  # 最終行（2025-04-02 の48コマ目）を落とす
        with self.assertRaises(AggregationError):
            aggregate_fy_csv(truncated, 2025)

    def test_nan_price_raises(self) -> None:
        body = load_fixture().replace(b"15.00", b"NaN", 1)
        with self.assertRaises(AggregationError):
            aggregate_fy_csv(body, 2025)

    def test_infinity_price_raises(self) -> None:
        body = load_fixture().replace(b"15.00", b"Infinity", 1)
        with self.assertRaises(AggregationError):
            aggregate_fy_csv(body, 2025)


if __name__ == "__main__":
    unittest.main()
