"""マジックナンバーを一箇所に集める."""

from __future__ import annotations

# UIA 操作の既定タイムアウト (秒)
DEFAULT_OPERATION_TIMEOUT_SEC: float = 10.0

# チャットを切り替えた後にメッセージが再描画されるのを待つ
CHAT_SETTLE_SEC: float = 0.6

# 入力欄に文字を入れた後、 送信前に DOM が落ち着くのを待つ
INPUT_SETTLE_SEC: float = 0.15

# 連続操作の間に最低限挟むスリープ (UIA イベントが詰まらないように)
INTER_ACTION_SEC: float = 0.05

# リトライ
DEFAULT_RETRY_MAX: int = 3
DEFAULT_RETRY_BASE_SEC: float = 0.5  # 指数バックオフの初項

# メッセージ読み取り時の最大件数 (UIA の負荷を抑える上限)
READ_LIMIT_MAX: int = 200

# ログ上のメッセージ本文マスク文字
MASK_MARKER: str = "***"
