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

        まず pywinauto の `child_window(...)` を試し、 見つからなければ
        `descendants()` を歩いて `element_info` を直接比較する (mmui の独自 class や
        深い階層で child_window が拾えないケースのフォールバック)。
        """
        base = root if root is not None else self.main_window
        timeout = self.config.wechat.operation_timeout_sec
        ct = selector.control_type

        def _via_child_window(**kwargs: Any) -> Any | None:
            try:
                if ct is not None:
                    elem = base.child_window(control_type=ct, **kwargs)
                else:
                    elem = base.child_window(**kwargs)
                if elem.exists(timeout=timeout):
                    return elem.wrapper_object()
            except Exception as exc:
                logger.debug("child_window failed (kwargs={}): {}", kwargs, exc)
            return None

        for auto_id in selector.auto_ids:
            if (elem := _via_child_window(auto_id=auto_id)) is not None:
                return elem
        for class_name in selector.class_names:
            if (elem := _via_child_window(class_name=class_name)) is not None:
                return elem
        for name in selector.names:
            if (elem := _via_child_window(title=name)) is not None:
                return elem

        # ----- フォールバック: descendants を直接走査 -----
        logger.debug("{} を descendants 走査でフォールバック検索", what)
        try:
            elem = self._scan_descendants(base, selector)
        except Exception as exc:
            logger.debug("descendants 走査中に例外: {}", exc)
            elem = None
        if elem is not None:
            return elem

        raise ElementNotFoundError(
            f"{what} が見つかりません "
            f"(auto_ids={selector.auto_ids}, class_names={selector.class_names}, "
            f"names={selector.names}, control_type={ct})"
        )

    @staticmethod
    def _scan_descendants(base: Any, selector: locators.ElementSelector) -> Any | None:
        """`descendants()` を歩いて element_info を直接比較するフォールバック.

        重いので最初の child_window 試行が失敗した時のみ呼ぶ。
        control_type 名は UIA の friendly name と比較する。
        """
        ct = selector.control_type
        auto_ids = set(selector.auto_ids)
        class_names = set(selector.class_names)
        names = set(selector.names)

        try:
            iterator = base.descendants()
        except Exception:
            return None
        for d in iterator:
            try:
                info = d.element_info
                if ct is not None and info.control_type != ct:
                    continue
                if auto_ids and info.automation_id in auto_ids:
                    return d
                if class_names and info.class_name in class_names:
                    return d
                if names and (info.name or "") in names:
                    return d
            except Exception:
                continue
        return None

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

    def chat_message_page(self) -> Any:
        """現在開いているチャット (`ChatMessagePage`) を返す.

        チャットが選択されていない場合は `ChatPage` (プレースホルダ) しかないため
        `ElementNotFoundError`。 read/send の前提条件。
        """
        return self.find_descendant(self._loc().chat_message_page, what="chat_message_page")

    def has_chat_open(self) -> bool:
        """チャットが選択されているかを判定."""
        try:
            self.chat_message_page()
            return True
        except ElementNotFoundError:
            return False

    def chat_title_text(self) -> str | None:
        """現在開いているチャットのタイトル (相手名/グループ名) を返す.

        ChatTitleBarMasterView 配下のラベルを取る。 構造の詳細は depth>=14 で確認済み。
        失敗時は None。
        """
        try:
            bar = self.find_descendant(
                self._loc().chat_title_bar,
                root=self.chat_message_page(),
                what="chat_title_bar",
            )
            text = (bar.window_text() or "").strip()
            return text or None
        except Exception as exc:
            logger.debug("chat_title_text 取得失敗: {}", exc)
            return None

    def chat_list_pane(self) -> Any:
        # ChatMasterView をルートにして descendants 走査時の範囲を狭める。
        try:
            root = self.chat_master_view()
        except ElementNotFoundError:
            root = None
        return self.find_descendant(
            self._loc().chat_session_list,
            root=root,
            what="chat_session_list",
        )

    def search_edit(self) -> Any:
        # 検索ボックスは左ペイン (ChatMasterView) 配下にあるので root を絞る。
        try:
            root = self.chat_master_view()
        except ElementNotFoundError:
            root = None
        return self.find_descendant(self._loc().search_edit, root=root, what="search_edit")

    def message_list_pane(self) -> Any:
        return self.find_descendant(
            self._loc().message_list,
            root=self.chat_message_page(),
            what="message_list",
        )

    def input_view(self) -> Any:
        return self.find_descendant(
            self._loc().input_view,
            root=self.chat_message_page(),
            what="input_view",
        )

    def input_edit(self) -> Any:
        return self.find_descendant(
            self._loc().input_edit,
            root=self.input_view(),
            what="input_edit",
        )

    def send_button(self) -> Any:
        """送信ボタンを取得.

        XOutlineButton は汎用 class のため class_name と name='Send' の AND で絞る。
        InputView をルートにすることで、 ツールバー側の他ボタンと衝突しない。
        """
        sel = self._loc().send_button
        root = self.input_view()
        timeout = self.config.wechat.operation_timeout_sec
        last_exc: Exception | None = None
        for class_name in sel.class_names or ("",):
            for name in sel.names:
                try:
                    kwargs: dict[str, Any] = {"control_type": sel.control_type, "title": name}
                    if class_name:
                        kwargs["class_name"] = class_name
                    elem = root.child_window(**kwargs)
                    if elem.exists(timeout=timeout):
                        return elem.wrapper_object()
                except Exception as exc:
                    last_exc = exc
                    continue
        raise ElementNotFoundError(
            f"send_button が見つかりません (class={sel.class_names}, names={sel.names})"
        ) from last_exc

    def session_table(self) -> Any:
        """左ペインの会話一覧 (実 List = mmui::XTableView) を返す."""
        return self.find_descendant(
            self._loc().session_table,
            root=self.chat_master_view(),
            what="session_table",
        )

    def find_session_cell(self, chat_name: str) -> Any | None:
        """指定チャット名の会話セルを左ペインから直接探す.

        WeChat 4.x では各 ChatSessionCell に auto_id="session_item_<チャット名>" が
        振られている。 まず pywinauto の child_window で探し、 ダメなら descendants
        走査でフォールバック。 左ペインに表示されているチャットでのみ成功する。
        """
        loc = self._loc()
        timeout = self.config.wechat.operation_timeout_sec
        target_auto_id = f"{loc.session_cell_auto_id_prefix}{chat_name}"

        # 1) child_window で試す
        try:
            elem = self.main_window.child_window(
                auto_id=target_auto_id,
                control_type="ListItem",
            )
            if elem.exists(timeout=timeout):
                return elem.wrapper_object()
        except Exception as exc:
            logger.debug("session cell auto_id={!r} で検索失敗: {}", target_auto_id, exc)

        # 2) descendants 走査でフォールバック (左ペインに範囲を絞って高速化)
        try:
            root = self.chat_master_view()
        except Exception as exc:
            logger.debug("chat_master_view が取れずフルツリー走査にフォールバック: {}", exc)
            root = self.main_window
        try:
            for d in root.descendants():
                try:
                    info = d.element_info
                    if info.automation_id == target_auto_id:
                        logger.debug("session cell を descendants で発見: {}", target_auto_id)
                        return d
                except Exception:
                    continue
        except Exception as exc:
            logger.debug("descendants 走査失敗: {}", exc)
        return None
