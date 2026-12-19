"use client";

import { useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  AudioLines,
  BookOpen,
  Clock,
  FileText,
  ListChecks,
  Loader2,
  PlayCircle,
  Radio,
  Sparkles,
} from "lucide-react";
import {
  askTranscript,
  fetchHealth,
  fetchSampleVideo,
  formatTimestamp,
  summarizeVideo,
  validateYouTubeUrl,
} from "@/lib/api";
import type {
  HealthResponse,
  QAMessage,
  SummaryMode,
  SummaryPayload,
  TranscriptSegment,
  VideoMetadata,
} from "@/lib/types";
import { QAPanel } from "./QAPanel";
import { SummaryCard } from "./SummaryCard";
import { TranscriptPanel } from "./TranscriptPanel";

const MODE_OPTIONS: Array<{
  id: SummaryMode;
  label: string;
  shortLabel: string;
  Icon: typeof FileText;
}> = [
  {
    id: "brief",
    label: "Executive Brief",
    shortLabel: "Brief",
    Icon: FileText,
  },
  {
    id: "takeaways",
    label: "Key Takeaways",
    shortLabel: "Takeaways",
    Icon: ListChecks,
  },
  {
    id: "chapters",
    label: "Timestamped Chapters",
    shortLabel: "Chapters",
    Icon: Clock,
  },
];

const SOURCE_LABELS: Record<string, string> = {
  "youtube-transcript-api": "YouTube Captions",
  "yt-dlp-subtitles": "yt-dlp Subtitles",
  whisper: "Whisper Audio",
  sample: "Sample Transcript",
};

interface ActiveSession {
  video: VideoMetadata;
  transcript: TranscriptSegment[];
  summaries: Partial<Record<SummaryMode, SummaryPayload>>;
  transcriptSource: string;
  model: string;
  suggestedQuestions: string[];
}

