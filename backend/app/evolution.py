from __future__ import annotations

import json
import random
from pathlib import Path

import pandas as pd
from sklearn.ensemble import (
    GradientBoostingClassifier,
    GradientBoostingRegressor,
)

from app.data import get_price_history, list_tickers
from app.predict import FEATURE_COLS, _build_features


# ============================================================
# Evolution settings
# ============================================================

INITIAL_ACCURACY = 50.8
TEST_DAYS = 60
HISTORY_DAYS = 220

EVOLUTION_FILE = Path("evolution_history.json")
CHAMPION_FILE = Path("champion.json")


# ============================================================
# Initial champion
# ============================================================

DEFAULT_CHAMPION = {
    "generation": 0,
    "n_estimators": 200,
    "max_depth": 2,
    "learning_rate": 0.04,
    "min_samples_leaf": 4,
    "random_state": 42,
    "accuracy": INITIAL_ACCURACY,
}


# ============================================================
# Champion storage
# ============================================================

def load_champion() -> dict:

    if not CHAMPION_FILE.exists():
        save_champion(DEFAULT_CHAMPION.copy())
        return DEFAULT_CHAMPION.copy()

    try:
        return json.loads(
            CHAMPION_FILE.read_text()
        )
    except Exception:
        save_champion(DEFAULT_CHAMPION.copy())
        return DEFAULT_CHAMPION.copy()


def save_champion(champion: dict):

    CHAMPION_FILE.write_text(
        json.dumps(
            champion,
            indent=2,
        )
    )


# ============================================================
# Evolution history
# ============================================================

def load_history() -> list:

    if not EVOLUTION_FILE.exists():
        return []

    try:
        return json.loads(
            EVOLUTION_FILE.read_text()
        )
    except Exception:
        return []


def save_history(history: list):

    EVOLUTION_FILE.write_text(
        json.dumps(
            history,
            indent=2,
        )
    )


# ============================================================
# Mutate the current champion
# ============================================================

def create_candidate(champion: dict) -> dict:

    candidate = {
        "n_estimators": champion["n_estimators"],
        "max_depth": champion["max_depth"],
        "learning_rate": champion["learning_rate"],
        "min_samples_leaf": champion["min_samples_leaf"],
        "random_state": 42,
    }

    # Mutate 1–2 parameters
    mutation_count = random.choice([1, 2])

    parameters = [
        "n_estimators",
        "max_depth",
        "learning_rate",
        "min_samples_leaf",
    ]

    for parameter in random.sample(
        parameters,
        mutation_count,
    ):

        if parameter == "n_estimators":
            candidate[parameter] = random.choice(
                [100, 150, 200, 250, 300, 350]
            )

        elif parameter == "max_depth":
            candidate[parameter] = random.choice(
                [1, 2, 3, 4]
            )

        elif parameter == "learning_rate":
            candidate[parameter] = random.choice(
                [0.02, 0.03, 0.04, 0.05, 0.06, 0.08]
            )

        elif parameter == "min_samples_leaf":
            candidate[parameter] = random.choice(
                [2, 4, 6, 8, 10]
            )

    return candidate


# ============================================================
# Evaluate candidate
# ============================================================

