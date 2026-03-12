import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

DEFAULT_SYMBOLS = [
    "7203.T",  # トヨタ自動車    ~¥3,500
    "6758.T",  # ソニーグループ  ~¥3,500
    "7267.T",  # 本田技研工業    ~¥1,500
    "9984.T",  # ソフトバンクG  ~¥3,700
    "8306.T",  # 三菱UFJ銀行    ~¥2,700
    "7751.T",  # キヤノン        ~¥4,500
]

DEFAULT_BUDGET = 1_000_000
TRADING_UNIT = 100

PORTFOLIO_FILE = "portfolio.json"

# Trading rules
MAX_POSITION_PCT = 0.30   # Max 30% of portfolio in one symbol
STOP_LOSS_PCT = -0.05     # -5% stop loss
MIN_CASH_PCT = 0.20       # Don't BUY if cash < 20% of initial budget

CLAUDE_MODEL = "claude-sonnet-4-6"

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "anthropic")  # "anthropic" | "azure"

AZURE_OPENAI_ENDPOINT    = os.getenv("AZURE_OPENAI_ENDPOINT", "")
AZURE_OPENAI_API_KEY     = os.getenv("AZURE_OPENAI_API_KEY", "")
AZURE_OPENAI_DEPLOYMENT  = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o")
AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-01")
