from __future__ import annotations

from typing import Any

import pandas as pd

from app.data import get_price_history
from app.predict import predict_next_close, _build_features


def _safe_float(value: Any) -> float | None:
    """Convert a value to float safely."""
    try:
        if pd.isna(value):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _signal(value: float | None, positive: str, negative: str) -> str:
    """Convert a numeric signal into a readable label."""
    if value is None:
        return "Unavailable"

    if value > 0:
        return positive

    if value < 0:
        return negative

    return "Neutral"


def generate_analysis(
    ticker: str,
    history_days: int = 180,
) -> dict:
    """
    Generate a structured, explainable analysis.

    The prediction itself comes from predict_next_close().
    The explanation is based on the same technical features
    used by the prediction pipeline.
    """

    ticker = ticker.upper()

    # ---------------------------------------------------------
    # Get prediction from existing ML pipeline
    # ---------------------------------------------------------

    prediction = predict_next_close(
        ticker,
        history_days=history_days,
    )

    # ---------------------------------------------------------
    # Get the same historical data used for analysis
    # ---------------------------------------------------------

    raw = get_price_history(
        ticker,
        days=history_days,
    )

    if not raw:
        raise ValueError(
            f"No price history available for {ticker}"
        )

    df = pd.DataFrame(raw)

    features = _build_features(df)

    latest = features.dropna(
        subset=[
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
    )

    if latest.empty:
        raise ValueError(
            f"Not enough usable data to analyze {ticker}"
        )

    row = latest.iloc[-1]

    # ---------------------------------------------------------
    # Extract indicators
    # ---------------------------------------------------------

    indicators = {
        "return_1d": _safe_float(row["return_1d"]),
        "return_3d": _safe_float(row["return_3d"]),
        "return_5d": _safe_float(row["return_5d"]),
        "return_10d": _safe_float(row["return_10d"]),

        "ma_ratio": _safe_float(row["ma_ratio"]),
        "price_ma20_ratio": _safe_float(
            row["price_ma20_ratio"]
        ),

        "vol_5": _safe_float(row["vol_5"]),
        "vol_10": _safe_float(row["vol_10"]),
        "vol_20": _safe_float(row["vol_20"]),

        "momentum_5": _safe_float(row["momentum_5"]),
        "momentum_10": _safe_float(row["momentum_10"]),
        "momentum_20": _safe_float(row["momentum_20"]),

        "rsi": _safe_float(row["rsi"]),

        "macd": _safe_float(row["macd"]),
        "macd_signal": _safe_float(
            row["macd_signal"]
        ),
        "macd_hist": _safe_float(
            row["macd_hist"]
        ),

        "bb_position": _safe_float(
            row["bb_position"]
        ),

        "trend_strength": _safe_float(
            row["trend_strength"]
        ),
    }

    # ---------------------------------------------------------
    # Technical interpretation
    # ---------------------------------------------------------

    reasons: list[str] = []
    warnings: list[str] = []

    bullish_signals = 0
    bearish_signals = 0

    # Moving average relationship
    ma_ratio = indicators["ma_ratio"]

    if ma_ratio is not None:

        if ma_ratio > 0.01:
            bullish_signals += 1
            reasons.append(
                "The short-term moving average is above "
                "the 20-day moving average."
            )

        elif ma_ratio < -0.01:
            bearish_signals += 1
            reasons.append(
                "The short-term moving average is below "
                "the 20-day moving average."
            )

        else:
            reasons.append(
                "The moving-average relationship is relatively neutral."
            )

    # Price vs MA20
    price_ma20 = indicators["price_ma20_ratio"]

    if price_ma20 is not None:

        if price_ma20 > 0.01:
            bullish_signals += 1
            reasons.append(
                "Price is above its 20-day moving average."
            )

        elif price_ma20 < -0.01:
            bearish_signals += 1
            reasons.append(
                "Price is below its 20-day moving average."
            )

    # Momentum
    momentum_10 = indicators["momentum_10"]

    if momentum_10 is not None:

        if momentum_10 > 0.01:
            bullish_signals += 1
            reasons.append(
                "Medium-term momentum is positive."
            )

        elif momentum_10 < -0.01:
            bearish_signals += 1
            reasons.append(
                "Medium-term momentum is negative."
            )

    # RSI
    rsi = indicators["rsi"]

    rsi_state = "Unavailable"

    if rsi is not None:

        if rsi >= 70:
            rsi_state = "Overbought"
            warnings.append(
                "RSI is above 70, indicating potentially "
                "overbought conditions."
            )

        elif rsi <= 30:
            rsi_state = "Oversold"
            warnings.append(
                "RSI is below 30, indicating potentially "
                "oversold conditions."
            )

        elif rsi >= 55:
            rsi_state = "Bullish momentum"
            bullish_signals += 1

        elif rsi <= 45:
            rsi_state = "Bearish momentum"
            bearish_signals += 1

        else:
            rsi_state = "Neutral"

    # MACD
    macd_hist = indicators["macd_hist"]

    macd_state = "Unavailable"

    if macd_hist is not None:

        if macd_hist > 0:
            bullish_signals += 1
            macd_state = "Bullish"
            reasons.append(
                "MACD histogram is positive."
            )

        elif macd_hist < 0:
            bearish_signals += 1
            macd_state = "Bearish"
            reasons.append(
                "MACD histogram is negative."
            )

        else:
            macd_state = "Neutral"

    # Bollinger position
    bb_position = indicators["bb_position"]

    bb_state = "Unavailable"

    if bb_position is not None:

        if bb_position > 0.8:
            bb_state = "Upper-band region"
            warnings.append(
                "Price is relatively close to the upper "
                "Bollinger Band."
            )

        elif bb_position < 0.2:
            bb_state = "Lower-band region"
            warnings.append(
                "Price is relatively close to the lower "
                "Bollinger Band."
            )

        else:
            bb_state = "Middle range"

    # Trend strength
    trend_strength = indicators["trend_strength"]

    if trend_strength is not None:

        if trend_strength > 0.02:
            bullish_signals += 1

        elif trend_strength < -0.02:
            bearish_signals += 1

    # Volatility
    vol_20 = indicators["vol_20"]

    volatility_state = "Unavailable"

    if vol_20 is not None:

        if vol_20 > 0.03:
            volatility_state = "High"
            warnings.append(
                "Recent volatility is relatively high, "
                "which increases prediction uncertainty."
            )

        elif vol_20 > 0.015:
            volatility_state = "Moderate"

        else:
            volatility_state = "Low"

    # ---------------------------------------------------------
    # Overall technical bias
    # ---------------------------------------------------------

    if bullish_signals > bearish_signals:
        technical_bias = "Bullish"

    elif bearish_signals > bullish_signals:
        technical_bias = "Bearish"

    else:
        technical_bias = "Neutral"

    # ---------------------------------------------------------
    # Model prediction
    # ---------------------------------------------------------

    direction = prediction["direction"]

    predicted_return = float(
        prediction["predicted_return_pct"]
    )

    confidence = float(
        prediction["confidence"]
    )

    # ---------------------------------------------------------
    # Risk level
    # ---------------------------------------------------------

    if confidence >= 70 and volatility_state != "High":
        risk_level = "Moderate"

    elif confidence >= 55:
        risk_level = "Moderate-High"

    else:
        risk_level = "High"

    if volatility_state == "High":
        risk_level = "High"

    # ---------------------------------------------------------
    # Generate summary
    # ---------------------------------------------------------

    if direction == "up":
        summary = (
            f"The model currently favors an upward move "
            f"for {ticker}, with an estimated return of "
            f"{predicted_return:.2f}%."
        )

    else:
        summary = (
            f"The model currently favors a downward move "
            f"for {ticker}, with an estimated return of "
            f"{predicted_return:.2f}%."
        )

    # ---------------------------------------------------------
    # Final structured report
    # ---------------------------------------------------------

    return {
        "ticker": ticker,

        "prediction": {
            "direction": direction,
            "confidence_pct": confidence,
            "last_close": prediction["last_close"],
            "predicted_close": prediction[
                "predicted_close"
            ],
            "predicted_return_pct": predicted_return,
            "prediction_date": prediction[
                "prediction_date"
            ],
        },

        "technical_analysis": {
            "bias": technical_bias,
            "bullish_signals": bullish_signals,
            "bearish_signals": bearish_signals,

            "rsi": rsi,
            "rsi_state": rsi_state,

            "macd": indicators["macd"],
            "macd_signal": indicators[
                "macd_signal"
            ],
            "macd_hist": macd_hist,
            "macd_state": macd_state,

            "price_ma20_ratio": price_ma20,
            "ma_ratio": ma_ratio,

            "momentum_5": indicators[
                "momentum_5"
            ],
            "momentum_10": indicators[
                "momentum_10"
            ],
            "momentum_20": indicators[
                "momentum_20"
            ],

            "bollinger_position": bb_position,
            "bollinger_state": bb_state,

            "trend_strength": trend_strength,

            "volatility_20": vol_20,
            "volatility_state": volatility_state,
        },

        "evidence": {
            "supporting_factors": reasons,
            "warnings": warnings,
        },

        "risk": {
            "level": risk_level,
            "volatility": volatility_state,
        },

        "summary": summary,

        "model": {
            "type": "Gradient Boosting regression + classification",

            "features_used": [
                "returns",
                "moving averages",
                "volatility",
                "momentum",
                "RSI",
                "MACD",
                "Bollinger Bands",
                "trend strength",
            ],

            "feature_importance": prediction.get(
                "feature_importance",
                {},
            ),
        },
    }


if __name__ == "__main__":

    import json
    import sys

    ticker = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "AAPL"
    )

    report = generate_analysis(ticker)

    print(
        json.dumps(
            report,
            indent=2,
        )
    )