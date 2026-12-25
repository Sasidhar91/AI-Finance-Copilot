"""
insights.py
-----------
The "AI-driven investment insights" objective: turns raw numbers into a
short written analysis.

Uses the Anthropic API if ANTHROPIC_API_KEY is set in the environment.
Falls back to a rule-based template if it isn't — so the app still works
out of the box, offline, with zero setup, and the demo never breaks on
stage because of a missing/rate-limited API key.
"""

from __future__ import annotations

import os


def _rule_based_insight(ticker: str, predicted_return_pct: float, confidence: int,
                         ann_vol_pct: float, recent_direction_accuracy: float | None) -> str:
    direction_word = "rise" if predicted_return_pct >= 0 else "fall"
    magnitude = "sharply" if abs(predicted_return_pct) > 2 else "slightly"

    vol_word = "calm" if ann_vol_pct < 25 else "choppy" if ann_vol_pct < 45 else "highly volatile"

    track_record = (
        f"Over its last resolved predictions, the model called direction correctly "
        f"{recent_direction_accuracy:.0f}% of the time for this ticker's peer set."
        if recent_direction_accuracy is not None
        else "The model doesn't have enough resolved history yet to report a track record."
    )

    return (
        f"{ticker} is modeled to {magnitude} {direction_word} by "
        f"{abs(predicted_return_pct):.2f}% next session, with {confidence}% confidence "
        f"based on recent trend and momentum signals. "
        f"Trading conditions have been {vol_word}, with annualized volatility around "
        f"{ann_vol_pct:.1f}%. {track_record} "
        f"Treat this as a data-driven signal, not financial advice — pair it with your own "
        f"risk tolerance and time horizon before acting."
    )


def generate_insight(ticker: str, predicted_return_pct: float, confidence: int,
                      ann_vol_pct: float, recent_direction_accuracy: float | None = None) -> str:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return _rule_based_insight(ticker, predicted_return_pct, confidence, ann_vol_pct, recent_direction_accuracy)

    try:
        import anthropic

        client = anthropic.Anthropic(api_key=api_key)
        prompt = (
            f"You are a financial analyst writing a 2-3 sentence investment insight. "
            f"Ticker: {ticker}. Model-predicted next-session return: {predicted_return_pct:.2f}%. "
            f"Model confidence: {confidence}%. Annualized volatility: {ann_vol_pct:.1f}%. "
            f"Recent model direction accuracy for this ticker: "
            f"{recent_direction_accuracy if recent_direction_accuracy is not None else 'unknown'}%. "
            f"Write a concise, plain-English insight a retail investor could understand. "
            f"End with a short reminder this is not financial advice."
        )
        response = client.messages.create(
            model="claude-sonnet-5",
            max_tokens=220,
            messages=[{"role": "user", "content": prompt}],
        )
        text_blocks = [b.text for b in response.content if getattr(b, "type", None) == "text"]
        return "".join(text_blocks).strip() or _rule_based_insight(
            ticker, predicted_return_pct, confidence, ann_vol_pct, recent_direction_accuracy
        )
    except Exception:
        # Any API/network issue -> fall back so the demo never breaks.
        return _rule_based_insight(ticker, predicted_return_pct, confidence, ann_vol_pct, recent_direction_accuracy)
