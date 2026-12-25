"""
main.py
-------
FastAPI app exposing everything the frontend needs:

  GET  /api/tickers                     -> list of available tickers
  GET  /api/predict/{ticker}             -> history + next-day prediction
  GET  /api/insight/{ticker}             -> AI-written insight for a ticker
  POST /api/portfolio                    -> portfolio risk/return metrics
  GET  /api/accuracy                     -> rolling model accuracy (self-evolving signal)
  POST /api/seed                         -> (re)run the historical backtest seeder

Run with:
    uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations
import asyncio
import sqlite3
import uuid
from datetime import datetime, timezone
from app.chat import chat_with_finance_ai
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.backtest import seed_all
from app.data import list_tickers
from app.data import get_latest_price, get_price_history
from app.feedback import get_accuracy_summary, init_db, log_prediction, resolve_pending_for_ticker
from app.insights import generate_insight
from app.portfolio import analyze_portfolio
from app.predict import predict_next_close

app = FastAPI(title="AI Finance Copilot API")
ALERT_DB = __import__("pathlib").Path(__file__).with_name("alerts.db")


def _alert_db():
    conn = sqlite3.connect(ALERT_DB)
    conn.row_factory = sqlite3.Row
    return conn


def _init_alerts():
    with _alert_db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS price_alerts (
            id TEXT PRIMARY KEY, ticker TEXT NOT NULL, direction TEXT NOT NULL,
            target REAL NOT NULL, status TEXT NOT NULL DEFAULT 'active',
            current_price REAL, created_at TEXT NOT NULL, triggered_at TEXT
        )""")


async def _monitor_alerts():
    while True:
        try:
            with _alert_db() as conn:
                active = conn.execute("SELECT * FROM price_alerts WHERE status='active'").fetchall()
            for alert in active:
                try:
                    price = await asyncio.to_thread(get_latest_price, alert["ticker"])
                    hit = price >= alert["target"] if alert["direction"] == "above" else price <= alert["target"]
                    with _alert_db() as conn:
                        if hit:
                            conn.execute("UPDATE price_alerts SET status='triggered', current_price=?, triggered_at=? WHERE id=? AND status='active'", (price, datetime.now(timezone.utc).isoformat(), alert["id"]))
                        else:
                            conn.execute("UPDATE price_alerts SET current_price=? WHERE id=? AND status='active'", (price, alert["id"]))
                except Exception:
                    continue
        except Exception:
            pass
        await asyncio.sleep(60)


@app.on_event("startup")
async def start_alert_monitor():
    _init_alerts()
    app.state.alert_monitor = asyncio.create_task(_monitor_alerts())


@app.on_event("shutdown")
async def stop_alert_monitor():
    task = getattr(app.state, "alert_monitor", None)
    if task:
        task.cancel()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten this to your frontend origin before shipping
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {
        "service": "AI Finance Copilot API",
        "status": "online",
        "dashboard": "http://localhost:3000",
        "api_docs": "/docs",
        "health": "/api/health",
    }


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/api/tickers")
def get_tickers():
    return {"tickers": list_tickers()}


@app.get("/api/predict/{ticker}")
def get_prediction(ticker: str):
    try:
        result = predict_next_close(ticker)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Resolve any predictions we can now check against this fresh history,
    # then log the new one — this is the live half of the feedback loop.
    resolve_pending_for_ticker(result["ticker"], result["history"])
    log_prediction(
        ticker=result["ticker"],
        prediction_date=result["prediction_date"],
        predicted_close=result["predicted_close"],
        direction=result["direction"],
        confidence=result["confidence"],
    )
    return result


class PortfolioRequest(BaseModel):
    tickers: list[str]
    weights: list[float] | None = None


@app.post("/api/portfolio")
def post_portfolio(req: PortfolioRequest):
    if not req.tickers:
        raise HTTPException(status_code=400, detail="Provide at least one ticker")
    if req.weights and len(req.weights) != len(req.tickers):
        raise HTTPException(status_code=400, detail="weights must match tickers length")
    return analyze_portfolio(req.tickers, req.weights)


@app.get("/api/insight/{ticker}")
def get_insight(ticker: str):
    pred = predict_next_close(ticker)
    from app.feedback import get_recent_errors

    recent = get_recent_errors(pred["ticker"], limit=15)
    hits = [r["direction_correct"] for r in recent if r["direction_correct"] is not None]
    recent_accuracy = round(100 * sum(hits) / len(hits), 1) if hits else None

    # Rough annualized vol proxy from recent history for the insight text.
    closes = [p["close"] for p in pred["history"][-30:]]
    import numpy as np

    rets = np.diff(closes) / closes[:-1]
    ann_vol_pct = float(np.std(rets) * (252 ** 0.5) * 100) if len(rets) > 1 else 25.0

    text = generate_insight(
        ticker=pred["ticker"],
        predicted_return_pct=pred["predicted_return_pct"],
        confidence=pred["confidence"],
        ann_vol_pct=ann_vol_pct,
        recent_direction_accuracy=recent_accuracy,
    )
    return {"ticker": pred["ticker"], "insight": text}


@app.get("/api/accuracy")
def get_accuracy(window: int = 30):
    return get_accuracy_summary(window=window)


@app.post("/api/seed")
def post_seed(backtest_days: int = 60):
    return seed_all(backtest_days=backtest_days)


@app.get("/api/health")
def health():
    return {"status": "ok"}


class PriceAlertRequest(BaseModel):
    ticker: str
    direction: str
    target: float


@app.get("/api/alerts")
def get_alerts():
    with _alert_db() as conn:
        rows = conn.execute("SELECT * FROM price_alerts ORDER BY created_at DESC").fetchall()
    return {"alerts": [dict(row) for row in rows]}


@app.post("/api/alerts")
def create_alert(req: PriceAlertRequest):
    ticker = req.ticker.strip().upper()
    if req.direction not in ("above", "below"):
        raise HTTPException(status_code=400, detail="direction must be above or below")
    if not ticker or req.target <= 0:
        raise HTTPException(status_code=400, detail="Provide a ticker and positive target price")
    try:
        current_price = get_latest_price(ticker)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Unable to load {ticker}: {e}")
    row = {"id": str(uuid.uuid4()), "ticker": ticker, "direction": req.direction,
           "target": req.target, "status": "active", "current_price": current_price,
           "created_at": datetime.now(timezone.utc).isoformat(), "triggered_at": None}
    with _alert_db() as conn:
        conn.execute("INSERT INTO price_alerts (id,ticker,direction,target,status,current_price,created_at,triggered_at) VALUES (:id,:ticker,:direction,:target,:status,:current_price,:created_at,:triggered_at)", row)
    return row


@app.delete("/api/alerts/{alert_id}")
def delete_alert(alert_id: str):
    with _alert_db() as conn:
        result = conn.execute("DELETE FROM price_alerts WHERE id=?", (alert_id,))
    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Alert not found")
    return {"deleted": alert_id}
class ChatRequest(BaseModel):
    message: str
    ticker: str | None = None


@app.post("/api/chat")
def post_chat(req: ChatRequest):
    try:
        return chat_with_finance_ai(
            message=req.message,
            ticker=req.ticker,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e),
        )
