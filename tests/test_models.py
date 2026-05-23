import pytest
from pydantic import ValidationError
from models import (
    SearchResult, CritiqueReport, FinalBrief,
    ResearchPlan, SubQuestion, Section, Clarifications,
)


class TestSearchResultConfidence:
    def test_rejects_above_one(self):
        with pytest.raises(ValidationError):
            SearchResult(confidence=1.1)

    def test_rejects_below_zero(self):
        with pytest.raises(ValidationError):
            SearchResult(confidence=-0.1)

    def test_accepts_zero(self):
        r = SearchResult(confidence=0.0)
        assert r.confidence == 0.0

    def test_accepts_one(self):
        r = SearchResult(confidence=1.0)
        assert r.confidence == 1.0

    def test_default_confidence(self):
        assert SearchResult().confidence == 0.8


class TestSearchResultDefaults:
    def test_defaults(self):
        r = SearchResult()
        assert r.question == ""
        assert r.focus_area == ""
        assert r.findings == ""
        assert r.key_points == []


class TestCritiqueReportScore:
    def test_rejects_above_one(self):
        with pytest.raises(ValidationError):
            CritiqueReport(overall_score=1.1)

    def test_rejects_below_zero(self):
        with pytest.raises(ValidationError):
            CritiqueReport(overall_score=-0.01)

    def test_default_score(self):
        assert CritiqueReport().overall_score == 0.5

    def test_default_needs_more_research(self):
        assert CritiqueReport().needs_more_research is False


class TestFinalBriefConfidence:
    def test_rejects_above_one(self):
        with pytest.raises(ValidationError):
            FinalBrief(
                title="T", executive_summary="S",
                sections=[], key_takeaways=[],
                confidence_score=1.1,
            )

    def test_default_confidence(self):
        b = FinalBrief(title="T", executive_summary="S", sections=[], key_takeaways=[])
        assert b.confidence_score == 0.8


class TestResearchPlan:
    def test_empty_questions_is_valid(self):
        plan = ResearchPlan(questions=[])
        assert plan.questions == []


class TestSubQuestion:
    def test_required_fields_raise(self):
        with pytest.raises(ValidationError):
            SubQuestion()


class TestSection:
    def test_required_fields_raise(self):
        with pytest.raises(ValidationError):
            Section()


class TestClarifications:
    def test_default_has_sufficient_context_is_false(self):
        c = Clarifications(questions=[])
        assert c.has_sufficient_context is False


class TestSearchResultSources:
    def test_sources_default_empty(self):
        assert SearchResult().sources == []

    def test_sources_accepts_list_of_strings(self):
        r = SearchResult(sources=["https://example.com", "https://go.dev"])
        assert len(r.sources) == 2
