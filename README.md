# Stock Trader Sim

AI を使ったペーパートレードシミュレーター。
日本株関連の米国上場銘柄（ETF・ADR）を対象に、1時間ごとにテクニカル分析を行い自動売買シグナルを生成します。
LLM プロバイダーは Anthropic Claude（デフォルト）または Azure OpenAI を選択できます。

## 対象銘柄

| ティッカー | 説明 |
|---|---|
| EWJ | iShares MSCI Japan ETF |
| DXJ | WisdomTree Japan Hedged Equity |
| TM | トヨタ自動車 |
| SONY | ソニーグループ |
| HMC | 本田技研工業 |
| NTDOY | 任天堂 |

## セットアップ

### 前提条件

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) インストール済み
- Anthropic API キー（デフォルト）または Azure OpenAI リソース

### インストール

```bash
# リポジトリに移動
cd stock_trader_sim

# 仮想環境の作成と依存関係のインストール
uv sync

# APIキーの設定
cp .env.example .env
# .env を編集して ANTHROPIC_API_KEY（または Azure OpenAI の設定）を入力
```

## 使い方

### 初回起動

```bash
uv run python main.py --init --budget 100000
```

`portfolio.json` を新規作成し、1時間ループを開始します。
`--budget` を省略した場合はデフォルト $10,000 で初期化します。

### 2回目以降の起動（ループ再開）

```bash
uv run python main.py
```

既存の `portfolio.json` をロードして取引ループを継続します。

### P&L 確認（ループなし）

```bash
uv run python main.py --status
```

現在の保有ポジション・損益をターミナルにリッチ表示します。

### グラフ表示

```bash
uv run python main.py --chart
```

P&L 折れ線グラフとポジション円グラフを表示し、`pnl_chart.png` / `positions_chart.png` として保存します。

## 自動実行フロー

```
起動 → ポートフォリオ読み込み
  └─ 毎時間:
      1. 対象銘柄のデータ取得（yfinance）
      2. テクニカル指標計算（RSI・MA5/20・MACD）
      3. LLM API に分析依頼（銘柄ごと）
      4. 推奨を表示 + 自動実行
         [BUY]  SONY 10株 @ $25.50
         [SELL] TM   5株 @ $185.00
         [HOLD] EWJ → スキップ
      5. portfolio.json を更新
      6. P&L サマリー表示
      7. pnl_chart.png を自動保存
```

## 取引ルール

| ルール | 内容 |
|---|---|
| 集中投資禁止 | 1銘柄への投資は総資産の最大 30% まで |
| ストップロス | 含み損 -5% で自動売却推奨 |
| 現金保持 | 現金が初期予算の 20% 以下なら新規 BUY 禁止 |

## ファイル構成

```
stock_trader_sim/
├── main.py           # CLI エントリポイント・スケジュールループ
├── analyzer.py       # LLM API への推奨リクエスト（Anthropic / Azure OpenAI）
├── data_fetcher.py   # yfinance データ取得・テクニカル指標計算
├── portfolio.py      # ポートフォリオ管理・永続化
├── chart.py          # matplotlib グラフ生成
├── config.py         # 設定・銘柄リスト・APIキー読み込み
├── pyproject.toml    # uv プロジェクト定義
├── .env.example      # APIキーテンプレート
├── portfolio.json    # 取引状態（自動生成）
├── pnl_chart.png     # P&L グラフ（自動生成）
└── positions_chart.png  # ポジション円グラフ（自動生成）
```

## 環境変数

`.env` ファイルに以下を設定してください：

```env
# --- Anthropic Claude（デフォルト）---
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-your-key-here

# --- Azure OpenAI に切り替える場合 ---
# LLM_PROVIDER=azure
# AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
# AZURE_OPENAI_API_KEY=your-azure-key
# AZURE_OPENAI_DEPLOYMENT=gpt-4o
# AZURE_OPENAI_API_VERSION=2024-02-01
```
