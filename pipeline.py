import asyncio
import os
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable

from models import ResearchPlan, SearchResult, CritiqueReport, FinalBrief, SubQuestion
from agents.base import LLMClient
from agents.planner import PlannerAgent
from agents.searcher import SearcherAgent
from agents.critic import CriticAgent
from agents.synthesizer import SynthesizerAgent

MAX_CRITIC_ITERATIONS = 3


class EventType(Enum):
    PIPELINE_START = "pipeline_start"
    PLANNING = "planning"
    PLAN_READY = "plan_ready"
    SEARCHING = "searching"
    SEARCH_RESULT = "search_result"
    CRITIQUING = "critiquing"
    CRITIQUE_READY = "critique_ready"
    SYNTHESIZING = "synthesizing"
    BRIEF_READY = "brief_ready"
    DONE = "done"
    ERROR = "error"
    WEB_SEARCH = "web_search"
    LLM_RESPONSE = "llm_response"


@dataclass
class PipelineEvent:
    type: EventType
    data: Any = None
    message: str = ""


def _fmt_ms(ms: int) -> str:
    if ms < 1000:
        return f"{ms}ms"
    s, rem = divmod(ms, 1000)
    return f"{s}s {rem}ms" if rem else f"{s}s"


async def run_pipeline(
    topic: str,
    client: LLMClient,
    on_event: Callable[[PipelineEvent], None] | None = None,
    clarifications: str = "",
) -> FinalBrief:
    def emit(event: PipelineEvent) -> None:
        if on_event:
            on_event(event)

    web_search_fn = None
    if os.getenv("WEB_SEARCH_ENABLED", "false").lower() == "true":
        from agents.web_search import web_search as web_search_fn

    def _on_llm_response(stats: dict) -> None:
        tail = [f"{stats['gen_tokens']} tok"]
        if stats.get("tok_per_s"):
            tail.append(f"{stats['tok_per_s']:.0f} tok/s")
        if stats.get("attempt"):
            tail.append(f"retry #{stats['attempt']}")
        if stats.get("stop_reason") == "length":
            tail.append("⚠ truncated")
        emit(PipelineEvent(EventType.LLM_RESPONSE,
                           data=stats,
                           message=f"**{_fmt_ms(stats['time_ms'])}** | " + " | ".join(tail)))

    client.on_response = _on_llm_response

    def _on_web_search(query: str, reason: str, results: list[dict]) -> None:
        count = len(results)
        emit(PipelineEvent(
            EventType.WEB_SEARCH,
            data={"query": query, "reason": reason, "results": results},
            message=f"Web search: '{query}' — {count} result{'s' if count != 1 else ''} found",
        ))

    planner = PlannerAgent(client)
    searcher = SearcherAgent(client, web_search_fn=web_search_fn, on_web_search=_on_web_search)
    critic = CriticAgent(client)
    synthesizer = SynthesizerAgent(client)

    emit(PipelineEvent(EventType.PIPELINE_START, message=f"Researching: {topic}"))

    try:
        # ── Plan ──────────────────────────────────────────────────────────────
        emit(PipelineEvent(EventType.PLANNING, message="Breaking topic into sub-questions..."))
        plan: ResearchPlan = await asyncio.to_thread(planner.run, topic, clarifications)
        emit(PipelineEvent(EventType.PLAN_READY, data=plan,
                           message=f"Created {len(plan.questions)} sub-questions"))

        # ── Search ────────────────────────────────────────────────────────────
        # Searchers are independent — parallelisable on cloud LLMs.
        # With a local Ollama instance we run sequentially to avoid VRAM contention.
        results: list[SearchResult] = []
        emit(PipelineEvent(EventType.SEARCHING, message=f"Searching {len(plan.questions)} sub-questions..."))
        for q in plan.questions:
            emit(PipelineEvent(EventType.SEARCHING, message=f"- {q.question}"))
            result: SearchResult = await asyncio.to_thread(searcher.run, q)
            results.append(result)
            emit(PipelineEvent(EventType.SEARCH_RESULT, data=result,
                               message=f"✓ **{q.focus_area}** (confidence {result.confidence:.0%})"))

        # ── Critique loop ─────────────────────────────────────────────────────
        critique: CritiqueReport | None = None
        for iteration in range(MAX_CRITIC_ITERATIONS):
            emit(PipelineEvent(EventType.CRITIQUING,
                               message=f"Critiquing (pass {iteration + 1}/{MAX_CRITIC_ITERATIONS})..."))
            critique = await asyncio.to_thread(critic.run, topic, results)
            status = "needs more research" if critique.needs_more_research else "sufficient"
            emit(PipelineEvent(EventType.CRITIQUE_READY, data=critique,
                               message=f"**Score: {critique.overall_score:.0%}** — {status}"))

            if not critique.needs_more_research or iteration == MAX_CRITIC_ITERATIONS - 1:
                break

            gap_questions = [SubQuestion(question=g, focus_area="gap") for g in critique.follow_up_questions]
            emit(PipelineEvent(EventType.SEARCHING, message=f"Filling {len(gap_questions)} gaps..."))
            for q in gap_questions:
                emit(PipelineEvent(EventType.SEARCHING, message=f"- {q.question}"))
                result = await asyncio.to_thread(searcher.run, q)
                results.append(result)
                emit(PipelineEvent(EventType.SEARCH_RESULT, data=result,
                                   message=f"✓ **gap filled** (confidence {result.confidence:.0%})"))

        # ── Synthesize ────────────────────────────────────────────────────────
        emit(PipelineEvent(EventType.SYNTHESIZING, message="Writing final brief..."))
        brief: FinalBrief = await asyncio.to_thread(synthesizer.run, topic, results, critique)
        brief.references = sorted(set(url for r in results for url in r.sources))
        emit(PipelineEvent(EventType.BRIEF_READY, data=brief, message="Brief complete"))
        emit(PipelineEvent(EventType.DONE))

        return brief

    except Exception as exc:
        emit(PipelineEvent(EventType.ERROR, message=str(exc)))
        raise
