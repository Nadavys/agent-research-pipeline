"""
Minimal pipeline runner for debugging — no Rich UI, just print events.
Set breakpoints anywhere in agents/ or pipeline.py and run this.
"""
import asyncio
import os
import time
from agents.base import LLMClient
from agents.critic import NEEDS_MORE_RESEARCH_THRESHOLD
from pipeline import run_pipeline, PipelineEvent, EventType, MAX_CRITIC_ITERATIONS
from models import ResearchPlan, SearchResult, CritiqueReport, FinalBrief

TOPIC = "quantum computing fundamentals"

SEP = "─" * 60

# track counts across events to show context at synthesis time
_original_search_count = 0
_gap_search_count = 0
_last_critique: CritiqueReport | None = None


def on_event(event: PipelineEvent) -> None:
    global _original_search_count, _gap_search_count, _last_critique

    if event.message:
        print(f"[{event.type.value}] {event.message}")

    if event.type == EventType.PLAN_READY and isinstance(event.data, ResearchPlan):
        plan: ResearchPlan = event.data
        print(f"  Sub-questions ({len(plan.questions)}):")
        for i, q in enumerate(plan.questions, 1):
            print(f"    {i}. [{q.focus_area}] {q.question}")

    elif event.type == EventType.SEARCH_RESULT and isinstance(event.data, SearchResult):
        r: SearchResult = event.data
        is_gap = r.focus_area == "gap"
        if is_gap:
            _gap_search_count += 1
            print(f"  [gap-fill search #{_gap_search_count}]")
        else:
            _original_search_count += 1
        print(f"  Confidence: {r.confidence:.0%}")
        print(f"  Key points ({len(r.key_points)}):")
        for kp in r.key_points:
            print(f"    • {kp}")

    elif event.type == EventType.CRITIQUE_READY and isinstance(event.data, CritiqueReport):
        c: CritiqueReport = event.data
        _last_critique = c
        threshold = NEEDS_MORE_RESEARCH_THRESHOLD
        verdict = (
            f"score {c.overall_score:.0%} < {threshold:.0%} threshold → loop"
            if c.needs_more_research
            else f"score {c.overall_score:.0%} ≥ {threshold:.0%} threshold → stop"
        )
        print(f"  Overall score:       {c.overall_score:.0%}  ({verdict})")
        print(f"  Needs more research: {c.needs_more_research}  (max iterations: {MAX_CRITIC_ITERATIONS})")
        if c.strengths:
            print(f"  Strengths ({len(c.strengths)}):")
            for s in c.strengths:
                print(f"    + {s}")
        if c.gaps:
            print(f"  Gaps ({len(c.gaps)}):")
            for g in c.gaps:
                print(f"    ! {g}")
        if c.needs_more_research and c.follow_up_questions:
            print(f"  Follow-up questions → will trigger another search pass:")
            for q in c.follow_up_questions:
                print(f"    ? {q}")
        else:
            print(f"  → Critic satisfied, no further search passes")

    elif event.type == EventType.LLM_RESPONSE:
        if event.message:
            print(f"  {event.message.strip()}")

    elif event.type == EventType.WEB_SEARCH and isinstance(event.data, dict):
        data = event.data
        print(f"  Research question: {data.get('reason', '')}")
        results = data.get("results", [])
        if results:
            for r in results:
                print(f"    [{r.get('score', 0):.0%}] {r.get('href', '?')}  —  {r.get('title', '?')}")
        else:
            print("  (no results — will fall back to model knowledge)")

    elif event.type == EventType.SYNTHESIZING:
        total = _original_search_count + _gap_search_count
        print(f"  Input: {total} search results ({_original_search_count} original + {_gap_search_count} gap-fills)")
        if _last_critique:
            print(f"  Critic quality signal passed to synthesizer: {_last_critique.overall_score:.0%}")
            if _last_critique.strengths:
                print(f"  Strengths the synthesizer will lean on:")
                for s in _last_critique.strengths:
                    print(f"    + {s}")

    elif event.type == EventType.BRIEF_READY and isinstance(event.data, FinalBrief):
        b: FinalBrief = event.data
        print(f"  Title:      {b.title}")
        print(f"  Confidence: {b.confidence_score:.0%}")
        print(f"  Sections ({len(b.sections)}): {', '.join(s.heading for s in b.sections)}")
        print(f"  Key takeaways ({len(b.key_takeaways)}):")
        for kt in b.key_takeaways:
            print(f"    • {kt}")
        if b.references:
            print(f"  References ({len(b.references)}):")
            for ref in b.references:
                print(f"    • {ref}")

    elif event.type == EventType.DONE:
        print(SEP)


async def main() -> None:
    client = LLMClient()
    client.verify_connection()
    web_enabled = os.getenv("WEB_SEARCH_ENABLED", "false").lower() == "true"
    print(SEP)
    print(f"Topic: {TOPIC}")
    print(f"Critic loop: max {MAX_CRITIC_ITERATIONS} iterations, threshold {NEEDS_MORE_RESEARCH_THRESHOLD:.0%}")
    print(f"Web search:  {'enabled — LLM decides per question (Tavily)' if web_enabled else 'disabled (model knowledge only)'}")
    print(SEP)

    wall_start = time.monotonic()
    brief = await run_pipeline(TOPIC, client, on_event=on_event)
    wall_sec = time.monotonic() - wall_start

    print("\n--- SESSION STATS ---")
    total_tokens = client.total_prompt_tokens + client.total_gen_tokens
    print(f"  Wall clock time:    {wall_sec:.1f}s")
    print(f"  Ollama time (sum):  {client.total_time_ms / 1000:.1f}s")
    print(f"  LLM calls:         {client.total_calls}")
    print(f"  Retries:           {client.total_retries}" + ("  ⚠" if client.total_retries else ""))
    print(f"  Total tokens:      {total_tokens}  (prompt: {client.total_prompt_tokens}, generated: {client.total_gen_tokens})")
    print(f"  Avg tokens/call:   {total_tokens // client.total_calls if client.total_calls else 0}")

    print("\n--- FULL BRIEF (JSON) ---")
    print(brief.model_dump_json(indent=2))


asyncio.run(main())
