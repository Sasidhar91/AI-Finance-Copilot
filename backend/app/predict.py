from __future__ import annotations

import numpy as np
import pandas as pd
import threading
import time

from sklearn.ensemble import (
    GradientBoostingRegressor,
    HistGradientBoostingClassifier,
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


def build_direction_model():
    """Build the direction classifier selected by the real-price walk-forward."""
    return HistGradientBoostingClassifier(
        max_iter=100,
        max_leaf_nodes=7,
        l2_regularization=2,
        learning_rate=0.05,
        random_state=42,
    )


_prediction_cache: dict[tuple[str, int], tuple[float, dict]] = {}
_prediction_cache_lock = threading.Lock()
_PREDICTION_CACHE_SECONDS = 300


def predict_next_close(ticker: str, history_days: int = 180) -> dict:
    """Return a short-lived cached forecast to avoid duplicate model fitting."""
    key = (ticker.strip().upper(), history_days)
    now = time.monotonic()
    with _prediction_cache_lock:
        cached = _prediction_cache.get(key)
        if cached and now - cached[0] < _PREDICTION_CACHE_SECONDS:
            return cached[1]
        result = _compute_prediction(*key)
        _prediction_cache[key] = (time.monotonic(), result)
        # Keep the process cache bounded if users search many different symbols.
        if len(_prediction_cache) > 32:
            oldest = min(_prediction_cache, key=lambda item: _prediction_cache[item][0])
            _prediction_cache.pop(oldest, None)
        return result


def _compute_prediction(ticker: str, history_days: int = 180) -> dict:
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

    classifier = build_direction_model()

    classifier.fit(
        train[FEATURE_COLS],
        train["direction_target"],
    )
    # Model feature importance
    # This shows which input features were most influential
    # to the trained models overall.

    regressor_importance = dict(
        zip(
            FEATURE_COLS,
            regressor.feature_importances_,
        )
    )

    importance_rows = train.tail(60)
    baseline_score = classifier.score(
        importance_rows[FEATURE_COLS],
        importance_rows["direction_target"],
    )
    importance_rng = np.random.default_rng(42)
    classifier_importance = {}
    for feature in FEATURE_COLS:
        score_drops = []
        for _ in range(3):
            shuffled = importance_rows[FEATURE_COLS].copy()
            shuffled[feature] = importance_rng.permutation(shuffled[feature].to_numpy())
            score_drops.append(
                baseline_score
                - classifier.score(shuffled, importance_rows["direction_target"])
            )
        classifier_importance[feature] = float(np.mean(score_drops))

    combined_importance = {}

    for feature in FEATURE_COLS:
        combined_importance[feature] = float(
        round(
            (
                regressor_importance[feature]
                + classifier_importance[feature]
            ) / 2,
            4,
        )
    )

    # Highest importance first
    combined_importance = dict(
        sorted(
            combined_importance.items(),
            key=lambda item: item[1],
            reverse=True,
        )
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

    class_probabilities = {
        int(label): float(probability)
        for label, probability in zip(classifier.classes_, probabilities)
    }
    down_probability = class_probabilities.get(0, 0.0)
    up_probability = class_probabilities.get(1, 0.0)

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

        # Explainability
        "feature_importance": combined_importance,
    }


def _next_trading_day(date_str: str) -> str:
    d = pd.Timestamp(date_str) + pd.Timedelta(days=1)

    while d.weekday() >= 5:
        d += pd.Timedelta(days=1)

    return d.date().isoformat()
