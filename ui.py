import asyncio
import re
from datetime import datetime
from pathlib import Path

from rich.console import Console
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.spinner import Spinner
from rich.status import Status
from rich.table import Table
from rich.text import Text
from rich import box

from pipeline import EventType, PipelineEvent, run_pipeline
from agents.base import LLMClient
from agents.clarifier import ClarifierAgent
from models import FinalBrief, brief_to_markdown

console = Console()

_AGENT_FOR_EVENT = {
    EventType.PLANNING: "Planner",
    EventType.PLAN_READY: "Planner",
    EventType.SEARCHING: "Searcher",
    EventType.SEARCH_RESULT: "Searcher",
    EventType.WEB_SEARCH: "Searcher",
    EventType.CRITIQUING: "Critic",
    EventType.CRITIQUE_READY: "Critic",
    EventType.SYNTHESIZING: "Synthesizer",
    EventType.BRIEF_READY: "Synthesizer",
}

_AGENT_COLOR = {
    "Planner": "cyan",
    "Searcher": "green",
    "Critic": "yellow",
    "Synthesizer": "magenta",
}


_BRIEFS_DIR = Path("briefs")


def _save_brief(content: str, topic: str) -> Path:
    slug = re.sub(r"[^\w\s-]", "", topic.lower())
    slug = re.sub(r"[\s_-]+", "_", slug).strip("_")[:50]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    _BRIEFS_DIR.mkdir(exist_ok=True)
    path = _BRIEFS_DIR / f"{slug}_{timestamp}.md"
    path.write_text(content, encoding="utf-8")
    return path


MAX_CLARIFICATION_ROUNDS = 1
MAX_CLARIFICATION_QUESTIONS = 4


def _prompt_clarifications(topic: str, client: LLMClient) -> str:
    """Interactively collect clarifications. Returns a formatted context string."""
    clarifier = ClarifierAgent(client)
    history: list[tuple[str, str]] = []

    console.print()
    console.rule("[bold cyan]Clarification[/bold cyan]")
    console.print(
        "[dim]Answer questions to focus the research. Press Enter to skip any.[/dim]\n"
    )

    for round_num in range(MAX_CLARIFICATION_ROUNDS):
        with Status("Thinking about what to ask...", console=console):
            result = clarifier.run(topic, history or None)

        if result.has_sufficient_context:
            if history:
                console.print("[dim]✓ Sufficient context collected.[/dim]\n")
            break

        questions = result.questions[:MAX_CLARIFICATION_QUESTIONS]
        for i, q in enumerate(questions, start=1):
            console.print(f"[bold]{i}.[/bold] {q.question}")
            console.print(f"   [dim]{q.purpose}[/dim]")
            try:
                answer = input("   → ").strip()
            except (EOFError, KeyboardInterrupt):
                answer = ""
            console.print()
            history.append((q.question, answer or "no preference"))

    if not history:
        return ""

    lines = [f"- {q}: {a}" for q, a in history]
    return "\n".join(lines)


async def run_with_ui(topic: str, client: LLMClient) -> None:
    clarifications = await asyncio.to_thread(_prompt_clarifications, topic, client)

    log_lines: list[tuple[str, Text]] = []
    current_agent: list[str] = [""]
    is_working: list[bool] = [True]
    brief_holder: list[FinalBrief] = []

    _WORKING_EVENTS = {
        EventType.PLANNING, EventType.SEARCHING,
        EventType.CRITIQUING, EventType.SYNTHESIZING,
    }
    _DONE_EVENTS = {
        EventType.PLAN_READY, EventType.SEARCH_RESULT, EventType.WEB_SEARCH,
        EventType.CRITIQUE_READY, EventType.BRIEF_READY, EventType.DONE,
        EventType.LLM_RESPONSE,
    }

    def build_panel() -> Panel:
        table = Table(box=None, show_header=False, expand=True, padding=(0, 1))
        table.add_column(style="dim", no_wrap=True, width=14)
        table.add_column()
        for agent, line in log_lines[-22:]:
            color = _AGENT_COLOR.get(agent, "white")
            table.add_row(
                Text(f"[{agent}]", style=f"bold {color}") if agent else Text(""),
                line,
            )
        if is_working[0] and current_agent[0]:
            color = _AGENT_COLOR.get(current_agent[0], "white")
            table.add_row(
                Text(f"[{current_agent[0]}]", style=f"bold {color}"),
                Spinner("dots", style=color),
            )
        return Panel(
            table,
            title=f"[bold]Multi-Agent Research Pipeline[/bold]  [dim]·[/dim]  [italic]{topic}[/italic]",
            border_style="blue",
            padding=(1, 2),
        )

    def _plain(msg: str) -> str:
        return msg.replace("**", "")

    def on_event(event: PipelineEvent) -> None:
        if event.type == EventType.LLM_RESPONSE:
            if event.message:
                log_lines.append(("", Text(_plain(event.message), style="dim")))
            return

        agent = _AGENT_FOR_EVENT.get(event.type, "")

        if event.message:
            log_lines.append((agent, Text(_plain(event.message))))

        if agent:
            current_agent[0] = agent

        if event.type == EventType.CRITIQUE_READY and event.data:
            c = event.data
            for s in c.strengths:
                log_lines.append(("", Text(f"  ✓ {s}", style="dim green")))
            for g in c.gaps:
                log_lines.append(("", Text(f"  ✗ {g}", style="dim yellow")))
            for q in c.follow_up_questions:
                log_lines.append(("", Text(f"  ? {q}", style="dim")))

        if event.type in _WORKING_EVENTS:
            is_working[0] = True
        elif event.type in _DONE_EVENTS:
            is_working[0] = False

        if event.type == EventType.BRIEF_READY and event.data:
            brief_holder.append(event.data)

    with Live(build_panel(), refresh_per_second=12, console=console) as live:
        async def _refresh() -> None:
            while True:
                live.update(build_panel())
                await asyncio.sleep(0.08)

        refresh_task = asyncio.create_task(_refresh())
        try:
            await run_pipeline(topic, client, on_event=on_event, clarifications=clarifications)
        finally:
            refresh_task.cancel()
            live.update(build_panel())

    if brief_holder:
        md = brief_to_markdown(brief_holder[0], topic=topic, clarifications=clarifications)
        path = _save_brief(md, topic)
        console.print()
        console.rule("[bold blue]Research Brief[/bold blue]")
        console.print(Markdown(md))
        console.print()
        console.print(f"[bold green]✓[/bold green] Saved to [bold]{path}[/bold]")
