"""WeChat メインウィンドウへの接続を保持するクライアント."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from loguru import logger

from wechat_bridge import constants
from wechat_bridge.config import AppConfig
from wechat_bridge.wechat import locators
from wechat_bridge.wechat._uia import import_pywinauto
from wechat_bridge.wechat.errors import (
    ElementNotFoundError,
    WeChatNotRunningError,
)


@dataclass(slots=True)
class WeChatClient:
    """WeChat メインウィンドウへの接続.

    `connect()` で pywinauto の `Application` をアタッチし、 `main_window` を保持する。
    UIA 要素は WeChat のバージョン/言語で変わるため、 selector は `locators` で吸収する。
    """

    config: AppConfig
    _app: Any = None  # pywinauto.Application
    _main: Any = None  # UIAWrapper (メインウィンドウ)
    locators: locators.WeChatLocators | None = None

    # --- ライフサイクル -----------------------------------------------------

    def connect(self) -> None:
        """起動済みの WeChat ウィンドウにアタッチする.

        WeChat が起動していなければ `WeChatNotRunningError` を投げる。
        """
        Application, _ = import_pywinauto()
        title = self.config.wechat.window_title or "WeChat"
        timeout = self.config.wechat.operation_timeout_sec

        logger.info("WeChat ウィンドウに接続します (title={}, timeout={}s)", title, timeout)
        try:
            app = Application(backend="uia").connect(title=title, timeout=timeout)
        except Exception as exc:  # pywinauto.findwindows.ElementNotFoundError 等
            raise WeChatNotRunningError(
                f"WeChat メインウィンドウ '{title}' に接続できません。 "
                f"WeChat が起動しているか、 ログイン済みか確認してください。"
            ) from exc

        main = app.window(title=title)
        # 取り敢えず exists を待つ。 内部で UIA のクエリが走るので失敗時はそのまま raise。
        if not main.exists(timeout=timeout):
            raise WeChatNotRunningError(f"WeChat メインウィンドウ '{title}' が見つかりません。")

        self._app = app
        self._main = main.wrapper_object()
        self.locators = locators.merged(
            overrides_chat_list_pane_title=self.config.locators.chat_list_pane_title,
            overrides_message_list_pane_title=self.config.locators.message_list_pane_title,
            overrides_input_edit_name=self.config.locators.input_edit_name,
            overrides_send_button_name=self.config.locators.send_button_name,
            overrides_search_edit_name=self.config.locators.search_edit_name,
        )
        logger.info("接続成功: main_window class={}", self._main.element_info.class_name)

    @property
    def main_window(self) -> Any:
        if self._main is None:
            raise WeChatNotRunningError("WeChatClient.connect() を先に呼んでください。")
        return self._main

    def ensure_foreground(self) -> None:
        """WeChat ウィンドウを前面に出す.

        UIA 操作の多くはウィンドウが最小化状態だと失敗するため、 操作前に呼ぶ。
        """
        try:
            self.main_window.set_focus()
        except Exception as exc:
            # set_focus は環境依存で失敗することがあるが、 致命ではないので警告に留める。
            logger.warning("set_focus 失敗: {} (続行します)", exc)
        time.sleep(constants.INTER_ACTION_SEC)

    # --- 子要素探索ヘルパ ---------------------------------------------------

    def find_by_title_candidates(
        self,
        candidates: tuple[str, ...],
        *,
        control_type: str | None = None,
    ) -> Any:
        """候補リストを順に試して見つかった最初の UIA 要素を返す.

        どれも見つからなければ `ElementNotFoundError`。
        """
        last_exc: Exception | None = None
        for name in candidates:
            try:
                if control_type is not None:
                    elem = self.main_window.child_window(title=name, control_type=control_type)
                else:
                    elem = self.main_window.child_window(title=name)
                if elem.exists(timeout=self.config.wechat.operation_timeout_sec):
                    return elem.wrapper_object()
            except Exception as exc:
                last_exc = exc
                continue
        raise ElementNotFoundError(
            f"いずれの候補名でも要素が見つかりませんでした: {candidates!r}"
        ) from last_exc

    # --- 共通 selector ------------------------------------------------------

    def chat_list_pane(self) -> Any:
        assert self.locators is not None
        return self.find_by_title_candidates(
            self.locators.chat_list_pane_titles,
            control_type="List",
        )

    def message_list_pane(self) -> Any:
        assert self.locators is not None
        return self.find_by_title_candidates(
            self.locators.message_list_pane_titles,
            control_type="List",
        )

    def input_edit(self) -> Any:
        assert self.locators is not None
        return self.find_by_title_candidates(
            self.locators.input_edit_names,
            control_type="Edit",
        )

    def send_button(self) -> Any:
        assert self.locators is not None
        return self.find_by_title_candidates(
            self.locators.send_button_names,
            control_type="Button",
        )

    def search_edit(self) -> Any:
        assert self.locators is not None
        return self.find_by_title_candidates(
            self.locators.search_edit_names,
            control_type="Edit",
        )
