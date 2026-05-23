import pytest
from unittest.mock import patch, MagicMock
from tests.fake_client import FakeLLMClient
from models import (
    ResearchPlan, SubQuestion, SearchResult,
    CritiqueReport, FinalBrief, Section,
    Clarifications, ClarificationQuestion,
    WebSearchDecision,
)


def make_plan(n_questions: int = 2) -> ResearchPlan:
    return ResearchPlan(
        topic="test topic",
        questions=[
            SubQuestion(question=f"Q{i}", focus_area=f"area{i}")
            for i in range(n_questions)
        ],
    )


def make_result(confidence: float = 0.9, question: str = "Q1", focus_area: str = "area1") -> SearchResult:
    return SearchResult(
        question=question,
        focus_area=focus_area,
        findings=f"Findings for {question}.",
        key_points=["point A", "point B"],
        confidence=confidence,
    )


def make_critique(
    needs_more: bool = False,
    score: float = 0.85,
    follow_ups: list[str] | None = None,
) -> CritiqueReport:
    return CritiqueReport(
        overall_score=score,
        strengths=["good coverage"],
        gaps=["missing context"] if needs_more else [],
        follow_up_questions=follow_ups if follow_ups is not None else (["What about X?"] if needs_more else []),
        needs_more_research=needs_more,
    )


def make_brief() -> FinalBrief:
    return FinalBrief(
        title="Test Brief",
        executive_summary="A summary.",
        sections=[Section(heading="Intro", content="Content here.")],
        key_takeaways=["takeaway 1", "takeaway 2"],
        confidence_score=0.85,
    )


def make_web_decision(needs_search: bool = True, query: str = "test query", reason: str = "stale data") -> WebSearchDecision:
    return WebSearchDecision(
        needs_web_search=needs_search,
        search_query=query if needs_search else "",
        reason=reason,
    )


def make_clarifications(sufficient: bool = True) -> Clarifications:
    return Clarifications(
        questions=[ClarificationQuestion(question="Who is this for?", purpose="audience")],
        has_sufficient_context=sufficient,
    )


@pytest.fixture(autouse=True)
def disable_web_search(monkeypatch):
    """Ensure WEB_SEARCH_ENABLED is off for all tests.
    Agent tests that want web search pass web_search_fn directly to SearcherAgent."""
    monkeypatch.setenv("WEB_SEARCH_ENABLED", "false")


@pytest.fixture(autouse=True)
def mock_tavily_client():
    """Patch TavilyClient at the API boundary so no test ever makes a real Tavily call,
    even if WEB_SEARCH_ENABLED leaks in from the environment."""
    with patch("agents.web_search.TavilyClient") as mock_cls:
        mock_cls.return_value.search.return_value = {"results": []}
        yield mock_cls


@pytest.fixture
def fake_client():
    def _factory(responses=None):
        return FakeLLMClient(responses=responses)
    return _factory
