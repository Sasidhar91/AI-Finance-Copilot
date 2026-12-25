"use client";

type Props = {
  ticker: string;
  insight: string | null;
  loading: boolean;
};

export default function InsightPanel({ ticker, insight, loading }: Props) {
  return (
    <div className="panel p-6 border-l-2 border-l-signal">
      <span className="eyebrow">AI investment insight</span>
      <h2 className="text-xl font-bold mt-1 mb-3">{ticker}</h2>
      {loading || !insight ? (
        <div className="space-y-2">
          <div className="h-3 bg-ink-border rounded w-full animate-pulse" />
          <div className="h-3 bg-ink-border rounded w-5/6 animate-pulse" />
          <div className="h-3 bg-ink-border rounded w-3/4 animate-pulse" />
        </div>
      ) : (
        <p className="text-sm leading-relaxed text-text-primary/90">{insight}</p>
      )}
    </div>
  );
}
