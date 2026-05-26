"""loguru の初期化と本文マスク用ヘルパ."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Final

from loguru import logger

from wechat_bridge import constants
from wechat_bridge.config import LoggingConfig

_LOG_FORMAT: Final[str] = (
    "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> "
    "| <level>{level: <7}</level> "
    "| <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> "
    "- <level>{message}</level>"
)


def setup_logging(cfg: LoggingConfig) -> None:
    """設定に従ってロガーを構成する。"""
    logger.remove()
    logger.add(sys.stderr, level=cfg.level, format=_LOG_FORMAT, enqueue=True)
    if cfg.file:
        path = Path(cfg.file)
        path.parent.mkdir(parents=True, exist_ok=True)
        logger.add(
            cfg.file,
            level=cfg.level,
            format=_LOG_FORMAT,
            rotation="20 MB",
            retention="30 days",
            enqueue=True,
        )


def mask_body(body: str, *, mask: bool) -> str:
    """ログ出力用に本文をマスクする。

    mask=True なら長さ情報だけ残して伏せる。 False なら原文を返す (開発時のみ)。
    """
    if not mask:
        return body
    return f"{constants.MASK_MARKER}(len={len(body)})"
