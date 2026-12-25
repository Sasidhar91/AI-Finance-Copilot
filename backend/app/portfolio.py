"""
portfolio.py
------------
Standard portfolio performance & risk metrics — the "Portfolio Analysis"
objective. Deliberately uses plain formulas rather than a heavyweight
library (Riskfolio-Lib, pyfolio) so it's easy to explain line-by-line in
a demo Q&A.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.data import get_price_history

RISK_FREE_RATE = 0.04  # annualized, rough T-bill proxy


def _returns_frame(tickers: list[str], days: int = 180) -> pd.DataFrame:
    series = {}
    for t in tickers:
        hist = get_price_history(t, days=days)
        closes = pd.Series(
            [p["close"] for p in hist], index=[p["date"] for p in hist], name=t
        )
        series[t] = closes
    prices = pd.DataFrame(series).sort_index().dropna()
    returns = prices.pct_change().dropna()
    return prices, returns


def analyze_portfolio(tickers: list[str], weights: list[float] | None = None, days: int = 180) -> dict:
    tickers = [t.upper() for t in tickers]
    if weights is None:
        weights = [1 / len(tickers)] * len(tickers)
    weights = np.array(weights, dtype=float)
    weights = weights / weights.sum()  # normalize in case they don't sum to 1

    prices, returns = _returns_frame(tickers, days=days)

    port_daily_returns = returns[tickers].dot(weights)
    ann_return = float((1 + port_daily_returns.mean()) ** 252 - 1)
    ann_vol = float(port_daily_returns.std() * np.sqrt(252))
    sharpe = float((ann_return - RISK_FREE_RATE) / ann_vol) if ann_vol > 0 else 0.0

    cum = (1 + port_daily_returns).cumprod()
    running_max = cum.cummax()
    drawdown = (cum - running_max) / running_max
    max_drawdown = float(drawdown.min())

    per_asset = []
    for t, w in zip(tickers, weights):
        r = returns[t]
        a_ann_return = float((1 + r.mean()) ** 252 - 1)
        a_ann_vol = float(r.std() * np.sqrt(252))
        per_asset.append(
            {
                "ticker": t,
                "weight_pct": round(float(w) * 100, 1),
                "annualized_return_pct": round(a_ann_return * 100, 2),
                "annualized_volatility_pct": round(a_ann_vol * 100, 2),
            }
        )

    return {
        "tickers": tickers,
        "weights_pct": [round(float(w) * 100, 1) for w in weights],
        "annualized_return_pct": round(ann_return * 100, 2),
        "annualized_volatility_pct": round(ann_vol * 100, 2),
        "sharpe_ratio": round(sharpe, 2),
        "max_drawdown_pct": round(max_drawdown * 100, 2),
        "per_asset": per_asset,
        "cumulative_value": [
            {"date": d, "value": round(float(v), 4)} for d, v in cum.items()
        ],
        "risk_level": _risk_label(ann_vol),
    }


def _risk_label(ann_vol: float) -> str:
    if ann_vol < 0.15:
        return "Low"
    if ann_vol < 0.30:
        return "Moderate"
    if ann_vol < 0.50:
        return "High"
    return "Very High"
