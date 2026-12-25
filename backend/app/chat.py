from __future__ import annotations

import json
import os

from app.analysis import generate_analysis


def _fallback_response(message: str, analysis: dict) -> str:
    """
    Question-aware deterministic Finance Copilot.

    Used when ANTHROPIC_API_KEY is not configured.
    It uses the real ML analysis but changes the answer
    depending on what the user actually asks.
    """

    message_lower = message.lower().strip()

    ticker = analysis["ticker"]
    prediction = analysis["prediction"]
    technical = analysis["technical_analysis"]
    risk = analysis["risk"]
    evidence = analysis["evidence"]

    direction = prediction["direction"]
    confidence = float(prediction["confidence_pct"])
    predicted_return = float(prediction["predicted_return_pct"])

    last_close = float(prediction["last_close"])
    predicted_close = float(prediction["predicted_close"])

    bias = technical["bias"]
    risk_level = risk["level"]
    volatility = technical.get("volatility_20")
    volatility_state = technical.get("volatility_state", "Unavailable")

    rsi = technical.get("rsi")
    rsi_state = technical.get("rsi_state", "Unavailable")

    macd = technical.get("macd")
    macd_signal = technical.get("macd_signal")
    macd_hist = technical.get("macd_hist")
    macd_state = technical.get("macd_state", "Unavailable")

    price_ma20_ratio = technical.get("price_ma20_ratio")
    ma_ratio = technical.get("ma_ratio")

    momentum_5 = technical.get("momentum_5")
    momentum_10 = technical.get("momentum_10")
    momentum_20 = technical.get("momentum_20")

    bb_position = technical.get("bollinger_position")
    bb_state = technical.get("bollinger_state", "Unavailable")

    trend_strength = technical.get("trend_strength")

    supporting = evidence.get("supporting_factors", [])
    warnings = evidence.get("warnings", [])

    # ---------------------------------------------------------
    # Helper functions
    # ---------------------------------------------------------

    def pct(value):
        if value is None:
            return "Unavailable"
        return f"{float(value) * 100:.2f}%"

    def number(value):
        if value is None:
            return "Unavailable"
        return f"{float(value):.2f}"

    # ---------------------------------------------------------
    # 1. WHY / PREDICTION QUESTION
    # ---------------------------------------------------------

    if (
        "why" in message_lower
        or "prediction" in message_lower
        or "move this way" in message_lower
        or "going up" in message_lower
        or "going down" in message_lower
    ):
        technical_explanation = []

        if ma_ratio is not None:
            if ma_ratio > 0.01:
                technical_explanation.append(
                    "the short-term moving average is above the 20-day moving average"
                )
            elif ma_ratio < -0.01:
                technical_explanation.append(
                    "the short-term moving average is below the 20-day moving average"
                )

        if price_ma20_ratio is not None:
            if price_ma20_ratio > 0.01:
                technical_explanation.append(
                    "price is above its 20-day moving average"
                )
            elif price_ma20_ratio < -0.01:
                technical_explanation.append(
                    "price is below its 20-day moving average"
                )

        if momentum_10 is not None:
            if momentum_10 > 0.01:
                technical_explanation.append(
                    "medium-term momentum is positive"
                )
            elif momentum_10 < -0.01:
                technical_explanation.append(
                    "medium-term momentum is negative"
                )

        if macd_hist is not None:
            if macd_hist > 0:
                technical_explanation.append(
                    "the MACD histogram is positive"
                )
            elif macd_hist < 0:
                technical_explanation.append(
                    "the MACD histogram is negative"
                )

        response = (
            f"## {ticker} — Prediction Explanation\n\n"
            f"### Model forecast\n"
            f"The ML model currently favors a **{direction.upper()}** move "
            f"for the next session.\n\n"
            f"- Current price: **{number(last_close)}**\n"
            f"- Predicted price: **{number(predicted_close)}**\n"
            f"- Expected return: **{predicted_return:.2f}%**\n"
            f"- Model confidence: **{confidence:.1f}%**\n\n"
            f"### Why?\n"
        )

        if technical_explanation:
            response += "\n".join(
                f"- {item.capitalize()}."
                for item in technical_explanation
            )
        else:
            response += "The available technical signals do not provide a clear explanation."

        response += (
            f"\n\n### Important conflict to note\n"
            f"The overall technical bias is **{bias}**, while the ML model "
            f"predicts **{direction.upper()}**.\n\n"
            f"That means the model forecast should not be interpreted as "
            f"being fully supported by every technical indicator."
        )

        return response

    # ---------------------------------------------------------
    # 2. RISK QUESTION
    # ---------------------------------------------------------

    if (
        "risk" in message_lower
        or "danger" in message_lower
        or "risky" in message_lower
        or "risk level" in message_lower
    ):
        response = (
            f"## {ticker} — Risk Assessment\n\n"
            f"### Overall risk\n"
            f"**{risk_level}**\n\n"
            f"### Volatility\n"
            f"- Volatility state: **{volatility_state}**\n"
        )

        if volatility is not None:
            response += (
                f"- 20-day volatility measure: **{number(volatility)}**\n"
            )

        response += "\n### Technical warning signs\n"

        if rsi is not None:
            response += (
                f"- RSI: **{number(rsi)}** — {rsi_state}\n"
            )

        if macd_hist is not None:
            response += (
                f"- MACD histogram: **{number(macd_hist)}** — {macd_state}\n"
            )

        if price_ma20_ratio is not None:
            response += (
                f"- Price vs 20-day MA: **{pct(price_ma20_ratio)}**\n"
            )

        if bb_position is not None:
            response += (
                f"- Bollinger position: **{number(bb_position)}** — {bb_state}\n"
            )

        if warnings:
            response += "\n### Warnings\n"
            for warning in warnings:
                response += f"- {warning}\n"

        response += (
            "\n### Bottom line\n"
            f"The model currently sees a **{direction.upper()}** next-session "
            f"move, but the risk level is **{risk_level}**. "
            "The model confidence should be treated as a model score, "
            "not as a guarantee of correctness."
        )

        return response

    # ---------------------------------------------------------
    # 3. TECHNICAL INDICATORS QUESTION
    # ---------------------------------------------------------

    if (
        "indicator" in message_lower
        or "technical" in message_lower
        or "rsi" in message_lower
        or "macd" in message_lower
        or "bollinger" in message_lower
        or "moving average" in message_lower
        or "momentum" in message_lower
    ):
        response = (
            f"## {ticker} — Technical Analysis\n\n"
            f"### Moving averages\n"
            f"- Short-term vs 20-day relationship: **{pct(ma_ratio)}**\n"
            f"- Price vs 20-day MA: **{pct(price_ma20_ratio)}**\n\n"
            f"### Momentum\n"
            f"- 5-day momentum: **{pct(momentum_5)}**\n"
            f"- 10-day momentum: **{pct(momentum_10)}**\n"
            f"- 20-day momentum: **{pct(momentum_20)}**\n\n"
            f"### RSI\n"
            f"- RSI: **{number(rsi)}**\n"
            f"- Interpretation: **{rsi_state}**\n\n"
            f"### MACD\n"
            f"- MACD: **{number(macd)}**\n"
            f"- Signal: **{number(macd_signal)}**\n"
            f"- Histogram: **{number(macd_hist)}**\n"
            f"- Interpretation: **{macd_state}**\n\n"
            f"### Bollinger Bands\n"
            f"- Position: **{number(bb_position)}**\n"
            f"- Region: **{bb_state}**\n\n"
            f"### Overall technical bias\n"
            f"**{bias}**"
        )

        return response

    # ---------------------------------------------------------
    # 4. CONFIDENCE QUESTION
    # ---------------------------------------------------------

    if (
        "confidence" in message_lower
        or "certain" in message_lower
        or "sure" in message_lower
        or "accuracy" in message_lower
    ):
        return (
            f"## {ticker} — Model Confidence\n\n"
            f"The model currently has a confidence score of "
            f"**{confidence:.1f}%** for its **{direction.upper()}** prediction.\n\n"
            f"### What that means\n"
            f"This is the model's confidence score based on the available "
            f"features. It should **not** be interpreted as a {confidence:.1f}% "
            f"probability that the prediction will definitely be correct.\n\n"
            f"### Current forecast\n"
            f"- Direction: **{direction.upper()}**\n"
            f"- Expected return: **{predicted_return:.2f}%**\n"
            f"- Current price: **{number(last_close)}**\n"
            f"- Predicted price: **{number(predicted_close)}**\n"
            f"- Technical bias: **{bias}**\n"
            f"- Risk level: **{risk_level}**"
        )

    # ---------------------------------------------------------
    # 5. PRICE / TARGET QUESTION
    # ---------------------------------------------------------

    if (
        "price" in message_lower
        or "target" in message_lower
        or "forecast" in message_lower
        or "expected return" in message_lower
    ):
        return (
            f"## {ticker} — Price Forecast\n\n"
            f"| Metric | Value |\n"
            f"|---|---:|\n"
            f"| Current price | **{number(last_close)}** |\n"
            f"| Predicted next-session price | **{number(predicted_close)}** |\n"
            f"| Expected return | **{predicted_return:.2f}%** |\n"
            f"| Direction | **{direction.upper()}** |\n"
            f"| Model confidence | **{confidence:.1f}%** |\n"
            f"| Technical bias | **{bias}** |\n"
            f"| Risk level | **{risk_level}** |\n\n"
            f"The predicted price is a model forecast for the next session, "
            f"not a guaranteed target."
        )

    # ---------------------------------------------------------
    # 6. FULL REPORT / SUMMARY
    # ---------------------------------------------------------

    if (
        "report" in message_lower
        or "summary" in message_lower
        or "analyze" in message_lower
        or "analysis" in message_lower
        or "overview" in message_lower
    ):
        response = (
            f"# {ticker} — AI Finance Report\n\n"
            f"## 1. Executive Summary\n"
            f"The model currently favors a **{direction.upper()}** move "
            f"with an estimated next-session return of "
            f"**{predicted_return:.2f}%** and a confidence score of "
            f"**{confidence:.1f}%**.\n\n"
            f"## 2. Price Forecast\n"
            f"- Current price: **{number(last_close)}**\n"
            f"- Predicted price: **{number(predicted_close)}**\n"
            f"- Expected return: **{predicted_return:.2f}%**\n\n"
            f"## 3. Technical Position\n"
            f"- Technical bias: **{bias}**\n"
            f"- RSI: **{number(rsi)}** ({rsi_state})\n"
            f"- MACD: **{macd_state}**\n"
            f"- Bollinger position: **{bb_state}**\n"
            f"- Volatility: **{volatility_state}**\n\n"
            f"## 4. Supporting Evidence\n"
        )

        if supporting:
            for factor in supporting:
                response += f"- {factor}\n"
        else:
            response += "- No supporting factors were reported.\n"

        if warnings:
            response += "\n## 5. Warnings\n"
            for warning in warnings:
                response += f"- {warning}\n"

        response += (
            f"\n## 6. Risk\n"
            f"Overall risk level: **{risk_level}**.\n\n"
            f"## 7. Interpretation\n"
            f"The most important point is that the ML prediction and "
            f"technical indicators should be considered together. "
            f"The current model favors **{direction.upper()}**, while "
            f"the technical bias is **{bias}**.\n\n"
            f"**This is model-generated analysis, not financial advice.**"
        )

        return response

    # ---------------------------------------------------------
    # 7. DEFAULT / GENERAL QUESTION
    # ---------------------------------------------------------

    return (
        f"## {ticker} — Finance Copilot\n\n"
        f"I can analyze **{ticker}** using the current ML prediction "
        f"and technical indicators.\n\n"
        f"### Current signal\n"
        f"- Direction: **{direction.upper()}**\n"
        f"- Expected return: **{predicted_return:.2f}%**\n"
        f"- Confidence: **{confidence:.1f}%**\n"
        f"- Technical bias: **{bias}**\n"
        f"- Risk: **{risk_level}**\n\n"
        f"Try asking me:\n"
        f"- **Why is it predicted to move this way?**\n"
        f"- **What are the biggest risks?**\n"
        f"- **Explain the technical indicators.**\n"
        f"- **How confident is the model?**\n"
        f"- **Give me a full report.**"
    )


