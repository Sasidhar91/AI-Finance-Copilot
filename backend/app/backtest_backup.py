"""
backtest.py
-----------
Seeds the feedback loop with historical predictions so the "accuracy over
time" chart already has a believable trend the moment you start the demo,
instead of a flat empty line. This is the single most important file for
making the self-evolving story land in a live hackathon demo.

For each ticker, we walk through its history day by day starting partway
in, train the model on data available "as of" that day only (no
look-ahead), predict the next day, then immediately resolve it against
what actually happened — exactly like the live loop, just compressed
into a fast batch run instead of waiting for real calendar days.
"""

from __future__ import annotations

import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor

from app.data import get_price_history, list_tickers
from app.feedback import init_db, log_prediction, resolve_prediction
from app.predict import FEATURE_COLS, _build_features


def seed_ticker(ticker: str, history_days: int = 220, backtest_days: int = 60) -> int:
    raw = get_price_history(ticker, days=history_days)
    df = pd.DataFrame(raw)
    if len(df) < backtest_days + 40:
        backtest_days = max(10, len(df) - 40)

    count = 0
    start_idx = len(df) - backtest_days - 1

    for i in range(start_idx, len(df) - 1):
        train_slice = df.iloc[: i + 1]
        feat = _build_features(train_slice)
        train = feat.dropna(subset=FEATURE_COLS + ["target"])
        if len(train) < 30:
            continue

        model = GradientBoostingRegressor(
            n_estimators=100, max_depth=2, learning_rate=0.08, random_state=42
        )
        model.fit(train[FEATURE_COLS], train["target"])

        last_row = feat.iloc[[-1]][FEATURE_COLS]
        if last_row.isnull().any(axis=None):
            continue
        predicted_return = float(model.predict(last_row)[0])
        last_close = float(train_slice["close"].iloc[-1])
        predicted_close = round(last_close * (1 + predicted_return), 2)
        direction = "up" if predicted_return > 0 else "down"

        prediction_date = df.iloc[i + 1]["date"]
        actual_close = float(df.iloc[i + 1]["close"])

        log_prediction(ticker, prediction_date, predicted_close, direction, confidence=50)
        resolve_prediction(ticker, prediction_date, actual_close, prior_close=last_close)
        count += 1

    return count


def seed_all(backtest_days: int = 60) -> dict:
    init_db()
    results = {}
    for t in list_tickers():
        results[t] = seed_ticker(t, backtest_days=backtest_days)
    return results


if __name__ == "__main__":
    print(seed_all())
