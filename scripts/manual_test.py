"""安定性テスト用: 指定チャットを定期的に読み取り続け、 エラー率を集計する.

Step 1.5 (安定性テスト) で使う。 送信はしない (読み取りのみ)。

使い方:
    uv run python scripts/manual_test.py --chat "テストチャット" --interval 60 --count 60
        → 60 秒ごとに 60 回 (=1 時間) 読み取りを繰り返し、 エラー率を最後に表示
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

# src/ レイアウト対応
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from loguru import logger

from wechat_bridge.config import load_config
from wechat_bridge.logging_setup import setup_logging
from wechat_bridge.wechat.client import WeChatClient
from wechat_bridge.wechat.reader import read_messages


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--chat", required=True, help="読み取り対象のチャット名")
    p.add_argument("--limit", type=int, default=10, help="毎回読み取る件数")
    p.add_argument("--interval", type=float, default=60.0, help="ループ間隔 (秒)")
    p.add_argument("--count", type=int, default=60, help="総ループ回数")
    p.add_argument("--config", type=Path, default=Path("config.toml"))
    args = p.parse_args()

    cfg = load_config(args.config if args.config.exists() else None)
    setup_logging(cfg.logging)
    client = WeChatClient(config=cfg)
    client.connect()

    ok = 0
    ng = 0
    started = time.monotonic()
    for i in range(args.count):
        loop_start = time.monotonic()
        try:
            msgs = read_messages(client, args.chat, limit=args.limit)
            logger.info("[{}/{}] read {} messages", i + 1, args.count, len(msgs))
            ok += 1
        except Exception as exc:
            logger.exception("[{}/{}] failed: {}", i + 1, args.count, exc)
            ng += 1
        elapsed = time.monotonic() - loop_start
        sleep_for = max(0.0, args.interval - elapsed)
        time.sleep(sleep_for)

    total = ok + ng
    rate = (ng / total) if total else 0.0
    duration = time.monotonic() - started
    logger.info(
        "完了: total={}, ok={}, ng={}, error_rate={:.1%}, elapsed={:.1f}s",
        total,
        ok,
        ng,
        rate,
        duration,
    )
    # Phase 1 完了基準: error_rate < 5%
    return 0 if rate < 0.05 else 1


if __name__ == "__main__":
    sys.exit(main())
