"""設定ファイル読み込みの単体テスト (Windows でなくても走る)."""

from __future__ import annotations

from pathlib import Path

from wechat_bridge.config import load_config


def test_load_default_when_path_missing(tmp_path: Path) -> None:
    cfg = load_config(tmp_path / "does-not-exist.toml")
    assert cfg.wechat.window_title == "WeChat"
    assert cfg.wechat.window_class == "mmui::MainWindow"
    assert cfg.logging.mask_message_body is True
    assert cfg.safety.enforce_send_whitelist is True


def test_load_real_example(tmp_path: Path) -> None:
    src = Path(__file__).resolve().parents[1] / "config.example.toml"
    dst = tmp_path / "config.toml"
    dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    cfg = load_config(dst)
    assert cfg.wechat.ui_language == "en"
    assert cfg.wechat.window_class == "mmui::MainWindow"
    assert cfg.safety.enforce_send_whitelist is True
    assert cfg.safety.send_per_minute >= 1


def test_load_with_overrides(tmp_path: Path) -> None:
    p = tmp_path / "config.toml"
    p.write_text(
        """
[wechat]
window_title = "微信"
ui_language = "zh-CN"

[locators]
send_button_name = "送信"

[safety]
send_whitelist = ["テスト"]
""".strip(),
        encoding="utf-8",
    )
    cfg = load_config(p)
    assert cfg.wechat.window_title == "微信"
    assert cfg.locators.send_button_name == "送信"
    assert "テスト" in cfg.safety.send_whitelist
