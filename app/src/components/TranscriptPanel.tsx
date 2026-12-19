"use client";

import { useMemo, useState } from "react";
import { ChevronDown, ChevronUp, ExternalLink, Search } from "lucide-react";
import { buildYouTubeTimestampUrl, formatTimestamp } from "@/lib/api";
import type { TranscriptSegment } from "@/lib/types";

interface TranscriptPanelProps {
  segments: TranscriptSegment[];
  videoUrl: string;
  isSample: boolean;
  highlightedStart: number | null;
  expanded: boolean;
  onToggleExpanded: () => void;
}

export function TranscriptPanel({
  segments,
  videoUrl,
  isSample,
  highlightedStart,
  expanded,
  onToggleExpanded,
}: TranscriptPanelProps) {
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return segments;
    return segments.filter(
      (seg) =>
        seg.text.toLowerCase().includes(q) ||
        formatTimestamp(seg.start).includes(q)
    );
  }, [segments, query]);

  return (
    <section className="rounded-xl border border-line bg-surface shadow-[0_1px_2px_rgba(23,22,20,0.04)]">
      <button
        type="button"
        onClick={onToggleExpanded}
        className="flex w-full items-center justify-between gap-3 px-5 py-3.5 text-left transition-colors hover:bg-canvas/70 sm:px-6"
        aria-expanded={expanded}
      >
        <div className="flex items-center gap-2.5">
          <h2 className="text-sm font-semibold text-ink">
            Timestamped Transcript
          </h2>
          <span className="rounded-md bg-surface-muted px-2 py-0.5 font-mono text-[11px] font-medium text-ink-muted tabular-nums">
            {segments.length} cues
          </span>
        </div>
        {expanded ? (
          <ChevronUp className="h-4 w-4 text-ink-muted" strokeWidth={1.75} />
        ) : (
          <ChevronDown className="h-4 w-4 text-ink-muted" strokeWidth={1.75} />
        )}
      </button>

      {expanded && (
        <div className="border-t border-line">
          <div className="border-b border-line bg-canvas/50 px-5 py-2.5 sm:px-6">
            <label className="relative flex items-center">
              <Search
                className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-ink-muted"
                strokeWidth={1.75}
              />
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Filter transcript by keyword or timestamp..."
                className="w-full rounded-lg border border-line bg-surface py-1.5 pl-8 pr-3 text-xs text-ink placeholder:text-ink-muted focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
              />
            </label>
          </div>

          <div className="max-h-[420px] divide-y divide-line overflow-y-auto">
            {filtered.length === 0 ? (
              <p className="px-5 py-6 text-center text-xs text-ink-muted">
                No transcript cues match &ldquo;{query}&rdquo;.
              </p>
            ) : (
              filtered.map((seg) => {
                const isHighlighted =
                  highlightedStart !== null &&
                  Math.abs(seg.start - highlightedStart) < 1;
                const label = formatTimestamp(seg.start);
                return (
                  <div
                    key={`${seg.start}-${label}`}
                    id={`transcript-cue-${Math.floor(seg.start)}`}
                    className={`group grid grid-cols-[auto_1fr] gap-3.5 px-5 py-3 text-sm transition-colors sm:px-6 ${
                      isHighlighted
                        ? "segment-highlighted ring-1 ring-inset ring-accent-border"
                        : "hover:bg-canvas/70"
                    }`}
                  >
                    <div className="flex flex-col items-start gap-1">
                      <span
                        className={`rounded-md px-1.5 py-0.5 font-mono text-[11px] font-medium tabular-nums ${
                          isHighlighted
                            ? "bg-accent text-white"
                            : "bg-surface-muted text-ink-secondary"
                        }`}
                      >
                        {label}
                      </span>
                      {!isSample && (
                        <a
                          href={buildYouTubeTimestampUrl(videoUrl, seg.start)}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-0.5 text-[10px] text-ink-muted opacity-0 transition-opacity hover:text-accent group-hover:opacity-100"
                          title={`Open YouTube at ${label}`}
                        >
                          <ExternalLink className="h-2.5 w-2.5" />
                        </a>
                      )}
                    </div>
                    <p className="leading-relaxed text-ink-secondary">
                      {seg.text}
                    </p>
                  </div>
                );
              })
            )}
          </div>
        </div>
      )}
    </section>
  );
}
