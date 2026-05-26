"""WeChat 関連の dataclass."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

MessageDirection = Literal["incoming", "outgoing", "system", "unknown"]
"""メッセージの方向。 system は通知メッセージ (「〜さんが入室しました」等)。"""


@dataclass(frozen=True, slots=True)
class Message:
    """WeChat 上の 1 メッセージ.

    UIA から取得できる情報は限定的で、 タイムスタンプは取得できない場合がある (None)。
    `raw_text` は UIA から取れた素のテキスト、 `body` はそれを正規化したもの。
    """

    chat_name: str
    sender: str | None
    body: str
    direction: MessageDirection
    timestamp: datetime | None
    raw_text: str
    # UIA 要素を一意に識別するためのキー (取得順序ベース)。 メッセージ重複排除に使う。
    element_key: str


@dataclass(frozen=True, slots=True)
class Contact:
    """WeChat の連絡先 / グループ (左ペインの 1 行に対応)."""

    display_name: str
    is_group: bool
    unread_count: int = 0
