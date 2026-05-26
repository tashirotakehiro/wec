# wechat-bridge-daemon

WeChat for Windows を UI Automation 経由で操作する常駐 daemon。
設計の前提・フェーズ計画・運用要件は [CLAUDE.md](./CLAUDE.md) を参照。

## 動作環境

- Windows 10/11 (UI Automation のため)
- Python 3.11+
- WeChat for Windows (国際版 / 日本語 UI 前提)
- 専用 PC + 専用 WeChat アカウント

> Linux/macOS では `pywinauto` / `comtypes` がインストールされないため、 import は失敗する。 開発用のロジック確認は可能だが、 実際の WeChat 操作は Windows 上でのみ動作する。

## セットアップ

```powershell
# uv が未インストールなら https://docs.astral.sh/uv/ から入れる
uv sync --extra dev

# 設定をコピーして編集
copy config.example.toml config.toml
# config.toml の chat_name 等を編集 (テスト用チャット名を入れる)
```

## Phase 1 で使うコマンド

WeChat を起動してログイン済みの状態で実行する前提。

```powershell
# WeChat の UIA ツリーを dump (selector 調整用)
uv run python scripts/inspect_tree.py --out inspect_dump/tree.txt

# WeChat ウィンドウへの接続確認
uv run wechat-bridge ping

# 指定チャットの直近メッセージを読む
uv run wechat-bridge read --chat "テストチャット" --limit 20

# 指定チャットにテキストを送信 (必ずテスト用チャットで)
uv run wechat-bridge send --chat "テストチャット" --text "hello from daemon"

# 安定性テスト (1 分ごと x 60 回)
uv run python scripts/manual_test.py --chat "テストチャット" --interval 60 --count 60
```

## ログ

- デフォルトでメッセージ本文は `***` でマスクされる
- 開発時のみ `config.toml` の `[logging] mask_message_body = false` で本文を出せる
- 本番では絶対に false にしない

## やらないこと

- メモリインジェクション系 (WeChatFerry / ntchat / wxhook 等) は採用しない
- ローカル SQLite (`Msg*.db`) の復号は行わない
- 詳細は [CLAUDE.md](./CLAUDE.md) の「やらないこと」を参照