export function StudioClient() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState(false);

  const [urlInput, setUrlInput] = useState("");
  const [urlError, setUrlError] = useState<string | null>(null);
  const [activeMode, setActiveMode] = useState<SummaryMode>("brief");
  const [session, setSession] = useState<ActiveSession | null>(null);

  const [isLoading, setIsLoading] = useState(false);
  const [loadingMode, setLoadingMode] = useState<SummaryMode | null>(null);
  const [requestError, setRequestError] = useState<string | null>(null);

  const [messages, setMessages] = useState<QAMessage[]>([]);
  const [isAsking, setIsAsking] = useState(false);
  const [qaError, setQaError] = useState<string | null>(null);

  const [transcriptExpanded, setTranscriptExpanded] = useState(false);
  const [highlightedStart, setHighlightedStart] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    fetchHealth()
      .then((data) => {
        if (!active) return;
        setHealth(data);
        setHealthError(false);
      })
      .catch(() => {
        if (!active) return;
        setHealthError(true);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleLoadSample = async () => {
    setIsLoading(true);
    setRequestError(null);
    setUrlError(null);
    setQaError(null);
    try {
      const sample = await fetchSampleVideo();
      setUrlInput(sample.video.url);
      setSession({
        video: sample.video,
        transcript: sample.transcript,
        summaries: sample.summaries,
        transcriptSource: "sample",
        model: health?.ollama_reachable ? health.model : "Sample Mode",
        suggestedQuestions: sample.suggested_questions,
      });
      setActiveMode("brief");
      setMessages([]);
      setTranscriptExpanded(false);
      setHighlightedStart(null);
    } catch (err) {
      setRequestError(
        err instanceof Error
          ? err.message
          : "Could not load sample session from the API."
      );
    } finally {
      setIsLoading(false);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const validationErr = validateYouTubeUrl(urlInput);
    if (validationErr) {
      setUrlError(validationErr);
      return;
    }
    setUrlError(null);
    setRequestError(null);
    setQaError(null);
    setIsLoading(true);
    try {
      const result = await summarizeVideo(urlInput.trim(), activeMode);
      setSession({
        video: result.video,
        transcript: result.transcript,
        summaries: { [activeMode]: result.summary },
        transcriptSource: result.transcript_source,
        model: result.model,
        suggestedQuestions: [
          "What are the main arguments made in this video?",
          "Which concrete examples or numbers are mentioned?",
          "What limitations or caveats does the speaker note?",
        ],
      });
      setMessages([]);
      setTranscriptExpanded(false);
      setHighlightedStart(null);
    } catch (err) {
      setRequestError(
        err instanceof Error ? err.message : "Failed to summarize video."
      );
    } finally {
      setIsLoading(false);
    }
  };

  const handleModeChange = async (mode: SummaryMode) => {
    setActiveMode(mode);
    if (!session || session.summaries[mode] || session.video.is_sample) {
      return;
    }
    setLoadingMode(mode);
    setRequestError(null);
    try {
      const result = await summarizeVideo(session.video.url, mode);
      setSession((prev) =>
        prev
          ? {
              ...prev,
              summaries: { ...prev.summaries, [mode]: result.summary },
            }
          : prev
      );
    } catch (err) {
      setRequestError(
        err instanceof Error
          ? err.message
          : `Failed to generate ${mode} view.`
      );
    } finally {
      setLoadingMode(null);
    }
  };

  const handleAsk = async (question: string) => {
    if (!session) return;
    const userMsg: QAMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      content: question,
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsAsking(true);
    setQaError(null);
    try {
      const res = await askTranscript({
        question,
        videoId: session.video.video_id,
        transcript: session.transcript,
        sampleMode: session.video.is_sample,
        url: session.video.url,
      });
      const assistantMsg: QAMessage = {
        id: `a-${Date.now()}`,
        role: "assistant",
        content: res.answer,
        citations: res.citations,
        grounded: res.grounded,
        source: res.source,
        model: res.model,
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      setQaError(
        err instanceof Error ? err.message : "Failed to query transcript."
      );
    } finally {
      setIsAsking(false);
    }
  };

  const handleJumpToTimestamp = (seconds: number) => {
    setTranscriptExpanded(true);
    setHighlightedStart(seconds);
    window.setTimeout(() => {
      const target = document.getElementById(
        `transcript-cue-${Math.floor(seconds)}`
      );
      if (target) {
        target.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    }, 60);
  };

  const activeSummary = session?.summaries[activeMode];

  const statusTone = healthError
    ? "red"
    : health?.ollama_reachable
      ? "green"
      : health
        ? "amber"
        : "neutral";

  const statusText = healthError
    ? "API Offline"
    : health?.ollama_reachable
      ? `Ollama · ${health.model}`
      : health
        ? "Sample Mode Ready"
        : "Checking API…";

  return (
    <div className="min-h-[100dvh] flex flex-col">
      {/* Header */}
      <header className="sticky top-0 z-20 border-b border-line bg-canvas/90 backdrop-blur-md">
        <div className="mx-auto flex h-14 max-w-[1320px] items-center justify-between gap-4 px-4 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent text-white">
              <AudioLines className="h-4 w-4" strokeWidth={2} />
            </div>
            <div className="flex items-baseline gap-2">
              <span className="text-[15px] font-semibold tracking-tight text-ink">
                EchoSummarize
              </span>
              <span className="hidden rounded border border-line bg-surface-muted px-1.5 py-0.5 font-mono text-[10px] font-medium uppercase tracking-[0.06em] text-ink-muted sm:inline-block">
                Local Studio
              </span>
            </div>
          </div>

          <div
            className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 font-mono text-[11px] font-medium ${
              statusTone === "green"
                ? "border-accent-border bg-accent-soft text-accent"
                : statusTone === "amber"
                  ? "border-amber-200 bg-amber-50 text-amber-800"
                  : statusTone === "red"
                    ? "border-red-200 bg-red-50 text-red-800"
                    : "border-line bg-surface text-ink-muted"
            }`}
            role="status"
            aria-live="polite"
          >
            <span
              className={`h-2 w-2 rounded-full ${
                statusTone === "green"
                  ? "bg-emerald-600"
                  : statusTone === "amber"
                    ? "bg-amber-500"
                    : statusTone === "red"
                      ? "bg-red-500"
                      : "bg-ink-muted animate-pulse"
              }`}
            />
            <span className="whitespace-nowrap">{statusText}</span>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-[1320px] flex-1 px-4 py-5 sm:px-6 sm:py-6">
        {/* Command / Input Band */}
        <section className="mb-5 space-y-3.5">
          <div className="max-w-2xl space-y-1.5">
            <h1 className="text-2xl font-semibold tracking-[-0.03em] text-ink sm:text-3xl">
              Turn long videos into structured, cited notes.
            </h1>
            <p className="text-sm leading-relaxed text-ink-secondary">
              Local-first YouTube summarization and grounded transcript Q&amp;A
              powered by Ollama. No paid API keys required.
            </p>
          </div>

          <form
            onSubmit={handleSubmit}
            className="flex flex-col gap-2.5 sm:flex-row sm:items-start"
            noValidate
          >
            <div className="min-w-0 flex-1 space-y-1.5">
              <div className="relative">
                <input
                  type="url"
                  value={urlInput}
                  onChange={(e) => {
                    setUrlInput(e.target.value);
                    if (urlError) setUrlError(null);
                  }}
                  placeholder="https://www.youtube.com/watch?v=..."
                  aria-label="YouTube video URL"
                  aria-invalid={Boolean(urlError)}
                  className={`w-full rounded-xl border bg-surface px-4 py-3 text-sm text-ink placeholder:text-ink-muted shadow-[0_1px_2px_rgba(23,22,20,0.04)] focus:outline-none focus:ring-2 ${
                    urlError
                      ? "border-red-300 focus:border-red-500 focus:ring-red-100"
                      : "border-line-strong focus:border-accent focus:ring-accent/15"
                  }`}
                />
              </div>
              {urlError ? (
                <p className="flex items-center gap-1.5 text-xs text-red-700">
                  <AlertCircle className="h-3.5 w-3.5 shrink-0" />
                  <span>{urlError}</span>
                </p>
              ) : (
                <p className="font-mono text-[11px] text-ink-muted">
                  Supports youtube.com/watch, youtu.be, /shorts, and /embed
                  links
                </p>
              )}
            </div>

            <div className="flex shrink-0 flex-col gap-2 sm:flex-row">
              <button
                type="submit"
                disabled={isLoading}
                className="inline-flex h-[46px] items-center justify-center gap-2 rounded-xl bg-accent px-5 text-sm font-medium text-white shadow-[0_1px_2px_rgba(23,22,20,0.08)] transition-colors hover:bg-accent-hover disabled:opacity-60 disabled:cursor-not-allowed"
              >
                {isLoading ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    <span>Working…</span>
                  </>
                ) : (
                  <>
                    <Sparkles className="h-4 w-4" strokeWidth={1.75} />
                    <span>Summarize</span>
                  </>
                )}
              </button>
              <button
                type="button"
                disabled={isLoading}
                onClick={handleLoadSample}
                className="inline-flex h-[46px] items-center justify-center gap-2 rounded-xl border border-line-strong bg-surface px-4 text-sm font-medium text-ink transition-colors hover:border-accent-border hover:bg-accent-soft hover:text-accent disabled:opacity-60"
              >
                <PlayCircle className="h-4 w-4" strokeWidth={1.75} />
                <span>Load Sample Video</span>
              </button>
            </div>
          </form>

          {requestError && (
            <div className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <div className="space-y-1">
                <p className="font-medium">Unable to process request</p>
                <p className="text-xs leading-relaxed text-red-700">
                  {requestError}
                </p>
              </div>
            </div>
          )}
        </section>

        {/* Workspace or Empty State */}
        {!session ? (
          <section className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <div className="rounded-xl border border-line bg-surface p-5 space-y-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent-soft text-accent border border-accent-border">
                <BookOpen className="h-4 w-4" strokeWidth={1.75} />
              </div>
              <h2 className="text-sm font-semibold text-ink">
                Three structured reading modes
              </h2>
              <p className="text-xs leading-relaxed text-ink-secondary">
                Switch between an Executive Brief, numbered Key Takeaways, or a
                Timestamped Chapter outline — then copy or export clean Markdown.
              </p>
            </div>

            <div className="rounded-xl border border-line bg-surface p-5 space-y-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-surface-muted text-ink-secondary border border-line">
                <Radio className="h-4 w-4" strokeWidth={1.75} />
              </div>
              <h2 className="text-sm font-semibold text-ink">
                Timestamped Q&amp;A citations
              </h2>
              <p className="text-xs leading-relaxed text-ink-secondary">
                Ask targeted questions against overlapping transcript chunks.
                Click any citation badge to jump directly to the supporting cue.
              </p>
            </div>

            <div className="rounded-xl border border-accent-border bg-accent-soft/50 p-5 flex flex-col justify-between gap-3">
              <div className="space-y-1.5">
                <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-accent">
                  Offline Ready
                </p>
                <h2 className="text-sm font-semibold text-ink">
                  Explore without Ollama running
                </h2>
                <p className="text-xs leading-relaxed text-ink-secondary">
                  Load the built-in 18:40 technical session to test summaries,
                  timestamp jumps, Markdown export, and grounded Q&amp;A.
                </p>
              </div>
              <button
                type="button"
                onClick={handleLoadSample}
                disabled={isLoading}
                className="w-fit inline-flex items-center gap-1.5 rounded-lg bg-accent px-3.5 py-2 text-xs font-medium text-white transition-colors hover:bg-accent-hover disabled:opacity-60"
              >
                <PlayCircle className="h-3.5 w-3.5" strokeWidth={1.75} />
                <span>Open sample session</span>
              </button>
            </div>
          </section>
        ) : (
          <div className="space-y-5">
            {/* Video Meta Strip */}
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface px-5 py-3.5 shadow-[0_1px_2px_rgba(23,22,20,0.03)]">
              <div className="min-w-0 space-y-0.5">
                <h2 className="leading-snug sm:truncate text-[15px] font-semibold tracking-tight text-ink sm:text-base">
                  {session.video.title}
                </h2>
                <p className="text-xs text-ink-muted">
                  {session.video.channel}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2 font-mono text-[11px]">
                <span className="rounded-md bg-surface-muted px-2 py-1 text-ink-secondary tabular-nums">
                  {formatTimestamp(session.video.duration_seconds)}
                </span>
                <span className="rounded-md bg-surface-muted px-2 py-1 text-ink-secondary">
                  {SOURCE_LABELS[session.transcriptSource] ??
                    session.transcriptSource}
                </span>
                <span
                  className={`rounded-md border px-2 py-1 font-medium ${
                    session.video.is_sample
                      ? "border-amber-200 bg-amber-50 text-amber-800"
                      : "border-accent-border bg-accent-soft text-accent"
                  }`}
                >
                  {session.model}
                </span>
              </div>
            </div>

            {/* Two-column studio workspace */}
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12 lg:items-start">
              <div className="space-y-4 lg:col-span-7">
                {/* Mode switcher */}
                <div
                  role="tablist"
                  aria-label="Summary modes"
                  className="grid grid-cols-3 gap-1 rounded-xl border border-line bg-surface-muted p-1"
                >
                  {MODE_OPTIONS.map(({ id, label, shortLabel, Icon }) => {
                    const selected = activeMode === id;
                    return (
                      <button
                        key={id}
                        type="button"
                        role="tab"
                        aria-selected={selected}
                        onClick={() => handleModeChange(id)}
                        className={`inline-flex items-center justify-center gap-1.5 rounded-lg px-2.5 py-2 text-xs font-medium transition-all ${
                          selected
                            ? "bg-surface text-ink shadow-[0_1px_2px_rgba(23,22,20,0.08)] ring-1 ring-line"
                            : "text-ink-secondary hover:text-ink"
                        }`}
                      >
                        <Icon className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} />
                        <span className="hidden sm:inline">{label}</span>
                        <span className="sm:hidden">{shortLabel}</span>
                      </button>
                    );
                  })}
                </div>

                {loadingMode === activeMode ? (
                  <div className="flex items-center justify-center gap-2.5 rounded-xl border border-line bg-surface px-6 py-16 text-sm text-ink-muted">
                    <Loader2 className="h-4 w-4 animate-spin text-accent" />
                    <span>Generating {activeMode} summary with Ollama…</span>
                  </div>
                ) : activeSummary ? (
                  <SummaryCard
                    mode={activeMode}
                    summary={activeSummary}
                    videoTitle={session.video.title}
                    onJumpToTimestamp={handleJumpToTimestamp}
                  />
                ) : null}

                <TranscriptPanel
                  segments={session.transcript}
                  videoUrl={session.video.url}
                  isSample={session.video.is_sample}
                  highlightedStart={highlightedStart}
                  expanded={transcriptExpanded}
                  onToggleExpanded={() => setTranscriptExpanded((v) => !v)}
                />
              </div>

              <div className="lg:col-span-5 lg:sticky lg:top-20">
                <QAPanel
                  messages={messages}
                  suggestedQuestions={session.suggestedQuestions}
                  isAsking={isAsking}
                  isSample={session.video.is_sample}
                  error={qaError}
                  onAsk={handleAsk}
                  onJumpToTimestamp={handleJumpToTimestamp}
                />
              </div>
            </div>
          </div>
        )}
      </main>

      <footer className="border-t border-line bg-canvas">
        <div className="mx-auto flex max-w-[1320px] flex-wrap items-center justify-between gap-2 px-4 py-4 text-xs text-ink-muted sm:px-6">
          <span>EchoSummarize · Local-first video notes powered by Ollama</span>
          <span className="font-mono text-[11px]">
            MIT Licensed · Zero paid API keys
          </span>
        </div>
      </footer>
    </div>
  );
}
