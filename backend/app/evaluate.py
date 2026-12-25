from __future__ import annotations

import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor

from app.data import get_price_history, list_tickers
from app.predict import FEATURE_COLS, _build_features, build_direction_model


def evaluate_ticker(
    ticker: str,
    history_days: int = 220,
    test_days: int = 60,
):
    raw = get_price_history(ticker, days=history_days)
    df = pd.DataFrame(raw)

    if len(df) < test_days + 40:
        return None

    start_idx = len(df) - test_days - 1

    correct = 0
    total = 0
    errors = []

    for i in range(start_idx, len(df) - 1):

        # Data available before the prediction day
        train_slice = df.iloc[:i + 1]

        feat = _build_features(train_slice)

        train = feat.dropna(
            subset=FEATURE_COLS + ["target", "direction_target"]
        ).copy()

        if len(train) < 40:
            continue

        # Regression model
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

        # Classification model
        classifier = build_direction_model()

        classifier.fit(
            train[FEATURE_COLS],
            train["direction_target"],
        )

        latest = feat.dropna(
            subset=FEATURE_COLS
        ).iloc[-1][FEATURE_COLS]

        X = latest.to_frame().T

        # Model prediction
        predicted_return = float(
            regressor.predict(X)[0]
        )

        predicted_direction = int(
            classifier.predict(X)[0]
        )

        # Actual next-day movement
        today_close = float(
            df.iloc[i]["close"]
        )

        tomorrow_close = float(
            df.iloc[i + 1]["close"]
        )

        actual_direction = int(
            tomorrow_close > today_close
        )

        if predicted_direction == actual_direction:
            correct += 1

        total += 1

        predicted_close = today_close * (
            1 + predicted_return
        )

        error_pct = abs(
            tomorrow_close - predicted_close
        ) / tomorrow_close * 100

        errors.append(error_pct)

    if total == 0:
        return None

    return {
        "accuracy": 100 * correct / total,
        "total": total,
        "correct": correct,
        "avg_error": sum(errors) / len(errors),
    }


def main():
    print("\nCURRENT MODEL - CLEAN 60-DAY BACKTEST")
    print("=" * 50)

    total_correct = 0
    total_predictions = 0
    all_errors = []

    for ticker in list_tickers():
        result = evaluate_ticker(ticker)

        if result is None:
            print(f"{ticker}: not enough data")
            continue

        print(
            f"{ticker:5} -> "
            f"{result['accuracy']:.1f}% accuracy | "
            f"{result['correct']}/{result['total']} correct | "
            f"avg error {result['avg_error']:.2f}%"
        )

        total_correct += result["correct"]
        total_predictions += result["total"]

        all_errors.append(
            result["avg_error"] * result["total"]
        )

    if total_predictions:
        overall_accuracy = (
            100 * total_correct / total_predictions
        )

        overall_error = (
            sum(all_errors) / total_predictions
        )

        print("=" * 50)
        print(
            f"OVERALL -> "
            f"{overall_accuracy:.1f}% accuracy | "
            f"{total_correct}/{total_predictions} correct | "
            f"avg error {overall_error:.2f}%"
        )


if __name__ == "__main__":
    main()
