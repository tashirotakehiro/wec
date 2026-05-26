"""設定ファイル (TOML) の読み込み."""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path

from pydantic import BaseModel, Field

from wechat_bridge import constants


class WeChatConfig(BaseModel):
    ui_language: str = "en"
    window_title: str = "WeChat"
    window_class: str = "mmui::MainWindow"
    executable_path: str = ""
    operation_timeout_sec: float = constants.DEFAULT_OPERATION_TIMEOUT_SEC
    chat_settle_sec: float = constants.CHAT_SETTLE_SEC


class LocatorOverrides(BaseModel):
    """`config.toml [locators]` で上書きされた selector 値。

    値が空文字なら locators.py のデフォルトを使う。
    優先順位は auto_id > class_name > name (label) の順 (上ほど言語非依存)。
    """

    # label (name) フォールバック
    chat_list_pane_title: str = ""
    message_list_pane_title: str = ""
    input_edit_name: str = ""
    send_button_name: str = ""
    search_edit_name: str = ""

    # auto_id (言語非依存)
    chat_list_auto_id: str = ""
    message_list_auto_id: str = ""
    input_edit_auto_id: str = ""
    send_button_auto_id: str = ""
    search_edit_auto_id: str = ""

    # class_name (言語非依存・mmui::* 系を指定)
    chat_list_class_name: str = ""
    message_list_class_name: str = ""
    input_edit_class_name: str = ""
    send_button_class_name: str = ""
    search_edit_class_name: str = ""


class LoggingConfig(BaseModel):
    mask_message_body: bool = True
    level: str = "INFO"
    file: str = ""


class SafetyConfig(BaseModel):
    send_whitelist: list[str] = Field(default_factory=list)
    enforce_send_whitelist: bool = True
    send_per_minute: int = 6


class AppConfig(BaseModel):
    wechat: WeChatConfig = Field(default_factory=WeChatConfig)
    locators: LocatorOverrides = Field(default_factory=LocatorOverrides)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)


def load_config(path: Path | None) -> AppConfig:
    """指定パスから設定を読み込む。 path が None または存在しない場合はデフォルト値。"""
    if path is None:
        return AppConfig()
    if not path.exists():
        print(f"[config] {path} が見つかりません。 デフォルト設定で起動します。", file=sys.stderr)
        return AppConfig()
    with path.open("rb") as f:
        raw = tomllib.load(f)
    return AppConfig.model_validate(raw)
