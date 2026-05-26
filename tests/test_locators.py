"""locators の merge ロジック単体テスト."""

from __future__ import annotations

from wechat_bridge.wechat.locators import WeChatLocators, merged


def test_merged_no_overrides_returns_defaults() -> None:
    loc = merged()
    base = WeChatLocators()
    assert loc.send_button_name_candidates == base.send_button_name_candidates
    assert loc.main_window_classes == base.main_window_classes


def test_main_window_classes_include_mmui() -> None:
    loc = merged()
    assert loc.main_window_classes[0] == "mmui::MainWindow"
    assert "WeChatMainWndForPC" in loc.main_window_classes


def test_merged_name_override_prepended() -> None:
    loc = merged(overrides_send_button_name="Send(S)")
    assert loc.send_button_name_candidates[0] == "Send(S)"
    # 既定候補に元から "Send(S)" があった場合は重複しない
    assert loc.send_button_name_candidates.count("Send(S)") == 1


def test_merged_new_name_added_first() -> None:
    loc = merged(overrides_input_edit_name="独自の入力欄ラベル")
    assert loc.input_edit_name_candidates[0] == "独自の入力欄ラベル"
    # 既定候補も残っている (フォールバック用)
    assert "Type a message" in loc.input_edit_name_candidates


def test_merged_auto_id_override_prepended() -> None:
    loc = merged(overrides_send_button_auto_id="MainView.input.send_btn")
    assert loc.send_button_auto_ids[0] == "MainView.input.send_btn"


def test_default_input_candidate_is_english() -> None:
    loc = merged()
    # 国際版に日本語 UI はないため、 デフォルトは英語想定。
    assert "Type a message" in loc.input_edit_name_candidates
