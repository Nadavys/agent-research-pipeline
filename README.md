# agent-research-pipeline

A reference implementation of a **multi-agent AI pipeline** — the pattern that produces better outputs than asking an LLM a single question.

---

**1. Enter a topic** — the pipeline starts here. Agent roles are shown at the bottom.

![Topic input](demo/1.topic.png)

**2. Clarification** — before planning, the Clarifier asks up to 2 scoping questions when the topic is ambiguous. Answers shape the research plan; you can skip to proceed immediately.

![Clarify step](demo/2.clarify-step.png)

**3. Plan → Search → Critique loop** — the Planner breaks the topic into sub-questions, each Searcher handles one independently, and the Critic scores coverage. If gaps remain, the Searcher runs another pass before synthesis begins.

![Planner, searcher, critic](demo/3.planner-researcher-critic.png)

**4. Final brief** — the Synthesizer writes a structured report informed by the Critic's score, rendered as formatted markdown in the thread.

![Final brief](demo/4.brief.png)

---

## The problem with single-shot LLM calls

Ask an LLM "explain quantum computing" and you get an answer — but one that:
- may be confidently wrong on details it hasn't seen recently
- answers the question you literally typed, not the one you meant
- has no idea what it doesn't know, and no mechanism to fill those gaps
- can't improve its own output before handing it to you

## What a pipeline changes

This project runs five specialised agents in sequence, each with a narrow job:

| Agent | Job | Why it matters |
|---|---|---|
| **Clarifier** | Asks 1–2 scoping questions if the topic is ambiguous | Prevents the plan from being built on a misunderstood brief |
| **Planner** | Decomposes the topic into 3–5 focused sub-questions | Breaks one hard question into answerable pieces |
| **Searcher** | Researches each sub-question independently | Parallel, focused prompts hallucinate less than one broad prompt |
| **Critic** | Scores coverage, flags gaps, triggers a follow-up search pass if needed | Catches errors and omissions *before* synthesis |
| **Synthesizer** | Writes the final brief using the critique score as a quality signal | Knows what the Critic found weak; can compensate |

The Critic can loop back to the Searcher up to 3 times. Each pass narrows the gap between what the pipeline knows and what a complete answer requires.

## What this repo is

A working demo of the pattern — not a product. It runs against any Ollama instance — local or cloud — exposes every moving part, and ships three interfaces so you can see the same pipeline from different angles:

```
CLI      — terminal output, ideal for scripting or quick experiments
API      — FastAPI with streaming SSE, ready to wire into any frontend or workflow
Frontend — React web UI that streams the pipeline live, card by card
```

---

## CLI demo

```
$ uv run research "the rise of transformer architectures in AI"

╭─ Multi-Agent Research Pipeline  ·  the rise of transformer architectures in AI ─╮
│  [Planner]     Breaking topic into sub-questions...                              │
│                1s 823ms | 312 tok | 11 tok/s                                    │
│  [Planner]     Created 4 sub-questions                                           │
│  [Searcher]    - What were the key innovations in the 2017 Attention paper?      │
│                2s 14ms | 198 tok | 9 tok/s                                      │
│  [Searcher]    ✓ history (confidence 90%)                                        │
│  [Searcher]    - How do transformers scale compared to RNNs?                     │
│                1s 744ms | 201 tok | 11 tok/s                                    │
│  [Searcher]    ✓ technical details (confidence 85%)                              │
│  [Critic]      Critiquing (pass 1/3)...                                          │
│                2s 301ms | 289 tok | 12 tok/s                                    │
│  [Critic]      Score: 82% — sufficient                                           │
│  [Synthesizer] Writing final brief...                                            │
╰──────────────────────────────────────── ● Synthesizer ───────────────────────────╯

━━━━━━━━━━━━━━━━━━━━━━━━ Research Brief ━━━━━━━━━━━━━━━━━━━━━━━━

# The Rise of Transformer Architectures in AI
...
```

## Web UI

