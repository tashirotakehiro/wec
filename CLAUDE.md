# wechat-bridge-daemon

WeChat Windows クライアントを UI Automation で操作する常駐 daemon。
最終的に PORTA (社内物流管理システム) と双方向連携させ、 WeChat 上のやり取りを業務システムに反映 / 業務システムからの送信を WeChat に流す。

---

## 設計の前提と確定済みの方針

これらは検討済み。 **覆さないこと**。 もし覆す必要が出たら、 まずユーザに確認する。

### 採用方式: UI Automation 一択

- Windows の UI Automation (UIA) API を pywinauto + comtypes 経由で叩く
- WeChat のウィンドウを「ユーザーがマウス/キーボードで操作する」のと同じ層で操作する
- **メモリインジェクション系 (WeChatFerry / ntchat / wxhook 等) は採用しない**

不採用の理由:

| 観点 | UI Automation | メモリフック系 |
|---|---|---|
| WeChat プロセスへの権限 | 画面に見える範囲のみ | プロセスメモリ全権 |
| WeChat バージョン追従 | UI 変更のみで済む | 毎回 RE 必要 |
| 必要な専門知識 | Windows GUI 自動化 | リバースエンジニアリング |
| 監査可能なコードサイズ | 数千行 | 数万行 + バイナリ |
| Tencent 検知リスク | 相対的に低い | 高い |

### 自前で構築する

`wxauto` 等の既存 OSS は参考にするが、 **依存はしない**。 理由:

- 依存ライブラリの supply chain リスクを最小化
- 必要な機能だけに絞った最小実装にする
- メンテナンス主権を完全に持つ

ただし以下は使う:

- `pywinauto` / `comtypes`: Microsoft 公式 UIA を叩くための汎用ライブラリ。 10 年以上の実績あり、 WeChat に特化していない
- `httpx` / `websockets`: 通信
- 標準ライブラリ中心の構成

### 別リポで運用する理由

`survaq/agent-workspace` (Cloudflare Workers ベースの社内プラットフォーム) とは分離する:

- デプロイ先が違う (Windows PC vs Cloudflare)
- 言語スタックが違う (Python vs TypeScript)
- ライフサイクルが違う (バージョン付き release vs 継続デプロイ)
- 機微度が違う (専用 PC 内で完結すべきコード)

PORTA 側との連携コードは `agent-workspace/teams/logistics/apps/porta/` 配下に別途実装される (このリポでは扱わない)。

---

## 全体アーキテクチャ

```
[Windows PC - 専用機]                    [Cloudflare - PORTA]
┌──────────────────────┐                ┌───────────────────────┐
│  WeChat for Windows  │                │  porta Worker         │
│         ▲            │                │   ├─ /wechat/ws       │
│         │ UIA        │                │   ├─ Durable Object   │
│         ▼            │     WSS        │   │   (session 保持)   │
│  wechat-bridge       │ ─────────────> │   ├─ Claude 連携       │
│  daemon (このリポ)    │ <─────────────  │   └─ PORTA business   │
│  ├─ UIA core         │                │       logic           │
│  ├─ WS client        │                └───────────────────────┘
│  └─ config           │
└──────────────────────┘
```

- daemon から PORTA に WebSocket を貼る (firewall 越しに楽)
- 受信: WeChat → daemon → WSS push → PORTA
- 送信: PORTA → WSS → daemon → WeChat (UIA で送信操作)
- daemon オフライン時の送信指示は PORTA 側の DO 内キューに溜まる

---

## 技術スタック

- **Python 3.11+** (型ヒント前提)
- **uv** (依存管理 / 仮想環境)
- **pywinauto** + **comtypes** (UI Automation)
- **websockets** (PORTA との接続)
- **httpx** (補助的な HTTP)
- **pydantic** (config / message schema)
- **loguru** または標準 logging (ログ)
- **pytest** (テスト)
- **pyinstaller** (将来の配布用、 Phase 1 では不要)

依存は `pyproject.toml` に固定、 `uv.lock` をコミット。 ハッシュ検証も有効にする。

---

## ディレクトリ構成

