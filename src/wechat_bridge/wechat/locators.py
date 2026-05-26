"""WeChat 国際版の UIA selector 既定値.

実機 (Windows + WeChat 国際版 日本語 UI) で `scripts/inspect_tree.py` を実行し、
ここの値を確認/差し替えること。 バージョンで変わる前提。

ここに書いてあるのは「ありそうな名前」のフォールバック候補で、 真の値ではない。
`config.toml [locators]` で上書きできる。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WeChatLocators:
    """UIA で要素を特定するための名前/タイトル候補.

    各フィールドは「優先する候補のリスト」。 先頭から順に試して見つかったものを採用する。
    """

    # 左ペイン: 連絡先/会話の一覧
    chat_list_pane_titles: tuple[str, ...] = (
        "会話",
        "セッション",
        "Sessions",
        "Chats",
        "会话",
    )
    # 検索ボックス (左上)
    search_edit_names: tuple[str, ...] = (
        "検索",
        "Search",
        "搜索",
    )
    # 中央ペイン: メッセージリスト
    message_list_pane_titles: tuple[str, ...] = (
        "メッセージ",
        "Messages",
        "消息",
    )
    # 入力欄 (中央下)
    input_edit_names: tuple[str, ...] = (
        "メッセージを入力",
        "テキストを入力",
        "Type a message",
        "输入",
    )
    # 送信ボタン (Enter で送信できるので普段はそちらを使う)
    send_button_names: tuple[str, ...] = (
        "送信(S)",
        "送信",
        "Send",
        "发送(S)",
        "发送",
    )
    # メインウィンドウクラス名 (WeChat のメインフレームは "WeChatMainWndForPC" 系の独自クラス)
    main_window_classes: tuple[str, ...] = (
        "WeChatMainWndForPC",
        "WeChatMainWnd",
    )


def merged(
    *,
    overrides_chat_list_pane_title: str = "",
    overrides_message_list_pane_title: str = "",
    overrides_input_edit_name: str = "",
    overrides_send_button_name: str = "",
    overrides_search_edit_name: str = "",
) -> WeChatLocators:
    """config からの override を適用した locator セットを返す.

    override が空文字なら既定の候補リストをそのまま使う。
    値が指定されていればそれを **最優先** にする (既定候補は後ろに残してフォールバック)。
    """
    base = WeChatLocators()

    def prepend(value: str, candidates: tuple[str, ...]) -> tuple[str, ...]:
        if not value:
            return candidates
        return (value, *(c for c in candidates if c != value))

    return WeChatLocators(
        chat_list_pane_titles=prepend(overrides_chat_list_pane_title, base.chat_list_pane_titles),
        search_edit_names=prepend(overrides_search_edit_name, base.search_edit_names),
        message_list_pane_titles=prepend(
            overrides_message_list_pane_title, base.message_list_pane_titles
        ),
        input_edit_names=prepend(overrides_input_edit_name, base.input_edit_names),
        send_button_names=prepend(overrides_send_button_name, base.send_button_names),
        main_window_classes=base.main_window_classes,
    )
