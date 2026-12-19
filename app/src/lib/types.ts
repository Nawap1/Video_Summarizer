export type SummaryMode = "brief" | "takeaways" | "chapters";

export interface TranscriptSegment {
  start: number;
  duration: number;
  text: string;
}

export interface VideoMetadata {
  video_id: string;
  url: string;
  title: string;
  channel: string;
  duration_seconds: number;
  thumbnail_url: string | null;
  is_sample: boolean;
}

export interface TakeawayItem {
  title: string;
  detail: string;
  timestamp: string;
  start_seconds: number;
}

export interface ChapterItem {
  title: string;
  start_seconds: number;
  timestamp: string;
  summary: string;
}

export interface Citation {
  timestamp: string;
  start_seconds: number;
  excerpt: string;
}

export interface SummaryPayload {
  mode: SummaryMode;
  overview: string;
  bullets: string[];
  key_quote: string | null;
  takeaways: TakeawayItem[];
  chapters: ChapterItem[];
  markdown: string;
}

export interface HealthResponse {
  status: "ok";
  version: string;
  model: string;
  ollama_base_url: string;
  ollama_reachable: boolean;
  sample_mode_available: boolean;
}

export interface SampleResponse {
  video: VideoMetadata;
  transcript: TranscriptSegment[];
  summaries: Record<SummaryMode, SummaryPayload>;
  suggested_questions: string[];
}

export interface SummarizeResponse {
  video: VideoMetadata;
  mode: SummaryMode;
  summary: SummaryPayload;
  markdown: string;
  transcript: TranscriptSegment[];
  transcript_source:
    | "youtube-transcript-api"
    | "yt-dlp-subtitles"
    | "whisper"
    | "sample";
  model: string;
  duration_seconds: number;
}

export interface AskResponse {
  question: string;
  answer: string;
  citations: Citation[];
  grounded: boolean;
  source: "ollama" | "sample-retrieval";
  model: string;
}

export interface QAMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  grounded?: boolean;
  source?: "ollama" | "sample-retrieval";
  model?: string;
}
