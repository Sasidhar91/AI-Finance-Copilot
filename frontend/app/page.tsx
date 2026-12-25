"use client";

import { useEffect, useState } from "react";
import {
  api,
  AccuracySummary,
  Prediction,
  PortfolioResult,
} from "@/lib/api";

import TickerTape from "./components/TickerTape";
import PredictionPanel from "./components/PredictionPanel";
import InsightPanel from "./components/InsightPanel";
import PortfolioPanel from "./components/PortfolioPanel";
import AccuracyPanel from "./components/AccuracyPanel";
import ChatPanel from "./components/ChatPanel";
import PriceAlerts from "./components/PriceAlerts";
import { PriceAlert } from "@/lib/api";

const STOCK_INFO: Record<
  string,
  {
    name: string;
    logo: string;
  }
> = {
  AAPL: {
    name: "Apple Inc.",
    logo: "https://cdn.simpleicons.org/apple",
  },

  MSFT: {
    name: "Microsoft Corporation",
    logo: "https://cdn.simpleicons.org/microsoft",
  },

  GOOGL: {
    name: "Alphabet Inc.",
    logo: "https://cdn.simpleicons.org/google",
  },

  AMZN: {
    name: "Amazon.com, Inc.",
    logo: "https://cdn.simpleicons.org/amazon",
  },

  TSLA: {
    name: "Tesla, Inc.",
    logo: "https://cdn.simpleicons.org/tesla",
  },

  NVDA: {
    name: "NVIDIA Corporation",
    logo: "https://cdn.simpleicons.org/nvidia",
  },

  "INFY.NS": {
    name: "Infosys Limited",
    logo: "https://cdn.simpleicons.org/infosys",
  },

  "HDFCBANK.NS": {
    name: "HDFC Bank Limited",
    logo: "https://cdn.simpleicons.org/hdfcbank",
  },

  "RELIANCE.NS": {
    name: "Reliance Industries Limited",
    logo: "https://cdn.simpleicons.org/relianceindustries",
  },

  "TCS.NS": {
    name: "Tata Consultancy Services",
    logo: "https://cdn.simpleicons.org/tcs",
  },
};