The React frontend (`frontend/`) connects to the FastAPI backend and streams the same pipeline live — one card per agent, updating as events arrive.

```bash
# Terminal 1 — backend
uv run serve-dev       # http://127.0.0.1:8000

# Terminal 2 — frontend
cd frontend && pnpm install && pnpm dev    # http://localhost:5173
```

What you see:
- **Clarification flow** — calls `POST /clarify` first; if the topic is ambiguous, a Q&A form appears before research starts
- **Live thread view** — each agent gets its own card, updating as SSE events stream in
- **Web search panels** — when Tavily is enabled, queries and scored results appear inline in the timeline
- **Stats** — tokens, tok/s, retries, and elapsed time in the topbar
- **Final brief** — the synthesized report renders as formatted markdown at the end of the thread

---

## Architecture

```
Topic Input
     │
     ▼  (interactive mode only)
[Clarifier]         at most 1 round, up to 2 questions → clarifications string
     │
     ▼
[Planner]           breaks topic → 3–5 focused sub-questions
     │
     ▼  (sequential on local Ollama; parallelisable on cloud LLMs)
[Searcher × N]      one agent per sub-question → SearchResult
     │
     ▼
[Critic]            scores coverage, flags gaps            ──┐
     │  ↑  loop back if needs_more_research (max 3 passes) ←─┘
     ▼
[Synthesizer]       writes the final structured brief
```

### Why this sequence?

| Decision | Why it reduces hallucination / improves quality |
|---|---|
| Clarifier runs before the pipeline | Prevents the plan from being built on a misread brief |
| Each Searcher handles one sub-question | Narrow prompts stay in-context; broad prompts wander |
| Searchers are independent | Could run in parallel — no shared state between them |
| Critic sees all results before synthesis | Catches omissions and low-confidence findings as a batch |
| Synthesizer receives the critique score | Knows what was weak and can frame the brief accordingly |
| Critic loop is bounded | `MAX_CRITIC_ITERATIONS = 3` caps cost; loop only runs if `needs_more_research` is true |

## Setup

```bash
git clone <repo>
cd agent-research-pipeline
cp .env.example .env   # fill in your Ollama host and model
uv sync --extra api    # installs pipeline + FastAPI + uvicorn
```

### React frontend

```bash
cd frontend
pnpm install           # or: npm install
pnpm dev               # http://localhost:5173
```

The frontend proxies `/api/*` to `http://localhost:8000`, so start the backend first:

```bash
uv run serve-dev       # http://127.0.0.1:8000, auto-reloads on file changes
```

### Ollama — local or cloud

