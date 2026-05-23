from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class ClarificationQuestion(BaseModel):
    question: str
    purpose: str


class Clarifications(BaseModel):
    questions: list[ClarificationQuestion]
    has_sufficient_context: bool = False


class SubQuestion(BaseModel):
    question: str
    focus_area: str


class ResearchPlan(BaseModel):
    topic: str = ""
    questions: list[SubQuestion]


class WebSearchDecision(BaseModel):
    needs_web_search: bool
    search_query: str = ""
    reason: str = ""


def _coerce_str_list(v: object) -> object:
    if not isinstance(v, list):
        return v
    result = []
    for item in v:
        if isinstance(item, str):
            result.append(item)
        elif isinstance(item, dict):
            url = item.get("url") or item.get("link") or item.get("href") or item.get("text") or ""
            if url:
                result.append(str(url))
    return result


class SearchResult(BaseModel):
    question: str = ""
    focus_area: str = ""
    findings: str = ""
    key_points: list[str] = []
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    sources: list[str] = []

    @field_validator("sources", mode="before")
    @classmethod
    def coerce_sources(cls, v: object) -> object:
        return _coerce_str_list(v)


class CritiqueReport(BaseModel):
    overall_score: float = Field(default=0.5, ge=0.0, le=1.0)
    strengths: list[str] = []
    gaps: list[str] = []
    follow_up_questions: list[str] = []
    needs_more_research: bool = False


class Section(BaseModel):
    heading: str
    content: str


class FinalBrief(BaseModel):
    title: str
    executive_summary: str
    sections: list[Section]
    key_takeaways: list[str]
    confidence_score: float = Field(default=0.8, ge=0.0, le=1.0)
    references: list[str] = []

    @field_validator("references", mode="before")
    @classmethod
    def coerce_references(cls, v: object) -> object:
        return _coerce_str_list(v)


def brief_to_markdown(brief: FinalBrief, topic: str = "", clarifications: str = "") -> str:
    lines = [f"# {brief.title}", ""]

    if topic:
        lines += [f"*Topic: {topic}*", f"*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}*", ""]

    if clarifications:
        lines += ["## Research Scope", ""]
        for line in clarifications.splitlines():
            lines.append(line)
        lines.append("")

    lines += ["## Executive Summary", brief.executive_summary, ""]

    for section in brief.sections:
        lines += [f"## {section.heading}", section.content, ""]

    lines += ["## Key Takeaways", ""]
    for kp in brief.key_takeaways:
        lines.append(f"- {kp}")

    if brief.references:
        lines += ["", "## References", ""]
        for url in brief.references:
            lines.append(f"- {url}")

    lines.append(f"\n---\n*Research confidence: {brief.confidence_score:.0%}*")
    return "\n".join(lines)