export default function Home() {
  const [tickers, setTickers] = useState<string[]>([]);
  const [tapePredictions, setTapePredictions] = useState<Prediction[]>([]);

  const [selected, setSelected] = useState<string>("AAPL");
  const [search, setSearch] = useState("");

  const [prediction, setPrediction] = useState<Prediction | null>(null);
  const [predictionLoading, setPredictionLoading] = useState(true);

  const [insight, setInsight] = useState<string | null>(null);
  const [insightLoading, setInsightLoading] = useState(true);

  const [accuracy, setAccuracy] = useState<AccuracySummary | null>(null);
  const [accuracyLoading, setAccuracyLoading] = useState(true);

  const [portfolio, setPortfolio] = useState<PortfolioResult | null>(null);
  const [portfolioLoading, setPortfolioLoading] = useState(false);

  const [apiError, setApiError] = useState<string | null>(null);
  const [apiConnected, setApiConnected] = useState(false);
  const [alertNotice, setAlertNotice] = useState<string | null>(null);

  useEffect(() => {
    const onTriggered = (event: Event) => {
      const alert = (event as CustomEvent<PriceAlert>).detail;
      setAlertNotice(`${alert.ticker} crossed your ${alert.direction} limit of ${alert.target.toFixed(2)} (now ${alert.current_price?.toFixed(2)}).`);
      window.setTimeout(() => setAlertNotice(null), 8000);
    };
    window.addEventListener("price-alert-triggered", onTriggered);
    return () => window.removeEventListener("price-alert-triggered", onTriggered);
  }, []);

  /* --------------------------------------------------
     LOAD AVAILABLE TICKERS + MARKET TAPE
  -------------------------------------------------- */

  useEffect(() => {
    api
      .tickers()
      .then(async ({ tickers }) => {
        setApiConnected(true);
        setApiError(null);
        setTickers(tickers);

        if (tickers.length > 0) {
          setSelected(tickers[0]);
        }
      })
      .catch((e) => {
        setApiConnected(false);
        setApiError(`Backend connection failed. Start FastAPI on 127.0.0.1:8000. ${String(e)}`);
      });

    api
      .accuracy(360)
      .then(setAccuracy)
      .catch((e) => setApiError(String(e)))
      .finally(() => setAccuracyLoading(false));
  }, []);

  /* --------------------------------------------------
     LOAD SELECTED STOCK
  -------------------------------------------------- */

  useEffect(() => {
    if (!selected) return;

    setPredictionLoading(true);
    setInsightLoading(true);
    setApiError(null);

    api
      .predict(selected)
      .then((result) => {
        setPrediction(result);
        setTapePredictions((current) => [
          ...current.filter((item) => item.ticker !== result.ticker),
          result,
        ]);
      })
      .catch((e) => setApiError(String(e)))
      .finally(() => setPredictionLoading(false));

    api
      .insight(selected)
      .then((result) => setInsight(result.insight))
      .catch((e) => setApiError(String(e)))
      .finally(() => setInsightLoading(false));
  }, [selected]);

  /* --------------------------------------------------
     SEARCH
  -------------------------------------------------- */

  const handleSearch = async () => {
    const ticker = search.trim().toUpperCase();

    if (!ticker) return;

    try {
      setApiError(null);

      // Get the actual prediction for the searched ticker
      const result = await api.predict(ticker);

      // Add ticker to watchlist if it isn't already there
      setTickers((current) =>
        current.includes(ticker) ? current : [...current, ticker]
      );

      // Add its prediction to the ticker tape/watchlist data
      setTapePredictions((current) => {
        const existing = current.filter(
          (item) => item.ticker !== ticker
        );

        return [...existing, result];
      });

      // Make it the active stock
      setSelected(ticker);

      // Clear search box
      setSearch("");
    } catch (e) {
      setApiError(
        `Couldn't analyze ${ticker}. Make sure it is a supported ticker.`
      );
    }
  };

  const handleSearchKeyDown = (
    event: React.KeyboardEvent<HTMLInputElement>
  ) => {
    if (event.key === "Enter") {
      handleSearch();
    }
  };

  /* --------------------------------------------------
     PORTFOLIO
  -------------------------------------------------- */

  const handleAnalyzePortfolio = (picked: string[]) => {
    setPortfolioLoading(true);

    api
      .portfolio(picked)
      .then(setPortfolio)
      .catch((e) => setApiError(String(e)))
      .finally(() => setPortfolioLoading(false));
  };

  /* --------------------------------------------------
     HELPERS
  -------------------------------------------------- */

  const selectedPrediction = prediction;

  const currentPrice = selectedPrediction?.last_close ?? null;
  const predictedPrice = selectedPrediction?.predicted_close ?? null;
  const predictedReturn = selectedPrediction?.predicted_return_pct ?? null;

  const isUp = selectedPrediction?.direction === "up";

  return (
    <main className="min-h-screen">
      {/* ==================================================
          TOP MARKET TAPE
      ================================================== */}

      <TickerTape
        predictions={tapePredictions}
        accuracyPct={accuracy?.direction_accuracy_pct ?? null}
        selected={selected}
        onSelect={setSelected}
      />

      {/* ==================================================
          APPLICATION HEADER
      ================================================== */}

      <header className="border-b border-ink-border bg-[#091426]">
        <div className="max-w-[1500px] mx-auto px-5 h-16 flex items-center gap-6">
          <div className="flex items-center gap-3 min-w-fit">
            <div className="w-9 h-9 rounded-lg bg-[#0879c9] flex items-center justify-center font-bold">
              AI
            </div>

            <div>
              <div className="font-semibold leading-none">
                Finance Copilot
              </div>

              <div className="eyebrow mt-1">
                AI Market Intelligence
              </div>
            </div>
          </div>

          {/* SEARCH */}

          <div className="flex-1 max-w-2xl mx-auto relative">
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              onKeyDown={handleSearchKeyDown}
              placeholder="Search stocks, ETFs & more..."
              className="w-full h-10 px-4 pr-24 rounded-lg bg-[#0c1729] border border-[#2b4262] text-sm text-white placeholder:text-[#718198] focus:border-[#3b9cff]"
            />

            <button
              onClick={handleSearch}
              className="absolute right-1 top-1 h-8 px-4 rounded-md bg-[#0879c9] hover:bg-[#0d8bdc] text-white text-sm font-medium"
            >
              Analyze
            </button>
          </div>

          <div className="hidden md:block text-right">
            <div className="eyebrow">System status</div>

            <div className="flex items-center gap-2 text-xs mt-1">
              <span className={`w-2 h-2 rounded-full ${apiConnected ? "bg-[#20d99a]" : "bg-[#ff5c5c]"}`} />
              <span className={apiConnected ? "text-[#20d99a]" : "text-[#ff7b7b]"}>{apiConnected ? "API CONNECTED" : "API OFFLINE"}</span>
            </div>
          </div>
        </div>
      </header>

      {/* ==================================================
          MAIN TERMINAL
      ================================================== */}

      <div className="max-w-[1500px] mx-auto px-4 py-5">
        <div className="grid grid-cols-1 xl:grid-cols-[240px_minmax(0,1fr)_300px] gap-4">
          {/* ==================================================
              LEFT WATCHLIST
          ================================================== */}

          <aside className="panel p-3 h-fit xl:sticky xl:top-4">
            <div className="flex items-center justify-between px-2 py-2">
              <div>
                <div className="font-semibold">Watchlist</div>
                <div className="eyebrow mt-1">
                  {tickers.length} symbols
                </div>
              </div>

              <button
                onClick={() => {
                  setSearch("");
                }}
                className="text-[#718198] hover:text-white text-xl"
              >
                +
              </button>
            </div>

            <div className="border-t border-[#243652] my-2" />

            <div className="space-y-1">
              {tickers.map((ticker) => {
                const tapePrediction = tapePredictions.find(
                  (item) => item.ticker === ticker
                );

                const active = ticker === selected;

                return (
                  <button
                    key={ticker}
                    onClick={() => setSelected(ticker)}
                    className={`w-full text-left px-3 py-3 rounded-lg transition ${
                      active
                        ? "bg-[#142d4a] border border-[#287fbe]"
                        : "hover:bg-[#101f34] border border-transparent"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-3 min-w-0">
                        {/* Company logo */}
                        <div className="w-9 h-9 rounded-full bg-white flex items-center justify-center overflow-hidden shrink-0">
                          {STOCK_INFO[ticker] ? (
                            <img
                              src={STOCK_INFO[ticker].logo}
                              alt=""
                              className="w-6 h-6 object-contain"
                              onError={(e) => {
                                e.currentTarget.style.display = "none";
                              }}
                            />
                          ) : (
                            <span className="text-[#0b1220] font-bold text-xs">
                              {ticker.replace(".NS", "").slice(0, 2)}
                            </span>
                          )}
                        </div>

                        {/* Company name + ticker */}
                        <div className="min-w-0">
                          <div
                            className={`font-semibold text-sm truncate ${
                              active ? "text-white" : "text-[#c3cfdf]"
                            }`}
                          >
                            {STOCK_INFO[ticker]?.name || ticker}
                          </div>

                          <div className="text-xs text-[#718198] mt-0.5">
                            {ticker}
                          </div>
                        </div>
                      </div>

                      {tapePrediction && (
                        <span
                          className={
                            tapePrediction.direction === "up"
                              ? "text-[#20d99a]"
                              : "text-[#ff5c5c]"
                          }
                        >
                          {tapePrediction.direction === "up" ? "▲" : "▼"}
                        </span>
                      )}
                    </div>

                    {tapePrediction && (
                      <div className="flex justify-between mt-2 text-xs">
                        <span className="text-[#8fa0b8]">
                          {tapePrediction.last_close.toFixed(2)}
                        </span>

                        <span
                          className={
                            tapePrediction.predicted_return_pct >= 0
                              ? "text-[#20d99a]"
                              : "text-[#ff5c5c]"
                          }
                        >
                          {tapePrediction.predicted_return_pct >= 0
                            ? "+"
                            : ""}
                          {tapePrediction.predicted_return_pct.toFixed(2)}%
                        </span>
                      </div>
                    )}
                  </button>
                );
              })}
            </div>

            <div className="border-t border-[#243652] mt-3 pt-3 px-2">
              <div className="eyebrow">Quick search</div>

              <div className="text-xs text-[#718198] mt-2 leading-5">
                Enter any supported market ticker above to analyze it.
              </div>
            </div>
          </aside>

          {/* ==================================================
              CENTER CONTENT
          ================================================== */}

          <section className="min-w-0 space-y-4">
            {/* STOCK HEADER */}

            <div className="panel px-5 py-4">
              <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
                <div>
                  <div className="eyebrow">Stock analysis</div>

                  <div className="flex items-center gap-3 mt-1">
                    <h1 className="text-3xl font-bold">
                      {selected}
                    </h1>

                    <span className="status-badge warning">
                      AI ANALYZED
                    </span>
                  </div>

                  <div className="text-sm text-[#718198] mt-1">
                    Market data · Technical analysis · ML forecast
                  </div>
                </div>

                {currentPrice !== null && (
                  <div className="text-right">
                    <div className="text-3xl font-bold tabular">
                      {currentPrice.toFixed(2)}
                    </div>

                    {predictedReturn !== null && (
                      <div
                        className={
                          predictedReturn >= 0
                            ? "text-gain text-sm font-semibold"
                            : "text-loss text-sm font-semibold"
                        }
                      >
                        {predictedReturn >= 0 ? "▲" : "▼"}{" "}
                        {Math.abs(predictedReturn).toFixed(2)}%
                        {" next session"}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>

            {/* PRICE FORECAST */}

            <PredictionPanel
              prediction={prediction}
              loading={predictionLoading}
            />

            {/* QUICK METRICS */}

            {!predictionLoading && prediction && (
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                <div className="metric-card">
                  <div className="metric-label">Current price</div>
                  <div className="metric-value">
                    {currentPrice?.toFixed(2)}
                  </div>
                </div>

                <div className="metric-card">
                  <div className="metric-label">Forecast</div>
                  <div className="metric-value">
                    {predictedPrice?.toFixed(2)}
                  </div>
                </div>

                <div className="metric-card">
                  <div className="metric-label">Expected return</div>
                  <div
                    className={`metric-value ${
                      isUp ? "text-gain" : "text-loss"
                    }`}
                  >
                    {predictedReturn !== null
                      ? `${predictedReturn >= 0 ? "+" : ""}${predictedReturn.toFixed(
                          2
                        )}%`
                      : "--"}
                  </div>
                </div>

                <div className="metric-card">
                  <div className="metric-label">Confidence</div>
                  <div className="metric-value">
                    {prediction.confidence.toFixed(1)}%
                  </div>
                </div>
              </div>
            )}

            {/* MODEL PERFORMANCE */}

            <AccuracyPanel
              accuracy={accuracy}
              loading={accuracyLoading}
            />

            <PriceAlerts ticker={selected} currentPrice={currentPrice} />
          </section>

          {/* ==================================================
              RIGHT INTELLIGENCE PANEL
          ================================================== */}

          <aside className="space-y-4">
            {/* AI FORECAST */}

            <div className="panel p-5">
              <div className="eyebrow">AI forecast</div>

              <h2 className="text-xl font-semibold mt-2">
                {selected}
              </h2>

              {predictionLoading ? (
                <div className="text-sm text-[#718198] mt-5">
                  Analyzing market data...
                </div>
              ) : prediction ? (
                <>
                  <div className="mt-5">
                    <div
                      className={`text-3xl font-bold ${
                        isUp ? "text-gain" : "text-loss"
                      }`}
                    >
                      {isUp ? "▲ UP" : "▼ DOWN"}
                    </div>

                    <div className="text-sm text-[#9aa9bd] mt-1">
                      Next-session model direction
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-3 mt-5">
                    <div className="metric-card">
                      <div className="metric-label">Confidence</div>

                      <div className="metric-value">
                        {prediction.confidence.toFixed(1)}%
                      </div>
                    </div>

                    <div className="metric-card">
                      <div className="metric-label">Return</div>

                      <div
                        className={`metric-value ${
                          isUp ? "text-gain" : "text-loss"
                        }`}
                      >
                        {prediction.predicted_return_pct >= 0
                          ? "+"
                          : ""}
                        {prediction.predicted_return_pct.toFixed(2)}%
                      </div>
                    </div>
                  </div>
                </>
              ) : (
                <div className="text-sm text-[#718198] mt-4">
                  No prediction available.
                </div>
              )}
            </div>

            {/* AI INSIGHT */}

            <InsightPanel
              ticker={selected}
              insight={insight}
              loading={insightLoading}
            />

            {/* PORTFOLIO */}

            <PortfolioPanel
              allTickers={tickers}
              portfolio={portfolio}
              loading={portfolioLoading}
              onAnalyze={handleAnalyzePortfolio}
            />
          </aside>
        </div>
        {/* ==================================================
            FINANCE COPILOT
        ================================================== */}

        <div className="mt-6">
          <ChatPanel ticker={selected} />
        </div>

        {alertNotice && (
          <div role="status" className="fixed right-5 bottom-5 z-50 max-w-sm rounded-xl border border-[#20d99a]/40 bg-[#0c1729] p-4 shadow-2xl">
            <div className="text-xs font-semibold uppercase tracking-wider text-[#20d99a]">Price alert triggered</div>
            <div className="text-sm text-white mt-1">{alertNotice}</div>
          </div>
        )}
        
        {/* ==================================================
            ERROR
        ================================================== */}

        {apiError && (
          <div className="panel border-l-2 border-l-[#ff5c5c] p-4 mt-4 text-sm text-[#ff7b7b]">
            <strong>API connection issue:</strong> {apiError}
          </div>
        )}

        {/* ==================================================
            FOOTER
        ================================================== */}

        <footer className="eyebrow border-t border-[#243652] mt-8 pt-5 pb-8">
          Finance Copilot · Educational market intelligence ·
          Model-generated analysis is not financial advice.
        </footer>
      </div>
    </main>
  );
}
