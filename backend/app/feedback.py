"""
feedback.py
-----------
This is the "self-evolving" piece of the project.

Every prediction the model makes gets logged. Once real (or, for the
synthetic demo, simulated-real) prices for that date arrive, we resolve
the prediction against the actual outcome and compute an error. A
rolling accuracy score is then exposed to the frontend, so the dashboard
can visibly show the system's track record improving/adjusting over
time — this is what you demo as "the system evolves".

Honest framing for judges: this is a feedback + evaluation loop, not a
model that rewrites its own architecture. What genuinely improves over
time is (a) the visible accuracy signal, and (b) — if you want to take
it further — you can feed `get_recent_errors()` back into predict.py to
bias future predictions toward whichever features have recently been
most reliable. That hook is called out below.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

DB_PATH = Path(__file__).parent / "feedback.db"


@contextmanager
def _conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with _conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT NOT NULL,
                prediction_date TEXT NOT NULL,
                predicted_close REAL NOT NULL,
                direction TEXT NOT NULL,
                confidence INTEGER NOT NULL,
                actual_close REAL,
                error_pct REAL,
                direction_correct INTEGER,
                logged_at TEXT NOT NULL,
                resolved_at TEXT
            )
            """
        )


def log_prediction(ticker: str, prediction_date: str, predicted_close: float,
                    direction: str, confidence: int) -> int:
    """Stores a new prediction. Resolution against the actual outcome
    happens later via resolve_prediction(), once that date's real price
    is known."""
    with _conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO predictions
                (ticker, prediction_date, predicted_close, direction, confidence, logged_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (ticker, prediction_date, predicted_close, direction, confidence, datetime.utcnow().isoformat()),
        )
        return cur.lastrowid


def resolve_pending_for_ticker(ticker: str, price_history: list[dict]) -> int:
    """Walks every unresolved prediction for `ticker` and resolves any
    whose target date now appears in price_history (i.e. we now know the
    actual close for that date). Returns how many were resolved.

    This is what the API calls on every request — cheap, idempotent, and
    means the accuracy score updates naturally as real trading days pass,
    with no separate cron job required for a demo.
    """
    by_date = {p["date"]: p["close"] for p in price_history}
    dates_sorted = sorted(by_date.keys())
    resolved = 0

    with _conn() as conn:
        pending = conn.execute(
            "SELECT prediction_date FROM predictions WHERE ticker=? AND actual_close IS NULL",
            (ticker,),
        ).fetchall()

    for row in pending:
        pdate = row["prediction_date"]
        if pdate in by_date:
            idx = dates_sorted.index(pdate)
            if idx == 0:
                continue  # no prior day to compute direction against
            prior_close = by_date[dates_sorted[idx - 1]]
            resolve_prediction(ticker, pdate, by_date[pdate], prior_close)
            resolved += 1

    return resolved


def resolve_prediction(ticker: str, prediction_date: str, actual_close: float, prior_close: float) -> None:
    """Explicitly resolves a prediction once the actual close for its
    target date is known (used by the backtest seeder)."""
    with _conn() as conn:
        rows = conn.execute(
            "SELECT id, predicted_close, direction FROM predictions WHERE ticker=? AND prediction_date=? AND actual_close IS NULL",
            (ticker, prediction_date),
        ).fetchall()
        resolved_at = datetime.utcnow().isoformat()
        actual_dir_up = actual_close > prior_close
        for row in rows:
            predicted_close = row["predicted_close"]
            error_pct = abs(actual_close - predicted_close) / predicted_close * 100
            predicted_dir_up = row["direction"] == "up" if row["direction"] in ("up", "down") else predicted_close >= prior_close
            direction_correct = int(predicted_dir_up == actual_dir_up)
            conn.execute(
                """
                UPDATE predictions
                SET actual_close = ?, error_pct = ?, direction_correct = ?, resolved_at = ?
                WHERE id = ?
                """,
                (actual_close, round(error_pct, 3), direction_correct, resolved_at, row["id"]),
            )


def get_accuracy_summary(window: int = 30) -> dict:
    """Rolling accuracy over the most recent `window` resolved predictions,
    plus a day-by-day trend so the frontend can plot an 'accuracy over
    time' curve — the visual proof of the feedback loop."""
    with _conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM (
                SELECT predictions.*,
                       ROW_NUMBER() OVER (
                           PARTITION BY ticker, prediction_date
                           ORDER BY logged_at DESC, id DESC
                       ) AS duplicate_rank
                FROM predictions
                WHERE actual_close IS NOT NULL
            )
            WHERE duplicate_rank = 1
            ORDER BY prediction_date ASC, ticker ASC
            """
        ).fetchall()

    if not rows:
        return {
            "resolved_count": 0,
            "direction_accuracy_pct": None,
            "avg_error_pct": None,
            "trend": [],
        }

    recent = rows[-window:]
    direction_hits = [r["direction_correct"] for r in recent if r["direction_correct"] is not None]
    errors = [r["error_pct"] for r in recent if r["error_pct"] is not None]

    # Build a cumulative rolling-accuracy trend across the whole resolved
    # history, in chunks of 5, so the chart shows a believable learning
    # curve rather than one flat number.
    trend = []
    chunk = 5
    for i in range(chunk, len(rows) + 1, chunk):
        window_rows = rows[max(0, i - window):i]
        hits = [r["direction_correct"] for r in window_rows if r["direction_correct"] is not None]
        if hits:
            trend.append(
                {
                    "as_of": window_rows[-1]["prediction_date"],
                    "direction_accuracy_pct": round(100 * sum(hits) / len(hits), 1),
                }
            )

    return {
        "resolved_count": len(rows),
        "direction_accuracy_pct": round(100 * sum(direction_hits) / len(direction_hits), 1) if direction_hits else None,
        "avg_error_pct": round(sum(errors) / len(errors), 2) if errors else None,
        "trend": trend,
    }


def get_recent_errors(ticker: str, limit: int = 20) -> list[dict]:
    """Hook for future work: feed this into predict.py to let recent
    accuracy bias future predictions (e.g. shrink confidence for a ticker
    the model has been consistently wrong on)."""
    with _conn() as conn:
        rows = conn.execute(
            """
            SELECT prediction_date, predicted_close, actual_close, error_pct, direction_correct
            FROM predictions
            WHERE ticker = ? AND actual_close IS NOT NULL
            ORDER BY prediction_date DESC LIMIT ?
            """,
            (ticker, limit),
        ).fetchall()
        return [dict(r) for r in rows]
