"""Shared data structures used by providers, tools and the agent loop."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Optional


@dataclass
class ToolCall:
    """A tool invocation requested by the model."""

    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)
    raw_arguments: str = ""


@dataclass
class ToolResult:
    """Outcome of executing one :class:`ToolCall`."""

    call: ToolCall
    output: str
    ok: bool = True
    duration_ms: float = 0.0
    files: list[str] = field(default_factory=list)  # attachments produced (images, videos, downloads…)

    @property
    def name(self) -> str:
        return self.call.name

    @property
    def arguments(self) -> dict[str, Any]:
        return self.call.arguments


@dataclass
class LLMResponse:
    """Normalised chat completion: a final answer, tool calls, or both."""

    content: Optional[str] = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    finish_reason: str = "stop"
    model: str = ""
    usage: dict[str, int] = field(default_factory=dict)

    @property
    def has_tool_calls(self) -> bool:
        return bool(self.tool_calls)

    @property
    def thought(self) -> str:
        """Text accompanying the response (may be empty)."""
        return (self.content or "").strip()


@dataclass
class StepTrace:
    """One iteration of the agent loop: the model call plus the tools it triggered."""

    step: int
    thought: str = ""
    results: list[ToolResult] = field(default_factory=list)
    llm_duration_ms: float = 0.0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    error: Optional[str] = None

    @property
    def tool_names(self) -> list[str]:
        return [r.name for r in self.results]


@dataclass
class AgentResult:
    """Final output of :meth:`Agent.run`."""

    answer: str
    steps: list[StepTrace] = field(default_factory=list)
    model: str = ""
    provider: str = ""
    total_duration_ms: float = 0.0
    reached_limit: bool = False
    error: Optional[str] = None
    attachments: list[str] = field(default_factory=list)  # file paths to show the user (images, videos…)

    @property
    def tool_calls_count(self) -> int:
        return sum(len(s.results) for s in self.steps)

    @property
    def tools_used(self) -> list[str]:
        seen: list[str] = []
        for s in self.steps:
            for r in s.results:
                if r.name not in seen:
                    seen.append(r.name)
        return seen

    @property
    def prompt_tokens(self) -> int:
        return sum(s.prompt_tokens for s in self.steps)

    @property
    def completion_tokens(self) -> int:
        return sum(s.completion_tokens for s in self.steps)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
