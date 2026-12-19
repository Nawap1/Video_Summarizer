"use client";

import { useState } from "react";
import { Check, Copy, Download, FileText, ListChecks, Clock } from "lucide-react";
import type { SummaryMode, SummaryPayload } from "@/lib/types";

interface SummaryCardProps {
  mode: SummaryMode;
  summary: SummaryPayload;
  videoTitle: string;
  onJumpToTimestamp: (seconds: number) => void;
}

const MODE_META: Record<
  SummaryMode,
  { label: string; subtitle: string; Icon: typeof FileText }
> = {
  brief: {
    label: "Executive Brief",
    subtitle: "Core thesis, key points, and standout quote",
    Icon: FileText,
  },
  takeaways: {
    label: "Key Takeaways",
    subtitle: "Actionable lessons linked to exact timestamps",
    Icon: ListChecks,
  },
  chapters: {
    label: "Timestamped Chapters",
    subtitle: "Structured timeline across the full session",
    Icon: Clock,
  },
};

export function SummaryCard({
  mode,
  summary,
  videoTitle,
  onJumpToTimestamp,
}: SummaryCardProps) {
  const [copied, setCopied] = useState(false);
  const { label, subtitle, Icon } = MODE_META[mode];

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(summary.markdown);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // Fallback for contexts without Clipboard API permissions.
      const area = document.createElement("textarea");
      area.value = summary.markdown;
      document.body.appendChild(area);
      area.select();
      document.execCommand("copy");
      document.body.removeChild(area);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    }
  };

  const handleExport = () => {
    const safeSlug = videoTitle
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "")
      .slice(0, 48);
    const filename = `${safeSlug || "echosummarize"}-${mode}.md`;
    const blob = new Blob([`# ${videoTitle}\n\n${summary.markdown}\n`], {
      type: "text/markdown;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  };

  return (
    <section className="rounded-xl border border-line bg-surface shadow-[0_1px_2px_rgba(23,22,20,0.04)]">
      <header className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-5 py-4 sm:px-6">
        <div className="flex items-start gap-3">
          <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent-soft text-accent border border-accent-border">
            <Icon className="h-4 w-4" strokeWidth={1.75} />
          </div>
          <div>
            <h2 className="text-base font-semibold tracking-tight text-ink">
              {label}
            </h2>
            <p className="text-xs text-ink-muted">{subtitle}</p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-canvas px-2.5 py-1.5 text-xs font-medium text-ink-secondary transition-colors hover:border-line-strong hover:text-ink"
          >
            {copied ? (
              <>
                <Check className="h-3.5 w-3.5 text-accent" strokeWidth={2} />
                <span className="text-accent">Copied</span>
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" strokeWidth={1.75} />
                <span>Copy</span>
              </>
            )}
          </button>
          <button
            type="button"
            onClick={handleExport}
            className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-canvas px-2.5 py-1.5 text-xs font-medium text-ink-secondary transition-colors hover:border-line-strong hover:text-ink"
          >
            <Download className="h-3.5 w-3.5" strokeWidth={1.75} />
            <span>Export .md</span>
          </button>
        </div>
      </header>

      <div className="space-y-5 px-5 py-5 sm:px-6">
        <p className="text-[15px] leading-relaxed text-ink-secondary max-w-[68ch]">
          {summary.overview}
        </p>

        {mode === "brief" && (
          <>
            {summary.bullets.length > 0 && (
              <div className="space-y-2.5 border-t border-line pt-4">
                <h3 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-muted">
                  Key Points
                </h3>
                <ul className="space-y-2.5">
                  {summary.bullets.map((bullet, idx) => (
                    <li
                      key={idx}
                      className="flex gap-3 text-sm leading-relaxed text-ink"
                    >
                      <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-accent" />
                      <span>{bullet}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {summary.key_quote && (
              <blockquote className="rounded-r-lg border-l-[3px] border-accent bg-accent-soft/60 px-4 py-3 text-sm leading-relaxed text-ink italic">
                &ldquo;{summary.key_quote}&rdquo;
              </blockquote>
            )}
          </>
        )}

        {mode === "takeaways" && summary.takeaways.length > 0 && (
          <ol className="divide-y divide-line border-t border-line">
            {summary.takeaways.map((item, idx) => (
              <li key={idx} className="flex gap-3.5 py-4 first:pt-4 last:pb-1">
                <span className="mt-0.5 font-mono text-xs font-medium text-ink-muted tabular-nums">
                  {String(idx + 1).padStart(2, "0")}
                </span>
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold text-ink">
                      {item.title}
                    </h3>
                    <button
                      type="button"
                      onClick={() => onJumpToTimestamp(item.start_seconds)}
                      className="rounded-md border border-accent-border bg-accent-soft px-2 py-0.5 font-mono text-[11px] font-medium text-accent tabular-nums transition-colors hover:bg-accent hover:text-white"
                      title={`Jump to ${item.timestamp} in transcript`}
                    >
                      {item.timestamp}
                    </button>
                  </div>
                  <p className="text-sm leading-relaxed text-ink-secondary">
                    {item.detail}
                  </p>
                </div>
              </li>
            ))}
          </ol>
        )}

        {mode === "chapters" && summary.chapters.length > 0 && (
          <ol className="divide-y divide-line border-t border-line">
            {summary.chapters.map((chapter, idx) => (
              <li
                key={idx}
                className="grid grid-cols-[auto_1fr] gap-3.5 py-3.5 first:pt-4 last:pb-1"
              >
                <button
                  type="button"
                  onClick={() => onJumpToTimestamp(chapter.start_seconds)}
                  className="h-fit rounded-md border border-line bg-surface-muted px-2 py-1 font-mono text-xs font-medium text-ink tabular-nums transition-colors hover:border-accent-border hover:bg-accent-soft hover:text-accent"
                  title={`Jump to ${chapter.timestamp} in transcript`}
                >
                  {chapter.timestamp}
                </button>
                <div className="space-y-1">
                  <h3 className="text-sm font-semibold text-ink">
                    {chapter.title}
                  </h3>
                  <p className="text-sm leading-relaxed text-ink-secondary">
                    {chapter.summary}
                  </p>
                </div>
              </li>
            ))}
          </ol>
        )}
      </div>
    </section>
  );
}