def evaluate_candidate(candidate: dict) -> dict:

    total_correct = 0
    total_predictions = 0
    total_error = 0.0

    for ticker in list_tickers():

        raw = get_price_history(
            ticker,
            days=HISTORY_DAYS,
        )

        df = pd.DataFrame(raw)

        if len(df) < TEST_DAYS + 40:
            continue

        start_idx = len(df) - TEST_DAYS - 1

        for i in range(
            start_idx,
            len(df) - 1,
        ):

            train_slice = df.iloc[:i + 1]

            feat = _build_features(
                train_slice
            )

            train = feat.dropna(
                subset=FEATURE_COLS
                + [
                    "target",
                    "direction_target",
                ]
            ).copy()

            if len(train) < 40:
                continue

            # -----------------------------
            # Regression model
            # -----------------------------

            regressor = GradientBoostingRegressor(
                n_estimators=candidate[
                    "n_estimators"
                ],
                max_depth=candidate[
                    "max_depth"
                ],
                learning_rate=candidate[
                    "learning_rate"
                ],
                min_samples_leaf=candidate[
                    "min_samples_leaf"
                ],
                random_state=42,
            )

            regressor.fit(
                train[FEATURE_COLS],
                train["target"],
            )

            # -----------------------------
            # Classification model
            # -----------------------------

            classifier = GradientBoostingClassifier(
                n_estimators=candidate[
                    "n_estimators"
                ],
                max_depth=candidate[
                    "max_depth"
                ],
                learning_rate=candidate[
                    "learning_rate"
                ],
                min_samples_leaf=candidate[
                    "min_samples_leaf"
                ],
                random_state=42,
            )

            classifier.fit(
                train[FEATURE_COLS],
                train["direction_target"],
            )

            latest = feat.dropna(
                subset=FEATURE_COLS
            ).iloc[-1][FEATURE_COLS]

            X = latest.to_frame().T

            predicted_return = float(
                regressor.predict(X)[0]
            )

            predicted_direction = int(
                classifier.predict(X)[0]
            )

            today_close = float(
                df.iloc[i]["close"]
            )

            tomorrow_close = float(
                df.iloc[i + 1]["close"]
            )

            actual_direction = int(
                tomorrow_close > today_close
            )

            if (
                predicted_direction
                == actual_direction
            ):
                total_correct += 1

            total_predictions += 1

            predicted_close = (
                today_close
                * (1 + predicted_return)
            )

            error = (
                abs(
                    tomorrow_close
                    - predicted_close
                )
                / tomorrow_close
                * 100
            )

            total_error += error

    if total_predictions == 0:

        return {
            "accuracy": 0.0,
            "predictions": 0,
            "avg_error": 0.0,
        }

    return {
        "accuracy": round(
            100
            * total_correct
            / total_predictions,
            2,
        ),
        "predictions": total_predictions,
        "avg_error": round(
            total_error
            / total_predictions,
            2,
        ),
    }


# ============================================================
# Evolution cycle
# ============================================================

def evolve(experiments: int = 5):

    champion = load_champion()
    history = load_history()

    generation = (
        champion["generation"] + 1
    )

    print()
    print("=" * 60)
    print("AI EVOLUTION ENGINE V2")
    print("=" * 60)

    print(
        f"Current champion: "
        f"{champion['accuracy']:.2f}%"
    )

    print(
        f"Generation: {generation}"
    )

    print(
        f"Testing {experiments} mutations..."
    )

    best_candidate = None

    for experiment in range(
        1,
        experiments + 1,
    ):

        candidate = create_candidate(
            champion
        )

        print()
        print(
            f"Experiment "
            f"{experiment}/{experiments}"
        )

        print(
            "Mutation:",
            candidate,
        )

        result = evaluate_candidate(
            candidate
        )

        record = {
            "generation": generation,
            "candidate": candidate,
            "result": result,
        }

        history.append(record)

        print(
            f"Accuracy: "
            f"{result['accuracy']:.2f}%"
        )

        print(
            f"Average error: "
            f"{result['avg_error']:.2f}%"
        )

        if (
            best_candidate is None
            or result["accuracy"]
            > best_candidate["result"][
                "accuracy"
            ]
        ):
            best_candidate = record

    # ========================================================
    # Decide whether evolution succeeded
    # ========================================================

    print()
    print("=" * 60)
    print("EVOLUTION DECISION")
    print("=" * 60)

    if best_candidate is None:

        print("No valid candidate.")
        save_history(history)
        return

    best_accuracy = best_candidate[
        "result"
    ]["accuracy"]

    champion_accuracy = champion[
        "accuracy"
    ]

    print(
        f"Champion: "
        f"{champion_accuracy:.2f}%"
    )

    print(
        f"Best candidate: "
        f"{best_accuracy:.2f}%"
    )

    if best_accuracy > champion_accuracy:

        new_champion = (
            best_candidate["candidate"].copy()
        )

        new_champion[
            "generation"
        ] = generation

        new_champion[
            "accuracy"
        ] = best_accuracy

        new_champion[
            "avg_error"
        ] = best_candidate[
            "result"
        ]["avg_error"]

        save_champion(
            new_champion
        )

        print()
        print("✅ EVOLUTION SUCCESS")
        print(
            "New champion accepted."
        )

        print(
            f"Improvement: "
            f"+{best_accuracy - champion_accuracy:.2f}%"
        )

    else:

        print()
        print("❌ NO IMPROVEMENT")
        print(
            "Current champion retained."
        )

    save_history(history)

    print()
    print(
        "Champion saved to:"
    )
    print(
        CHAMPION_FILE
    )

    print(
        "History saved to:"
    )
    print(
        EVOLUTION_FILE
    )


if __name__ == "__main__":
    evolve(experiments=5)