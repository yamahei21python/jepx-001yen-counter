"""fetch_fy_csv のテスト（ネットワークには出ない）。"""

from __future__ import annotations

import io
import urllib.error
import unittest
from unittest import mock

from jepx import fetch


class FakeResponse(io.BytesIO):
    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


class FetchTest(unittest.TestCase):
    def test_returns_body_and_sends_referer(self) -> None:
        body = b"x" * fetch.MIN_BYTES
        with mock.patch.object(
            fetch.urllib.request, "urlopen", return_value=FakeResponse(body)
        ) as urlopen:
            got = fetch.fetch_fy_csv(2025, sleep=lambda _: None)
        self.assertEqual(got, body)
        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_header("Referer"), fetch.REFERER)
        self.assertIn(b"spot_summary_2025.csv", request.data)
        self.assertEqual(urlopen.call_args.kwargs["timeout"], fetch.TIMEOUT_SECONDS)

    def test_zero_bytes_response_raises_and_retries(self) -> None:
        sleeps: list[float] = []
        with mock.patch.object(
            fetch.urllib.request, "urlopen", side_effect=lambda *a, **k: FakeResponse(b"")
        ) as urlopen:
            with self.assertRaises(fetch.FetchError) as ctx:
                fetch.fetch_fy_csv(2025, attempts=3, sleep=sleeps.append)
        self.assertEqual(urlopen.call_count, 3)
        self.assertEqual(sleeps, [1.0, 2.0])  # 指数バックオフ
        self.assertIn("3回試行", str(ctx.exception))

    def test_retry_then_success(self) -> None:
        body = b"y" * fetch.MIN_BYTES
        responses = [FakeResponse(b""), FakeResponse(body)]
        sleeps: list[float] = []
        with mock.patch.object(
            fetch.urllib.request, "urlopen", side_effect=responses
        ) as urlopen:
            got = fetch.fetch_fy_csv(2025, attempts=3, sleep=sleeps.append)
        self.assertEqual(got, body)
        self.assertEqual(urlopen.call_count, 2)
        self.assertEqual(sleeps, [1.0])

    def test_attempts_must_be_positive(self) -> None:
        with self.assertRaises(ValueError):
            fetch.fetch_fy_csv(2025, attempts=0, sleep=lambda _: None)

    def test_network_error_is_wrapped(self) -> None:
        err = urllib.error.URLError("boom")
        with mock.patch.object(fetch.urllib.request, "urlopen", side_effect=err):
            with self.assertRaises(fetch.FetchError) as ctx:
                fetch.fetch_fy_csv(2025, attempts=2, sleep=lambda _: None)
        self.assertIn("FY2025", str(ctx.exception))
        self.assertIn("boom", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