```
wechat-bridge-daemon/
├── pyproject.toml
├── uv.lock
├── README.md
├── CLAUDE.md                    # このファイル
├── .gitignore
├── src/
│   └── wechat_bridge/
│       ├── __init__.py
│       ├── __main__.py          # python -m wechat_bridge のエントリ
│       ├── wechat/              # UIA 操作のコア
│       │   ├── client.py        # WeChat ウィンドウへの接続
│       │   ├── reader.py        # メッセージ読み取り
│       │   ├── sender.py        # メッセージ送信
│       │   └── models.py        # Message / Contact 等の dataclass
│       ├── transport/           # PORTA との通信 (Phase 2 以降)
│       │   └── ws_client.py
│       ├── config.py            # 設定読み込み (pydantic)
│       └── cli.py               # 開発用 CLI
├── tests/
├── scripts/
│   ├── inspect_tree.py          # WeChat の UIA ツリーを dump する開発補助
│   └── manual_test.py           # 手動動作確認
└── config.example.toml
```

---

## フェーズ計画

技術リスクが集中している Phase 1 を最優先で潰す。 PORTA 連携を先に作らない。

### Phase 1: daemon 単体での動作確認 ★今ここ

PORTA は完全に無視。 ローカル CLI として完結させる。

**目標:**

1. WeChat ウィンドウを掴める
2. 特定のチャット (1on1 / グループ) を選択できる
3. そのチャットの直近 N 件のメッセージを取得できる
4. そのチャットに任意テキストを送信できる
5. 上記が **30 分〜数時間連続で動作しても安定** している

**この時点で「思ったより無理」が判明する可能性が一番高い。 PORTA 側に着手する前にここを潰す。**

詳細タスクは下記「Phase 1 の進め方」を参照。

### Phase 2: HTTP/WebSocket サーバ化 + 認証

- daemon にローカル HTTP サーバを生やす (FastAPI)
- 認証 token で保護
- 受信を Server-Sent Events か WebSocket で push
- まだ PORTA は繋がない

### Phase 3: PORTA 側エンドポイント (agent-workspace 側で実装)

- agent-workspace の porta アプリに `/wechat/ws` 追加
- Durable Object で daemon との WebSocket を保持
- 受信メッセージを raw のまま DB 保存
- 簡易管理画面で受信状況を可視化

### Phase 4: Claude 連携 (agent-workspace 側)

- 2 段フィルタ: Haiku で業務関連判定 → Sonnet で構造化抽出
- prompt caching で取引先辞書・スレッド履歴をキャッシュ
- 抽出結果に必ず根拠 (引用元 message ID + 理由) を付ける

### Phase 5: 送信フロー

- PORTA から daemon に送信指示 → 人間レビュー後に WeChat 送信
- 誤送信防止: 送信先 / 文面の最終確認 UI を必ず挟む

---

## Phase 1 の進め方 (このリポでまず着手する範囲)

### Step 1.1: 環境準備

- [ ] `pyproject.toml` 作成 (uv init)
- [ ] 依存追加: `pywinauto`, `comtypes`, `pydantic`, `loguru`
- [ ] `.gitignore` (Python 標準 + venv + ログ + config.toml)
- [ ] `config.example.toml` 作成 (WeChat の表示言語、 対象チャット名等)

### Step 1.2: WeChat の UIA ツリー観察

- [ ] `scripts/inspect_tree.py`: WeChat ウィンドウの UIA ツリーを pretty print する開発補助スクリプト
- [ ] WeChat を起動した状態で実行し、 以下を特定:
  - メインウィンドウのクラス名 / タイトル
  - チャット一覧 (左ペイン) の要素
  - 会話履歴 (中央ペイン) の要素
  - 入力欄の要素
  - 送信ボタンの要素
- [ ] 発見した selector を `wechat/locators.py` に定数化

**注意**: WeChat は内部的に Duilib (カスタム描画) を使っているため UIA ツリーが標準より粗い。 一部の要素は名前なしで、 位置・順序・親要素で特定する必要がある場合がある。 Microsoft 純正の `inspect.exe` も併用すること (WeChat 国際版 / 中国版 / バージョンで構造が違うので毎回確認)。

### Step 1.3: メッセージ読み取り

- [ ] `wechat/client.py`: WeChat ウィンドウへの接続 (起動済み前提)
- [ ] `wechat/reader.py`:
  - 指定したチャット名を左ペインから検索してクリック
  - 中央ペインに表示されている直近メッセージを取得
  - 各メッセージから「送信者・本文・タイムスタンプ (取得できれば)」を抽出
- [ ] `wechat/models.py`: `Message` dataclass
- [ ] `cli.py` に `read --chat "<name>" --limit 20` コマンドを追加

