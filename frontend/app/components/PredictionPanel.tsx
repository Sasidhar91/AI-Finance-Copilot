"use client";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceDot,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Prediction } from "@/lib/api";

type Props = {
  prediction: Prediction | null;
  loading: boolean;
};

export default function PredictionPanel({ prediction, loading }: Props) {
  if (loading) {
    return (
      <div className="panel p-6 h-[420px] flex items-center justify-center">
        <span className="eyebrow">Training model on latest history…</span>
      </div>
    );
  }

  if (!prediction) {
    return (
      <div className="panel p-6 h-[420px] flex flex-col items-center justify-center text-center">
        <span className="eyebrow text-loss">Forecast unavailable</span>
        <p className="text-sm text-[#8fa0b8] mt-2">Check that the backend is running at 127.0.0.1:8000, then refresh.</p>
      </div>
    );
  }

  const chartData = prediction.history.slice(-60).map((p) => ({
    date: p.date.slice(5),
    close: p.close,
  }));
  chartData.push({ date: prediction.prediction_date.slice(5), close: prediction.predicted_close });

  const up = prediction.direction === "up";

  return (
    <div className="panel p-6">
      <div className="flex items-start justify-between mb-1">
        <div>
          <span className="eyebrow">Next-session forecast</span>
          <h2 className="text-2xl font-bold mt-1">{prediction.ticker}</h2>
        </div>
        <div className="text-right">
          <div className="tabular text-3xl font-bold">${prediction.predicted_close.toFixed(2)}</div>
          <div className={`tabular text-sm font-semibold ${up ? "text-gain" : "text-loss"}`}>
            {up ? "▲" : "▼"} {Math.abs(prediction.predicted_return_pct).toFixed(2)}% from ${prediction.last_close.toFixed(2)}
          </div>
        </div>
      </div>

      <div className="flex gap-4 mb-4">
        <div className="eyebrow">
          Confidence <span className="tabular text-text-primary">{prediction.confidence}%</span>
        </div>
        <div className="eyebrow">
          Target date <span className="tabular text-text-primary">{prediction.prediction_date}</span>
        </div>
      </div>

      <ResponsiveContainer width="100%" height={260}>
        <AreaChart data={chartData} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
          <defs>
            <linearGradient id="fillClose" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={up ? "#3DD68C" : "#FF6B5B"} stopOpacity={0.35} />
              <stop offset="100%" stopColor={up ? "#3DD68C" : "#FF6B5B"} stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="#1C2B42" vertical={false} />
          <XAxis
            dataKey="date"
            stroke="#5B6678"
            tick={{ fontFamily: "var(--font-mono)", fontSize: 11 }}
            interval={9}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            stroke="#5B6678"
            tick={{ fontFamily: "var(--font-mono)", fontSize: 11 }}
            domain={["auto", "auto"]}
            axisLine={false}
            tickLine={false}
            width={54}
          />
          <Tooltip
            contentStyle={{
              background: "#101A2C",
              border: "1px solid #1C2B42",
              borderRadius: 8,
              fontFamily: "var(--font-mono)",
              fontSize: 12,
            }}
            labelStyle={{ color: "#8B96A5" }}
          />
          <Area
            type="monotone"
            dataKey="close"
            stroke={up ? "#3DD68C" : "#FF6B5B"}
            strokeWidth={2}
            fill="url(#fillClose)"
          />
          <ReferenceDot
            x={chartData[chartData.length - 1].date}
            y={prediction.predicted_close}
            r={5}
            fill="#F5B942"
            stroke="#0B1220"
            strokeWidth={2}
          />
        </AreaChart>
      </ResponsiveContainer>
      <p className="eyebrow mt-2">
        <span className="text-signal">●</span> amber point = model forecast, not yet realized
      </p>
    </div>
  );
}
