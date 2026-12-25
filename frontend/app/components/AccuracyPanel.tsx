"use client";

import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AccuracySummary } from "@/lib/api";

type Props = {
  accuracy: AccuracySummary | null;
  loading: boolean;
};

export default function AccuracyPanel({ accuracy, loading }: Props) {
  if (loading || !accuracy) {
    return (
      <div className="panel p-6 h-[300px] flex items-center justify-center">
        <span className="eyebrow">Loading track record…</span>
      </div>
    );
  }

  const chartData = accuracy.trend.map((t, i) => ({ idx: i, as_of: t.as_of.slice(5), acc: t.direction_accuracy_pct }));

  return (
    <div className="panel p-6">
      <div className="flex items-center justify-between mb-1">
        <div>
          <span className="eyebrow">Feedback loop</span>
          <h2 className="text-xl font-bold mt-1">Model accuracy over time</h2>
        </div>
        <div className="text-right">
          <div className="tabular text-2xl font-bold text-signal">
            {accuracy.direction_accuracy_pct === null ? "—" : `${accuracy.direction_accuracy_pct.toFixed(1)}%`}
          </div>
          <div className="eyebrow">last 360 unique predictions</div>
        </div>
      </div>

      <p className="text-sm text-text-muted mb-3 max-w-prose">
        Predictions are checked against the next session&apos;s actual close. Repeated entries
        for the same stock and date count once. This scorecard uses {accuracy.resolved_count}
        resolved stock-date predictions.
      </p>

      <ResponsiveContainer width="100%" height={160}>
        <LineChart data={chartData} margin={{ top: 4, right: 8, left: -24, bottom: 0 }}>
          <CartesianGrid stroke="#1C2B42" vertical={false} />
          <XAxis
            dataKey="as_of"
            stroke="#5B6678"
            tick={{ fontFamily: "var(--font-mono)", fontSize: 10 }}
            interval={Math.max(0, Math.floor(chartData.length / 6))}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            stroke="#5B6678"
            tick={{ fontFamily: "var(--font-mono)", fontSize: 10 }}
            domain={[0, 100]}
            axisLine={false}
            tickLine={false}
            width={34}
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
          <Line type="monotone" dataKey="acc" stroke="#F5B942" strokeWidth={2} dot={false} />
        </LineChart>
      </ResponsiveContainer>

      <div className="flex gap-6 mt-3">
        <div>
          <div className="eyebrow">Avg. price error</div>
          <div className="tabular text-lg font-semibold">
            {accuracy.avg_error_pct === null ? "—" : `${accuracy.avg_error_pct.toFixed(2)}%`}
          </div>
        </div>
        <div>
          <div className="eyebrow">Resolved predictions</div>
          <div className="tabular text-lg font-semibold">{accuracy.resolved_count}</div>
        </div>
      </div>
    </div>
  );
}
