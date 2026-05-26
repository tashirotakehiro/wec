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
    _app: Any = None  # pywinauto.Application
    _main: Any = None  # UIAWrapper (メインウィンドウ)
    locators: locators.WeChatLocators | None = None

    # --- ライフサイクル -----------------------------------------------------

    def connect(self) -> None:
        """起動済みの WeChat ウィンドウにアタッチする.

        WeChat が起動していなければ `WeChatNotRunningError` を投げる。
        title (デフォルト "WeChat") で見つからなければ class_name でリトライする。
        """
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
        self.locators = locators.merged(
            overrides_chat_list_pane_title=self.config.locators.chat_list_pane_title,
            overrides_message_list_pane_title=self.config.locators.message_list_pane_title,
            overrides_input_edit_name=self.config.locators.input_edit_name,
            overrides_send_button_name=self.config.locators.send_button_name,
            overrides_search_edit_name=self.config.locators.search_edit_name,
            overrides_chat_list_auto_id=self.config.locators.chat_list_auto_id,
            overrides_message_list_auto_id=self.config.locators.message_list_auto_id,
            overrides_input_edit_auto_id=self.config.locators.input_edit_auto_id,
            overrides_send_button_auto_id=self.config.locators.send_button_auto_id,
            overrides_search_edit_auto_id=self.config.locators.search_edit_auto_id,
        )
        info = self._main.element_info
        logger.info(
            "接続成功: class={}, name={!r}, auto_id={!r}",
            info.class_name,
            info.name,
            info.automation_id,
        )
        # 想定外の class なら警告だけ出して続行 (将来のリリースで構造が変わる可能性)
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

    def find_by_auto_id(
        self,
        candidates: tuple[str, ...],
        *,
        control_type: str | None = None,
    ) -> Any | None:
        """auto_id の候補から最初に見つかった要素を返す. 見つからなければ None."""
        for auto_id in candidates:
            try:
                if control_type is not None:
                    elem = self.main_window.child_window(auto_id=auto_id, control_type=control_type)
                else:
                    elem = self.main_window.child_window(auto_id=auto_id)
                if elem.exists(timeout=self.config.wechat.operation_timeout_sec):
                    return elem.wrapper_object()
            except Exception as exc:
                logger.debug("auto_id={!r} で検索失敗: {}", auto_id, exc)
                continue
        return None

    def find_by_name(
        self,
        candidates: tuple[str, ...],
        *,
        control_type: str | None = None,
    ) -> Any | None:
        """name の候補から最初に見つかった要素を返す. 見つからなければ None."""
        for name in candidates:
            try:
                if control_type is not None:
                    elem = self.main_window.child_window(title=name, control_type=control_type)
                else:
                    elem = self.main_window.child_window(title=name)
                if elem.exists(timeout=self.config.wechat.operation_timeout_sec):
                    return elem.wrapper_object()
            except Exception as exc:
                logger.debug("name={!r} で検索失敗: {}", name, exc)
                continue
        return None

    def find_first(
        self,
        *,
        auto_ids: tuple[str, ...] = (),
        names: tuple[str, ...] = (),
        control_type: str | None = None,
        what: str = "element",
    ) -> Any:
        """auto_id を優先しつつ name でフォールバックして要素を探す.

        どちらでも見つからなければ `ElementNotFoundError`。
        """
        if auto_ids:
            elem = self.find_by_auto_id(auto_ids, control_type=control_type)
            if elem is not None:
                return elem
        if names:
            elem = self.find_by_name(names, control_type=control_type)
            if elem is not None:
                return elem
        raise ElementNotFoundError(
            f"{what} が見つかりません (auto_ids={auto_ids!r}, names={names!r}, "
            f"control_type={control_type!r})"
        )

    # --- 共通 selector ------------------------------------------------------

    def chat_list_pane(self) -> Any:
        assert self.locators is not None
        return self.find_first(
            auto_ids=self.locators.chat_list_auto_ids,
            names=self.locators.chat_list_name_candidates,
            control_type="List",
            what="chat_list_pane",
        )

    def message_list_pane(self) -> Any:
        assert self.locators is not None
        return self.find_first(
            auto_ids=self.locators.message_list_auto_ids,
            names=self.locators.message_list_name_candidates,
            control_type="List",
            what="message_list_pane",
        )

    def input_edit(self) -> Any:
        assert self.locators is not None
        return self.find_first(
            auto_ids=self.locators.input_edit_auto_ids,
            names=self.locators.input_edit_name_candidates,
            control_type="Edit",
            what="input_edit",
        )

    def send_button(self) -> Any:
        assert self.locators is not None
        return self.find_first(
            auto_ids=self.locators.send_button_auto_ids,
            names=self.locators.send_button_name_candidates,
            control_type="Button",
            what="send_button",
        )

    def search_edit(self) -> Any:
        assert self.locators is not None
        return self.find_first(
            auto_ids=self.locators.search_edit_auto_ids,
            names=self.locators.search_edit_name_candidates,
            control_type="Edit",
            what="search_edit",
        )
