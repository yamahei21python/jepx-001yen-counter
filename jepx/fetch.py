"""JEPX公式サイトから年度別CSVを取得する。

注意: Referer が無いと HTTP 200 で 0 バイトが返る。取得サイズが小さすぎる
場合は異常として扱い、呼び出し側（CLI）が書き込みを中止できるようにする。
一時的な失敗（タイムアウト・0バイト応答）は指数バックオフで数回試す。
"""

from __future__ import annotations

import time
import urllib.parse
import urllib.request
from typing import Callable

DOWNLOAD_URL = "https://www.jepx.jp/_download.php"
REFERER = "https://www.jepx.jp/electricpower/market-data/spot/"
USER_AGENT = (
    "Mozilla/5.0 (compatible; jepx-001yen-counter/1.0; "
    "+https://github.com/yamahei21python/jepx-001yen-counter)"
)
MIN_BYTES = 10_000  # 1年度分は約2MB。これ未満は取得失敗とみなす
TIMEOUT_SECONDS = 60
MAX_ATTEMPTS = 3
BACKOFF_SECONDS = 1.0  # 2回目 1秒、3回目 2秒待つ


class FetchError(RuntimeError):
    """CSV取得に失敗した。"""


def fetch_fy_csv(
    fy: int,
    *,
    attempts: int = MAX_ATTEMPTS,
    backoff_seconds: float = BACKOFF_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
) -> bytes:
    """年度 fy の spot_summary CSV を取得して bytes で返す。

    失敗したら backoff_seconds × 2^(n-1) 秒待って再試行する。
    attempts 回すべて失敗したら FetchError を投げる。
    """
    if attempts < 1:
        raise ValueError(f"attempts は1以上が必要: {attempts}")
    last_error: FetchError | None = None
    for attempt in range(1, attempts + 1):
        try:
            return _fetch_once(fy)
        except FetchError as exc:
            last_error = exc
            if attempt < attempts:
                sleep(backoff_seconds * (2 ** (attempt - 1)))
    raise FetchError(f"{last_error}（{attempts}回試行して失敗）")


def _fetch_once(fy: int) -> bytes:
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