### Step 1.4: メッセージ送信

- [ ] `wechat/sender.py`:
  - 指定チャットを開く
  - 入力欄にテキストを入れる (改行のエスケープに注意: WeChat は Enter で送信、 Shift+Enter で改行)
  - 送信ボタンを押す or Enter 送信
- [ ] `cli.py` に `send --chat "<name>" --text "<message>"` コマンドを追加
- [ ] **必ず自分宛て / テスト用チャットでだけ動作確認**。 取引先には絶対に流さない

### Step 1.5: 安定性テスト

- [ ] 連続読み取りスクリプト: 1 分ごとに 1 時間読み取りを繰り返してエラー率を測る
- [ ] WeChat 側で別チャットを開いたり最小化したりした場合の挙動確認
- [ ] PC スリープ / WeChat 再起動からの復帰挙動

### Phase 1 完了の判定基準

- 1on1 と グループ両方で読み取り / 送信が動く
- 1 時間連続稼働でエラー率 5% 未満 (一時的な失敗は許容、 全死しないこと)
- 異常時のログから原因特定できる

---

## セキュリティ / 運用要件

### 必須

- **専用 Windows PC + 専用 WeChat アカウント**で稼働させる前提で設計する。 個人アカウント / 業務メイン PC では絶対に動かさない
- 依存パッケージは `uv.lock` でハッシュ込み pin
- **ログにメッセージ本文を出さない設定**を用意 (デフォルト masked、 開発時のみ明示的に有効化)
- 設定ファイル (`config.toml`) と認証 token は `.gitignore`、 リポにコミットしない
- WeChat のバージョン番号を起動時にログ出力 (壊れた時の切り分け用)

### 運用想定

- WeChat の自動アップデートは止めない方針 (止めると古いビルドのセキュリティリスク)。 代わりに **UI 変更で daemon が壊れたら都度直す**
- daemon は Windows サービス or タスクスケジューラで自動起動 (Phase 2 以降)
- 落ちたら自動再起動 (Phase 2 以降)
- WeChat 自体の QR ログインは人間が手動で行う (自動化しない)

### やらないこと (明示)

- ❌ DLL インジェクション
- ❌ プロセスメモリの読み取り
- ❌ ローカル SQLite (`Msg*.db`) の復号 / ダンプ
- ❌ WeChat の自動アップデート無効化
- ❌ 大量送信 / 短時間連投 (BAN リスク)
- ❌ ログイン情報の保存

---

## コーディング規約

- 型ヒント必須 (`pyright` or `mypy` strict)
- フォーマット: `ruff format`
- リント: `ruff check`
- 例外は握りつぶさない: UIA は予告なく `ElementNotFoundError` 等を投げてくるので、 失敗箇所が分かるロギングを徹底
- リトライは指数バックオフ + 最大回数を必ず設定
- UIA 操作の間に `time.sleep` を入れる場面は出てくるが、 マジックナンバーは `constants.py` にまとめる

---

## 関連リポ / ドキュメント

- **PORTA 側の連携実装**: `survaq/agent-workspace` の `teams/logistics/apps/porta/` 配下 (Phase 3 以降で実装)
- **agent-workspace のプラットフォーム概要**: `survaq/agent-workspace/shared/docs/platform-overview.md`

このリポ単独で完結する作業は Phase 1〜2 まで。 Phase 3 以降は agent-workspace 側との連動になる。

---

## Claude (このリポで作業する Claude Code セッション) への指示

1. **最初の指示**: ユーザから具体的なタスクが来るまで、 上記 Phase 1 の Step を順に進める前提で動く
2. **WeChat に対する操作は必ずテスト用チャットでのみ実行**。 ユーザの確認なく取引先 / 不明な相手のチャットに送信しない
3. **UIA ツリー観察 (`inspect_tree.py`) の出力は機密性が低いが、 実メッセージ本文は機密**。 ログやコミットに本文を残さない
4. **WeChat の挙動はバージョンで変わる**。 「以前動いていた selector」が動かなくなった時は、 まず `inspect.exe` で現状確認するようユーザに伝える
5. **メモリインジェクション系の手段を提案しない**。 機能不足が判明した場合は、 UI Automation の範囲で工夫するか、 ユーザに「この機能は UI Automation では困難」と報告する
6. PORTA 側の実装は **このリポでは触らない**。 agent-workspace 側で別途行う
