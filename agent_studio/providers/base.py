"""Provider interface implemented by every LLM backend."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional

from ..schemas import LLMResponse

Message = dict[str, Any]


class ProviderError(RuntimeError):
    """Raised when the LLM backend cannot serve a request (auth, quota, network...)."""


class BaseProvider(ABC):
    name: str = "base"
    #: whether tool-result messages should carry a "name" field (used by the demo brain)
    include_tool_name: bool = False

    def __init__(self, model: str, temperature: float = 0.3, max_tokens: int = 1024) -> None:
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    @abstractmethod
    def chat(self, messages: list[Message], tools: Optional[list[dict]] = None) -> LLMResponse:
        """Return the next model turn given the conversation so far."""

    def ping(self) -> tuple[bool, str]:
        """Cheap connectivity check. Returns (ok, message)."""
        return True, "ok"

    @property
    def display_name(self) -> str:
        return f"{self.name}:{self.model}"
