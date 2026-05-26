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
    assert "mmui::ChatPage" in loc.chat_page.class_names
    assert "mmui::ChatDetailView" in loc.chat_detail_view.class_names
    assert "MainView.main_tabbar" in loc.main_tabbar.auto_ids
    assert "main_window_sub_splitter_view" in loc.sub_splitter.auto_ids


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
