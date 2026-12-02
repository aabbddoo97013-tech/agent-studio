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
    #: optional per-tool timeout (media tools poll for minutes)
    timeout: float | None = None

    def to_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    def run(self, **kwargs: Any) -> str | dict[str, Any]:
        """Execute; returns a string for the LLM, or ``{"text": str, "files": [paths]}`` with UI attachments."""
        kwargs = {k: v for k, v in kwargs.items() if v is not None}
        out = self.func(**kwargs)
        if isinstance(out, (str, dict)):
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
        limit = timeout or (tool.timeout if tool else None) or self.timeout
        if tool is None:
            return ToolResult(
                call,
                f"ERROR: unknown tool '{call.name}'. Available tools: {', '.join(self._tools)}",
                ok=False,
            )
        executor = ThreadPoolExecutor(max_workers=1)
        try:
            future = executor.submit(tool.run, **(call.arguments or {}))
            raw = future.result(timeout=limit)
            if isinstance(raw, dict):
                output = str(raw.get("text") or json.dumps(raw, ensure_ascii=False))
                files = [str(p) for p in raw.get("files") or [] if p]
            else:
                output, files = str(raw), []
            return ToolResult(call, output=output, ok=not output.startswith("ERROR"), duration_ms=_ms(started), files=files)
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
    from .automations import N8N_TOOL, SUPABASE_INSERT_TOOL, SUPABASE_QUERY_TOOL
    from .calculator import CALCULATOR_TOOL
    from .datetime_tool import DATETIME_TOOL
    from .delegate import DELEGATE_TOOL
    from .files import LIST_FILES_TOOL, READ_FILE_TOOL, WRITE_FILE_TOOL
    from .memory import FORGET_MEMORY_TOOL, RECALL_MEMORY_TOOL, SAVE_MEMORY_TOOL
    from .osint import PHONE_LOOKUP_TOOL, USERNAME_SEARCH_TOOL
    from .media import COMFYUI_TOOL, GENERATE_IMAGE_TOOL, GENERATE_VIDEO_TOOL
    from .skills_tools import LIST_SKILLS_TOOL, LOAD_SKILL_TOOL
    from .web import FIRECRAWL_SCRAPE_TOOL, FIRECRAWL_SEARCH_TOOL, READ_URL_TOOL
    from .web_search import WEB_SEARCH_TOOL
    from .weather import WEATHER_TOOL
    from .wikipedia_tool import WIKIPEDIA_TOOL

    tools = [
        # core
        CALCULATOR_TOOL, DATETIME_TOOL,
        # web
        READ_URL_TOOL, FIRECRAWL_SCRAPE_TOOL, FIRECRAWL_SEARCH_TOOL, WEB_SEARCH_TOOL, WIKIPEDIA_TOOL, WEATHER_TOOL,
        # files & memory
        LIST_FILES_TOOL, READ_FILE_TOOL, WRITE_FILE_TOOL, SAVE_MEMORY_TOOL, RECALL_MEMORY_TOOL, FORGET_MEMORY_TOOL,
        # skills
        LIST_SKILLS_TOOL, LOAD_SKILL_TOOL,
        # media & external agents
        GENERATE_IMAGE_TOOL, GENERATE_VIDEO_TOOL, COMFYUI_TOOL, DELEGATE_TOOL,
        # footprint
        PHONE_LOOKUP_TOOL, USERNAME_SEARCH_TOOL,
        # automations & backend (n8n, Supabase)
        N8N_TOOL, SUPABASE_QUERY_TOOL, SUPABASE_INSERT_TOOL,
    ]
    return ToolRegistry(tools, timeout=timeout or config.TOOL_TIMEOUT_SECONDS)


__all__ = ["Tool", "ToolRegistry", "build_default_registry"]
