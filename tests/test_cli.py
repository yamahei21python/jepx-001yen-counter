"""CLI（python3 -m jepx）のテスト。フィクスチャCSVで--from-dirを使う。"""

from __future__ import annotations

import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from jepx.__main__ import main
from jepx.areas import AREAS
from jepx.store import load_days, write_document

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "spot_summary_2025_sample.csv"
SERIES = len(AREAS)
I = {a: i for i, a in enumerate(AREAS)}


def run_cli(argv: list[str]) -> tuple[int, str]:
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = main(argv)
    return code, buf.getvalue()


class CliTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.csv_dir = self.tmp / "csv"
        self.csv_dir.mkdir()
        shutil.copy(FIXTURE, self.csv_dir / "spot_summary_2025.csv")
        self.data = self.tmp / "data.json"
        empty = [0] * (2 * SERIES)
        write_document({"2025-04-01": empty}, self.data)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_updates_and_merges(self) -> None:
        code, out = run_cli(["--from-dir", str(self.csv_dir), "--data", str(self.data)])
        self.assertEqual(code, 0)
        self.assertIn("変化", out)
        days = load_days(self.data)
        self.assertEqual(sorted(days), ["2025-04-01", "2025-04-02"])
        tot = [a + b for a, b in zip(days["2025-04-01"], days["2025-04-02"])]
        self.assertEqual(tot[I["東北"]], 2)
        self.assertEqual(tot[I["九州"]], 3)

    def test_second_run_is_noop(self) -> None:
        run_cli(["--from-dir", str(self.csv_dir), "--data", str(self.data)])
        before = self.data.read_text(encoding="utf-8")
        code, out = run_cli(["--from-dir", str(self.csv_dir), "--data", str(self.data)])
        self.assertEqual(code, 0)
        self.assertIn("変化なし", out)
        self.assertEqual(self.data.read_text(encoding="utf-8"), before)

    def test_dry_run_does_not_write(self) -> None:
        before = self.data.read_text(encoding="utf-8")
        code, out = run_cli(
            ["--from-dir", str(self.csv_dir), "--data", str(self.data), "--dry-run"]
        )
        self.assertEqual(code, 0)
        self.assertIn("dry-run", out)
        self.assertEqual(self.data.read_text(encoding="utf-8"), before)

    def test_missing_csv_dir_returns_error(self) -> None:
        empty_dir = self.tmp / "empty"
        empty_dir.mkdir()
        code, _ = run_cli(["--from-dir", str(empty_dir), "--data", str(self.data)])
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
