"""指定チャットへのメッセージ送信."""

from __future__ import annotations

import collections
import threading
import time

from loguru import logger

from wechat_bridge import constants
from wechat_bridge.config import SafetyConfig
from wechat_bridge.logging_setup import mask_body
from wechat_bridge.wechat.client import WeChatClient
from wechat_bridge.wechat.errors import SendBlockedError
from wechat_bridge.wechat.reader import open_chat


class _RateLimiter:
    """1 分あたりの送信回数を制限する単純な sliding window."""

    def __init__(self, per_minute: int) -> None:
        self._per_minute = max(1, per_minute)
        self._lock = threading.Lock()
        self._events: collections.deque[float] = collections.deque()

    def acquire(self) -> None:
        with self._lock:
            now = time.monotonic()
            cutoff = now - 60.0
            while self._events and self._events[0] < cutoff:
                self._events.popleft()
            if len(self._events) >= self._per_minute:
                wait_for = 60.0 - (now - self._events[0])
                raise SendBlockedError(
                    f"送信レート制限に達しました ({self._per_minute}/min)。 "
                    f"約 {wait_for:.1f} 秒待ってから再試行してください。"
                )
            self._events.append(now)


_RATE_LIMITERS: dict[int, _RateLimiter] = {}


def _get_limiter(safety: SafetyConfig) -> _RateLimiter:
    limiter = _RATE_LIMITERS.get(safety.send_per_minute)
    if limiter is None:
        limiter = _RateLimiter(safety.send_per_minute)
        _RATE_LIMITERS[safety.send_per_minute] = limiter
    return limiter


def _check_whitelist(chat_name: str, safety: SafetyConfig) -> None:
    if not safety.enforce_send_whitelist:
        logger.warning(
            "enforce_send_whitelist=false のまま送信を実行します。 本番では必ず true にしてください。"
        )
        return
    if chat_name not in safety.send_whitelist:
        raise SendBlockedError(
            f"送信先 '{chat_name}' は safety.send_whitelist に含まれていません。 "
            f"config.toml の [safety] send_whitelist に追加するか、 "
            f"明示的に enforce_send_whitelist=false を設定してください "
            f"(後者は絶対に本番でやらないこと)。"
        )


def send_text(
    client: WeChatClient,
    chat_name: str,
    text: str,
) -> None:
    """指定チャットにテキストを送る.

    多重安全装置:
      - `safety.send_whitelist` に含まれない宛先は拒否
      - `safety.send_per_minute` を超える頻度は拒否
      - 開いたチャットのタイトルが `chat_name` と一致しない場合は中止

    動作:
      1. チャットを開く (session_item_<name> 直クリック → 検索フォールバック)
      2. 開いたチャットのタイトルを取得して、 指定と一致するか確認
      3. 入力欄にテキストを入力 (改行は Shift+Enter、 Enter は送信になるため使わない)
      4. 送信ボタン (XOutlineButton name='Send') をクリックして送信
    """
    safety = client.config.safety
    _check_whitelist(chat_name, safety)
    _get_limiter(safety).acquire()

    masked = mask_body(text, mask=client.config.logging.mask_message_body)
    logger.info("送信: chat={}, body={}", chat_name, masked)

    open_chat(client, chat_name)

    # 宛先の最終確認: 開いたチャットのタイトルが指示と一致するか
    opened = client.chat_title_text()
    if opened is not None and chat_name not in opened:
        raise SendBlockedError(
            f"開いたチャット '{opened}' と指示 '{chat_name}' が一致しません。 送信を中止しました。"
        )

    edit = client.input_edit()
    edit.click_input()
    time.sleep(constants.INPUT_SETTLE_SEC)

    # 既存入力をクリア
    edit.type_keys("^a", with_spaces=True)
    edit.type_keys("{DELETE}")
    time.sleep(constants.INPUT_SETTLE_SEC)

    lines = text.split("\n")
    try:
        for i, line in enumerate(lines):
            if line:
                # set_edit_text を優先、 失敗時は 1 文字ずつタイプ
                try:
                    if i == 0:
                        edit.set_edit_text(line)
                    else:
                        _type_literal(edit, line)
                except Exception:
                    _type_literal(edit, line)
            if i < len(lines) - 1:
                # Shift+Enter で改行 (Enter は送信になってしまうため使えない)
                edit.type_keys("+{ENTER}")
                time.sleep(constants.INPUT_SETTLE_SEC)
    except Exception as exc:
        logger.error("入力欄へのテキスト投入に失敗: {}", exc)
        raise

    time.sleep(constants.INPUT_SETTLE_SEC)

    # 送信ボタンクリック (確認済み: class='mmui::XOutlineButton', name='Send', InputView 配下)
    button = client.send_button()
    button.click_input()
    logger.info("送信完了: chat={}", chat_name)


def _type_literal(edit, text: str) -> None:
    """`type_keys` の特殊文字解釈を無効化して 1 行を入力する."""
    # pywinauto の type_keys は {} ^ + 等を特殊扱いする。 `with_spaces` だけでは足りないので、
    # 1 文字ずつ送るのが最も安全 (遅いが Phase 1 では妥協)。
    for ch in text:
        if ch in "+^%~(){}[]":
            edit.type_keys("{" + ch + "}")
        else:
            edit.type_keys(ch, with_spaces=True)
        time.sleep(0.005)
