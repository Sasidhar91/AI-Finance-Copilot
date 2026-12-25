# AI Finance Copilot

A hackathon-ready system covering three objectives in one app:

1. **Stock prediction** — trains a lightweight model on each ticker's recent history to
   forecast the next trading day's close.
2. **AI-driven investment insights** — turns the model's numbers into a short written
   analysis (uses Claude if you provide an API key, otherwise a solid rule-based writer).
3. **Portfolio analysis** — computes annualized return, volatility, Sharpe ratio, max
   drawdown, and per-asset breakdown for any set of tickers you pick.

Plus the piece that ties it together: a **feedback loop**. Every prediction is logged, then
checked against what actually happened once that trading day resolves. A rolling accuracy
score and trend chart make that track record visible — this is the "self-evolving" element,
and the honest way to describe it (see `backend/app/feedback.py` for the full explanation of
what genuinely updates vs. what doesn't).

## How it's structured

```
backend/     FastAPI app: data, prediction, portfolio math, insights, feedback loop
frontend/    Next.js + Tailwind + Recharts dashboard
```

Both work **fully offline out of the box**: the data layer generates realistic seeded
synthetic price histories if `yfinance`/internet isn't available, and the insights module
falls back to a rule-based writer if no `ANTHROPIC_API_KEY` is set. Nothing about the demo
depends on venue wifi.

## Running it

**Backend** (from `backend/`):

```bash
./run.sh
```

This creates a virtualenv, installs dependencies, seeds ~60 days of backtested predictions
per ticker (so the accuracy chart already has a real trend on first load), and starts the
API on `http://localhost:8000`.

**Frontend** (from `frontend/`, in a second terminal):

```bash
cp .env.local.example .env.local
npm install
npm run dev
```

Open `http://localhost:3000`.

## Using real market data instead of synthetic

`yfinance` is already in `backend/requirements.txt`. With internet access, `data.py`
automatically prefers real Yahoo Finance data over synthetic and falls back silently if a
request fails — nothing else needs to change.

## Using real AI-generated insights instead of the rule-based writer

Set `ANTHROPIC_API_KEY` in your shell (or in `backend/.env` loaded however you prefer) before
starting the backend. `insights.py` detects it automatically.

## Talking points for judges

- **What genuinely evolves**: the accuracy score and trend are computed fresh from real
  resolved predictions each time, not hardcoded. As real trading days pass, they keep
  updating with zero manual intervention.
- **What doesn't (be upfront about this)**: the model architecture itself doesn't rewrite
  itself. If you want to go further, `feedback.get_recent_errors()` is a ready-made hook for
  feeding recent performance back into feature weighting — call it out as a "next step" if
  asked, it's genuinely a small addition from here.
- **Why the numbers might look "only" ~50% direction accuracy on synthetic data**: the
  synthetic series is a random walk (geometric Brownian motion) by design — an efficient
  market has no exploitable pattern, so ~50% is close to the theoretical ceiling. Real market
  data (via yfinance) has genuine momentum/mean-reversion structure the model can pick up on.

## Extending it

- Swap `GradientBoostingRegressor` in `predict.py` for an LSTM if you want the "AI" story to
  lean more heavily on deep learning.
- `backtest.py` is reusable for any new ticker — just add it to `TICKERS` in `data.py`.
- The frontend ticker tape (`TickerTape.tsx`) is the visual signature — if you add more
  tickers, it scales automatically.
