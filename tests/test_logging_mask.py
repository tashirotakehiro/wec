"""ログマスクの単体テスト."""

from __future__ import annotations

from wechat_bridge import constants
from wechat_bridge.logging_setup import mask_body


def test_mask_true_hides_body() -> None:
    s = "顧客への連絡内容を含む本文"
    out = mask_body(s, mask=True)
    assert constants.MASK_MARKER in out
    assert s not in out
    assert f"len={len(s)}" in out


def test_mask_false_passes_through() -> None:
    s = "dev のときだけ生本文を見たい"
    assert mask_body(s, mask=False) == s
