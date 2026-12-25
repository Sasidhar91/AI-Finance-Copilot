"use client";

import { Prediction } from "@/lib/api";

type Props = {
  predictions: Prediction[];
  accuracyPct: number | null;
  selected: string;
  onSelect: (ticker: string) => void;
};

function TapeItem({
  p,
  selected,
  onSelect,
}: {
  p: Prediction;
  selected: boolean;
  onSelect: (t: string) => void;
}) {
  const up = p.direction === "up";
  return (
    <button
      onClick={() => onSelect(p.ticker)}
      className={`focus-ring flex items-center gap-2 px-5 py-3 border-r border-ink-border shrink-0 transition-colors ${
        selected ? "bg-ink" : "hover:bg-white/[0.02]"
      }`}
    >
      <span className="tabular text-sm font-medium text-text-primary">{p.ticker}</span>
      <span className="tabular text-sm text-text-muted">${p.last_close.toFixed(2)}</span>
      <span
        className={`tabular text-xs font-semibold ${up ? "text-gain" : "text-loss"}`}
      >
        {up ? "▲" : "▼"} {Math.abs(p.predicted_return_pct).toFixed(2)}%
      </span>
    </button>
  );
}

export default function TickerTape({ predictions, accuracyPct, selected, onSelect }: Props) {
  const items = predictions.length ? [...predictions, ...predictions] : [];

  return (
    <div className="w-full border-b border-ink-border bg-ink-panel/60 backdrop-blur">
      <div className="flex items-center justify-between px-5 pt-3">
        <div className="flex items-center gap-2">
          <span className="relative flex h-2 w-2">
            <span className="animate-pulseDot absolute inline-flex h-full w-full rounded-full bg-signal" />
          </span>
          <span className="eyebrow">Live model feed</span>
        </div>
        <div className="eyebrow flex items-center gap-1.5">
          <span>Direction accuracy, trailing window</span>
          <span className="tabular text-signal font-semibold text-sm">
            {accuracyPct === null ? "—" : `${accuracyPct.toFixed(1)}%`}
          </span>
        </div>
      </div>
      <div className="relative overflow-hidden mt-2">
        {items.length > 0 ? (
          <div className="scroll-track">
            {items.map((p, i) => (
              <TapeItem key={`${p.ticker}-${i}`} p={p} selected={selected === p.ticker} onSelect={onSelect} />
            ))}
          </div>
        ) : (
          <div className="px-5 py-3 eyebrow">Analyze a stock to add it to the live model feed.</div>
        )}
      </div>
    </div>
  );
}
