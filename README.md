# EchoSummarize

Local-first YouTube video summarizer and timestamped transcript Q&A workbench. Built with **FastAPI**, **yt-dlp**, **youtube-transcript-api**, **langchain-ollama**, and **Next.js (React 19 + TypeScript + Tailwind CSS v4)**.

No paid API keys required. Run everything locally with [Ollama](https://ollama.com/), or click **Load Sample Video** to explore the full studio UI and grounded Q&A offline.

![EchoSummarize studio interface with sample transcript, structured summary modes, and cited Q&A](docs/screenshot.png)

## Highlights

- **Fast transcript path with safe fallbacks:** uses `youtube-transcript-api` first, falls back to `yt-dlp` VTT subtitle extraction, and supports optional local audio transcription via `faster-whisper` (`uv sync --extra whisper`).
- **Three structured summary modes:**
  - **Executive Brief** — concise overview, key bullets, and standout quote.
  - **Key Takeaways** — numbered lessons linked to clickable timestamp badges.
  - **Timestamped Chapters** — chronological outline across the full video.
- **Grounded transcript Q&A:** overlapping timestamp-preserving chunks + lightweight lexical TF-IDF retrieval (no vector database or embedding download needed) returning answers with clickable timestamp citations that jump straight to and highlight the matching cue.
- **Markdown export:** one-click copy and `.md` download for every summary view.
- **Built-in offline sample mode:** `GET /sample` serves a complete 18:40 synthetic technical session so the interface works end-to-end without Ollama or YouTube access.
- **Strict validation & modern hygiene:** strict YouTube host/ID validation, explicit `ALLOWED_ORIGINS` CORS (no wildcard credentials), typed Pydantic settings, `<think>` tag stripping for reasoning models like `qwen3:8b`, and an offline `pytest` suite.

## Architecture

```mermaid
flowchart LR
    UI["Next.js 16 Studio UI<br/>(React 19 + TypeScript)"] -->|HTTP JSON| API["FastAPI Backend<br/>(echosummarize.api)"]
    API -->|/health, /sample| Sample["Built-in Sample Session<br/>(Offline Ready)"]
    API -->|/summarize, /ask| YT["YouTube Pipeline<br/>youtube-transcript-api -> yt-dlp VTT"]
    YT -->|Optional audio fallback| Whisper["faster-whisper<br/>(extra: whisper)"]
    YT --> Chunk["Timestamp-Preserving Chunker<br/>+ TF-IDF Retriever"]
    Chunk --> LLM["ChatOllama (LCEL)<br/>langchain-ollama"]
    LLM --> Ollama["Local Ollama Server<br/>(default: qwen3:8b)"]
```

## Quick Start

### Prerequisites

- **Python 3.11+** and [`uv`](https://docs.astral.sh/uv/)
- **Node.js 20+** and `npm`
- **[Ollama](https://ollama.com/)** *(optional for sample mode, required for live YouTube summarization)*

### 1. Clone the repository

```bash
git clone https://github.com/Nawap1/Video_Summarizer.git
cd Video_Summarizer
```

### 2. Configure environment (optional)

```bash
cp .env.example .env
```

Defaults target `qwen3:8b` at `http://localhost:11434` and allow CORS from `http://localhost:3000` and `http://127.0.0.1:3000`.

### 3. Pull a local model (optional for live summarization)

```bash
ollama pull qwen3:8b
```

You can swap models at any time with `OLLAMA_MODEL` (for example, `llama3.1:8b` or `gemma3:4b`).

### 4. Start the FastAPI backend

```bash
uv sync --extra dev
uv run uvicorn echosummarize.api:app --reload --port 8000
```

The API runs at `http://localhost:8000` with interactive OpenAPI docs at `http://localhost:8000/docs`.

### 5. Start the Next.js frontend

In a second terminal:

```bash
cd app
npm ci
npm run dev
```

Open `http://localhost:3000`. Click **Load Sample Video** to test summaries, timestamp jumps, transcript search, Markdown export, and Q&A immediately — even without Ollama running.

## API Reference

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Returns API version, configured model, Ollama reachability, and sample-mode availability. |
| `GET` | `/sample` | Returns the built-in synthetic video metadata, timestamped transcript, all 3 summary modes, and starter questions. |
| `POST` | `/summarize` | Body: `{ "url": "<youtube-url>", "mode": "brief" \| "takeaways" \| "chapters" }`. Validates URL, fetches transcript, runs Ollama summarization, returns structured JSON, Markdown, and transcript cues. |
| `POST` | `/ask` | Body: `{ "question": "...", "url"?: "...", "video_id"?: "...", "transcript"?: [...], "sample_mode"?: false }`. Retrieves top timestamped chunks and returns a grounded answer with citation badges. |

## Testing & Verification

```bash
# Backend lint + offline pytest suite (mocked LLM and providers)
uv run ruff check src tests
uv run pytest -q

# Frontend type-check + production build
cd app
npm run typecheck
npm run build
```

## Optional Audio Fallback (Whisper)

Videos without captions can be transcribed locally by installing the optional `faster-whisper` extra and enabling `ENABLE_AUDIO_FALLBACK=true` in `.env`:

```bash
uv sync --extra whisper
ENABLE_AUDIO_FALLBACK=true uv run uvicorn echosummarize.api:app --port 8000
```

## Project Structure

```text
.
├── src/echosummarize/
│   ├── api.py          # FastAPI routes, CORS, dependency injection
│   ├── chunking.py     # Timestamp-preserving chunking + TF-IDF retrieval
│   ├── config.py       # Typed Pydantic environment settings
│   ├── llm.py          # ChatOllama adapter, <think> tag stripper, JSON parser
│   ├── models.py       # Request/response/domain schemas
│   ├── sample.py       # Built-in offline sample transcript & summaries
│   ├── service.py      # Multi-mode summarization & grounded Q&A orchestration
│   └── youtube.py      # Strict URL validation, transcript API, yt-dlp/Whisper fallback
├── tests/
│   └── test_echosummarize.py
├── app/                # Next.js 16 + React 19 + TypeScript + Tailwind CSS v4 UI
├── Notebooks/          # Historical exploratory notebooks (vendored in .gitattributes)
├── docs/               # Screenshots
├── .github/workflows/  # CI workflow (ruff, pytest, tsc, Next.js build)
├── .env.example
└── pyproject.toml
```

## Honest Limitations

- **YouTube access limits:** YouTube occasionally rate-limits or blocks unauthenticated transcript/subtitle requests depending on IP and video settings.
- **English captions default:** The transcript fetcher prioritizes `en`, `en-US`, and `en-GB` captions. Multi-language selection is not yet exposed in the UI.
- **Small local model JSON variability:** 8B local models occasionally return prose instead of strict JSON; EchoSummarize strips `<think>` blocks and falls back gracefully, though structured takeaways/chapters depend on model adherence.
- **Lexical retrieval scope:** TF-IDF chunk scoring is fast and zero-dependency for talks and tutorials under ~30–60 minutes, but it does not perform semantic synonym matching across multi-hour archives.
- **No persistent storage:** Sessions live in browser memory; export summaries as Markdown to keep them.

## License

MIT License — see [LICENSE](LICENSE).
