"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api, PriceAlert } from "@/lib/api";

export default function PriceAlerts({ ticker, currentPrice }: { ticker: string; currentPrice: number | null }) {
  const [alerts, setAlerts] = useState<PriceAlert[]>([]);
  const [direction, setDirection] = useState<"above" | "below">("above");
  const [target, setTarget] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const seen = useRef(new Set<string>());

  const refresh = useCallback(async () => {
    const result = await api.alerts();
    setAlerts(result.alerts);
    for (const alert of result.alerts) {
      if (alert.status === "triggered" && !seen.current.has(alert.id)) {
        seen.current.add(alert.id);
        window.dispatchEvent(new CustomEvent("price-alert-triggered", { detail: alert }));
      }
    }
  }, []);

  useEffect(() => {
    refresh().catch(() => setError("Could not load saved alerts."));
    const timer = window.setInterval(() => refresh().catch(() => undefined), 15000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  async function addAlert(event: React.FormEvent) {
    event.preventDefault();
    const price = Number(target);
    if (!Number.isFinite(price) || price <= 0) {
      setError("Enter a price greater than zero.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await api.createAlert(ticker, direction, price);
      setTarget("");
      await refresh();
    } catch {
      setError("Could not create this alert. Check the ticker and try again.");
    } finally {
      setBusy(false);
    }
  }

  async function removeAlert(id: string) {
    try {
      await api.deleteAlert(id);
      setAlerts((items) => items.filter((item) => item.id !== id));
    } catch {
      setError("Could not remove this alert.");
    }
  }

  return (
    <section className="panel p-5" aria-label="Price alerts">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="eyebrow">Price alarms</div>
          <h2 className="text-xl font-semibold mt-1">Get notified at your price</h2>
          <p className="text-xs text-[#718198] mt-1">Alerts are saved and checked by the server while it is running.</p>
        </div>
        {currentPrice !== null && <div className="text-right"><div className="eyebrow">{ticker} current</div><div className="font-semibold tabular mt-1">{currentPrice.toFixed(2)}</div></div>}
      </div>

      <form onSubmit={addAlert} className="grid grid-cols-1 sm:grid-cols-[minmax(0,1fr)_150px_150px_auto] gap-2 mt-4">
        <div className="rounded-lg border border-[#2b4262] bg-[#0c1729] px-3 py-2 text-sm font-semibold">{ticker}</div>
        <select aria-label="Price condition" value={direction} onChange={(e) => setDirection(e.target.value as "above" | "below")} className="rounded-lg border border-[#2b4262] bg-[#0c1729] px-3 py-2 text-sm">
          <option value="above">Crosses above</option><option value="below">Crosses below</option>
        </select>
        <input aria-label="Target price" type="number" min="0.01" step="0.01" value={target} onChange={(e) => setTarget(e.target.value)} placeholder="Target price" className="rounded-lg border border-[#2b4262] bg-[#0c1729] px-3 py-2 text-sm" />
        <button disabled={busy} className="rounded-lg bg-[#0879c9] px-4 py-2 text-sm font-semibold hover:bg-[#0d8bdc] disabled:opacity-50">{busy ? "Saving…" : "Create alert"}</button>
      </form>
      {error && <p role="alert" className="text-xs text-[#ff7b7b] mt-2">{error}</p>}

      <div className="mt-4 border-t border-[#243652] pt-3">
        <div className="flex items-center justify-between mb-2"><span className="eyebrow">Your alerts</span><span className="text-xs text-[#718198]">{alerts.length}</span></div>
        {alerts.length === 0 ? <p className="text-sm text-[#718198] py-2">No alerts yet. Set a price above to get started.</p> : <div className="space-y-2">
          {alerts.map((alert) => <div key={alert.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-[#0c1729] border border-[#223651] px-3 py-2">
            <div className="flex items-center gap-3"><span className={`status-badge ${alert.status === "triggered" ? "gain" : "warning"}`}>{alert.status}</span><span className="text-sm font-semibold">{alert.ticker}</span><span className="text-sm text-[#9aa9bd]">{alert.direction === "above" ? "above" : "below"} <b className="text-white tabular">{alert.target.toFixed(2)}</b></span>{alert.status === "triggered" && <span className="text-xs text-[#20d99a]">Hit at {alert.current_price?.toFixed(2)}</span>}</div>
            <button onClick={() => removeAlert(alert.id)} className="text-xs text-[#8fa0b8] hover:text-white">Remove</button>
          </div>)}
        </div>}
      </div>
    </section>
  );
}
