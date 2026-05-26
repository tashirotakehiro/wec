"""WeChat 4.x (mmui ベース) の UIA selector 定義.

確認済みの事実:
  - メインウィンドウ class は `mmui::MainWindow`、 タイトルは "WeChat"
  - 子要素は Qt + 独自 mmui::* で構成され、 主要 view に `auto_id` が振られている
    - 例: `MainView`, `MainView.main_tabbar`, `main_window_main_splitter_view`,
          `main_window_sub_splitter_view`
  - サブタブ (連絡先/モーメンツ等) の name はクライアント言語に追従する
    - 中国語: 通讯录 / 收藏 / 朋友圈 / 视频号 / 搜一搜
    - 英語版に切り替え済み (国際版に日本語 UI はない)

selector の優先順位:
  1. auto_id (言語非依存・最も堅い)
  2. class + 構造的位置 (例: `MainView` 配下の N 番目の `XSplitterView`)
  3. name (label) のフォールバック — 言語切替時に死ぬので最終手段

実機 `scripts/inspect_tree.py --max-depth 14` の出力で各値を確定する。
ここのデフォルトは「英語 UI に変更済み」前提で書いてある。
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class WeChatLocators:
    """UIA で要素を特定するための auto_id / name 候補.

    各フィールドは「優先する候補のタプル」。 先頭から順に試して見つかったものを採用する。
    auto_id 系は言語非依存なので最も信頼できる。
    """

    # --- メインウィンドウ -------------------------------------------------
    main_window_classes: tuple[str, ...] = (
        "mmui::MainWindow",  # WeChat 4.x
        "WeChatMainWndForPC",  # WeChat 3.x (旧 Duilib 版、 念のため)
    )

    # --- 構造 (auto_id) -------------------------------------------------
    main_view_auto_ids: tuple[str, ...] = ("MainView",)
    main_splitter_auto_ids: tuple[str, ...] = (
        "MainView.main_window_main_splitter_view",
        "main_window_main_splitter_view",
    )
    sub_splitter_auto_ids: tuple[str, ...] = ("main_window_sub_splitter_view",)
    main_tabbar_auto_ids: tuple[str, ...] = ("MainView.main_tabbar",)

    # --- 左ペイン: 会話一覧 ------------------------------------------------
    # auto_id を入れたいが、 splitter 配下の場所は inspect_tree で確認後に確定する。
    chat_list_auto_ids: tuple[str, ...] = field(default_factory=tuple)
    chat_list_name_candidates: tuple[str, ...] = (
        # 英語
        "Chats",
        "Sessions",
        # 中国語 (フォールバック)
        "会话",
        # 旧国際版が出していた可能性のあるラベル
        "Conversations",
    )

    # --- 検索ボックス (左上) -----------------------------------------------
    search_edit_auto_ids: tuple[str, ...] = field(default_factory=tuple)
    search_edit_name_candidates: tuple[str, ...] = (
        "Search",
        "搜索",
    )

    # --- 中央ペイン: メッセージ List ---------------------------------------
    message_list_auto_ids: tuple[str, ...] = field(default_factory=tuple)
    message_list_name_candidates: tuple[str, ...] = (
        "Messages",
        "Message",
        "消息",
    )

    # --- 入力欄 ------------------------------------------------------------
    input_edit_auto_ids: tuple[str, ...] = field(default_factory=tuple)
    input_edit_name_candidates: tuple[str, ...] = (
        "Type a message",
        "Enter a message",
        "输入",
    )

    # --- 送信ボタン --------------------------------------------------------
    send_button_auto_ids: tuple[str, ...] = field(default_factory=tuple)
    send_button_name_candidates: tuple[str, ...] = (
        "Send(S)",
        "Send",
        "发送(S)",
        "发送",
    )


def merged(
    *,
    overrides_chat_list_pane_title: str = "",
    overrides_message_list_pane_title: str = "",
    overrides_input_edit_name: str = "",
    overrides_send_button_name: str = "",
    overrides_search_edit_name: str = "",
    overrides_chat_list_auto_id: str = "",
    overrides_message_list_auto_id: str = "",
    overrides_input_edit_auto_id: str = "",
    overrides_send_button_auto_id: str = "",
    overrides_search_edit_auto_id: str = "",
) -> WeChatLocators:
    """config からの override を適用した locator セットを返す.

    `_name` 系は label フォールバック候補の **先頭** に追加。
    `_auto_id` 系は auto_id 候補の **先頭** に追加 (言語非依存なので強く優先される)。
    どちらも空文字なら既定候補のまま。
    """
    base = WeChatLocators()

    def prepend(value: str, candidates: tuple[str, ...]) -> tuple[str, ...]:
        if not value:
            return candidates
        return (value, *(c for c in candidates if c != value))

    return WeChatLocators(
        main_window_classes=base.main_window_classes,
        main_view_auto_ids=base.main_view_auto_ids,
        main_splitter_auto_ids=base.main_splitter_auto_ids,
        sub_splitter_auto_ids=base.sub_splitter_auto_ids,
        main_tabbar_auto_ids=base.main_tabbar_auto_ids,
        chat_list_auto_ids=prepend(overrides_chat_list_auto_id, base.chat_list_auto_ids),
        chat_list_name_candidates=prepend(
            overrides_chat_list_pane_title, base.chat_list_name_candidates
        ),
        search_edit_auto_ids=prepend(overrides_search_edit_auto_id, base.search_edit_auto_ids),
        search_edit_name_candidates=prepend(
            overrides_search_edit_name, base.search_edit_name_candidates
        ),
        message_list_auto_ids=prepend(overrides_message_list_auto_id, base.message_list_auto_ids),
        message_list_name_candidates=prepend(
            overrides_message_list_pane_title, base.message_list_name_candidates
        ),
        input_edit_auto_ids=prepend(overrides_input_edit_auto_id, base.input_edit_auto_ids),
        input_edit_name_candidates=prepend(
            overrides_input_edit_name, base.input_edit_name_candidates
        ),
        send_button_auto_ids=prepend(overrides_send_button_auto_id, base.send_button_auto_ids),
        send_button_name_candidates=prepend(
            overrides_send_button_name, base.send_button_name_candidates
        ),
    )
