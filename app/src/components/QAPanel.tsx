"use client";

import { useState, type FormEvent } from "react";
import { ArrowUp, Loader2, MessageSquareText, Quote } from "lucide-react";
import type { QAMessage } from "@/lib/types";

interface QAPanelProps {
  messages: QAMessage[];
  suggestedQuestions: string[];
  isAsking: boolean;
  isSample: boolean;
  error: string | null;
  onAsk: (question: string) => void;
  onJumpToTimestamp: (seconds: number) => void;
}

export function QAPanel({
  messages,
  suggestedQuestions,
  isAsking,
  isSample,
  error,
  onAsk,
  onJumpToTimestamp,
}: QAPanelProps) {
  const [input, setInput] = useState("");

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || isAsking) return;
    onAsk(trimmed);
    setInput("");
  };

  return (
    <aside className="flex flex-col rounded-xl border border-line bg-surface shadow-[0_1px_2px_rgba(23,22,20,0.04)] lg:max-h-[calc(100dvh-5.5rem)]">
      <header className="flex items-start justify-between gap-3 border-b border-line px-5 py-4">
        <div className="flex items-start gap-2.5">
          <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-line bg-surface-muted text-ink-secondary">
            <MessageSquareText className="h-4 w-4" strokeWidth={1.75} />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-ink">
              Ask the Transcript
            </h2>
            <p className="text-xs text-ink-muted">
              Grounded answers with clickable timestamp citations
            </p>
          </div>
        </div>
        {isSample && (
          <span className="shrink-0 whitespace-nowrap rounded-md border border-amber-200 bg-amber-50 px-2 py-0.5 font-mono text-[10px] font-medium text-amber-800">
            Sample Q&amp;A
          </span>
        )}
      </header>

      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4 min-h-[240px]">
        {messages.length === 0 ? (
          <div className="space-y-3">
            <p className="text-xs leading-relaxed text-ink-muted">
              Query any detail from the transcript. Every citation badge jumps
              straight to the supporting line.
            </p>
            {suggestedQuestions.length > 0 && (
              <div className="space-y-1.5">
                <p className="text-[10px] font-semibold uppercase tracking-[0.08em] text-ink-muted">
                  Suggested questions
                </p>
                <div className="flex flex-col gap-1.5">
                  {suggestedQuestions.map((question) => (
                    <button
                      key={question}
                      type="button"
                      disabled={isAsking}
                      onClick={() => onAsk(question)}
                      className="rounded-lg border border-line bg-canvas px-3 py-2 text-left text-xs leading-snug text-ink-secondary transition-colors hover:border-accent-border hover:bg-accent-soft hover:text-ink disabled:opacity-50"
                    >
                      {question}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className="space-y-4">
            {messages.map((msg) => (
              <div
                key={msg.id}
                className={
                  msg.role === "user"
                    ? "ml-6 rounded-lg bg-ink px-3.5 py-2.5 text-xs leading-relaxed text-white"
                    : "rounded-lg border border-line bg-canvas px-3.5 py-3 text-xs leading-relaxed text-ink"
                }
              >
                <p>{msg.content}</p>

                {msg.role === "assistant" &&
                  msg.citations &&
                  msg.citations.length > 0 && (
                    <div className="mt-3 space-y-2 border-t border-line pt-2.5">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-[10px] font-semibold uppercase tracking-[0.06em] text-ink-muted">
                          Citations
                        </span>
                        {msg.citations.map((cit) => (
                          <button
                            key={`${msg.id}-${cit.timestamp}`}
                            type="button"
                            onClick={() => onJumpToTimestamp(cit.start_seconds)}
                            className="inline-flex items-center gap-1 rounded-md border border-accent-border bg-accent-soft px-2 py-0.5 font-mono text-[11px] font-medium text-accent tabular-nums transition-colors hover:bg-accent hover:text-white"
                            title={cit.excerpt}
                          >
                            {cit.timestamp}
                          </button>
                        ))}
                      </div>
                      <p className="flex items-start gap-1.5 text-[11px] leading-snug text-ink-muted">
                        <Quote className="mt-0.5 h-3 w-3 shrink-0" />
                        <span className="line-clamp-2">
                          {msg.citations[0].excerpt}
                        </span>
                      </p>
                      <div className="flex items-center justify-between pt-0.5 font-mono text-[10px] text-ink-muted">
                        <span>
                          {msg.source === "sample-retrieval"
                            ? "source: sample-retrieval"
                            : `model: ${msg.model ?? "ollama"}`}
                        </span>
                        <span>
                          {msg.grounded ? "grounded" : "insufficient source"}
                        </span>
                      </div>
                    </div>
                  )}
              </div>
            ))}

            {isAsking && (
              <div className="flex items-center gap-2 rounded-lg border border-line bg-canvas px-3.5 py-2.5 text-xs text-ink-muted">
                <Loader2 className="h-3.5 w-3.5 animate-spin text-accent" />
                <span>Searching transcript segments...</span>
              </div>
            )}
          </div>
        )}

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800">
            {error}
          </div>
        )}
      </div>

      <form
        onSubmit={handleSubmit}
        className="border-t border-line bg-canvas/50 p-3"
      >
        <div className="flex items-center gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a question about this video..."
            aria-label="Ask a question about this video"
            disabled={isAsking}
            className="min-w-0 flex-1 rounded-lg border border-line bg-surface px-3 py-2 text-xs text-ink placeholder:text-ink-muted focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15 disabled:opacity-60"
          />
          <button
            type="submit"
            disabled={isAsking || input.trim().length < 2}
            aria-label="Send question"
            className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent text-white transition-colors hover:bg-accent-hover disabled:bg-line-strong disabled:text-ink-muted disabled:cursor-not-allowed"
          >
            {isAsking ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <ArrowUp className="h-4 w-4" strokeWidth={2} />
            )}
          </button>
        </div>
      </form>
    </aside>
  );
}
