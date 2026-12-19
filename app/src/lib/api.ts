import type {
  AskResponse,
  HealthResponse,
  SampleResponse,
  SummarizeResponse,
  SummaryMode,
  TranscriptSegment,
} from "./types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, "") ||
  "http://localhost:8000";

const YOUTUBE_HOSTS = new Set([
  "youtube.com",
  "www.youtube.com",
  "m.youtube.com",
  "music.youtube.com",
  "youtu.be",
  "www.youtu.be",
  "www.youtube-nocookie.com",
]);

const VIDEO_ID_REGEX = /^[A-Za-z0-9_-]{11}$/;

export function validateYouTubeUrl(input: string): string | null {
  const trimmed = input.trim();
  if (!trimmed) {
    return "Paste a YouTube video URL to summarize, or load the sample video.";
  }
  let parsed: URL;
  try {
    parsed = new URL(trimmed);
  } catch {
    return "Enter a valid URL starting with https://";
  }
  if (parsed.protocol !== "https:" && parsed.protocol !== "http:") {
    return "URL must start with http:// or https://";
  }
  const host = parsed.hostname.toLowerCase();
  if (!YOUTUBE_HOSTS.has(host)) {
    return "Only youtube.com, youtu.be, /shorts, and /embed links are supported.";
  }
  const parts = parsed.pathname.split("/").filter(Boolean);
  let id: string | null = null;
  if (host === "youtu.be" || host === "www.youtu.be") {
    if (parts.length === 1) id = parts[0];
  } else if (parsed.pathname === "/watch") {
    id = parsed.searchParams.get("v");
  } else if (
    parts.length >= 2 &&
    ["shorts", "embed", "live", "v"].includes(parts[0])
  ) {
    id = parts[1];
  }
  if (!id || !VIDEO_ID_REGEX.test(id)) {
    return "Could not find a valid 11-character YouTube video ID.";
  }
  return null;
}

export function formatTimestamp(seconds: number): string {
  const total = Math.max(0, Math.round(seconds));
  const hours = Math.floor(total / 3600);
  const mins = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  if (hours > 0) {
    return `${hours}:${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  }
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function buildYouTubeTimestampUrl(
  videoUrl: string,
  seconds: number
): string {
  const t = Math.max(0, Math.floor(seconds));
  try {
    const parsed = new URL(videoUrl);
    parsed.searchParams.set("t", `${t}s`);
    return parsed.toString();
  } catch {
    return videoUrl;
  }
}

async function parseErrorDetail(res: Response): Promise<string> {
  try {
    const data = await res.json();
    if (typeof data?.detail === "string") return data.detail;
  } catch {
    // Ignore JSON parsing failure and fall back to status text.
  }
  return `Request failed (${res.status}).`;
}

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE_URL}/health`, {
    method: "GET",
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res));
  }
  return res.json();
}

export async function fetchSampleVideo(): Promise<SampleResponse> {
  const res = await fetch(`${API_BASE_URL}/sample`, {
    method: "GET",
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res));
  }
  return res.json();
}

export async function summarizeVideo(
  url: string,
  mode: SummaryMode
): Promise<SummarizeResponse> {
  const res = await fetch(`${API_BASE_URL}/summarize`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url, mode }),
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res));
  }
  return res.json();
}

export async function askTranscript(params: {
  question: string;
  videoId: string;
  transcript: TranscriptSegment[];
  sampleMode: boolean;
  url?: string;
}): Promise<AskResponse> {
  const res = await fetch(`${API_BASE_URL}/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question: params.question,
      video_id: params.videoId,
      transcript: params.transcript,
      sample_mode: params.sampleMode,
      url: params.sampleMode ? undefined : params.url,
    }),
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res));
  }
  return res.json();
}
