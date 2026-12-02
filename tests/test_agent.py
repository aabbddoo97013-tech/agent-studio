from agent_studio.agent import Agent
from agent_studio.providers.base import BaseProvider
from agent_studio.providers.demo_provider import DemoProvider
from agent_studio.schemas import LLMResponse, ToolCall
from agent_studio.tools import build_default_registry


class AlwaysToolProvider(BaseProvider):
    """A broken model that never stops calling tools."""

    name = "loop"

    def chat(self, messages, tools=None):
        return LLMResponse(
            content="again",
            tool_calls=[ToolCall(id=f"c{len(messages)}", name="calculator", arguments={"expression": "1+1"})],
            finish_reason="tool_calls",
        )


class ErrorProvider(BaseProvider):
    name = "boom"

    def chat(self, messages, tools=None):
        raise RuntimeError("provider down")


def test_agent_solves_math_with_demo_brain(workspace):
    agent = Agent(DemoProvider(), build_default_registry(), system_prompt="sys", max_steps=4)
    seen = []
    result = agent.run("كم يساوي 12 * 8 ؟", on_step=lambda i, t: seen.append(i))
    assert "96" in result.answer
    assert result.tool_calls_count == 1
    assert result.tools_used == ["calculator"]
    assert not result.reached_limit and result.error is None
    assert seen == [1, 2]
    assert result.steps[0].results[0].ok


def test_agent_history_is_passed_to_provider():
    captured = {}

    class Spy(DemoProvider):
        def chat(self, messages, tools=None):
            captured.setdefault("messages", []).append(messages)
            return super().chat(messages, tools)

    agent = Agent(Spy(), build_default_registry(), system_prompt="SYS", max_steps=3)
    agent.run("ما هو الوقت؟", history=[{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}])
    first = captured["messages"][0]
    assert first[0] == {"role": "system", "content": "SYS"}
    assert first[1]["content"] == "hi" and first[2]["content"] == "hello" and first[3]["role"] == "user"


def test_agent_limits_runaway_loop(workspace):
    agent = Agent(AlwaysToolProvider("loop"), build_default_registry(), system_prompt="sys", max_steps=3)
    result = agent.run("keep going")
    assert result.reached_limit
    assert len(result.steps) == 3 and result.tool_calls_count == 3
    assert "الحد الأقصى" in result.answer


def test_agent_turns_provider_error_into_answer():
    agent = Agent(ErrorProvider("x"), build_default_registry(), system_prompt="sys", max_steps=3)
    result = agent.run("hello")
    assert result.error == "provider down" and "provider down" in result.answer
    assert len(result.steps) == 1 and result.steps[0].error == "provider down"
