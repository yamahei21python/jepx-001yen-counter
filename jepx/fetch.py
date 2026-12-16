"""JEPX公式サイトから年度別CSVを取得する。

注意: Referer が無いと HTTP 200 で 0 バイトが返る。取得サイズが小さすぎる
場合は異常として扱い、呼び出し側（CLI）が書き込みを中止できるようにする。
"""

from __future__ import annotations

import urllib.parse
import urllib.request

DOWNLOAD_URL = "https://www.jepx.jp/_download.php"
REFERER = "https://www.jepx.jp/electricpower/market-data/spot/"
USER_AGENT = "Mozilla/5.0 (compatible; jepx-001yen-counter/1.0; +https://github.com/yamahei21python/jepx-001yen-counter)"
MIN_BYTES = 10_000  # 1年度分は約2MB。これ未満は取得失敗とみなす
TIMEOUT_SECONDS = 60


class FetchError(RuntimeError):
    """CSV取得に失敗した。"""


def fetch_fy_csv(fy: int) -> bytes:
    """年度 fy の spot_summary CSV を取得して bytes で返す。"""
    payload = urllib.parse.urlencode(
        {"dir": "spot_summary", "file": f"spot_summary_{fy}.csv"}
    ).encode()
    request = urllib.request.Request(
        DOWNLOAD_URL,
        data=payload,
        headers={"User-Agent": USER_AGENT, "Referer": REFERER},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            body = response.read()
    except OSError as exc:  # URLError / timeout を含む
        raise FetchError(f"FY{fy}: 取得に失敗 {exc}") from exc
    if len(body) < MIN_BYTES:
        raise FetchError(f"FY{fy}: 取得サイズ異常 {len(body)} bytes")
    return body
