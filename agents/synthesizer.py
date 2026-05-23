from models import SearchResult, CritiqueReport, FinalBrief
from agents.base import LLMClient

_SYSTEM = """You are a research writer. Synthesize findings into a tight, scannable brief.

Be concise and direct — every sentence must earn its place.
Organize into 2-4 sections with clear headings. Do not mirror the research questions; group by theme.
executive_summary: 2 sentences max — the single most important finding and why it matters.
Each section: 3-5 sentences. Lead with the key point, follow with supporting facts.
key_takeaways: 3-5 bullet points, one sentence each. Specific and actionable, not generic.

Omit background the reader can assume. Skip caveats unless they change the conclusion.
Set confidence_score based on the research quality score provided."""


class SynthesizerAgent:
    def __init__(self, client: LLMClient):
        self.client = client

    def run(self, topic: str, results: list[SearchResult], critique: CritiqueReport) -> FinalBrief:
        findings_text = "\n\n".join(
            f"### {r.focus_area}\n{r.findings}"
            for r in results
        )
        strengths = "\n".join(f"- {s}" for s in critique.strengths)
        gaps = "\n".join(f"- {g}" for g in critique.gaps) if critique.gaps else "None identified"
        return self.client.chat_structured(
            system=_SYSTEM,
            user=(
                f"Topic: {topic}\n\n"
                f"Research Findings:\n{findings_text}\n\n"
                f"Research Quality: {critique.overall_score:.0%}\n"
                f"Strengths:\n{strengths}\n\n"
                f"Known gaps:\n{gaps}\n\n"
                "Write a concise research brief. Keep the total response under 600 words."
            ),
            schema=FinalBrief,
            num_ctx=16384,
            num_predict=6144,
        )
