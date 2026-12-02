"""Real LLM backend built on LiteLLM (one interface for 100+ providers).

LiteLLM is the "LLM Application Development" entry of the LLM Engineer Toolkit:
"Library to call 100+ LLM APIs in OpenAI format".  Model names use LiteLLM
notation, e.g. ``groq/llama-3.3-70b-versatile``, ``gemini/gemini-2.5-flash``,
``openrouter/openai/gpt-4o-mini``, ``ollama/llama3.2`` or ``openai/<model>`` for any
OpenAI-compatible endpoint (with ``api_base``).
"""
from __future__ import annotations

import json
import uuid
from typing import Any, Optional

from ..schemas import LLMResponse, ToolCall
from .base import BaseProvider, Message, ProviderError

_ERROR_HINTS: list[tuple[str, str]] = [
    ("401", "مفتاح API غير صحيح أو منتهي الصلاحية (401) — تحقق من المفتاح."),
    ("invalid api key", "مفتاح API غير صحيح — تحقق من المفتاح."),
    ("authentication", "فشل المصادقة — تحقق من مفتاح API."),
    ("429", "تم تجاوز حد الطلبات أو الحصة (429) — انتظر قليلاً أو تحقق من خطتك."),
    ("model not found", "اسم النموذج غير متوفر لدى هذا المزوّد — عدّله من الإعدادات."),
    ("does not exist", "اسم النموذج غير موجود — عدّله من الإعدادات."),
    ("connection", "تعذّر الاتصال بالمزوّد — تحقق من عنوان الـ API (Base URL) والشبكة."),
    ("timeout", "انتهت مهلة الطلب (timeout)."),
    ("insufficient", "الرصيد غير كافٍ لدى هذا المزوّد."),
]


def friendly_error(exc: BaseException, limit: int = 400) -> str:
    text = str(exc) or exc.__class__.__name__
    low = text.lower()
    for needle, hint in _ERROR_HINTS:
        if needle in low:
            return f"{hint}\n\n<details><summary>التفاصيل</summary>\n\n{text[:limit]}\n</details>"
    return text[:limit]


class LiteLLMProvider(BaseProvider):
    name = "litellm"

    def __init__(
        self,
        model: str,
        api_key: Optional[str] = None,
        api_base: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 1024,
        timeout: float = 90.0,
    ) -> None:
        super().__init__(model, temperature, max_tokens)
        self._api_key = api_key or None
        self._api_base = api_base or None
        self._timeout = timeout
        self._litellm: Any = None

    # -- internals ---------------------------------------------------------
    def _llm(self) -> Any:
        if self._litellm is None:
            try:
                import litellm  # imported lazily so demo mode never pays for it
            except ImportError as exc:  # pragma: no cover - depends on env
                raise ProviderError("مكتبة litellm غير مثبّتة — شغّل: pip install litellm") from exc
            litellm.telemetry = False
            self._litellm = litellm
        return self._litellm

    def _kwargs(self) -> dict[str, Any]:
        kw: dict[str, Any] = {"model": self.model, "timeout": self._timeout}
        if self._api_key:
            kw["api_key"] = self._api_key
        if self._api_base:
            kw["api_base"] = self._api_base
        return kw

    @staticmethod
    def _content_to_text(content: Any) -> str:
        if content is None:
            return ""
        if isinstance(content, str):
            return content
        if isinstance(content, list):  # some providers return content parts
            return "".join(
                part.get("text", "") if isinstance(part, dict) else str(part) for part in content
            )
        return str(content)

    @staticmethod
    def _parse_arguments(raw: Any) -> tuple[dict[str, Any], str]:
        raw_text = raw if isinstance(raw, str) else json.dumps(raw or {}, ensure_ascii=False)
        try:
            parsed = json.loads(raw_text) if raw_text.strip() else {}
        except json.JSONDecodeError:
            return {}, raw_text
        if not isinstance(parsed, dict):
            return {"value": parsed}, raw_text
        return parsed, raw_text

    # -- public API --------------------------------------------------------
    def chat(self, messages: list[Message], tools: Optional[list[dict]] = None) -> LLMResponse:
        kw = self._kwargs()
        kw.update(
            messages=messages,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )
        if tools:
            kw["tools"] = tools
            kw["tool_choice"] = "auto"
        try:
            response = self._llm().completion(**kw)
        except Exception as exc:  # litellm raises many exception types
            raise ProviderError(friendly_error(exc)) from exc

        if not response.choices:
            raise ProviderError("استجابة فارغة من المزوّد (لا توجد اختيارات).")
        choice = response.choices[0]
        message = choice.message

        tool_calls: list[ToolCall] = []
        for tc in getattr(message, "tool_calls", None) or []:
            fn = getattr(tc, "function", None)
            if fn is None or not getattr(fn, "name", None):
                continue
            arguments, raw_text = self._parse_arguments(fn.arguments)
            tool_calls.append(
                ToolCall(
                    id=getattr(tc, "id", None) or f"call_{uuid.uuid4().hex[:10]}",
                    name=fn.name,
                    arguments=arguments,
                    raw_arguments=raw_text,
                )
            )

        usage: dict[str, int] = {}
        u = getattr(response, "usage", None)
        if u is not None:
            usage = {
                "prompt_tokens": int(getattr(u, "prompt_tokens", 0) or 0),
                "completion_tokens": int(getattr(u, "completion_tokens", 0) or 0),
            }

        return LLMResponse(
            content=self._content_to_text(getattr(message, "content", None)),
            tool_calls=tool_calls,
            finish_reason=str(getattr(choice, "finish_reason", "stop") or "stop"),
            model=str(getattr(response, "model", self.model) or self.model),
            usage=usage,
        )

    def ping(self) -> tuple[bool, str]:
        kw = self._kwargs()
        try:
            response = self._llm().completion(
                messages=[{"role": "user", "content": "Reply with the single word OK."}],
                max_tokens=5,
                temperature=0.0,
                **kw,
            )
            return True, f"✅ الاتصال ناجح · {getattr(response, 'model', self.model) or self.model}"
        except Exception as exc:
            return False, f"❌ {friendly_error(exc)}"