**Local** (default — run [Ollama](https://ollama.com) on your machine or LAN):
```
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=qwen2.5-coder:14b
```

**Cloud** ([api.ollama.com](https://api.ollama.com) — no GPU required, same models):
```
OLLAMA_HOST=https://api.ollama.com
OLLAMA_MODEL=qwen2.5-coder:14b
OLLAMA_API_KEY=your-key-here   # from https://ollama.com/settings/keys
```

`OLLAMA_API_KEY`, when set, is sent as an `Authorization: Bearer` header. Leave it unset for local instances.

### Web search (Tavily)

By default the pipeline uses only the LLM's built-in knowledge. Enable [Tavily](https://tavily.com) to let the Searcher pull live web results when the LLM judges they're needed:

1. Get a free API key at [tavily.com](https://tavily.com) (no credit card required for the free tier)
2. Add to `.env`:
   ```
   WEB_SEARCH_ENABLED=true
   TAVILY_API_KEY=tvly-...
   ```

When enabled, the Searcher makes a lightweight preliminary call per sub-question returning a `WebSearchDecision` — the LLM decides whether a live search is warranted and formulates the exact query (e.g. `"golang 1.23 release notes"` rather than the raw sub-question). Tavily results are then injected into the research prompt. Source URLs are aggregated onto `FinalBrief.references` and rendered as a `## References` section in the output. When disabled (default), that preliminary call is skipped entirely.

```bash
# interactive mode — clarifying Q&A before research begins
uv run python main.py

# topic as argument — skips clarification, goes straight to pipeline
uv run research "quantum computing fundamentals"

# test connection only — checks server reachability and model availability, then exits
uv run check
```

**Connection check output:**
```
✓ Connected — http://192.168.0.142:11434  model qwen2.5-coder:14b
```

If something is wrong:
```
✗ Cannot reach Ollama at http://192.168.0.142:11434

✗ Model 'qwen2.5-coder:14b' not found on http://192.168.0.142:11434
    Available: llama3.2:3b, mistral:7b
    Run: ollama pull qwen2.5-coder:14b
```

## Testing

No Ollama instance required — all tests use a `FakeLLMClient` that returns pre-configured model instances from a queue.

```bash
uv sync --group dev   # install pytest + pytest-asyncio
uv run pytest         # 62 tests, ~0.1s
uv run pytest -v      # verbose per-test output
```

| File | What it covers |
|---|---|
| `tests/fake_client.py` | `FakeLLMClient` — queue-based, type-checked, no ollama import |
| `tests/conftest.py` | Model factories, `fake_client` fixture, autouse mocks for `WEB_SEARCH_ENABLED` and `TavilyClient` |
| `tests/test_models.py` | Pydantic field validation and defaults |
| `tests/test_agents.py` | Each agent's prompt construction and return values |
| `tests/test_pipeline.py` | Event emission order, critic loop (1 pass / 2 passes / max iterations), clarifications forwarding |

## Project Structure

```
agent-research-pipeline/
  agents/
    base.py           # LLMClient — swap Ollama ↔ Claude API here
    clarifier.py      # Topic → Clarifications (interactive Q&A)
    planner.py        # Topic → ResearchPlan
    searcher.py       # SubQuestion → SearchResult (+ optional web search)
    critic.py         # [SearchResult] → CritiqueReport
    synthesizer.py    # [SearchResult] + CritiqueReport → FinalBrief
    web_search.py     # Tavily wrapper — called by SearcherAgent when LLM decides to search
  api/
    main.py           # FastAPI app — /clarify, /research, /research/stream (SSE), /health
  frontend/
    src/
      App.tsx         # single-page React app — thread view, clarification flow, brief rendering
      index.tsx       # entry point
    index.html
    vite.config.ts    # proxies /api/* → localhost:8000 in dev
    package.json
  models.py           # Pydantic schemas shared across all agents
  pipeline.py         # Orchestrator: plan → search → critique loop → synthesize
  ui.py               # Rich live display (subscribes to pipeline events)
  main.py             # CLI entry point (interactive, with Clarifier)
  debug_pipeline.py   # Minimal runner for debugging — no Rich UI, plain print output
  tests/              # Fast test suite — no real Ollama calls
  .env.example        # Template for all env vars
```

## Implementation patterns

These are the design decisions that make the pipeline produce better outputs than a single prompt.

**Clarification before planning** — `ClarifierAgent` asks at most 2 questions, only when the topic is genuinely ambiguous (e.g. "AI" or "the war"). The default is to proceed immediately. Answers are folded into the Planner's prompt so the plan is built on the right brief, not a guess. In the CLI, the user types answers interactively. In the web frontend, the browser calls `POST /clarify` and shows a form. `uv run research` skips the Clarifier entirely.

**Structured outputs between agents** — every LLM call returns a validated Pydantic model, never raw text. `chat_structured()` in `agents/base.py` appends the JSON schema to the system prompt and uses Ollama's `format="json"` mode. Downstream agents read typed fields. Validation errors surface immediately rather than silently corrupting later steps.

**Iterative refinement loop** — the Critic scores the full set of search results and, if coverage is insufficient, returns a list of gap questions. The pipeline feeds those back to the Searcher for another pass — up to `MAX_CRITIC_ITERATIONS = 3` times. This is the core mechanism for catching what a single-pass approach would miss.

**Autonomous web search** — when `WEB_SEARCH_ENABLED=true`, the Searcher asks the LLM before each sub-question whether a live search is needed. The LLM returns a `WebSearchDecision` with a formulated query (e.g. `"golang 1.23 release notes"` rather than the raw question). If yes, Tavily results are injected into the research prompt. If no, it falls back to model knowledge. All source URLs are aggregated onto `FinalBrief.references`.

**Event-driven, display-agnostic pipeline** — `pipeline.py` emits `PipelineEvent` objects via a callback; it has no import of `ui.py` or any display code. `ui.py` renders Rich panels in the terminal. `api/main.py` forwards the same events as SSE to the browser. Both subscribe to the same callback — adding or replacing a display layer requires no changes to the pipeline.

**Provider abstraction** — `LLMClient` in `agents/base.py` is the only file that imports `ollama`. Changing LLM providers means changing one class.

## API

A FastAPI app lives in `api/main.py`. Install its dependencies and start it:

```bash
uv sync --extra api   # installs fastapi + uvicorn
uv run serve          # production — http://0.0.0.0:8000, no auto-reload
uv run serve-dev      # development — http://127.0.0.1:8000, reloads on file changes
```

Optional env vars (default values shown):
```
API_HOST=0.0.0.0
API_PORT=8000
```

### Endpoints

**`POST /clarify`** — runs the ClarifierAgent on the topic and returns whether clarification is needed before research starts. Used by the web frontend to decide whether to show the Q&A form.
```bash
curl -X POST http://localhost:8000/clarify \
  -H "Content-Type: application/json" \
  -d '{"topic": "AI"}'
# {"needs_clarification": true, "questions": [{"question": "...", "purpose": "..."}]}
```

**`GET /health`** — checks Ollama reachability.
```bash
curl http://localhost:8000/health
# {"status":"ok","model":"qwen2.5-coder:14b","host":"http://..."}
```

**`POST /research`** — runs the full pipeline, blocks until done, returns all `FinalBrief` fields plus a `markdown` key containing the rendered brief.
```bash
curl -s -X POST http://localhost:8000/research \
  -H "Content-Type: application/json" \
  -d '{"topic": "how HTTPS works"}' | jq .title,.markdown
```

**`POST /research/stream`** — same pipeline, but streams progress as [Server-Sent Events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events). Each event is `data: <json>\n\n` with fields `type`, `message`, and optionally `data`.
```bash
curl -sN -X POST http://localhost:8000/research/stream \
  -H "Content-Type: application/json" \
  -d '{"topic": "how HTTPS works"}'
```

The optional `clarifications` field pre-answers the Clarifier's questions (same as the interactive prompt in `main.py`):
```json
{"topic": "AI", "clarifications": "Focus on LLMs and their use in code generation."}
```

### Message format

All `message` fields use markdown syntax — safe to render directly in a web UI:

```
**18s 375ms** | 2048 tok | 84 tok/s      ← llm_response (bold time, | separators)
- What is the TLS handshake?             ← searching (markdown list item)
✓ **mechanics** (confidence 87%)         ← search_result (bold focus area)
**Score: 82%** — sufficient              ← critique_ready (bold score)
```

### SSE event types

| `type` | When | `data` field |
|---|---|---|
| `pipeline_start` | First event | — |
| `planning` / `plan_ready` | Planner | `plan_ready` includes the `ResearchPlan` |
| `searching` / `search_result` | Each sub-question | `search_result` includes the `SearchResult` |
| `critiquing` / `critique_ready` | Critic | `critique_ready` includes the `CritiqueReport` |
| `synthesizing` / `brief_ready` | Synthesizer | `brief_ready` includes the full `FinalBrief` + a `markdown` key |
| `done` | Last event | — |
| `llm_response` | After every LLM call | timing/token stats in `message` |
| `web_search` | When Tavily is queried | query, reason, and raw results in `data` |
| `error` | On pipeline failure | error message |

A keepalive comment (`: ping`) is sent every 120 s of LLM silence so the connection stays open.
