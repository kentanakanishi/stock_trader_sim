import yfinance as yf
import pandas as pd
from ta.momentum import RSIIndicator
from ta.trend import MACD, SMAIndicator


def fetch_history(symbol: str, period: str = "1mo", interval: str = "1d") -> pd.DataFrame:
    """Fetch historical OHLCV data from Yahoo Finance."""
    ticker = yf.Ticker(symbol)
    df = ticker.history(period=period, interval=interval)
    if df.empty:
        raise ValueError(f"No data returned for {symbol}")
    df.index = df.index.tz_localize(None) if df.index.tzinfo else df.index
    return df


def get_current_price(symbol: str) -> float:
    """Get the latest closing price for a symbol."""
    ticker = yf.Ticker(symbol)
    hist = ticker.history(period="2d", interval="1d")
    if hist.empty:
        raise ValueError(f"No price data for {symbol}")
    return float(hist["Close"].iloc[-1])


def compute_indicators(df: pd.DataFrame) -> dict:
    """Compute technical indicators from a price DataFrame."""
    close = df["Close"]
    volume = df["Volume"]

    rsi = RSIIndicator(close=close, window=14)
    ma5 = SMAIndicator(close=close, window=5)
    ma20 = SMAIndicator(close=close, window=20)
    macd_obj = MACD(close=close)

    vol_change = volume.pct_change().iloc[-1] if len(volume) > 1 else 0.0

    current_price = float(close.iloc[-1])
    ma5_val = float(ma5.sma_indicator().iloc[-1])
    ma20_val = float(ma20.sma_indicator().iloc[-1])
    macd_val = float(macd_obj.macd().iloc[-1])
    macd_signal_val = float(macd_obj.macd_signal().iloc[-1])
    macd_diff = float(macd_obj.macd_diff().iloc[-1])
    rsi_val = float(rsi.rsi().iloc[-1])

    price_5d_ago = float(close.iloc[-6]) if len(close) >= 6 else float(close.iloc[0])
    price_change_5d = (current_price - price_5d_ago) / price_5d_ago * 100

    return {
        "symbol": df.index.name or "N/A",
        "current_price": round(current_price, 4),
        "rsi": round(rsi_val, 2),
        "ma5": round(ma5_val, 4),
        "ma20": round(ma20_val, 4),
        "macd": round(macd_val, 6),
        "macd_signal": round(macd_signal_val, 6),
        "macd_diff": round(macd_diff, 6),
        "volume_change_pct": round(float(vol_change) * 100, 2),
        "price_change_5d_pct": round(price_change_5d, 2),
    }
