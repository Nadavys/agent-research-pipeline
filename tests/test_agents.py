from models import SubQuestion
from agents.planner import PlannerAgent
from agents.searcher import SearcherAgent
from agents.critic import CriticAgent
from agents.synthesizer import SynthesizerAgent
from agents.clarifier import ClarifierAgent
from tests.conftest import make_plan, make_result, make_critique, make_brief, make_clarifications, make_web_decision
from tests.fake_client import FakeLLMClient


class TestPlannerAgent:
    def test_topic_injected_post_call(self):
        client = FakeLLMClient([make_plan()])
        plan = PlannerAgent(client).run("test topic")
        assert plan.topic == "test topic"

    def test_questions_from_fake_response(self):
        fake = make_plan(n_questions=3)
        client = FakeLLMClient([fake])
        plan = PlannerAgent(client).run("topic")
        assert len(plan.questions) == 3

    def test_clarifications_in_user_prompt(self):
        client = FakeLLMClient([make_plan()])
        PlannerAgent(client).run("topic", clarifications="focus on Python")
        assert "focus on Python" in client.call_log[0]["user"]

    def test_no_clarifications_omits_from_prompt(self):
        client = FakeLLMClient([make_plan()])
        PlannerAgent(client).run("topic", clarifications="")
        assert "clarifications" not in client.call_log[0]["user"].lower()

    def test_calls_llm_exactly_once(self):
        client = FakeLLMClient([make_plan()])
        PlannerAgent(client).run("topic")
        assert client.total_calls == 1


class TestSearcherAgent:
    def test_question_and_focus_area_injected(self):
        q = SubQuestion(question="What is X?", focus_area="history")
        client = FakeLLMClient([make_result()])
        result = SearcherAgent(client).run(q)
        assert result.question == "What is X?"
        assert result.focus_area == "history"

    def test_question_text_in_user_prompt(self):
        q = SubQuestion(question="What is X?", focus_area="history")
        client = FakeLLMClient([make_result()])
        SearcherAgent(client).run(q)
        assert "What is X?" in client.call_log[0]["user"]
        assert "history" in client.call_log[0]["user"]

    def test_run_batch_calls_once_per_question(self):
        questions = [SubQuestion(question=f"Q{i}", focus_area="f") for i in range(3)]
        client = FakeLLMClient([make_result(), make_result(), make_result()])
        SearcherAgent(client).run_batch(questions)
        assert client.total_calls == 3

    def test_no_web_search_fn_leaves_sources_empty(self):
        q = SubQuestion(question="Q", focus_area="f")
        client = FakeLLMClient([make_result()])
        result = SearcherAgent(client).run(q)
        assert result.sources == []

    def test_knowledge_prompt_used_without_web_search_fn(self):
        q = SubQuestion(question="Q", focus_area="f")
        client = FakeLLMClient([make_result()])
        SearcherAgent(client).run(q)
        assert "drawn from your knowledge" in client.call_log[0]["system"]

    def test_llm_decision_called_first_when_web_enabled(self):
        # queue: decision → search result
        client = FakeLLMClient([make_web_decision(needs_search=True, query="go latest"), make_result()])
        def fake_search(q, reason=""):
            return [{"title": "T", "body": "B", "href": "https://go.dev", "score": 0.9}]
        SearcherAgent(client, web_search_fn=fake_search).run(
            SubQuestion(question="latest Go version", focus_area="current state")
        )
        assert client.call_log[0]["schema"].__name__ == "WebSearchDecision"

    def test_llm_search_query_used_not_original_question(self):
        search_calls = []
        def fake_search(q, reason=""):
            search_calls.append(q)
            return [{"title": "T", "body": "B", "href": "https://go.dev", "score": 0.9}]
        client = FakeLLMClient([make_web_decision(needs_search=True, query="golang latest release"), make_result()])
        SearcherAgent(client, web_search_fn=fake_search).run(
            SubQuestion(question="What is the latest version of Go?", focus_area="current state")
        )
        assert search_calls == ["golang latest release"]

    def test_web_results_injected_into_research_prompt(self):
        def fake_search(q, reason=""):
            return [{"title": "Go 1.23", "body": "Go 1.23 released.", "href": "https://go.dev", "score": 0.9}]
        client = FakeLLMClient([make_web_decision(needs_search=True, query="go latest"), make_result()])
        SearcherAgent(client, web_search_fn=fake_search).run(
            SubQuestion(question="latest Go version", focus_area="current state")
        )
        assert "Go 1.23 released." in client.call_log[1]["user"]

    def test_sources_populated_from_web_results(self):
        def fake_search(q, reason=""):
            return [{"title": "T", "body": "B", "href": "https://go.dev", "score": 0.9}]
        client = FakeLLMClient([make_web_decision(needs_search=True, query="go latest"), make_result()])
        result = SearcherAgent(client, web_search_fn=fake_search).run(
            SubQuestion(question="latest Go version", focus_area="current state")
        )
        assert result.sources == ["https://go.dev"]

    def test_web_system_prompt_used_when_llm_decides_to_search(self):
        def fake_search(q, reason=""):
            return [{"title": "T", "body": "B", "href": "https://example.com", "score": 0.9}]
        client = FakeLLMClient([make_web_decision(needs_search=True, query="q"), make_result()])
        SearcherAgent(client, web_search_fn=fake_search).run(SubQuestion(question="Q", focus_area="f"))
        assert "Web search results" in client.call_log[1]["system"]

    def test_knowledge_prompt_used_when_llm_decides_no_search_needed(self):
        search_calls = []
        def fake_search(q, reason=""):
            search_calls.append(q)
            return []
        client = FakeLLMClient([make_web_decision(needs_search=False), make_result()])
        SearcherAgent(client, web_search_fn=fake_search).run(SubQuestion(question="Q", focus_area="f"))
        assert search_calls == []
        assert "drawn from your knowledge" in client.call_log[1]["system"]

    def test_knowledge_prompt_used_when_llm_decides_no_search_and_sources_empty(self):
        client = FakeLLMClient([make_web_decision(needs_search=False), make_result()])
        def fake_search(q, reason=""):
            return []
        result = SearcherAgent(client, web_search_fn=fake_search).run(SubQuestion(question="Q", focus_area="f"))
        assert result.sources == []


