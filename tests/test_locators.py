"""locators の merge ロジック単体テスト."""

from __future__ import annotations

from wechat_bridge.wechat.locators import WeChatLocators, merged


def test_merged_no_overrides_returns_defaults() -> None:
    loc = merged()
    base = WeChatLocators()
    assert loc.chat_list_pane_titles == base.chat_list_pane_titles
    assert loc.send_button_names == base.send_button_names


def test_merged_override_prepended() -> None:
    loc = merged(overrides_send_button_name="送信(S)")
    assert loc.send_button_names[0] == "送信(S)"
    # 既定候補に元から "送信(S)" があった場合は重複しない
    assert loc.send_button_names.count("送信(S)") == 1


def test_merged_override_new_value_added_first() -> None:
    loc = merged(overrides_input_edit_name="独自の入力欄ラベル")
    assert loc.input_edit_names[0] == "独自の入力欄ラベル"
    # 既定候補も残っている (フォールバック用)
    assert "メッセージを入力" in loc.input_edit_names
