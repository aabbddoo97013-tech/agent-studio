"""The agent: a ReAct-style tool-calling loop over any BaseProvider."""
from __future__ import annotations

import json
import time
from typing import Callable, Optional

from .providers.base import BaseProvider, Message
from .schemas import AgentResult, LLMResponse, StepTrace, ToolResult
from .tools import ToolRegistry

StepCallback = Callable[[int, StepTrace], None]


def _ms(since: float) -> float:
    return (time.perf_counter() - since) * 1000.0


class Agent:
    def __init__(
        self,
        provider: BaseProvider,
        registry: ToolRegistry,
        system_prompt: str,
        max_steps: int = 6,
        enabled_tools: Optional[list[str]] = None,
        tool_timeout: Optional[float] = None,
    ) -> None:
        self.provider = provider
        self.registry = registry
        self.system_prompt = system_prompt
        self.max_steps = max(1, int(max_steps))
        self.enabled_tools = enabled_tools
        self.tool_timeout = tool_timeout

    # -- public ------------------------------------------------------------
    def run(
        self,
        user_message: str,
        history: Optional[list[Message]] = None,
        on_step: Optional[StepCallback] = None,
    ) -> AgentResult:
        started = time.perf_counter()
        messages: list[Message] = [{"role": "system", "content": self.system_prompt}]
        messages.extend(history or [])
        messages.append({"role": "user", "content": user_message})
        schemas = self.registry.schemas(self.enabled_tools)

        steps: list[StepTrace] = []
        attachments: list[str] = []
        last_thought = ""
        for step_no in range(1, self.max_steps + 1):
            t0 = time.perf_counter()
            try:
                response = self.provider.chat(messages, schemas or None)
            except Exception as exc:  # provider errors become a readable answer
                trace = StepTrace(step=step_no, error=str(exc), llm_duration_ms=_ms(t0))
                steps.append(trace)
                if on_step:
                    on_step(step_no, trace)
                return AgentResult(
                    answer=f"⚠️ {exc}",
                    steps=steps,
                    model=self.provider.model,
                    provider=self.provider.name,
                    total_duration_ms=_ms(started),
                    error=str(exc),
                )

            trace = StepTrace(
                step=step_no,
                thought=response.thought,
                llm_duration_ms=_ms(t0),
                prompt_tokens=int(response.usage.get("prompt_tokens", 0) or 0),
                completion_tokens=int(response.usage.get("completion_tokens", 0) or 0),
            )
            last_thought = response.thought or last_thought

            if not response.has_tool_calls:
                steps.append(trace)
                if on_step:
                    on_step(step_no, trace)
                answer = response.thought or "⚠️ استجابة فارغة من النموذج. / Empty model response."
                return AgentResult(
                    answer=answer,
                    steps=steps,
                    model=response.model or self.provider.model,
                    provider=self.provider.name,
                    total_duration_ms=_ms(started),
                    attachments=attachments,
                )

            messages.append(self._assistant_message(response))
            for call in response.tool_calls:
                result: ToolResult = self.registry.execute(call, timeout=self.tool_timeout)
                trace.results.append(result)
                attachments.extend(result.files)
                tool_message: Message = {"role": "tool", "tool_call_id": call.id, "content": result.output}
                if self.provider.include_tool_name:
                    tool_message["name"] = call.name
                messages.append(tool_message)
            steps.append(trace)
            if on_step:
                on_step(step_no, trace)

        summary = "\n".join(
            f"- `{r.name}` → {r.output[:160]}" for s in steps for r in s.results
        )
        answer = (
            f"⚠️ وصلت إلى الحد الأقصى ({self.max_steps}) من الخطوات دون إجابة نهائية.\n\n"
            + (f"{last_thought}\n\n" if last_thought else "")
            + ("**آخر نتائج الأدوات:**\n" + summary if summary else "")
        )
        return AgentResult(
            answer=answer,
            steps=steps,
            model=self.provider.model,
            provider=self.provider.name,
            total_duration_ms=_ms(started),
            reached_limit=True,
            attachments=attachments,
        )

    # -- internals -----------------------------------------------------------
    @staticmethod
    def _assistant_message(response: LLMResponse) -> Message:
        return {
            "role": "assistant",
            "content": response.content or "",
            "tool_calls": [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {
                        "name": call.name,
                        "arguments": call.raw_arguments or json.dumps(call.arguments, ensure_ascii=False),
                    },
                }
                for call in response.tool_calls
            ],
        }