class TestCriticAgent:
    def test_returns_critique_report(self):
        results = [make_result(question="Q1"), make_result(question="Q2")]
        client = FakeLLMClient([make_critique()])
        result = CriticAgent(client).run("topic", results)
        from models import CritiqueReport
        assert isinstance(result, CritiqueReport)

    def test_findings_in_user_prompt(self):
        r1 = make_result(question="Q1")
        r2 = make_result(question="Q2")
        r1.findings = "Finding alpha."
        r2.findings = "Finding beta."
        client = FakeLLMClient([make_critique()])
        CriticAgent(client).run("topic", [r1, r2])
        user = client.call_log[0]["user"]
        assert "Finding alpha." in user
        assert "Finding beta." in user

    def test_topic_in_user_prompt(self):
        client = FakeLLMClient([make_critique()])
        CriticAgent(client).run("my unique topic", [make_result()])
        assert "my unique topic" in client.call_log[0]["user"]

    def test_needs_more_research_preserved(self):
        client = FakeLLMClient([make_critique(needs_more=True)])
        result = CriticAgent(client).run("topic", [make_result()])
        assert result.needs_more_research is True


class TestSynthesizerAgent:
    def test_returns_final_brief(self):
        client = FakeLLMClient([make_brief()])
        result = SynthesizerAgent(client).run("topic", [make_result()], make_critique())
        from models import FinalBrief
        assert isinstance(result, FinalBrief)

    def test_critique_score_in_user_prompt(self):
        critique = make_critique(score=0.8)
        client = FakeLLMClient([make_brief()])
        SynthesizerAgent(client).run("topic", [make_result()], critique)
        assert "80%" in client.call_log[0]["user"]

    def test_strengths_in_user_prompt(self):
        critique = make_critique()
        critique.strengths = ["excellent coverage"]
        client = FakeLLMClient([make_brief()])
        SynthesizerAgent(client).run("topic", [make_result()], critique)
        assert "excellent coverage" in client.call_log[0]["user"]

    def test_findings_in_user_prompt(self):
        result = make_result()
        result.findings = "Unique findings string."
        client = FakeLLMClient([make_brief()])
        SynthesizerAgent(client).run("topic", [result], make_critique())
        assert "Unique findings string." in client.call_log[0]["user"]


class TestClarifierAgent:
    def test_returns_clarifications(self):
        client = FakeLLMClient([make_clarifications()])
        result = ClarifierAgent(client).run("topic")
        from models import Clarifications
        assert isinstance(result, Clarifications)

    def test_no_history_omits_qa_section(self):
        client = FakeLLMClient([make_clarifications()])
        ClarifierAgent(client).run("topic", history=None)
        assert "Q&A so far" not in client.call_log[0]["user"]

    def test_history_included_in_prompt(self):
        client = FakeLLMClient([make_clarifications()])
        ClarifierAgent(client).run("topic", history=[("Who is this for?", "engineers")])
        user = client.call_log[0]["user"]
        assert "Who is this for?" in user
        assert "engineers" in user

    def test_empty_answer_shown_as_skipped(self):
        client = FakeLLMClient([make_clarifications()])
        ClarifierAgent(client).run("topic", history=[("Who is this for?", "")])
        assert "(skipped)" in client.call_log[0]["user"]
