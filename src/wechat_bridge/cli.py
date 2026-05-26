"""開発用 CLI: WeChat 接続 / 読み取り / 送信を手動で叩く."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from loguru import logger

from wechat_bridge.config import load_config
from wechat_bridge.logging_setup import mask_body, setup_logging
from wechat_bridge.wechat.client import WeChatClient
from wechat_bridge.wechat.errors import WeChatBridgeError


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wechat-bridge",
        description="WeChat for Windows を UI Automation で操作する開発用 CLI",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config.toml"),
        help="設定ファイルのパス (デフォルト: ./config.toml)",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="ログレベルを DEBUG に上げる (UIA 探索の試行を可視化)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("ping", help="WeChat ウィンドウへの接続確認")

    p_read = sub.add_parser("read", help="指定チャットの直近メッセージを読む")
    p_read.add_argument("--chat", required=True, help="対象チャット名 (左ペインの表示名)")
    p_read.add_argument("--limit", type=int, default=20, help="取得件数 (デフォルト: 20)")

    p_send = sub.add_parser("send", help="指定チャットにテキストを送信")
    p_send.add_argument("--chat", required=True, help="対象チャット名 (whitelist 必須)")
    p_send.add_argument("--text", required=True, help="送信するテキスト")

    return parser


def _cmd_ping(client: WeChatClient) -> int:
    client.connect()
    mw = client.main_window
    info = mw.element_info
    logger.info(
        "接続 OK: class={}, runtime_id={}, rect={}",
        info.class_name,
        info.runtime_id,
        mw.rectangle(),
    )
    return 0


def _cmd_read(client: WeChatClient, chat: str, limit: int) -> int:
    from wechat_bridge.wechat.reader import read_messages  # 遅延 import (Linux 静的解析向け)

    client.connect()
    messages = read_messages(client, chat, limit=limit)
    mask = client.config.logging.mask_message_body
    print(f"# {chat}: {len(messages)} messages")
    for m in messages:
        print(f"- [{m.direction}] sender={m.sender or '?'} body={mask_body(m.body, mask=mask)}")
    return 0


def _cmd_send(client: WeChatClient, chat: str, text: str) -> int:
    from wechat_bridge.wechat.sender import send_text  # 遅延 import

    client.connect()
    send_text(client, chat, text)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    cfg = load_config(args.config if args.config.exists() else None)
    if args.debug:
        cfg.logging.level = "DEBUG"
    setup_logging(cfg.logging)
    client = WeChatClient(config=cfg)

    try:
        if args.command == "ping":
            return _cmd_ping(client)
        if args.command == "read":
            return _cmd_read(client, args.chat, args.limit)
        if args.command == "send":
            return _cmd_send(client, args.chat, args.text)
    except WeChatBridgeError as exc:
        logger.error("操作失敗: {}", exc)
        return 2
    except KeyboardInterrupt:
        logger.warning("中断されました")
        return 130

    parser.error(f"未知のコマンド: {args.command}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
