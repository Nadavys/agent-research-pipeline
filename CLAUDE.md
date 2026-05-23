# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
uv sync --extra api                          # install pipeline + FastAPI + uvicorn
uv run research "topic"                      # run the pipeline CLI
uv run python main.py                        # interactive topic prompt
uv sync --group dev && uv run pytest         # run tests (no Ollama required)
uv run serve-dev                             # start API on http://127.0.0.1:8000 with auto-reload

# Frontend (separate terminal, requires backend on :8000)
cd frontend && pnpm install && pnpm dev     # → http://localhost:5173
```

## Architecture

The pipeline runs five agents. The Clarifier runs interactively before the pipeline starts (`main.py` only); the remaining four run in sequence with a bounded loop between Critic and Searcher:

```
[Clarifier] → Planner → Searcher(s) → Critic ──(loop if gaps)──> Searcher(s) → Synthesizer
```

**The Clarifier** (`agents/clarifier.py`) optionally gates the pipeline behind a single round of up to 2 questions. Its default is to proceed immediately — it only asks when the topic is genuinely ambiguous and a reasonable default cannot be assumed. In the CLI (`main.py`), answers are collected by `ui.py:_prompt_clarifications()`. In the web frontend, the browser calls `POST /api/clarify` which runs the same agent and returns questions as JSON; the user fills them in, and the formatted answers are passed to `/research/stream` as `clarifications`. The `uv run research "topic"` CLI skips the Clarifier entirely.

**Data flow is typed.** Every agent call goes through `LLMClient.chat_structured()` in `agents/base.py`, which appends the Pydantic JSON schema to the system prompt and uses Ollama's `format="json"` mode. The return value is always a validated Pydantic model from `models.py` — never raw text. Downstream agents read typed fields, not strings.

**The UI is fully decoupled from the pipeline.** `pipeline.py` emits `PipelineEvent` dataclass instances via an `on_event` callback. `ui.py` subscribes to that callback and renders Rich live panels. The pipeline has no import of `ui.py`. All output — including per-call LLM timing (`EventType.LLM_RESPONSE`) and web search activity (`EventType.WEB_SEARCH`) — flows through this callback. `LLMClient.on_response` is a callable set by `run_pipeline()` that converts raw Ollama response stats into `LLM_RESPONSE` events; when not set (e.g. `debug_pipeline.py` before pipeline wires it), it falls back to `print()`. The web frontend (`frontend/`) connects via `POST /research/stream` in `api/main.py`, which wraps `run_pipeline()` and forwards each event as an SSE line — nothing in `pipeline.py` changes.

**The critic loop** in `pipeline.py` is capped at `MAX_CRITIC_ITERATIONS = 3`. It only continues when `CritiqueReport.needs_more_research` is `True`. Gap questions are fed back as new `SubQuestion` objects to the same `SearcherAgent`.

**Web search is opt-in and LLM-driven.** When `WEB_SEARCH_ENABLED=true`, `SearcherAgent` makes a preliminary LLM call returning a `WebSearchDecision` model (`needs_web_search`, `search_query`, `reason`). The LLM decides per sub-question whether live data is needed. If yes, Tavily results are injected into the research prompt. Source URLs are stored on `SearchResult.sources`; after synthesis, `pipeline.py` aggregates them onto `FinalBrief.references` (deduplicated, sorted), which `ui.py` renders as a `## References` section in the saved report. When `WEB_SEARCH_ENABLED=false` (default), the decision call is skipped entirely.

**Tests never call external APIs.** Two autouse fixtures in `tests/conftest.py` block real calls: `disable_web_search` forces `WEB_SEARCH_ENABLED=false`, and `mock_tavily_client` patches `TavilyClient` directly so no HTTP request can escape even if the env var leaks in. Agent tests that exercise web-search behaviour pass a `fake_search` lambda directly to `SearcherAgent`.

## Configuration

Runtime config lives in `.env` (gitignored). Copy `.env.example` to get started:

```
OLLAMA_HOST=http://<host>:11434
OLLAMA_MODEL=qwen2.5-coder:14b

# Optional — web search via Tavily
WEB_SEARCH_ENABLED=false
TAVILY_API_KEY=tvly-...
```

`LLMClient` in `agents/base.py` is the only file that imports `ollama`. Changing LLM provider means changing only that class — the two methods to implement are `chat()` and `chat_structured()`.
