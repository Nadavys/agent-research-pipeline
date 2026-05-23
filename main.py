import asyncio
import sys

from rich.console import Console
from rich.status import Status

from agents.base import LLMClient
from ui import run_with_ui

console = Console()


def _check_connection(client: LLMClient) -> bool:
    with Status(
        f"Connecting to [bold]{client.host}[/bold] with model [bold]{client.model}[/bold]...",
        console=console,
    ):
        try:
            client.verify_connection()
        except RuntimeError as exc:
            console.print(f"[bold red]✗[/bold red] {exc}")
            return False
    console.print(
        f"[bold green]✓[/bold green] Connected — "
        f"[dim]{client.host}[/dim]  model [dim]{client.model}[/dim]"
    )
    return True


def main() -> None:
    if len(sys.argv) > 1:
        topic = " ".join(sys.argv[1:])
    else:
        try:
            topic = input("Research topic: ").strip()
        except (EOFError, KeyboardInterrupt):
            sys.exit(0)
        if not topic:
            print("Please provide a topic.")
            sys.exit(1)

    client = LLMClient()
    if not _check_connection(client):
        sys.exit(1)

    asyncio.run(run_with_ui(topic, client))


def check() -> None:
    client = LLMClient()
    sys.exit(0 if _check_connection(client) else 1)


if __name__ == "__main__":
    _COMMANDS = {"check": check, "research": main}
    if len(sys.argv) > 1 and sys.argv[1] in _COMMANDS:
        cmd = sys.argv.pop(1)
        _COMMANDS[cmd]()
    else:
        main()
