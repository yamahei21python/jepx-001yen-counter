#!/usr/bin/env python3
"""JEPXスポット年度別CSVを取得し、data.json（日次0.01円コマ数）を更新する。

設計方針（毎日自動実行しても壊れないこと）:
- 既存 data.json にマージする。取得できなかった年度の既存データは消さない。
- 既定では当年度と前年度を取得する（年度替わりと遡及修正の取り込みのため）。
- 取得・検証に失敗したら何も書かずに異常終了する（サイトは前回データを表示し続ける）。
- 日次データに変化がなければファイルに触らない（無駄なコミットを作らない）。

使い方:
  python3 update_data.py            # 当年度+前年度を取得してマージ
  python3 update_data.py --all      # 全年度（2005年度〜）を取得してマージ
  python3 update_data.py --dry-run  # 取得と検証だけ（書き込まない）
  python3 update_data.py --from-dir DIR  # DIR/spot_summary_YYYY.csv から読む（オフライン検証用）

手動で更新を走らせたいときは、このファイルへのpushでもGitHub Actionsが起動する
（workflow_dispatchでも可）。
"""
import argparse
import csv
import io
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA_JSON = HERE / "data.json"
AREAS = ["システム", "北海道", "東北", "東京", "中部", "北陸", "関西", "中国", "四国", "九州"]
COLS = ["システムプライス(円/kWh)"] + [f"エリアプライス{a}(円/kWh)" for a in AREAS[1:]]
FIRST_FY = 2005
JST = timezone(timedelta(hours=9))


def current_fy(today=None):
    t = today or datetime.now(JST).date()
    return t.year if t.month >= 4 else t.year - 1


def fetch_csv(fy):
    """JEPX公式から年度別CSVを取得する。Refererが無いとHTTP 200で0バイトが返る。"""
    data = urllib.parse.urlencode(
        {"dir": "spot_summary", "file": f"spot_summary_{fy}.csv"}).encode()
    req = urllib.request.Request(
        "https://www.jepx.jp/_download.php", data=data,
        headers={"User-Agent": "Mozilla/5.0",
                 "Referer": "https://www.jepx.jp/electricpower/market-data/spot/"})
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read()
    if len(body) < 10000:
        raise RuntimeError(f"FY{fy}: 取得サイズ異常 {len(body)} bytes")
    print(f"fetch FY{fy}: {len(body)} bytes")
    return body


def aggregate_csv(body, fy):
    """CSV1年度分を {受渡日: [0.01コマ数×10系列, 有効コマ数×10系列]} に集計する。

    エリアプライスが空欄のコマ（2011年東京、2018年北海道など）は
    その系列の分母から除外する。空欄を0円として数えない。
    """
    text = body.decode("cp932")
    days = {}
    seen = set()
    for row in csv.DictReader(io.StringIO(text)):
        if row.get("受渡日") is None or any(row.get(c) is None for c in COLS):
            raise RuntimeError(f"FY{fy}: 列が欠けた行がある（切り捨て・形式変更の疑い）")
        d = row["受渡日"].replace("/", "-")
        key = (d, row["時刻コード"])
        if key in seen:
            raise RuntimeError(f"FY{fy}: 重複行 {key}")
        seen.add(key)
        rec = days.setdefault(d, [0] * (2 * len(AREAS)))
        for i, col in enumerate(COLS):
            v = row[col].strip()
            if v == "":
                continue
            rec[len(AREAS) + i] += 1
            if float(v) == 0.01:
                rec[i] += 1
    if not days:
        raise RuntimeError(f"FY{fy}: 行が無い")
    # 年度範囲（4/1〜翌3/31）の外の日付が混ざっていたら形式変更を疑って止まる
    lo, hi = f"{fy}-04-01", f"{fy + 1}-03-31"
    outside = [d for d in days if not (lo <= d <= hi)]
    if outside:
        raise RuntimeError(f"FY{fy}: 年度範囲外の日付 {outside[:3]}")
    return days


