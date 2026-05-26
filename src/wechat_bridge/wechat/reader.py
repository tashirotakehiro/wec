"""指定チャットのメッセージ読み取り."""

from __future__ import annotations

import time
from typing import Any

from loguru import logger

from wechat_bridge import constants
from wechat_bridge.wechat.client import WeChatClient
from wechat_bridge.wechat.errors import ChatNotFoundError, ElementNotFoundError
from wechat_bridge.wechat.models import Message, MessageDirection


def open_chat(client: WeChatClient, chat_name: str) -> None:
    """左ペインから指定チャットを開く.

    優先順位:
      1. `session_item_<chat_name>` の auto_id で直接見つけてクリック (高速・確実)
      2. 1 が失敗 (= 左ペインに表示されていない) なら検索ボックス経由でフォールバック

    どちらも失敗すれば `ChatNotFoundError`。
    """
    client.ensure_foreground()
    logger.info("チャットを開きます: {}", chat_name)

    cell = client.find_session_cell(chat_name)
    if cell is not None:
        logger.debug("session_item_{} を直接クリック", chat_name)
        cell.click_input()
        time.sleep(client.config.wechat.chat_settle_sec)
        return

    logger.debug("左ペインに見つからないため検索経由でフォールバック: {}", chat_name)
    _open_via_search(client, chat_name)


def _open_via_search(client: WeChatClient, chat_name: str) -> None:
    """検索ボックスにチャット名を入力し、 Enter で最上位候補を開く."""
    try:
        search = client.search_edit()
    except ElementNotFoundError as exc:
        raise ChatNotFoundError(f"検索ボックスが見つからず '{chat_name}' を開けません") from exc

    try:
        search.click_input()
        time.sleep(constants.INPUT_SETTLE_SEC)
        search.type_keys("^a", with_spaces=True)
        search.type_keys("{DELETE}")
        time.sleep(constants.INPUT_SETTLE_SEC)
        try:
            search.set_edit_text(chat_name)
        except Exception:
            search.type_keys(chat_name, with_spaces=True, with_tabs=True, with_newlines=False)
        time.sleep(client.config.wechat.chat_settle_sec)
        search.type_keys("{ENTER}")
    except Exception as exc:
        raise ChatNotFoundError(f"検索操作中に失敗しました (chat='{chat_name}')") from exc

    time.sleep(client.config.wechat.chat_settle_sec)
    if not client.has_chat_open():
        raise ChatNotFoundError(
            f"検索後もチャットが開けませんでした: '{chat_name}'。 候補が存在しないか、 "
            f"複数候補のうち想定外のものが選択された可能性があります。"
        )


def _classify_direction(item_rect: Any, list_rect: Any) -> MessageDirection:
    """ListItem の rect と List の rect から送受信方向を推定する.

    WeChat 4.x では bubble の位置情報が ListItem 配下の Group rect まで降りないと
    確定できないため、 Phase 1 では rect の左右比較ベースで簡易判定する。
    確度が低い場合は `unknown` を返す。
    """
    try:
        item_left = item_rect.left
        item_right = item_rect.right
        list_left = list_rect.left
        list_right = list_rect.right
        list_center = (list_left + list_right) / 2
        # WeChat 4.x の ListItem は List 幅いっぱい (両端まで) のため、
        # rect だけでは direction が分からない。 確定情報が無いので unknown を返す。
        # bubble 子要素の中心座標で判定するロジックは後続改善で入れる。
        # ヒント: item_left == list_left and item_right == list_right なら判定不能
        if item_left == list_left and item_right == list_right:
            return "unknown"
        if (item_left + item_right) / 2 > list_center:
            return "outgoing"
        return "incoming"
    except Exception:
        return "unknown"


def _extract_text_message(elem: Any) -> str:
    """ChatTextItemView の本文を取り出す.

    name 属性に本文がそのまま入っている (実機 dump で確認済み)。
    """
    return (elem.window_text() or "").strip()


def _extract_bubble_message(elem: Any) -> str:
    """ChatBubbleItemView (添付付き) の name を整形.

    name の形式例: 'File\\n<filename>\\n<from>' のように \\n 区切り。
    Phase 1 ではそのまま返す (本文 + 添付名の連結)。
    """
    return (elem.window_text() or "").strip()


def read_messages(
    client: WeChatClient,
    chat_name: str,
    limit: int = 20,
) -> list[Message]:
    """指定チャットの直近 N 件メッセージを取得する.

    返り値は時系列 (古い順) で最大 `limit` 件。
    タイムスタンプ区切り (ChatItemView) は本体メッセージではないため除外し、
    後続メッセージの推定タイムスタンプとして注入する。
    """
    if limit <= 0:
        return []
    limit = min(limit, constants.READ_LIMIT_MAX)

    open_chat(client, chat_name)
    if not client.has_chat_open():
        raise ChatNotFoundError(f"チャット '{chat_name}' が開けませんでした")

    panel = client.message_list_pane()
    list_rect = None
    try:
        list_rect = panel.rectangle()
    except Exception as exc:
        logger.debug("message_list の rect 取得失敗: {}", exc)

    children = panel.children()
    logger.debug("message_list children = {}", len(children))

    loc = client._loc()  # type: ignore[reportPrivateUsage]
    text_class = loc.message_item_text_class
    bubble_class = loc.message_item_bubble_class
    separator_class = loc.message_item_separator_class

    # 古い順に走査して timestamp anchor を引き継ぐ
    parsed: list[Message] = []
    pending_timestamp: str | None = None
    for idx, elem in enumerate(children):
        try:
            info = elem.element_info
        except Exception as exc:
            logger.warning("element_info 取得失敗 (idx={}): {}", idx, exc)
            continue
        cls = info.class_name

        if cls == separator_class:
            # タイムスタンプ区切り → 次のメッセージのアンカーとして保持
            pending_timestamp = (elem.window_text() or "").strip() or None
            continue

        if cls == text_class:
            body = _extract_text_message(elem)
        elif cls == bubble_class:
            body = _extract_bubble_message(elem)
        else:
            # 想定外の class はスキップ (将来追加されるカスタムビュー対応のため落とさない)
            logger.debug("未知の ListItem class をスキップ: {}", cls)
            continue

        if not body:
            continue

        direction: MessageDirection = "unknown"
        if list_rect is not None:
            try:
                direction = _classify_direction(elem.rectangle(), list_rect)
            except Exception:
                direction = "unknown"

        parsed.append(
            Message(
                chat_name=chat_name,
                sender=None,
                body=body,
                direction=direction,
                timestamp=None,
                raw_text=body,
                element_key=f"{chat_name}#{idx}:{pending_timestamp or ''}",
            )
        )

    return parsed[-limit:] if len(parsed) > limit else parsed
