"""pywinauto / comtypes の遅延 import を集約する.

これらは Windows でしか import できないため、 Linux/macOS 上での静的解析や
ユニットテスト時に import エラーで全死しないよう、 必要になったタイミングで
import するためのヘルパを提供する。
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    # 型チェック用のスタブ。 実行時には参照しない。
    Application = Any
    UIAWrapper = Any
else:
    Application = Any
    UIAWrapper = Any


def import_pywinauto() -> tuple[Any, Any]:
    """`Application`, `UIAWrapper` を返す.

    Windows 以外で呼ぶと RuntimeError。
    """
    if sys.platform != "win32":
        raise RuntimeError(
            "pywinauto は Windows でのみ動作します。 実機 (専用 Windows PC) 上で実行してください。"
        )
    # ローカルインポート (Linux で import wechat_bridge.wechat.client しても落ちないように)
    from pywinauto import Application as _Application
    from pywinauto.controls.uiawrapper import UIAWrapper as _UIAWrapper

    return _Application, _UIAWrapper
