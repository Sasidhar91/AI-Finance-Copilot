"use client";

import { useState } from "react";
import { api } from "@/lib/api";

type Message = {
  role: "user" | "assistant";
  content: string;
};

type ChatPanelProps = {
  ticker: string;
};

export default function ChatPanel({ ticker }: ChatPanelProps) {
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "assistant",
      content:
        "Hi! I'm your Finance Copilot. Ask me why the model predicts this move, what the risks are, or how the technical indicators support the prediction.",
    },
  ]);

  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);

  const sendMessage = async (message?: string) => {
    const text = (message ?? input).trim();

    if (!text || loading) return;

    setMessages((prev) => [
      ...prev,
      {
        role: "user",
        content: text,
      },
    ]);

    setInput("");
    setLoading(true);

    try {
      const result = await api.chat(text, ticker);

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: result.response,
        },
      ]);
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content:
            "Sorry, I couldn't reach the Finance AI backend. Make sure the FastAPI server is running.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="panel p-5">
      <div className="mb-4">
        <span className="eyebrow">FINANCE COPILOT</span>

        <h2 className="text-2xl font-bold mt-2">
          Ask about {ticker}
        </h2>

        <p className="text-text-muted text-sm mt-1">
          Ask questions about the model prediction and technical evidence.
        </p>
      </div>

      <div className="flex flex-wrap gap-2 mb-4">
        <button
          onClick={() =>
            sendMessage("Why is this stock predicted to move this way?")
          }
          className="px-3 py-2 rounded-lg border border-ink-border text-sm hover:border-yellow-400 transition"
        >
          Why this prediction?
        </button>

        <button
          onClick={() =>
            sendMessage("What are the biggest risks right now?")
          }
          className="px-3 py-2 rounded-lg border border-ink-border text-sm hover:border-yellow-400 transition"
        >
          Biggest risks
        </button>

        <button
          onClick={() =>
            sendMessage("Explain the technical indicators in simple terms.")
          }
          className="px-3 py-2 rounded-lg border border-ink-border text-sm hover:border-yellow-400 transition"
        >
          Explain indicators
        </button>
      </div>

      <div className="h-80 overflow-y-auto rounded-xl border border-ink-border bg-black/10 p-4 space-y-4">
        {messages.map((message, index) => (
          <div
            key={index}
            className={
              message.role === "user"
                ? "flex justify-end"
                : "flex justify-start"
            }
          >
            <div
              className={
                message.role === "user"
                  ? "max-w-[80%] rounded-xl px-4 py-3 bg-yellow-500 text-black text-sm"
                  : "max-w-[80%] rounded-xl px-4 py-3 bg-panel text-text text-sm whitespace-pre-line"
              }
            >
              {message.content}
            </div>
          </div>
        ))}

        {loading && (
          <div className="text-sm text-text-muted">
            Finance Copilot is analyzing...
          </div>
        )}
      </div>

      <div className="flex gap-3 mt-4">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              sendMessage();
            }
          }}
          placeholder={`Ask something about ${ticker}...`}
          className="flex-1 rounded-lg border border-ink-border bg-[#0b1424] px-4 py-3 text-white outline-none focus:border-yellow-400"
        />

        <button
          onClick={() => sendMessage()}
          disabled={loading || !input.trim()}
          className="px-6 py-3 rounded-lg bg-yellow-500 text-black font-semibold disabled:opacity-40"
        >
          {loading ? "..." : "Send"}
        </button>
      </div>

      <p className="text-xs text-text-muted mt-3">
        Model-generated analysis only. Not financial advice.
      </p>
    </section>
  );
}