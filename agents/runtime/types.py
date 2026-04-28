from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol


TraceEventType = Literal[
    "user_message",
    "model_response",
    "tool_call",
    "tool_result",
    "final_answer",
    "error",
]


@dataclass
class TraceEvent:
    type: TraceEventType
    data: dict[str, Any]


@dataclass
class AgentResult:
    answer: str
    trace: list[TraceEvent] = field(default_factory=list)


class ChatModel(Protocol):
    async def complete(self, *, system: str, messages: list[dict[str, str]]) -> str: ...

