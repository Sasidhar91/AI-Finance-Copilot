const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000";

export type PricePoint = {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
};

export type Prediction = {
  ticker: string;
  history: PricePoint[];
  last_close: number;
  predicted_close: number;
  predicted_return_pct: number;
  direction: "up" | "down";
  confidence: number;
  prediction_date: string;
};

export type PortfolioAsset = {
  ticker: string;
  weight_pct: number;
  annualized_return_pct: number;
  annualized_volatility_pct: number;
};

export type PortfolioResult = {
  tickers: string[];
  weights_pct: number[];
  annualized_return_pct: number;
  annualized_volatility_pct: number;
  sharpe_ratio: number;
  max_drawdown_pct: number;
  per_asset: PortfolioAsset[];
  cumulative_value: { date: string; value: number }[];
  risk_level: string;
};

export type AccuracySummary = {
  resolved_count: number;
  direction_accuracy_pct: number | null;
  avg_error_pct: number | null;
  trend: { as_of: string; direction_accuracy_pct: number }[];
};

export type PriceAlert = {
  id: string;
  ticker: string;
  direction: "above" | "below";
  target: number;
  status: "active" | "triggered";
  current_price: number | null;
  created_at: string;
  triggered_at: string | null;
};

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    cache: "no-store",
  });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`${res.status} ${res.statusText}: ${body}`);
  }
  return res.json();
}

export const api = {
  tickers: () => req<{ tickers: string[] }>("/api/tickers"),

  predict: (ticker: string) =>
    req<Prediction>(`/api/predict/${ticker}`),

  insight: (ticker: string) =>
    req<{ ticker: string; insight: string }>(`/api/insight/${ticker}`),

  portfolio: (tickers: string[], weights?: number[]) =>
    req<PortfolioResult>("/api/portfolio", {
      method: "POST",
      body: JSON.stringify({ tickers, weights }),
    }),

  accuracy: (window = 30) =>
    req<AccuracySummary>(`/api/accuracy?window=${window}`),

  chat: (message: string, ticker?: string) =>
    req<{
      ticker: string;
      response: string;
      analysis: any;
      ai_provider: string;
    }>("/api/chat", {
      method: "POST",
      body: JSON.stringify({
        message,
        ticker,
      }),
    }),

  alerts: () => req<{ alerts: PriceAlert[] }>("/api/alerts"),

  createAlert: (ticker: string, direction: "above" | "below", target: number) =>
    req<PriceAlert>("/api/alerts", {
      method: "POST",
      body: JSON.stringify({ ticker, direction, target }),
    }),

  deleteAlert: (id: string) =>
    req<{ deleted: string }>(`/api/alerts/${id}`, { method: "DELETE" }),
};
