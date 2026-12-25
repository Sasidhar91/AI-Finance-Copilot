from __future__ import annotations

import numpy as np
import pandas as pd

from sklearn.ensemble import (
    GradientBoostingClassifier,
    GradientBoostingRegressor,
)

from app.data import get_price_history


def _build_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    close = df["close"]

    # Basic returns
    df["return_1d"] = close.pct_change()
    df["return_3d"] = close.pct_change(3)
    df["return_5d"] = close.pct_change(5)
    df["return_10d"] = close.pct_change(10)

    # Moving averages
    df["ma_5"] = close.rolling(5).mean()
    df["ma_10"] = close.rolling(10).mean()
    df["ma_20"] = close.rolling(20).mean()

    # Moving-average relationships
    df["ma_ratio"] = df["ma_5"] / df["ma_20"] - 1
    df["price_ma20_ratio"] = close / df["ma_20"] - 1

    # Volatility
    df["vol_5"] = df["return_1d"].rolling(5).std()
    df["vol_10"] = df["return_1d"].rolling(10).std()
    df["vol_20"] = df["return_1d"].rolling(20).std()

    # Momentum
    df["momentum_5"] = close / close.shift(5) - 1
    df["momentum_10"] = close / close.shift(10) - 1
    df["momentum_20"] = close / close.shift(20) - 1

    # RSI
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    df["rsi"] = 100 - (100 / (1 + rs))

    # MACD
    ema_12 = close.ewm(span=12, adjust=False).mean()
    ema_26 = close.ewm(span=26, adjust=False).mean()

    df["macd"] = ema_12 - ema_26
    df["macd_signal"] = df["macd"].ewm(span=9, adjust=False).mean()
    df["macd_hist"] = df["macd"] - df["macd_signal"]

    # Bollinger Bands
    bb_mid = close.rolling(20).mean()
    bb_std = close.rolling(20).std()

    df["bb_upper"] = bb_mid + 2 * bb_std
    df["bb_lower"] = bb_mid - 2 * bb_std

    band_width = (df["bb_upper"] - df["bb_lower"]).replace(0, np.nan)

    df["bb_position"] = (
        (close - df["bb_lower"]) / band_width
    )

    # Trend strength
    df["trend_strength"] = (
        df["ma_5"] / df["ma_20"] - 1
    )

    # Target: next trading day's return
    df["target"] = close.shift(-1) / close - 1

    # Classification target: next day up/down
    df["direction_target"] = (df["target"] > 0).astype(int)

    return df


FEATURE_COLS = [
    "return_1d",
    "return_3d",
    "return_5d",
    "return_10d",
    "ma_ratio",
    "price_ma20_ratio",
    "vol_5",
    "vol_10",
    "vol_20",
    "momentum_5",
    "momentum_10",
    "momentum_20",
    "rsi",
    "macd",
    "macd_signal",
    "macd_hist",
    "bb_position",
    "trend_strength",
]


def predict_next_close(ticker: str, history_days: int = 180) -> dict:
    """
    Train regression + classification models on historical data
    and predict the next trading day's return and direction.
    """

    raw = get_price_history(ticker, days=history_days)

    if not raw:
        raise ValueError(f"No price history available for {ticker}")

    df = pd.DataFrame(raw)

    if len(df) < 60:
        raise ValueError(
            f"Not enough history to train a model for {ticker}"
        )

    feat = _build_features(df)

    train = feat.dropna(
        subset=FEATURE_COLS + ["target", "direction_target"]
    ).copy()

    if len(train) < 40:
        raise ValueError(
            f"Not enough usable history to train a model for {ticker}"
        )

    # ---------------------------------------------------------
    # Regression model: predicts magnitude of next-day return
    # ---------------------------------------------------------

    regressor = GradientBoostingRegressor(
        n_estimators=200,
        max_depth=2,
        learning_rate=0.04,
        min_samples_leaf=4,
        random_state=42,
    )

    regressor.fit(
        train[FEATURE_COLS],
        train["target"],
    )

    # ---------------------------------------------------------
    # Classification model: predicts up/down
    # ---------------------------------------------------------

    classifier = GradientBoostingClassifier(
        n_estimators=150,
        max_depth=2,
        learning_rate=0.04,
        min_samples_leaf=4,
        random_state=42,
    )

    classifier.fit(
        train[FEATURE_COLS],
        train["direction_target"],
    )

    # Latest row is the point we want to forecast
    latest = feat.dropna(
        subset=FEATURE_COLS
    ).iloc[[-1]]

    # Regression prediction
    regression_return = float(
        regressor.predict(latest[FEATURE_COLS])[0]
    )

    # Classification probabilities
    probabilities = classifier.predict_proba(
        latest[FEATURE_COLS]
    )[0]

    down_probability = float(probabilities[0])
    up_probability = float(probabilities[1])

    # Direction comes from classifier
    direction = "up" if up_probability >= down_probability else "down"

    # Use the classifier direction to stabilize the regression output.
    # Keep the regression magnitude but prevent it from contradicting
    # a strong classification signal.
    predicted_return = regression_return

    if direction == "up" and predicted_return < 0:
        predicted_return = abs(predicted_return) * 0.5

    elif direction == "down" and predicted_return > 0:
        predicted_return = -abs(predicted_return) * 0.5

    last_close = float(df["close"].iloc[-1])

    predicted_close = round(
        last_close * (1 + predicted_return),
        2,
    )

    # Model-based directional confidence.
    # This is a probability estimate from the classifier,
    # not a guarantee that the prediction will be correct.
    confidence = round(
        max(up_probability, down_probability) * 100,
        1,
    )

    return {
        "ticker": ticker.upper(),
        "history": raw,
        "last_close": last_close,
        "predicted_close": predicted_close,
        "predicted_return_pct": round(
            predicted_return * 100,
            2,
        ),
        "direction": direction,
        "confidence": confidence,
        "prediction_date": _next_trading_day(
            raw[-1]["date"]
        ),
    }


def _next_trading_day(date_str: str) -> str:
    d = pd.Timestamp(date_str) + pd.Timedelta(days=1)

    while d.weekday() >= 5:
        d += pd.Timedelta(days=1)

    return d.date().isoformat()