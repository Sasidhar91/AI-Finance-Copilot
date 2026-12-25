"""
data.py
-------
Provides historical price data for a ticker.

Two modes:
1. Real data via yfinance (used automatically if the package is installed
   and the machine has internet access — this is what you'll use once you
   run this locally / deploy it).
2. Synthetic data via a seeded geometric Brownian motion model — used as a
   fallback so the whole app runs and demos deterministically even with
   zero internet access (e.g. during development in a sandbox, or as a
   safety net if the live demo wifi dies).

Every ticker's synthetic series is seeded from its name, so the same
ticker always produces the same "history" — predictions are reproducible
run to run, which matters for a judged demo.
"""

from __future__ import annotations

import hashlib
import math
import random
from dataclasses import dataclass
from datetime import datetime, timedelta

TICKERS = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA", "NVDA"]

# Rough starting price + annualized drift/vol per synthetic ticker, so each
# one has a distinct, plausible "personality" instead of all looking alike.
_TICKER_PROFILE = {
    "AAPL":  {"start": 190.0, "drift": 0.12, "vol": 0.24},
    "MSFT":  {"start": 420.0, "drift": 0.14, "vol": 0.22},
    "GOOGL": {"start": 175.0, "drift": 0.10, "vol": 0.27},
    "AMZN":  {"start": 185.0, "drift": 0.15, "vol": 0.30},
    "TSLA":  {"start": 250.0, "drift": 0.05, "vol": 0.55},
    "NVDA":  {"start": 130.0, "drift": 0.35, "vol": 0.45},
}


@dataclass
class PricePoint:
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: int


def _seeded_rng(ticker: str) -> random.Random:
    seed = int(hashlib.sha256(ticker.encode()).hexdigest(), 16) % (2**32)
    return random.Random(seed)


def _generate_synthetic_series(ticker: str, days: int = 260) -> list[PricePoint]:
    """Geometric Brownian motion price path, seeded per-ticker."""
    profile = _TICKER_PROFILE.get(ticker, {"start": 100.0, "drift": 0.08, "vol": 0.30})
    rng = _seeded_rng(ticker)

    dt = 1 / 252  # one trading day, annualized
    drift = profile["drift"]
    vol = profile["vol"]

    price = profile["start"]
    today = datetime.utcnow().date()
    points: list[PricePoint] = []

    # Walk backwards from "today" so the most recent point is ~today,
    # then reverse so the series is chronological.
    raw_prices = [price]
    for _ in range(days):
        shock = rng.gauss(0, 1)

        # Modest momentum persistence for realistic synthetic trends
        trend_signal = 0.0
        if len(raw_prices) >= 3:
            r1 = math.log(raw_prices[-1] / raw_prices[-2])
            r2 = math.log(raw_prices[-2] / raw_prices[-3])
            trend_signal = 0.25 * (r1 + r2)

        ret = (
            (drift - 0.5 * vol**2) * dt
            + trend_signal
            + vol * math.sqrt(dt) * shock
        )

        price = max(price * math.exp(ret), 0.5)
        raw_prices.append(price)

    raw_prices.reverse()

    for i, close in enumerate(raw_prices):
        day_offset = len(raw_prices) - 1 - i
        date = today - timedelta(days=day_offset)
        # Skip weekends to look like real trading data
        if date.weekday() >= 5:
            continue
        daily_vol = close * profile["vol"] * math.sqrt(1 / 252)
        open_ = close + rng.uniform(-daily_vol, daily_vol) * 0.5
        high = max(open_, close) + abs(rng.gauss(0, daily_vol * 0.4))
        low = min(open_, close) - abs(rng.gauss(0, daily_vol * 0.4))
        volume = int(rng.uniform(2_000_000, 40_000_000))
        points.append(
            PricePoint(
                date=date.isoformat(),
                open=round(open_, 2),
                high=round(high, 2),
                low=round(max(low, 0.1), 2),
                close=round(close, 2),
                volume=volume,
            )
        )

    return points


def get_price_history(ticker: str, days: int = 180) -> list[dict]:
    """
    Returns a list of {date, open, high, low, close, volume} dicts,
    oldest first. Tries real data first, falls back to synthetic.
    """
    ticker = ticker.upper()

    try:
        import yfinance as yf  # optional dependency, only used if available

        hist = yf.Ticker(ticker).history(period=f"{days}d", timeout=5)
        if not hist.empty:
            records = []
            for date, row in hist.iterrows():
                records.append(
                    {
                        "date": date.date().isoformat(),
                        "open": round(float(row["Open"]), 2),
                        "high": round(float(row["High"]), 2),
                        "low": round(float(row["Low"]), 2),
                        "close": round(float(row["Close"]), 2),
                        "volume": int(row["Volume"]),
                    }
                )
            return records
    except Exception:
        # No internet, package missing, bad ticker, rate-limited, etc.
        # Silently fall back to synthetic data — the app should never crash
        # because of a network hiccup during a live demo.
        pass

    points = _generate_synthetic_series(ticker, days=days)
    return [p.__dict__ for p in points]


def get_latest_price(ticker: str) -> float:
    """Fetch the latest available intraday price, falling back to daily history."""
    try:
        import yfinance as yf

        hist = yf.Ticker(ticker.upper()).history(period="1d", interval="1m", timeout=5)
        if not hist.empty:
            return round(float(hist["Close"].dropna().iloc[-1]), 2)
    except Exception:
        pass
    history = get_price_history(ticker, days=5)
    if not history:
        raise ValueError(f"No price data available for {ticker}")
    return float(history[-1]["close"])


def list_tickers() -> list[str]:
    return TICKERS
