"""sender の安全装置 (whitelist / rate limit) 単体テスト.

実 UIA は触らない (Linux でも走る)。
"""

from __future__ import annotations

import time

import pytest

from wechat_bridge.config import SafetyConfig
from wechat_bridge.wechat.errors import SendBlockedError
from wechat_bridge.wechat.sender import _check_whitelist, _RateLimiter


def test_whitelist_blocks_unknown_chat() -> None:
    safety = SafetyConfig(send_whitelist=["allowed"], enforce_send_whitelist=True)
    with pytest.raises(SendBlockedError):
        _check_whitelist("not-allowed", safety)


def test_whitelist_allows_listed_chat() -> None:
    safety = SafetyConfig(send_whitelist=["allowed"], enforce_send_whitelist=True)
    _check_whitelist("allowed", safety)  # 例外が出なければ OK


def test_whitelist_can_be_disabled() -> None:
    safety = SafetyConfig(send_whitelist=[], enforce_send_whitelist=False)
    _check_whitelist("anyone", safety)  # 例外が出なければ OK


def test_rate_limiter_allows_up_to_limit() -> None:
    limiter = _RateLimiter(per_minute=3)
    for _ in range(3):
        limiter.acquire()


def test_rate_limiter_blocks_over_limit() -> None:
    limiter = _RateLimiter(per_minute=2)
    limiter.acquire()
    limiter.acquire()
    with pytest.raises(SendBlockedError):
        limiter.acquire()


def test_rate_limiter_recovers_after_window(monkeypatch: pytest.MonkeyPatch) -> None:
    base = time.monotonic()
    fake_now = {"t": base}

    def fake_monotonic() -> float:
        return fake_now["t"]

    # _RateLimiter は time.monotonic を直接参照しているので monkeypatch する
    monkeypatch.setattr(time, "monotonic", fake_monotonic)

    limiter = _RateLimiter(per_minute=1)
    limiter.acquire()
    with pytest.raises(SendBlockedError):
        limiter.acquire()
    # 61 秒進めると窓から外れる
    fake_now["t"] = base + 61
    limiter.acquire()