def validate(days):
    """日次データ全体の整合性。問題があれば例外（書き込み前に止まる）。"""
    dates = sorted(days)
    d0, d1 = date.fromisoformat(dates[0]), date.fromisoformat(dates[-1])
    if (d1 - d0).days + 1 != len(dates):
        raise RuntimeError(f"欠測日がある: {dates[0]}..{dates[-1]} で {len(dates)} 日")
    for d in dates:
        rec = days[d]
        if len(rec) != 2 * len(AREAS):
            raise RuntimeError(f"{d}: 列数異常 {len(rec)}")
        for i in range(len(AREAS)):
            if not (0 <= rec[i] <= rec[len(AREAS) + i] <= 48):
                raise RuntimeError(f"{d} {AREAS[i]}: コマ数異常 {rec[i]}/{rec[len(AREAS) + i]}")
    return dates


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="全年度を再取得する")
    ap.add_argument("--dry-run", action="store_true", help="書き込まずに検証だけする")
    ap.add_argument("--from-dir", type=Path, default=None,
                    help="このディレクトリの spot_summary_YYYY.csv を使う（取得しない）")
    a = ap.parse_args()

    existing = json.loads(DATA_JSON.read_text(encoding="utf-8"))
    if existing["areas"] != AREAS:
        raise RuntimeError("既存 data.json のエリア定義が想定と違う")
    merged = {row[0]: row[1:] for row in existing["days"]}
    validate(merged)

    fy_now = current_fy()
    if a.from_dir:
        fys = sorted(int(p.stem.rsplit("_", 1)[1])
                     for p in a.from_dir.glob("spot_summary_*.csv"))
        if not fys:
            raise RuntimeError(f"{a.from_dir} に spot_summary_*.csv が無い")
    elif a.all:
        fys = list(range(FIRST_FY, fy_now + 1))
    else:
        fys = [fy_now - 1, fy_now]

    changed = []
    for fy in fys:
        if a.from_dir:
            body = (a.from_dir / f"spot_summary_{fy}.csv").read_bytes()
        else:
            body = fetch_csv(fy)
            time.sleep(0.5)
        fetched = aggregate_csv(body, fy)
        # 取得分が既存より日数が少ない＝切り捨て・形式変更を疑って止まる（縮小防止）
        lo, hi = f"{fy}-04-01", f"{fy + 1}-03-31"
        existing_in_fy = [d for d in merged if lo <= d <= hi]
        if len(fetched) < len(existing_in_fy):
            raise RuntimeError(
                f"FY{fy}: 取得 {len(fetched)} 日 < 既存 {len(existing_in_fy)} 日。縮小を防ぐため中止")
        for d, rec in fetched.items():
            if merged.get(d) != rec:
                changed.append(d)
            merged[d] = rec
        print(f"FY{fy}: {len(fetched)} 日（{min(fetched)}..{max(fetched)}）")

    dates = validate(merged)
    print(f"merged: {len(dates)} 日 {dates[0]}..{dates[-1]}、変化した日 {len(changed)}")
    if changed:
        print(f"  変化範囲: {min(changed)}..{max(changed)}")
    if not changed:
        print("変化なし。data.json は書き換えない。")
        return
    if a.dry_run:
        print("dry-run のため書き込まない。")
        return

    out = {
        "source": "JEPX（日本卸電力取引所）スポット市場取引結果 spot_summary 年度別CSV",
        "generated_at": datetime.now(JST).isoformat(timespec="seconds"),
        "first_date": dates[0],
        "last_date": dates[-1],
        "areas": AREAS,
        "missing_dates": [],
        # [date, 0.01コマ数×10系列, 有効コマ数×10系列]
        "days": [[d] + merged[d] for d in dates],
    }
    tmp = DATA_JSON.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")),
                   encoding="utf-8")
    tmp.replace(DATA_JSON)
    print(f"data.json 更新: {dates[0]}..{dates[-1]}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
