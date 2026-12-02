"""Tool definitions and the registry that executes them (with a hard timeout)."""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeout
from dataclasses import dataclass
from typing import Any, Callable, Optional

from .. import config
from ..schemas import ToolCall, ToolResult


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    func: Callable[..., Any]
    category: str = "general"

    def to_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    def run(self, **kwargs: Any) -> str:
        kwargs = {k: v for k, v in kwargs.items() if v is not None}
        out = self.func(**kwargs)
        if isinstance(out, str):
            return out
        return json.dumps(out, ensure_ascii=False, indent=2, default=str)

    @property
    def short_description(self) -> str:
        return self.description.split("\n")[0].strip()


def _ms(since: float) -> float:
    return (time.perf_counter() - since) * 1000.0


class ToolRegistry:
    def __init__(self, tools: list[Tool], timeout: float = config.TOOL_TIMEOUT_SECONDS) -> None:
        self._tools: dict[str, Tool] = {t.name: t for t in tools}
        self.timeout = timeout

    @property
    def tools(self) -> list[Tool]:
        return list(self._tools.values())

    def names(self) -> list[str]:
        return list(self._tools)

    def get(self, name: str) -> Optional[Tool]:
        return self._tools.get(name)

    def schemas(self, enabled: Optional[list[str]] = None) -> list[dict[str, Any]]:
        names = enabled if enabled is not None else list(self._tools)
        return [self._tools[n].to_schema() for n in names if n in self._tools]

    def execute(self, call: ToolCall, timeout: Optional[float] = None) -> ToolResult:
        tool = self.get(call.name)
        started = time.perf_counter()
        limit = timeout or self.timeout
        if tool is None:
            return ToolResult(
                call,
                f"ERROR: unknown tool '{call.name}'. Available tools: {', '.join(self._tools)}",
                ok=False,
            )
        executor = ThreadPoolExecutor(max_workers=1)
        try:
            future = executor.submit(tool.run, **(call.arguments or {}))
            output = future.result(timeout=limit)
            return ToolResult(call, output=output, ok=True, duration_ms=_ms(started))
        except FuturesTimeout:
            return ToolResult(call, f"ERROR: tool '{call.name}' timed out after {limit:.0f}s", ok=False, duration_ms=_ms(started))
        except TypeError as exc:
            return ToolResult(call, f"ERROR: invalid arguments for '{call.name}': {exc}", ok=False, duration_ms=_ms(started))
        except Exception as exc:  # noqa: BLE001 - tools must never crash the loop
            return ToolResult(call, f"ERROR in '{call.name}': {type(exc).__name__}: {exc}", ok=False, duration_ms=_ms(started))
        finally:
            executor.shutdown(wait=False, cancel_futures=True)


def build_default_registry(timeout: Optional[float] = None) -> ToolRegistry:
    """All built-in tools. Safe to call repeatedly (cheap)."""
    from .calculator import CALCULATOR_TOOL
    from .datetime_tool import DATETIME_TOOL
    from .files import LIST_FILES_TOOL, READ_FILE_TOOL, WRITE_FILE_TOOL
    from .memory import FORGET_MEMORY_TOOL, RECALL_MEMORY_TOOL, SAVE_MEMORY_TOOL
    from .weather import WEATHER_TOOL
    from .web_search import WEB_SEARCH_TOOL
    from .wikipedia_tool import WIKIPEDIA_TOOL

    tools = [
        CALCULATOR_TOOL,
        DATETIME_TOOL,
        WEATHER_TOOL,
        WIKIPEDIA_TOOL,
        WEB_SEARCH_TOOL,
        LIST_FILES_TOOL,
        READ_FILE_TOOL,
        WRITE_FILE_TOOL,
        SAVE_MEMORY_TOOL,
        RECALL_MEMORY_TOOL,
        FORGET_MEMORY_TOOL,
    ]
    return ToolRegistry(tools, timeout=timeout or config.TOOL_TIMEOUT_SECONDS)


__all__ = ["Tool", "ToolRegistry", "build_default_registry"]
