from __future__ import annotations

import asyncio
import json
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from agents.base import LLMClient
from agents.clarifier import ClarifierAgent
from models import FinalBrief, brief_to_markdown
from pipeline import EventType, PipelineEvent, run_pipeline


# ── Startup ───────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Warn at startup if Ollama is unreachable — don't hard-fail so the
    server can still start and return useful /health responses."""
    try:
        LLMClient().verify_connection()
        print("✓ Ollama connection verified")
    except RuntimeError as exc:
        print(f"⚠ Ollama not reachable at startup: {exc}")
    yield


app = FastAPI(title="Research Pipeline API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Schema ────────────────────────────────────────────────────────────────────

class ClarifyRequest(BaseModel):
    topic: str


class ResearchRequest(BaseModel):
    topic: str
    clarifications: str = ""


# ── Helpers ───────────────────────────────────────────────────────────────────

def _event_to_dict(event: PipelineEvent, topic: str = "", clarifications: str = "") -> dict:
    d: dict = {"type": event.type.value, "message": event.message}
    if event.data is not None:
        if hasattr(event.data, "model_dump"):
            d["data"] = event.data.model_dump()
            if event.type == EventType.BRIEF_READY:
                d["data"]["markdown"] = brief_to_markdown(event.data, topic=topic, clarifications=clarifications)
        elif isinstance(event.data, dict):
            d["data"] = event.data
    return d


# ── Routes ────────────────────────────────────────────────────────────────────

@app.post("/clarify")
async def clarify(req: ClarifyRequest) -> dict:
    agent = ClarifierAgent(LLMClient())
    result = await asyncio.to_thread(agent.run, req.topic)
    return {
        "needs_clarification": not result.has_sufficient_context,
        "questions": [q.model_dump() for q in result.questions],
    }


@app.get("/health")
async def health() -> dict:
    client = LLMClient()
    try:
        client.verify_connection()
        return {"status": "ok", "model": client.model, "host": client.host}
    except RuntimeError as exc:
        return {"status": "error", "detail": str(exc)}


@app.post("/research")
async def research(req: ResearchRequest) -> dict:
    brief = await run_pipeline(
        req.topic,
        LLMClient(),
        clarifications=req.clarifications,
    )
    return brief.model_dump() | {
        "markdown": brief_to_markdown(brief, topic=req.topic, clarifications=req.clarifications)
    }


@app.post("/research/stream")
async def research_stream(req: ResearchRequest) -> StreamingResponse:
    async def generate():
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[PipelineEvent] = asyncio.Queue()

        def on_event(event: PipelineEvent) -> None:
            # call_soon_threadsafe: safe from both the async coroutine and
            # from worker threads (LLM_RESPONSE fires inside asyncio.to_thread)
            loop.call_soon_threadsafe(queue.put_nowait, event)

        task = asyncio.create_task(
            run_pipeline(
                req.topic,
                LLMClient(),
                on_event=on_event,
                clarifications=req.clarifications,
            )
        )

        sent_error = False
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=120.0)
                yield f"data: {json.dumps(_event_to_dict(event, topic=req.topic, clarifications=req.clarifications), ensure_ascii=False)}\n\n"
                if event.type == EventType.DONE:
                    break
                if event.type == EventType.ERROR:
                    sent_error = True
                    break
            except asyncio.TimeoutError:
                if task.done():
                    break  # task died without emitting ERROR — surface below
                yield ": ping\n\n"  # SSE keepalive comment, clients ignore it

        try:
            await task
        except Exception as exc:
            if not sent_error:
                yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


# ── Entry point ───────────────────────────────────────────────────────────────

def serve() -> None:
    """Called by `uv run serve`. Production mode — no auto-reload."""
    import uvicorn
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8000"))
    uvicorn.run("api.main:app", host=host, port=port, reload=False)


def serve_dev() -> None:
    """Called by `uv run serve-dev`. Development mode — reloads on file changes."""
    import uvicorn
    host = os.getenv("API_HOST", "127.0.0.1")
    port = int(os.getenv("API_PORT", "8000"))
    uvicorn.run("api.main:app", host=host, port=port, reload=True)
