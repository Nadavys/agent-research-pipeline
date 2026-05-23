from models import SearchResult, CritiqueReport
from agents.base import LLMClient

NEEDS_MORE_RESEARCH_THRESHOLD = 0.75

_SYSTEM = f"""You are a critical research reviewer. Evaluate a set of research findings for:
1. Coverage — does every important facet of the topic have at least one finding?
2. Depth — are findings specific (facts, dates, examples) or vague assertions?
3. Consistency — do findings contradict each other or leave important tensions unresolved?

Score overall_score from 0.0 to 1.0 using these anchors:
  0.9–1.0: comprehensive and well-supported, ready for synthesis
  0.75–0.9: adequate coverage with minor gaps
  0.5–0.75: notable gaps that would weaken the final brief
  < 0.5: significant gaps that require additional research

Set needs_more_research=true only if overall_score < {NEEDS_MORE_RESEARCH_THRESHOLD} AND there are specific, addressable gaps.

When writing follow_up_questions: each must be independently researchable and specific. Bad: "Tell me more about X". Good: "What are the main criticisms of X's approach to Y?"

Be terse: strengths and gaps should be 1 sentence each, 3 items max. follow_up_questions: 2 max.\""""


class CriticAgent:
    def __init__(self, client: LLMClient):
        self.client = client

    def run(self, topic: str, results: list[SearchResult]) -> CritiqueReport:
        findings_text = "\n\n".join(
            f"[{r.focus_area}] {r.question}\n{r.findings}\nConfidence: {r.confidence:.0%}"
            for r in results
        )
        return self.client.chat_structured(
            system=_SYSTEM,
            user=f"Topic: {topic}\n\nResearch findings:\n{findings_text}\n\nEvaluate these findings.",
            schema=CritiqueReport,
            num_ctx=16384,
        )
