"""locators の merge ロジック単体テスト."""

from __future__ import annotations

from wechat_bridge.wechat.locators import ElementSelector, WeChatLocators, merged


def test_merged_no_overrides_returns_defaults() -> None:
    loc = merged()
    base = WeChatLocators()
    assert loc.main_window_classes == base.main_window_classes
    assert loc.send_button.names == base.send_button.names


def test_main_window_classes_include_mmui() -> None:
    loc = merged()
    assert loc.main_window_classes[0] == "mmui::MainWindow"
    assert "WeChatMainWndForPC" in loc.main_window_classes


def test_confirmed_defaults() -> None:
    """実機 inspect_tree で確認済みの class_name が default に入っているか."""
    loc = merged()
    assert "mmui::ChatMasterView" in loc.chat_master_view.class_names
    assert "mmui::ChatSessionList" in loc.chat_session_list.class_names
    assert loc.chat_session_list.control_type == "Group"
    assert "mmui::ChatDetailView" in loc.chat_detail_view.class_names
    assert "MainView.main_tabbar" in loc.main_tabbar.auto_ids
    assert "main_window_sub_splitter_view" in loc.sub_splitter.auto_ids


def test_chat_message_page_defaults() -> None:
    """チャット選択時の ChatMessagePage 構造."""
    loc = merged()
    assert "chat_message_page" in loc.chat_message_page.auto_ids
    assert "mmui::ChatMessagePage" in loc.chat_message_page.class_names
    assert "mmui::ChatPage" in loc.chat_placeholder_page.class_names
    assert "mmui::MessageView" in loc.message_view.class_names
    assert "mmui::InputView" in loc.input_view.class_names


def test_message_list_confirmed_three_axes() -> None:
    """メッセージリストは auto_id / class_name / name の 3 軸が確定済み."""
    loc = merged()
    assert "chat_message_list" in loc.message_list.auto_ids
    assert "mmui::RecyclerListView" in loc.message_list.class_names
    assert "Messages" in loc.message_list.names
    assert loc.message_list.control_type == "List"


def test_unread_bar_default() -> None:
    loc = merged()
    assert "mmui::UnreadBarView" in loc.unread_bar.class_names
    assert loc.unread_bar.control_type == "Button"


def test_input_edit_uses_auto_id_not_name() -> None:
    """入力欄の name は動的 (チャット名 + プレースホルダ) なので auto_id 主軸."""
    loc = merged()
    assert "chat_input_field" in loc.input_edit.auto_ids
    assert "mmui::ChatInputField" in loc.input_edit.class_names
    assert loc.input_edit.names == ()
    assert loc.input_edit.control_type == "Edit"


def test_send_button_requires_class_and_name() -> None:
    """送信ボタンは class が汎用なので name='Send' との AND 絞り込みが必要."""
    loc = merged()
    assert "mmui::XOutlineButton" in loc.send_button.class_names
    assert "Send" in loc.send_button.names
    assert loc.send_button.control_type == "Button"


def test_session_table_default() -> None:
    loc = merged()
    assert "session_list" in loc.session_table.auto_ids
    assert "mmui::XTableView" in loc.session_table.class_names
    assert "Chats" in loc.session_table.names
    assert loc.session_table.control_type == "List"
    assert loc.session_cell_auto_id_prefix == "session_item_"
    assert loc.session_cell_class_name == "mmui::ChatSessionCell"


def test_message_item_class_names() -> None:
    loc = merged()
    assert loc.message_item_text_class == "mmui::ChatTextItemView"
    assert loc.message_item_bubble_class == "mmui::ChatBubbleItemView"
    assert loc.message_item_separator_class == "mmui::ChatItemView"


def test_search_edit_default() -> None:
    loc = merged()
    assert loc.search_edit.control_type == "Edit"
    assert "Search" in loc.search_edit.names
    assert "mmui::XValidatorTextEdit" in loc.search_edit.class_names


def test_merged_name_override_prepended() -> None:
    loc = merged(overrides_send_button_name="Send(S)")
    assert loc.send_button.names[0] == "Send(S)"
    assert loc.send_button.names.count("Send(S)") == 1  # 重複しない


def test_merged_class_name_override_prepended() -> None:
    loc = merged(overrides_message_list_class_name="mmui::ChatMessageList")
    assert loc.message_list.class_names[0] == "mmui::ChatMessageList"


def test_merged_auto_id_override_prepended() -> None:
    loc = merged(overrides_input_edit_auto_id="ChatPage.input.editor")
    assert loc.input_edit.auto_ids[0] == "ChatPage.input.editor"


def test_element_selector_with_overrides_drops_blank() -> None:
    sel = ElementSelector(auto_ids=("a",), class_names=("c",), names=("n",))
    out = sel.with_overrides(auto_id="", class_name="", name="x")
    assert out.auto_ids == ("a",)
    assert out.class_names == ("c",)
    assert out.names[0] == "x"
