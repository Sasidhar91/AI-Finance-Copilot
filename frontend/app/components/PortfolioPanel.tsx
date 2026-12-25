"use client";

import { useState } from "react";
import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { PortfolioResult } from "@/lib/api";

type Props = {
  allTickers: string[];
  portfolio: PortfolioResult | null;
  loading: boolean;
  onAnalyze: (tickers: string[]) => void;
};

export default function PortfolioPanel({ allTickers, portfolio, loading, onAnalyze }: Props) {
  const [picked, setPicked] = useState<string[]>(allTickers.slice(0, 3));

  const toggle = (t: string) => {
    setPicked((prev) => (prev.includes(t) ? prev.filter((x) => x !== t) : [...prev, t]));
  };

  const chartData = portfolio?.cumulative_value.map((v) => ({
    date: v.date.slice(5),
    value: v.value,
  }));

  return (
    <div className="panel p-6">
      <span className="eyebrow">Portfolio analysis</span>
      <h2 className="text-xl font-bold mt-1 mb-4">Build a portfolio</h2>

      <div className="flex flex-wrap gap-2 mb-4">
        {allTickers.map((t) => (
          <button
            key={t}
            onClick={() => toggle(t)}
            className={`focus-ring tabular text-xs px-3 py-1.5 rounded-full border transition-colors ${
              picked.includes(t)
                ? "border-signal text-signal bg-signal/10"
                : "border-ink-border text-text-muted hover:text-text-primary"
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      <button
        onClick={() => onAnalyze(picked)}
        disabled={picked.length === 0 || loading}
        className="focus-ring w-full mb-5 rounded-md bg-signal text-ink font-semibold text-sm py-2.5 disabled:opacity-40 transition-opacity"
      >
        {loading ? "Analyzing…" : "Analyze portfolio"}
      </button>

      {portfolio && (
        <>
          <div className="grid grid-cols-2 gap-4 mb-4">
            <Metric label="Annualized return" value={`${portfolio.annualized_return_pct.toFixed(2)}%`} accent={portfolio.annualized_return_pct >= 0} />
            <Metric label="Annualized volatility" value={`${portfolio.annualized_volatility_pct.toFixed(2)}%`} />
            <Metric label="Sharpe ratio" value={portfolio.sharpe_ratio.toFixed(2)} accent={portfolio.sharpe_ratio >= 0} />
            <Metric label="Max drawdown" value={`${portfolio.max_drawdown_pct.toFixed(2)}%`} accent={false} />
          </div>

          <div className="flex items-center justify-between mb-2">
            <span className="eyebrow">Cumulative value of $1 invested</span>
            <span className="eyebrow">
              Risk level <span className="text-text-primary">{portfolio.risk_level}</span>
            </span>
          </div>

          {chartData && (
            <ResponsiveContainer width="100%" height={140}>
              <AreaChart data={chartData} margin={{ top: 4, right: 0, left: -30, bottom: 0 }}>
                <defs>
                  <linearGradient id="fillPortfolio" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#3DD68C" stopOpacity={0.3} />
                    <stop offset="100%" stopColor="#3DD68C" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <XAxis dataKey="date" hide />
                <YAxis
                  stroke="#5B6678"
                  tick={{ fontFamily: "var(--font-mono)", fontSize: 10 }}
                  domain={["auto", "auto"]}
                  axisLine={false}
                  tickLine={false}
                  width={40}
                />
                <Tooltip
                  contentStyle={{
                    background: "#101A2C",
                    border: "1px solid #1C2B42",
                    borderRadius: 8,
                    fontFamily: "var(--font-mono)",
                    fontSize: 12,
                  }}
                />
                <Area type="monotone" dataKey="value" stroke="#3DD68C" strokeWidth={2} fill="url(#fillPortfolio)" />
              </AreaChart>
            </ResponsiveContainer>
          )}

          <div className="mt-4 space-y-1.5">
            {portfolio.per_asset.map((a) => (
              <div key={a.ticker} className="flex items-center justify-between text-sm">
                <span className="tabular text-text-primary">{a.ticker}</span>
                <span className="tabular text-text-muted">{a.weight_pct.toFixed(0)}%</span>
                <span className={`tabular ${a.annualized_return_pct >= 0 ? "text-gain" : "text-loss"}`}>
                  {a.annualized_return_pct.toFixed(1)}%
                </span>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

function Metric({ label, value, accent }: { label: string; value: string; accent?: boolean }) {
  const color = accent === undefined ? "text-text-primary" : accent ? "text-gain" : "text-loss";
  return (
    <div>
      <div className="eyebrow">{label}</div>
      <div className={`tabular text-lg font-semibold ${color}`}>{value}</div>
    </div>
  );
}
