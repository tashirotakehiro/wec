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
    WeChat 4.x (mmui ベース) 前提。 旧版 (Duilib) はタイトル "WeChat" / class "WeChatMainWndForPC"。
    """

    config: AppConfig
    _app: Any = None
    _main: Any = None
    locators: locators.WeChatLocators | None = None

    # --- ライフサイクル -----------------------------------------------------

    def connect(self) -> None:
        Application, _ = import_pywinauto()
        title = self.config.wechat.window_title or "WeChat"
        klass = self.config.wechat.window_class
        timeout = self.config.wechat.operation_timeout_sec

        logger.info(
            "WeChat ウィンドウに接続します (title={}, class={}, timeout={}s)",
            title,
            klass,
            timeout,
        )
        app = self._connect_app(Application, title, klass, timeout)

        main = app.window(title=title)
        if not main.exists(timeout=timeout):
            main = app.window(class_name=klass)
            if not main.exists(timeout=timeout):
                raise WeChatNotRunningError(
                    f"WeChat メインウィンドウ (title='{title}' / class='{klass}') が見つかりません。"
                )

        self._app = app
        self._main = main.wrapper_object()
        loc = self.config.locators
        self.locators = locators.merged(
            overrides_chat_list_pane_title=loc.chat_list_pane_title,
            overrides_message_list_pane_title=loc.message_list_pane_title,
            overrides_input_edit_name=loc.input_edit_name,
            overrides_send_button_name=loc.send_button_name,
            overrides_search_edit_name=loc.search_edit_name,
            overrides_chat_list_auto_id=loc.chat_list_auto_id,
            overrides_message_list_auto_id=loc.message_list_auto_id,
            overrides_input_edit_auto_id=loc.input_edit_auto_id,
            overrides_send_button_auto_id=loc.send_button_auto_id,
            overrides_search_edit_auto_id=loc.search_edit_auto_id,
            overrides_chat_list_class_name=loc.chat_list_class_name,
            overrides_message_list_class_name=loc.message_list_class_name,
            overrides_input_edit_class_name=loc.input_edit_class_name,
            overrides_send_button_class_name=loc.send_button_class_name,
            overrides_search_edit_class_name=loc.search_edit_class_name,
        )
        info = self._main.element_info
        logger.info(
            "接続成功: class={}, name={!r}, auto_id={!r}",
            info.class_name,
            info.name,
            info.automation_id,
        )
        if info.class_name not in self.locators.main_window_classes:
            logger.warning(
                "WeChat メインウィンドウの class が想定外です: {} (期待: {})",
                info.class_name,
                self.locators.main_window_classes,
            )

    @staticmethod
    def _connect_app(Application: Any, title: str, klass: str, timeout: float) -> Any:
        try:
            return Application(backend="uia").connect(title=title, timeout=timeout)
        except Exception as exc_by_title:
            logger.debug("title での connect 失敗、 class でリトライ: {}", exc_by_title)
            try:
                return Application(backend="uia").connect(class_name=klass, timeout=timeout)
            except Exception as exc_by_class:
                raise WeChatNotRunningError(
                    f"WeChat に接続できません (title='{title}' / class='{klass}')。 "
                    f"WeChat が起動しているか、 ログイン済みか確認してください。"
                ) from exc_by_class

    @property
    def main_window(self) -> Any:
        if self._main is None:
            raise WeChatNotRunningError("WeChatClient.connect() を先に呼んでください。")
        return self._main

    def ensure_foreground(self) -> None:
        try:
            self.main_window.set_focus()
        except Exception as exc:
            logger.warning("set_focus 失敗: {} (続行します)", exc)
        time.sleep(constants.INTER_ACTION_SEC)

    # --- 子要素探索ヘルパ ---------------------------------------------------

    def find_descendant(
        self,
        selector: locators.ElementSelector,
        *,
        root: Any = None,
        what: str = "element",
    ) -> Any:
        """auto_id → class_name → name の順で要素を探す.

        `root` を指定すれば、 そのサブツリーだけを対象にする (None ならメインウィンドウ全体)。
        """
        base = root if root is not None else self.main_window
        timeout = self.config.wechat.operation_timeout_sec
        ct = selector.control_type

        def _try(**kwargs: Any) -> Any | None:
            try:
                if ct is not None:
                    elem = base.child_window(control_type=ct, **kwargs)
                else:
                    elem = base.child_window(**kwargs)
                if elem.exists(timeout=timeout):
                    return elem.wrapper_object()
            except Exception as exc:
                logger.debug("find failed (kwargs={}): {}", kwargs, exc)
            return None

        for auto_id in selector.auto_ids:
            if (elem := _try(auto_id=auto_id)) is not None:
                return elem
        for class_name in selector.class_names:
            if (elem := _try(class_name=class_name)) is not None:
                return elem
        for name in selector.names:
            if (elem := _try(title=name)) is not None:
                return elem

        raise ElementNotFoundError(
            f"{what} が見つかりません "
            f"(auto_ids={selector.auto_ids}, class_names={selector.class_names}, "
            f"names={selector.names}, control_type={ct})"
        )

    # --- 共通 selector ------------------------------------------------------

    def _loc(self) -> locators.WeChatLocators:
        assert self.locators is not None
        return self.locators

    def main_tabbar(self) -> Any:
        return self.find_descendant(self._loc().main_tabbar, what="main_tabbar")

    def chat_master_view(self) -> Any:
        return self.find_descendant(self._loc().chat_master_view, what="chat_master_view")

    def chat_detail_view(self) -> Any:
        return self.find_descendant(self._loc().chat_detail_view, what="chat_detail_view")

    def chat_page(self) -> Any:
        return self.find_descendant(self._loc().chat_page, what="chat_page")

    def chat_list_pane(self) -> Any:
        # `ChatSessionList` は ChatMasterView 配下にあるが、 構造が浅いのでメインから探索しても可。
        return self.find_descendant(self._loc().chat_session_list, what="chat_session_list")

    def search_edit(self) -> Any:
        return self.find_descendant(self._loc().search_edit, what="search_edit")

    def message_list_pane(self) -> Any:
        # メッセージリストは ChatPage 配下にしか存在しないため、 root を絞る。
        return self.find_descendant(
            self._loc().message_list,
            root=self.chat_page(),
            what="message_list",
        )

    def input_edit(self) -> Any:
        return self.find_descendant(
            self._loc().input_edit,
            root=self.chat_page(),
            what="input_edit",
        )

    def send_button(self) -> Any:
        return self.find_descendant(
            self._loc().send_button,
            root=self.chat_page(),
            what="send_button",
        )
