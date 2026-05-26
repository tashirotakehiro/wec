"""WeChat 操作中に発生する例外."""

from __future__ import annotations


class WeChatBridgeError(Exception):
    """このモジュール全体の基底例外."""


class WeChatNotRunningError(WeChatBridgeError):
    """WeChat のメインウィンドウが見つからない."""


class ChatNotFoundError(WeChatBridgeError):
    """指定したチャット名が左ペインに見つからない."""


class ElementNotFoundError(WeChatBridgeError):
    """期待した UIA 要素 (入力欄など) が見つからない."""


class SendBlockedError(WeChatBridgeError):
    """安全チェック (whitelist / rate limit) に引っかかって送信を中止した."""
