"""WeChat 4.x (mmui ベース) の UIA selector 定義.

実機 `scripts/inspect_tree.py --max-depth 14` (英語 UI) で確認済みの構造:

    mmui::MainWindow                                  title="WeChat"
    └── MainView (auto_id="MainView")
        ├── MainView.main_tabbar (左サイドバー)
        └── MainView.main_window_main_splitter_view
            └── main_window_sub_splitter_view
                ├── mmui::ChatMasterView              (会話一覧側 / 左)
                │   ├── mmui::XSearchField
                │   │   └── Edit name="Search"        (検索ボックス)
                │   └── mmui::ChatSessionList         (会話一覧本体)
                └── mmui::ChatDetailView              (チャット詳細側 / 右)
                    └── mmui::ChatPage                (開いている会話 - 未選択時は空)

メッセージ List / 入力欄 / 送信ボタンは `ChatPage` 配下にあるが、 チャットを開いた
状態で再 dump しないと露出しないため、 現時点では値が確定していない。
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class ElementSelector:
    """1 つの UIA 要素を見つけるための優先順位付き候補.

    `auto_id` → `class_name` → `name` の順で試す (上ほど言語非依存で堅い)。
    `control_type` は同時に絞り込みに使う (None なら指定なし)。
    """

    auto_ids: tuple[str, ...] = ()
    class_names: tuple[str, ...] = ()
    names: tuple[str, ...] = ()
    control_type: str | None = None

    def with_overrides(
        self,
        *,
        auto_id: str = "",
        class_name: str = "",
        name: str = "",
    ) -> ElementSelector:
        """空でない override 値を先頭に挿入した新しい selector を返す."""

        def prepend(value: str, candidates: tuple[str, ...]) -> tuple[str, ...]:
            if not value:
                return candidates
            return (value, *(c for c in candidates if c != value))

        return ElementSelector(
            auto_ids=prepend(auto_id, self.auto_ids),
            class_names=prepend(class_name, self.class_names),
            names=prepend(name, self.names),
            control_type=self.control_type,
        )


@dataclass(frozen=True, slots=True)
class WeChatLocators:
    """WeChat の主要 UIA 要素の selector セット.

    既定値は WeChat 4.x (国際版・英語 UI) で実機確認済み。
    `merged()` で config からの override を適用できる。
    """

    main_window_classes: tuple[str, ...] = (
        "mmui::MainWindow",  # WeChat 4.x
        "WeChatMainWndForPC",  # WeChat 3.x (旧 Duilib 版)
    )

    main_view: ElementSelector = field(
        default_factory=lambda: ElementSelector(auto_ids=("MainView",))
    )
    main_tabbar: ElementSelector = field(
        default_factory=lambda: ElementSelector(
            auto_ids=("MainView.main_tabbar",),
            class_names=("mmui::MainTabBar",),
            names=("Navigation",),
            control_type="ToolBar",
        )
    )
    sub_splitter: ElementSelector = field(
        default_factory=lambda: ElementSelector(
            auto_ids=("main_window_sub_splitter_view",),
            class_names=("mmui::XSplitterView",),
        )
    )

    # --- 左ペイン (会話一覧側) -------------------------------------------
    chat_master_view: ElementSelector = field(
        default_factory=lambda: ElementSelector(
            class_names=("mmui::ChatMasterView",),
            control_type="Group",
        )
    )
    chat_session_list: ElementSelector = field(
        default_factory=lambda: ElementSelector(
            class_names=("mmui::ChatSessionList",),
            # UIA 上は Group control_type で報告される (List ではない)
            control_type="Group",
        )
    )
    search_edit: ElementSelector = field(
        default_factory=lambda: ElementSelector(
            class_names=("mmui::XValidatorTextEdit",),
            names=("Search", "搜索"),
            control_type="Edit",
        )
    )

    # --- 右ペイン (チャット詳細側) ---------------------------------------
    chat_detail_view: ElementSelector = field(
        default_factory=lambda: ElementSelector(class_names=("mmui::ChatDetailView",))
    )
    # ChatMessagePage = チャット選択時 / ChatPage = チャット未選択時 (プレースホルダ)
    chat_message_page: ElementSelector = field(
        default_factory=lambda: ElementSelector(
            auto_ids=("chat_message_page",),
            class_names=("mmui::ChatMessagePage",),
        )
    )
    chat_placeholder_page: ElementSelector = field(
        default_factory=lambda: ElementSelector(class_names=("mmui::ChatPage",))
    )
    chat_title_bar: ElementSelector = field(
        default_factory=lambda: ElementSelector(
            class_names=(
                "mmui::ChatTitleBarMasterView",
                "mmui::ChatTitleBarChatRoomView",
            )
        )
    )

    # --- ChatMessagePage 配下 (実機 dump 済み) ---------------------------
    message_view: ElementSelector = field(
        default_factory=lambda: ElementSelector(class_names=("mmui::MessageView",))
    )
    input_view: ElementSelector = field(
        default_factory=lambda: ElementSelector(class_names=("mmui::InputView",))
    )
    message_list: ElementSelector = field(
        default_factory=lambda: ElementSelector(
            auto_ids=("chat_message_list",),
            class_names=("mmui::RecyclerListView",),
            names=("Messages",),
            control_type="List",
        )
    )
    unread_bar: ElementSelector = field(
        default_factory=lambda: ElementSelector(
            class_names=("mmui::UnreadBarView",),
            control_type="Button",
        )
    )

    # --- 会話一覧 (実 List) -----------------------------------------------
    # ChatSessionList (Group) 配下の実 List。 各セルは auto_id=session_item_<name> で
    # ダイレクトに掴めるため、 検索より優先する。
    session_table: ElementSelector = field(
        default_factory=lambda: ElementSelector(
            auto_ids=("session_list",),
            class_names=("mmui::XTableView",),
            names=("Chats",),
            control_type="List",
        )
    )
    session_cell_class_name: str = "mmui::ChatSessionCell"
    session_cell_auto_id_prefix: str = "session_item_"

    # --- メッセージ ListItem 種別 ----------------------------------------
    # ChatTextItemView: テキスト / ChatBubbleItemView: 添付 (File, 画像, etc) /
    # ChatItemView: タイムスタンプ区切り (本体メッセージではない)
    message_item_text_class: str = "mmui::ChatTextItemView"
    message_item_bubble_class: str = "mmui::ChatBubbleItemView"
    message_item_separator_class: str = "mmui::ChatItemView"

    # --- InputView 配下 (depth=18 dump で確定) ---------------------------
    input_edit: ElementSelector = field(
        default_factory=lambda: ElementSelector(
            auto_ids=("chat_input_field",),
            class_names=("mmui::ChatInputField",),
            # name はチャット名 + プレースホルダの連結なので使わない
            control_type="Edit",
        )
    )
    # 送信ボタン: class XOutlineButton は汎用なので、 必ず name='Send' との AND で絞る。
    send_button: ElementSelector = field(
        default_factory=lambda: ElementSelector(
            class_names=("mmui::XOutlineButton",),
            names=("Send", "发送", "送信"),
            control_type="Button",
        )
    )
    # 送信ボタン親 (ツールバー)。 InputView 内で絞り込みに使う。
    input_toolbar: ElementSelector = field(
        default_factory=lambda: ElementSelector(
            auto_ids=("tool_bar_accessible",),
            control_type="ToolBar",
        )
    )


def merged(
    *,
    # name (label) override
    overrides_chat_list_pane_title: str = "",
    overrides_message_list_pane_title: str = "",
    overrides_input_edit_name: str = "",
    overrides_send_button_name: str = "",
    overrides_search_edit_name: str = "",
    # auto_id override
    overrides_chat_list_auto_id: str = "",
    overrides_message_list_auto_id: str = "",
    overrides_input_edit_auto_id: str = "",
    overrides_send_button_auto_id: str = "",
    overrides_search_edit_auto_id: str = "",
    # class_name override
    overrides_chat_list_class_name: str = "",
    overrides_message_list_class_name: str = "",
    overrides_input_edit_class_name: str = "",
    overrides_send_button_class_name: str = "",
    overrides_search_edit_class_name: str = "",
) -> WeChatLocators:
    """config からの override を適用した locator セットを返す.

    空文字の override は無視され、 既定値がそのまま使われる。
    """
    base = WeChatLocators()
    return WeChatLocators(
        main_window_classes=base.main_window_classes,
        main_view=base.main_view,
        main_tabbar=base.main_tabbar,
        sub_splitter=base.sub_splitter,
        chat_master_view=base.chat_master_view,
        chat_session_list=base.chat_session_list.with_overrides(
            auto_id=overrides_chat_list_auto_id,
            class_name=overrides_chat_list_class_name,
            name=overrides_chat_list_pane_title,
        ),
        search_edit=base.search_edit.with_overrides(
            auto_id=overrides_search_edit_auto_id,
            class_name=overrides_search_edit_class_name,
            name=overrides_search_edit_name,
        ),
        chat_detail_view=base.chat_detail_view,
        chat_message_page=base.chat_message_page,
        chat_placeholder_page=base.chat_placeholder_page,
        chat_title_bar=base.chat_title_bar,
        message_view=base.message_view,
        input_view=base.input_view,
        message_list=base.message_list.with_overrides(
            auto_id=overrides_message_list_auto_id,
            class_name=overrides_message_list_class_name,
            name=overrides_message_list_pane_title,
        ),
        unread_bar=base.unread_bar,
        session_table=base.session_table,
        session_cell_class_name=base.session_cell_class_name,
        session_cell_auto_id_prefix=base.session_cell_auto_id_prefix,
        message_item_text_class=base.message_item_text_class,
        message_item_bubble_class=base.message_item_bubble_class,
        message_item_separator_class=base.message_item_separator_class,
        input_edit=base.input_edit.with_overrides(
            auto_id=overrides_input_edit_auto_id,
            class_name=overrides_input_edit_class_name,
            name=overrides_input_edit_name,
        ),
        send_button=base.send_button.with_overrides(
            auto_id=overrides_send_button_auto_id,
            class_name=overrides_send_button_class_name,
            name=overrides_send_button_name,
        ),
        input_toolbar=base.input_toolbar,
    )
