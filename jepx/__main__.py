"""CLI: `python3 -m jepx [--all] [--dry-run] [--from-dir DIR]`

設計方針（毎日自動実行しても壊れないこと）:
- 既存 data.json にマージする。取得できなかった年度の既存データは消さない。
- 既定では当年度と前年度を取得する（年度替わりと遡及修正の取り込みのため）。
- 取得・検証に失敗したら何も書かずに異常終了する（サイトは前回データを表示し続ける）。
- 日次データに変化がなければファイルに触らない（無駄なコミットを作らない）。
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from .aggregate import aggregate_fy_csv
from .areas import FIRST_FY, current_fy
from .fetch import fetch_fy_csv
from .store import DEFAULT_PATH, load_days, merge_fy, validate_days, write_document

SLEEP_BETWEEN_FETCH_SECONDS = 0.5


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python3 -m jepx", description=__doc__)
    parser.add_argument("--all", action="store_true", help="全年度を再取得する")
    parser.add_argument("--dry-run", action="store_true", help="書き込まずに検証だけする")
    parser.add_argument(
        "--from-dir",
        type=Path,
        default=None,
        help="このディレクトリの spot_summary_YYYY.csv を使う（取得しない）",
    )
    parser.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_PATH,
        help="更新対象の data.json（既定: リポジトリ直下）",
    )
    return parser.parse_args(argv)


def _years(args: argparse.Namespace) -> list[int]:
    if args.from_dir:
        years = sorted(
            int(p.stem.rsplit("_", 1)[1])
            for p in args.from_dir.glob("spot_summary_*.csv")
        )
        if not years:
            raise RuntimeError(f"{args.from_dir} に spot_summary_*.csv が無い")
        return years
    if args.all:
        return list(range(FIRST_FY, current_fy() + 1))
    fy_now = current_fy()
    return [fy_now - 1, fy_now]


def run(args: argparse.Namespace) -> int:
    merged = load_days(args.data)
    changed: list[str] = []

    for fy in _years(args):
        if args.from_dir:
            body = (args.from_dir / f"spot_summary_{fy}.csv").read_bytes()
        else:
            body = fetch_fy_csv(fy)
            time.sleep(SLEEP_BETWEEN_FETCH_SECONDS)
        fetched = aggregate_fy_csv(body, fy)
        changed.extend(merge_fy(merged, fetched, fy))
        print(f"FY{fy}: {len(fetched)} 日（{min(fetched)}..{max(fetched)}）")

    dates = validate_days(merged)
    print(f"merged: {len(dates)} 日 {dates[0]}..{dates[-1]}、変化した日 {len(changed)}")
    if changed:
        print(f"  変化範囲: {min(changed)}..{max(changed)}")
    else:
        print("変化なし。data.json は書き換えない。")
        return 0
    if args.dry_run:
        print("dry-run のため書き込まない。")
        return 0

    doc = write_document(merged, args.data)
    print(f"data.json 更新: {doc['first_date']}..{doc['last_date']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        return run(args)
    except Exception as exc:  # 失敗は必ず非0で返し、何も書かずに終える
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
