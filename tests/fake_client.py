from __future__ import annotations

from collections import deque
from typing import Type, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class FakeLLMClient:
    """
    Drop-in replacement for LLMClient. Does not import ollama.

    Usage:
        client = FakeLLMClient(responses=[
            ResearchPlan(...),
            SearchResult(...),
            CritiqueReport(...),
            FinalBrief(...),
        ])

    Each call to chat_structured() pops and returns the next item.
    Raises IndexError if the queue is exhausted.
    Raises TypeError if the popped item is the wrong schema type.
    """

    def __init__(self, responses: list[BaseModel | str] | None = None):
        self._queue: deque[BaseModel | str] = deque(responses or [])
        self.total_calls: int = 0
        self.total_retries: int = 0
        self.total_prompt_tokens: int = 0
        self.total_gen_tokens: int = 0
        self.total_time_ms: float = 0.0
        self.call_log: list[dict] = []

    def _pop(self) -> BaseModel | str:
        if not self._queue:
            raise IndexError(
                "FakeLLMClient: response queue exhausted — "
                "add more items to the responses list"
            )
        self.total_calls += 1
        return self._queue.popleft()

    def chat(self, system: str, user: str, label: str = "chat") -> str:
        self.call_log.append({"type": "chat", "system": system, "user": user})
        item = self._pop()
        return item if isinstance(item, str) else str(item)

    def chat_structured(self, system: str, user: str, schema: Type[T], label: str = "", **_: object) -> T:
        self.call_log.append(
            {"type": "chat_structured", "system": system, "user": user, "schema": schema}
        )
        item = self._pop()
        if not isinstance(item, schema):
            raise TypeError(
                f"FakeLLMClient: expected {schema.__name__}, got {type(item).__name__}"
            )
        return item

    def verify_connection(self) -> None:
        pass
