#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
python3 -m venv venv 2>/dev/null || true
source venv/bin/activate
pip install -r requirements.txt
python3 -m app.backtest   # seeds the accuracy history so the dashboard isn't empty
uvicorn app.main:app --reload --port 8000
