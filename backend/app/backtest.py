from __future__ import annotations

import pandas as pd

from sklearn.ensemble import GradientBoostingRegressor

from app.data import get_price_history, list_tickers
from app.feedback import init_db, log_prediction, resolve_prediction
from app.predict import FEATURE_COLS, _build_features, build_direction_model


def seed_ticker(
    ticker: str,
    history_days: int = 220,
    backtest_days: int = 60,
) -> int:
    raw = get_price_history(ticker, days=history_days)
    df = pd.DataFrame(raw)

    if len(df) < backtest_days + 40:
        backtest_days = max(10, len(df) - 40)

    count = 0
    start_idx = len(df) - backtest_days - 1

    for i in range(start_idx, len(df) - 1):
        # Only use information available up to this point.
        train_slice = df.iloc[: i + 1]

        feat = _build_features(train_slice)

        train = feat.dropna(
            subset=FEATURE_COLS + ["target", "direction_target"]
        ).copy()

        if len(train) < 40:
            continue

        # -----------------------------
        # Regression model
        # -----------------------------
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

        # -----------------------------
        # Classification model
        # -----------------------------
        classifier = build_direction_model()

        classifier.fit(
            train[FEATURE_COLS],
            train["direction_target"],
        )

        # Latest row = information available before next day.
        last_row = feat.dropna(
            subset=FEATURE_COLS
        ).iloc[-1][FEATURE_COLS]

        if last_row.isnull().any():
            continue

        # Regression prediction
        predicted_return = float(
            regressor.predict(last_row.to_frame().T)[0]
        )

        last_close = float(
            train_slice["close"].iloc[-1]
        )

        predicted_close = round(
            last_close * (1 + predicted_return),
            2,
        )

        # Classification prediction
        class_prediction = int(
            classifier.predict(last_row.to_frame().T)[0]
        )

        probabilities = classifier.predict_proba(
            last_row.to_frame().T
        )[0]

        # Find probability belonging to predicted class.
        class_probabilities = {
            int(cls): float(prob)
            for cls, prob in zip(
                classifier.classes_,
                probabilities,
            )
        }

        confidence = round(
            class_probabilities.get(class_prediction, 0.5) * 100,
            1,
        )

        direction = (
            "up"
            if class_prediction == 1
            else "down"
        )

        # The next day is completely unseen by the training data.
        prediction_date = df.iloc[i + 1]["date"]

        actual_close = float(
            df.iloc[i + 1]["close"]
        )

        log_prediction(
            ticker,
            prediction_date,
            predicted_close,
            direction,
            confidence=confidence,
        )

        resolve_prediction(
            ticker,
            prediction_date,
            actual_close,
            prior_close=last_close,
        )

        count += 1

    return count


def seed_all(backtest_days: int = 60) -> dict:
    init_db()

    results = {}

    for ticker in list_tickers():
        results[ticker] = seed_ticker(
            ticker,
            backtest_days=backtest_days,
        )

    return results


if __name__ == "__main__":
    print(seed_all())
