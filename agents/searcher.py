from models import SubQuestion, SearchResult, WebSearchDecision
from agents.base import LLMClient

_SYSTEM_DECISION = """You are deciding whether a research question requires current web information
or can be answered reliably from training data.

Answer needs_web_search=true only if the question asks about:
- Current versions, recent releases, or latest news
- Prices, statistics, or data that changes frequently
- Events that may have occurred after your training cutoff

Answer needs_web_search=false if the question is about:
- Fundamental concepts, theory, or stable history
- Facts unlikely to have changed recently

If needs_web_search=true: provide a concise search_query optimised for a search engine
(not the full question — think like someone typing into Google).
Always explain your decision briefly in the reason field."""

_SYSTEM_KNOWLEDGE = """You are a research specialist. Given a focused research question, provide thorough findings drawn from your knowledge.

Be specific — include facts, dates, names, and concrete examples wherever possible.
If the question involves recent events, statistics, or rapidly-changing information, note where your knowledge may be outdated.

Keep findings under 250 words — dense and specific, not exhaustive.
List 3-5 key_points: each should be a distinct insight or fact, not a restatement of the findings text.
Rate confidence 0.0–1.0: 0.9+ for well-established facts, 0.6–0.8 for general knowledge, below 0.6 for time-sensitive or uncertain areas."""

_SYSTEM_WEB = """You are a research specialist. Web search results are provided below.
Synthesize them into thorough findings. Prefer information from the search results over your own knowledge.

When sources conflict, note the disagreement rather than picking one arbitrarily.
If results are only partially relevant, fill the remaining gaps from your knowledge where reliable.
Be specific — include facts, dates, names, and concrete examples from the results.

Keep findings under 250 words — dense and specific, not exhaustive.
List 3-5 key_points: each should be a distinct insight or fact, not a restatement of the findings text.
Rate confidence 0.0–1.0 based on how directly the results answer the question (not just source count)."""


class SearcherAgent:
    def __init__(self, client: LLMClient, web_search_fn=None, on_web_search=None):
        self.client = client
        self._web_search = web_search_fn
        self._on_web_search = on_web_search

    def run(self, question: SubQuestion) -> SearchResult:
        web_context = ""
        sources = []

        if self._web_search:
            decision: WebSearchDecision = self.client.chat_structured(
                system=_SYSTEM_DECISION,
                user=f"Research question: {question.question}\nFocus area: {question.focus_area}",
                schema=WebSearchDecision,
            )

            if decision.needs_web_search and decision.search_query:
                raw = self._web_search(decision.search_query, reason=question.question)
                sources = [r["href"] for r in raw if r.get("href")]
                if self._on_web_search:
                    self._on_web_search(decision.search_query, question.question, raw)
                snippets = "\n\n".join(
                    f"[{r.get('title', '')}]\n{r.get('body', '')}"
                    for r in raw
                )
                web_context = f"\nWeb search results:\n{snippets}\n"

        result = self.client.chat_structured(
            system=_SYSTEM_WEB if web_context else _SYSTEM_KNOWLEDGE,
            user=(
                f"Research question: {question.question}\n"
                f"Focus area: {question.focus_area}\n"
                f"{web_context}\n"
                "Provide detailed findings."
            ),
            schema=SearchResult,
        )
        result.question = question.question
        result.focus_area = question.focus_area
        result.sources = sources
        return result

    def run_batch(self, questions: list[SubQuestion]) -> list[SearchResult]:
        return [self.run(q) for q in questions]
