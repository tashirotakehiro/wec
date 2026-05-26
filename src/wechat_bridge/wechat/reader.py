"""指定チャットのメッセージ読み取り."""

from __future__ import annotations

import time
from typing import Any

from loguru import logger

from wechat_bridge import constants
from wechat_bridge.wechat.client import WeChatClient
from wechat_bridge.wechat.errors import ChatNotFoundError
from wechat_bridge.wechat.models import Message, MessageDirection


def open_chat(client: WeChatClient, chat_name: str) -> None:
    """左ペインから指定チャットを開く.

    1. 検索ボックスに `chat_name` を入力
    2. 候補が出るのを待ち、 Enter で開く

    検索が見つからない場合は `ChatNotFoundError`.
    """
    client.ensure_foreground()
    logger.info("チャットを開きます: {}", chat_name)
    try:
        search = client.search_edit()
    except Exception as exc:
        raise ChatNotFoundError(f"検索ボックスが見つからず '{chat_name}' を開けません") from exc

    # クリア → 入力 → Enter
    try:
        search.click_input()
        time.sleep(constants.INPUT_SETTLE_SEC)
        # 既存テキストをクリア
        search.type_keys("^a", with_spaces=True)
        search.type_keys("{DELETE}")
        time.sleep(constants.INPUT_SETTLE_SEC)
        # `with_spaces=True` でスペースもそのまま送る。
        # set_edit_text の方が日本語/中国語入力で安定する場合がある。
        try:
            search.set_edit_text(chat_name)
        except Exception:
            search.type_keys(chat_name, with_spaces=True, with_tabs=True, with_newlines=False)
        time.sleep(client.config.wechat.chat_settle_sec)
        search.type_keys("{ENTER}")
    except Exception as exc:
        raise ChatNotFoundError(f"検索操作中に失敗しました (chat='{chat_name}')") from exc

    # チャット切り替え後、 中央ペインが描画されるのを待つ
    time.sleep(client.config.wechat.chat_settle_sec)


def _classify_direction(_raw_text: str, _element: Any) -> MessageDirection:
    """UIA 情報からメッセージ方向を推定する.

    WeChat の中央ペインでは、 自分のメッセージは右寄せ、 相手は左寄せ。
    UIA の bounding rect 中央座標と親 List 中央の比較で判定する想定。
    実機での検証が必要なため、 まずは "unknown" を返すスタブ。
    """
    # TODO(phase1): 実機で element.rectangle() の x 座標と親 List の x 中心位置を比較して判定する
    return "unknown"


def read_messages(
    client: WeChatClient,
    chat_name: str,
    limit: int = 20,
) -> list[Message]:
    """指定チャットの直近 N 件メッセージを取得する.

    返り値は時系列 (古い順) で最大 `limit` 件。
    """
    if limit <= 0:
        return []
    limit = min(limit, constants.READ_LIMIT_MAX)

    open_chat(client, chat_name)
    panel = client.message_list_pane()

    # message panel の直下の子 (= 1 メッセージごとの ListItem) を列挙する。
    # WeChat は遅延ロードするため、 limit より多く取れない場合がある。
    children = panel.children()
    logger.debug("メッセージ要素数: {}", len(children))

    # 末尾 (= 新しい) から limit 件取り、 古い順に並べ替えて返す
    target = children[-limit:] if len(children) > limit else children

    messages: list[Message] = []
    for idx, elem in enumerate(target):
        raw = ""
        try:
            raw = elem.window_text() or ""
        except Exception as exc:
            logger.warning("メッセージ要素のテキスト取得に失敗 (idx={}): {}", idx, exc)
            continue
        if not raw.strip():
            continue
        direction = _classify_direction(raw, elem)
        # TODO(phase1): 送信者名 / タイムスタンプの抽出
        #   - WeChat の各メッセージ要素は ListItem 配下に
        #     [送信者名 TextBlock, 本文 TextBlock, ...] という構造を取ることが多い。
        #     inspect_tree.py の出力を見て descendants() でラベルを取り分ける。
        messages.append(
            Message(
                chat_name=chat_name,
                sender=None,
                body=raw,
                direction=direction,
                timestamp=None,
                raw_text=raw,
                element_key=f"{chat_name}#{idx}",
            )
        )
    return messages
