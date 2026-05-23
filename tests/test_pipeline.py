import pytest
from pipeline import run_pipeline, EventType, PipelineEvent, MAX_CRITIC_ITERATIONS
from models import ResearchPlan, SearchResult, CritiqueReport, FinalBrief
from tests.conftest import make_plan, make_result, make_critique, make_brief
from tests.fake_client import FakeLLMClient


def collect_events(client: FakeLLMClient, topic: str = "test topic", clarifications: str = ""):
    events: list[PipelineEvent] = []

    async def _run():
        return await run_pipeline(topic, client, on_event=events.append, clarifications=clarifications)

    import asyncio
    brief = asyncio.get_event_loop().run_until_complete(_run())
    return events, brief


def build_responses_one_pass(n_questions: int = 2) -> list:
    """Happy path: plan → N searches → critique (sufficient) → brief."""
    return [
        make_plan(n_questions),
        *[make_result(question=f"Q{i}") for i in range(n_questions)],
        make_critique(needs_more=False),
        make_brief(),
    ]


class TestEventOrder:
    async def test_happy_path_event_types(self):
        client = FakeLLMClient(build_responses_one_pass(n_questions=2))
        events: list[PipelineEvent] = []
        await run_pipeline("topic", client, on_event=events.append)
        types = [e.type for e in events]
        assert types[0] == EventType.PIPELINE_START
        assert EventType.PLANNING in types
        assert EventType.PLAN_READY in types
        assert EventType.CRITIQUING in types
        assert EventType.CRITIQUE_READY in types
        assert EventType.SYNTHESIZING in types
        assert EventType.BRIEF_READY in types
        assert types[-1] == EventType.DONE

    async def test_done_is_last(self):
        client = FakeLLMClient(build_responses_one_pass())
        events: list[PipelineEvent] = []
        await run_pipeline("topic", client, on_event=events.append)
        assert events[-1].type == EventType.DONE

    async def test_plan_ready_carries_research_plan(self):
        client = FakeLLMClient(build_responses_one_pass())
        events: list[PipelineEvent] = []
        await run_pipeline("topic", client, on_event=events.append)
        plan_ready = next(e for e in events if e.type == EventType.PLAN_READY)
        assert isinstance(plan_ready.data, ResearchPlan)

    async def test_search_result_events_carry_search_result(self):
        client = FakeLLMClient(build_responses_one_pass(n_questions=2))
        events: list[PipelineEvent] = []
        await run_pipeline("topic", client, on_event=events.append)
        result_events = [e for e in events if e.type == EventType.SEARCH_RESULT]
        assert all(isinstance(e.data, SearchResult) for e in result_events)

    async def test_critique_ready_carries_critique_report(self):
        client = FakeLLMClient(build_responses_one_pass())
        events: list[PipelineEvent] = []
        await run_pipeline("topic", client, on_event=events.append)
        crit = next(e for e in events if e.type == EventType.CRITIQUE_READY)
        assert isinstance(crit.data, CritiqueReport)

    async def test_brief_ready_carries_final_brief(self):
        client = FakeLLMClient(build_responses_one_pass())
        events: list[PipelineEvent] = []
        await run_pipeline("topic", client, on_event=events.append)
        brief_ev = next(e for e in events if e.type == EventType.BRIEF_READY)
        assert isinstance(brief_ev.data, FinalBrief)

    async def test_pipeline_start_message_contains_topic(self):
        client = FakeLLMClient(build_responses_one_pass())
        events: list[PipelineEvent] = []
        await run_pipeline("unique topic string", client, on_event=events.append)
        start = events[0]
        assert "unique topic string" in start.message

    async def test_no_callback_completes_without_error(self):
        client = FakeLLMClient(build_responses_one_pass())
        result = await run_pipeline("topic", client, on_event=None)
        assert isinstance(result, FinalBrief)


class TestCriticLoop:
    async def test_stops_at_first_pass_when_sufficient(self):
        client = FakeLLMClient(build_responses_one_pass(n_questions=2))
        events: list[PipelineEvent] = []
        await run_pipeline("topic", client, on_event=events.append)
        critique_events = [e for e in events if e.type == EventType.CRITIQUE_READY]
        assert len(critique_events) == 1
        result_events = [e for e in events if e.type == EventType.SEARCH_RESULT]
        assert len(result_events) == 2

    async def test_loops_once_when_first_pass_needs_more(self):
        responses = [
            make_plan(n_questions=2),
            make_result(question="Q0"), make_result(question="Q1"),
            make_critique(needs_more=True, follow_ups=["gap Q"]),
            make_result(question="gap Q"),
            make_critique(needs_more=False),
            make_brief(),
        ]
        client = FakeLLMClient(responses)
        events: list[PipelineEvent] = []
        await run_pipeline("topic", client, on_event=events.append)
        critique_events = [e for e in events if e.type == EventType.CRITIQUE_READY]
        assert len(critique_events) == 2
        result_events = [e for e in events if e.type == EventType.SEARCH_RESULT]
        assert len(result_events) == 3  # 2 initial + 1 gap

    async def test_gap_fill_searching_event_emitted(self):
        responses = [
            make_plan(n_questions=1),
            make_result(question="Q0"),
            make_critique(needs_more=True, follow_ups=["gap Q"]),
            make_result(question="gap Q"),
            make_critique(needs_more=False),
            make_brief(),
        ]
        client = FakeLLMClient(responses)
        events: list[PipelineEvent] = []
        await run_pipeline("topic", client, on_event=events.append)
        searching_messages = [e.message for e in events if e.type == EventType.SEARCHING]
        assert any("gap" in m.lower() or "Filling" in m for m in searching_messages)

    async def test_stops_at_max_iterations_even_if_needs_more(self):
        n = MAX_CRITIC_ITERATIONS  # 3
        responses = [make_plan(n_questions=2)]
        responses += [make_result(question=f"Q{i}") for i in range(2)]
        for i in range(n):
            responses.append(make_critique(needs_more=True, follow_ups=["gap Q"]))
            if i < n - 1:
                responses.append(make_result(question="gap Q"))
        responses.append(make_brief())

        client = FakeLLMClient(responses)
        events: list[PipelineEvent] = []
        result = await run_pipeline("topic", client, on_event=events.append)

        critique_events = [e for e in events if e.type == EventType.CRITIQUE_READY]
        assert len(critique_events) == MAX_CRITIC_ITERATIONS
        assert isinstance(result, FinalBrief)
        assert critique_events[-1].data.needs_more_research is True

    async def test_final_brief_returned_after_one_pass(self):
        client = FakeLLMClient(build_responses_one_pass())
        result = await run_pipeline("topic", client)
        assert isinstance(result, FinalBrief)


class TestPipelineMisc:
    async def test_clarifications_forwarded_to_planner(self):
        client = FakeLLMClient(build_responses_one_pass())
        await run_pipeline("topic", client, clarifications="audience: engineers")
        planner_call = client.call_log[0]
        assert "audience: engineers" in planner_call["user"]

    async def test_return_value_is_final_brief(self):
        client = FakeLLMClient(build_responses_one_pass())
        result = await run_pipeline("topic", client)
        assert isinstance(result, FinalBrief)