def _build_context(analysis: dict) -> str:
    """
    Convert the structured analysis into trustworthy context
    for the language model.
    """

    return json.dumps(
        analysis,
        indent=2,
        default=str,
    )


def chat_with_finance_ai(message: str, ticker: str | None = None) -> dict:
    """
    Finance Copilot.

    1. Gets the real analysis from our ML pipeline.
    2. Gives that structured analysis to the language model.
    3. Returns an explanation grounded in the model output.

    If no Anthropic API key is configured, a deterministic
    fallback response is returned.
    """

    message = message.strip()

    if not message:
        raise ValueError("Message cannot be empty.")

    if ticker:
        ticker = ticker.upper().strip()

    # If no ticker was supplied, try to find one in the message.
    # The frontend can later provide a dedicated ticker selector.
    if not ticker:
        words = message.replace(",", " ").split()

        for word in words:
            candidate = word.upper().strip("?.!:;()[]{}")

            if "." in candidate and 2 <= len(candidate) <= 15:
                ticker = candidate
                break

    # Default ticker for the first version.
    if not ticker:
        ticker = "AAPL"

    analysis = generate_analysis(ticker)

    api_key = os.environ.get("ANTHROPIC_API_KEY")

    # Offline / no-key mode.
    if not api_key:
        return {
            "ticker": ticker,
            "response": _fallback_response(message, analysis),
            "analysis": analysis,
            "ai_provider": "rule_based_fallback",
        }

    try:
        import anthropic

        client = anthropic.Anthropic(api_key=api_key)

        context = _build_context(analysis)

        prompt = f"""
You are Finance Copilot, an AI assistant inside a stock-analysis
application.

The application has already calculated the following analysis for
{ticker}:

{context}

The user asks:

{message}

Answer the user's question using ONLY the supplied analysis as the
source of stock-specific facts.

Important rules:
- Do not invent prices, indicators, news, financial statements,
  probabilities, or events.
- Clearly distinguish the ML prediction from technical indicators.
- If the model prediction and technical bias disagree, explicitly
  mention the disagreement.
- Explain the reasoning in plain English.
- Do not claim that model confidence is a probability that the
  prediction will definitely be correct.
- Do not give personalized financial advice.
- If the requested information is not present in the analysis,
  say that it is unavailable.
- Keep the answer concise but useful.
"""

        response = client.messages.create(
            model=os.environ.get(
                "ANTHROPIC_MODEL",
                "claude-sonnet-5",
            ),
            max_tokens=500,
            messages=[
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
        )

        text_blocks = [
            block.text
            for block in response.content
            if getattr(block, "type", None) == "text"
        ]

        response_text = "\n".join(text_blocks).strip()

        if not response_text:
            raise RuntimeError("AI returned an empty response.")

        return {
            "ticker": ticker,
            "response": response_text,
            "analysis": analysis,
            "ai_provider": "anthropic",
        }

    except Exception:
        # Never allow the chatbot to crash the backend because
        # of an API/network/model problem.
        return {
            "ticker": ticker,
            "response": _fallback_response(message, analysis),
            "analysis": analysis,
            "ai_provider": "rule_based_fallback",
        }