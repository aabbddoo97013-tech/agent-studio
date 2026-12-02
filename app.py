"""Agent Studio — Streamlit web UI.

Run:  streamlit run app.py
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

import streamlit as st

from agent_studio import __version__, config
from agent_studio.agent import Agent
from agent_studio.prompts import DEFAULT_SYSTEM_PROMPT, build_system_prompt
from agent_studio.providers.base import BaseProvider
from agent_studio.providers.demo_provider import DemoProvider
from agent_studio.providers.litellm_provider import LiteLLMProvider
from agent_studio.schemas import AgentResult
from agent_studio.tools import build_default_registry

st.set_page_config(
    page_title="Agent Studio · وكيل الذكاء الاصطناعي",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

try:  # optional .env support
    from dotenv import load_dotenv

    load_dotenv(config.PROJECT_ROOT / ".env")
except ImportError:
    pass

config.ensure_dirs()

CSS = """
<style>
[data-testid="stChatMessageContent"] { direction: auto; }
[data-testid="stChatMessageContent"] p { text-align: start; }
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
header[data-testid="stHeader"] {background: linear-gradient(90deg, rgba(139,92,246,.25), transparent);}
.badge {display:inline-block;padding:2px 10px;border-radius:999px;font-size:.8rem;margin-right:6px;
        border:1px solid rgba(139,92,246,.5);background:rgba(139,92,246,.12);}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

EXAMPLES = [
    ("🧮 احسب 18% من 2450 + 37", "احسب 18% من 2450 ثم أضف 37"),
    ("🕒 ما الوقت والتاريخ الآن؟", "ما هو الوقت والتاريخ الآن؟"),
    ("🌤️ طقس تيزي وزو", "ما هو الطقس في تيزي وزو اليوم؟"),
    ("📚 من هو عبد الحميد بن باديس؟", "من هو عبد الحميد بن باديس؟"),
    ("📝 أنشئ ملفاً", "أنشئ ملفاً باسم ideas.md يحوي ثلاث أفكار لمشروع ذكاء اصطناعي"),
    ("🧠 تذكر معلومة", "تذكر أن لوني المفضل هو الأزرق"),
]

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def make_provider(key: str, model: str, api_key: str, api_base: str, temperature: float, max_tokens: int,
                  default_city: str, default_timezone: str) -> BaseProvider:
    if key == "demo":
        return DemoProvider(default_city=default_city or None, default_timezone=default_timezone or None)
    return LiteLLMProvider(
        model=model.strip(),
        api_key=api_key.strip() or None,
        api_base=api_base.strip() or None,
        temperature=temperature,
        max_tokens=max_tokens,
    )


def render_trace(result: AgentResult) -> None:
    if not result.steps:
        return
    with st.expander(
        f"🛠️ خطوات الوكيل · {len(result.steps)} خطوة · {result.tool_calls_count} استدعاء أداة · {result.total_duration_ms / 1000:.1f} ث",
        expanded=False,
    ):
        for s in result.steps:
            head = f"**الخطوة {s.step}** · ⏱ {s.llm_duration_ms:.0f} ms"
            if s.prompt_tokens or s.completion_tokens:
                head += f" · 🔤 {s.prompt_tokens}+{s.completion_tokens} tokens"
            st.markdown(head)
            if s.thought:
                st.markdown(f"🧠 {s.thought}")
            for r in s.results:
                status = "✅" if r.ok else "❌"
                st.markdown(f"{status} 🔧 `{r.name}` · ⏱ {r.duration_ms:.0f} ms")
                st.code(json.dumps(r.arguments, ensure_ascii=False, indent=2), language="json")
                out = r.output
                st.caption(out[:700] + (" …" if len(out) > 700 else ""))
            if s.error:
                st.error(s.error)
            elif not s.results:
                st.caption("✍️ الإجابة النهائية")


def render_message(msg: dict[str, Any]) -> None:
    avatar = "🧑‍💻" if msg["role"] == "user" else "🤖"
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])
        trace = msg.get("trace")
        if trace is not None:
            render_trace(trace)


def set_prompt(text: str) -> None:
    """Button callback: queue an example prompt to be sent on the next run."""
    st.session_state["pending_prompt"] = text


def reset_chat() -> None:
    st.session_state["messages"] = []


# ---------------------------------------------------------------------------
# sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## ⚙️ الإعدادات")
    st.caption("Settings · أدخل مفتاح API لتفعيل نموذج لغوي حقيقي")

    provider_key = st.radio(
        "مزوّد النموذج / Provider",
        list(config.PROVIDER_PRESETS),
        format_func=lambda k: config.PROVIDER_PRESETS[k]["label"],
        label_visibility="collapsed",
    )
    preset = config.PROVIDER_PRESETS[provider_key]
    is_demo = provider_key == "demo"

    env_value = os.getenv(preset["key_env"]) if preset.get("key_env") else None
    api_key = st.text_input(
        "🔑 مفتاح API",
        type="password",
        value=env_value or "",
        placeholder="sk-…  (يُحفظ في هذه الجلسة فقط)",
        disabled=not preset["requires_key"],
        help="يُقرأ أيضاً من متغير البيئة " + preset["key_env"] if preset.get("key_env") else None,
    )
    if preset.get("requires_key") and preset.get("key_url"):
        st.markdown(f"↳ [احصل على مفتاح مجاني]({preset['key_url']})")

    model = st.text_input(
        "🧠 النموذج / Model",
        value=preset["model"],
        disabled=is_demo,
        help="بصيغة LiteLLM، مثال: groq/llama-3.3-70b-versatile · gemini/gemini-2.5-flash · ollama/llama3.2",
    )
    api_base = preset.get("api_base", "")
    if preset.get("needs_api_base"):
        api_base = st.text_input("🌐 Base URL", value=api_base, help="عنوان الـ API المتوافق مع OpenAI")

    c1, c2 = st.columns(2)
    temperature = c1.slider("Temperature", 0.0, 1.5, 0.3, 0.1, disabled=is_demo, help="0 = دقيق، أعلى = أكثر إبداعاً")
    max_tokens = c2.slider("Max tokens", 256, 4096, 1024, 256, disabled=is_demo)
    max_steps = st.slider("🔁 أقصى عدد خطوات / Max steps", 1, 10, 6, help="عدد جولات «تفكير ← أداة» المسموح بها للمهمة")

    default_city = st.text_input("📍 المدينة الافتراضية", value=config.DEFAULT_CITY)
    default_timezone = st.text_input("🕐 المنطقة الزمنية الافتراضية", value=config.DEFAULT_TIMEZONE)

    if not is_demo:
        if st.button("🔌 اختبار الاتصال", help="يرسل طلباً صغيراً للتحقق من المفتاح والنموذج"):
            provider = make_provider(provider_key, model, api_key, api_base, temperature, max_tokens, default_city, default_timezone)
            with st.spinner("جارٍ الاختبار…"):
                ok, message = provider.ping()
            (st.success if ok else st.error)(message)

    st.divider()
    st.markdown("### 🛠️ الأدوات / Tools")
    registry = build_default_registry()
    enabled_tools: list[str] = []
    for tool in registry.tools:
        if st.checkbox(tool.name, value=True, key=f"tool_{tool.name}", help=tool.short_description):
            enabled_tools.append(tool.name)

    st.divider()
    system_prompt = st.text_area("🧬 تعليمات النظام / System prompt", value=DEFAULT_SYSTEM_PROMPT, height=230)

    st.divider()
    st.button("🗑️ مسح المحادثة", on_click=reset_chat, help="يحذف سجل المحادثة فقط (الملفات والذاكرة تبقى)")

# ---------------------------------------------------------------------------
# session state
# ---------------------------------------------------------------------------
ss = st.session_state
if "messages" not in ss:
    ss.messages = []  # list[dict]: role, content, trace (assistant only)

# ---------------------------------------------------------------------------
# header
# ---------------------------------------------------------------------------
st.markdown("# 🤖 Agent Studio")
st.caption(
    f"وكيل ذكي ينفذ المهام عبر أدوات حقيقية · v{__version__} · مبني بـ Streamlit + LiteLLM "
    "(من قائمة [LLM Engineer Toolkit](https://github.com/KalyanKS-NLP/llm-engineer-toolkit))"
)
m1, m2, m3, m4 = st.columns(4)
m1.metric("المزوّد", preset["label"].split("—")[0].strip())
m2.metric("النموذج", "demo-brain-v1" if is_demo else (model.split("/")[-1] if model else "—"))
m3.metric("الأدوات المفعّلة", f"{len(enabled_tools)}/{len(registry.tools)}")
m4.metric("الرسائل", len(ss.messages))

if is_demo:
    st.info(
        "🧪 **الوضع التجريبي:** الوكيل يستخدم «عقلاً قواعدياً» محلياً بدون نموذج لغوي — الأدوات حقيقية "
        "(حاسبة، ساعة، طقس، ويكيبيديا، ملفات، ذاكرة) لكن فهم اللغة محدود بالصيغ الواضحة. "
        "اختر مزوّداً وأدخل مفتاح API من الشريط الجانبي لتفعيل الفهم الكامل (Groq وGemini مجانيان)."
    )
elif preset["requires_key"] and not (api_key or env_value):
    st.warning(f"⚠️ لم يُدخل مفتاح API بعد — أضفه من الشريط الجانبي أو عبر متغير البيئة `{preset['key_env']}` (ملف .env).")

tab_chat, tab_files, tab_memory, tab_about = st.tabs(["💬 المحادثة", "📁 ملفات الوكيل", "🧠 الذاكرة", "ℹ️ كيف يعمل"])

# ---------------------------------------------------------------------------
# chat tab
# ---------------------------------------------------------------------------
with tab_chat:
    if not ss.messages:
        st.markdown(
            "👋 **مرحباً!** أنا وكيل ينفذ المهام: يحسب، يقرأ الساعة، يجلب الطقس، يبحث في ويكيبيديا والويب، "
            "ينشئ ملفات، ويتذكر معلوماتك بين الجلسات.\n\nجرّب أحد الأمثلة أو اكتب مهمتك:"
        )
        cols = st.columns(3)
        for i, (label, prompt_text) in enumerate(EXAMPLES):
            cols[i % 3].button(label, key=f"example_{i}", on_click=set_prompt, args=(prompt_text,))

    for msg in ss.messages:
        render_message(msg)

    prompt = st.chat_input(
        "اكتب مهمة للوكيل… مثال: احسب 18% من 2450 ثم احفظ النتيجة في الذاكرة",
        key="chat_input",
    )
    pending = ss.pop("pending_prompt", None)
    if pending or prompt:
        prompt = pending or prompt
        ss.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user", avatar="🧑‍💻"):
            st.markdown(prompt)

        provider = make_provider(provider_key, model, api_key, api_base, temperature, max_tokens, default_city, default_timezone)
        agent = Agent(
            provider,
            registry,
            system_prompt=build_system_prompt(system_prompt, enabled_tools, default_timezone, default_city),
            max_steps=max_steps,
            enabled_tools=enabled_tools,
        )
        history = [
            {"role": m["role"], "content": m["content"]}
            for m in ss.messages[:-1]
            if m["role"] in ("user", "assistant")
        ][-8:]

        with st.chat_message("assistant", avatar="🤖"):
            with st.status("🤔 يفكّر…", expanded=True) as status:

                def on_step(step_no: int, trace) -> None:
                    names = "، ".join(trace.tool_names)
                    if trace.error:
                        status.update(label=f"❌ الخطوة {step_no}: خطأ من المزوّد", state="error")
                    elif names:
                        status.update(label=f"🔧 الخطوة {step_no}: ينفّذ {names}")
                        for r in trace.results:
                            status.write(f"{r.name}({json.dumps(r.arguments, ensure_ascii=False)}) → {r.output[:120]}")
                    else:
                        status.update(label=f"✍️ الخطوة {step_no}: يصيغ الإجابة النهائية")

                result = agent.run(prompt, history, on_step=on_step)
                if result.error:
                    status.update(label="⚠️ حدث خطأ", state="error")
                elif result.reached_limit:
                    status.update(label=f"⚠️ انتهت الخطوات ({max_steps}) دون إجابة نهائية", state="complete")
                else:
                    status.update(
                        label=f"✅ تم في {result.total_duration_ms / 1000:.1f} ث · {result.tool_calls_count} استدعاء أداة",
                        state="complete",
                    )

            st.markdown(result.answer)
            render_trace(result)
            if result.reached_limit:
                st.warning("زد «أقصى عدد خطوات» من الشريط الجانبي إن كانت المهمة تحتاج أدوات أكثر.")

        ss.messages.append({"role": "assistant", "content": result.answer, "trace": result})

# ---------------------------------------------------------------------------
# files tab
# ---------------------------------------------------------------------------
with tab_files:
    st.caption(f"المجلد: `{config.FILES_DIR}` — الملفات التي ينشئها الوكيل بالأداة `write_file`")
    files = sorted((p for p in config.FILES_DIR.iterdir() if p.is_file()), key=lambda p: p.stat().st_mtime, reverse=True) if config.FILES_DIR.exists() else []
    if not files:
        st.info("لا توجد ملفات بعد. اطلب من الوكيل: «أنشئ ملف notes.md يحوي قائمة مشترياتي»")
    for p in files:
        c1, c2, c3 = st.columns([3, 2, 2])
        c1.write(f"📄 **{p.name}**")
        c2.caption(f"{p.stat().st_size:,} bytes · {time.strftime('%Y-%m-%d %H:%M', time.localtime(p.stat().st_mtime))}")
        c3.download_button("⬇️ تنزيل", data=p.read_bytes(), file_name=p.name, key=f"dl_{p.name}")
        if p.suffix.lower() in {".txt", ".md", ".csv", ".json", ".py", ".html", ".yml", ".yaml", ".log"}:
            with st.expander("معاينة"):
                st.code(p.read_text(encoding="utf-8", errors="replace")[:4000], language=None)

# ---------------------------------------------------------------------------
# memory tab
# ---------------------------------------------------------------------------
with tab_memory:
    st.caption(f"الملف: `{config.MEMORY_FILE}` — يبقى بين الجلسات")
    try:
        memory = json.loads(config.MEMORY_FILE.read_text(encoding="utf-8")) if config.MEMORY_FILE.exists() else {}
    except (json.JSONDecodeError, OSError):
        memory = {}
    if not memory:
        st.info("الذاكرة فارغة. قل للوكيل: «تذكر أن …»")
    else:
        rows = [{"المفتاح": k, "القيمة": v.get("value", ""), "تاريخ الحفظ": str(v.get("saved_at", ""))[:16]} for k, v in memory.items()]
        st.dataframe(rows, width="stretch", hide_index=True)

    def clear_memory() -> None:
        if config.MEMORY_FILE.exists():
            config.MEMORY_FILE.unlink()
        st.toast("تم مسح الذاكرة")

    st.button("🧹 مسح الذاكرة", on_click=clear_memory)

# ---------------------------------------------------------------------------
# about tab
# ---------------------------------------------------------------------------
with tab_about:
    st.markdown(
        f"""
### 🏗️ البنية المعمارية

```
واجهة Streamlit  ──▶  Agent (حلقة tool-calling)  ──▶  Provider
                        │                              ├─ DemoProvider   : عقل قواعدي محلي (بدون مفتاح)
                        │                              └─ LiteLLMProvider : OpenAI · Groq · Gemini · OpenRouter · Ollama · أي API متوافق
                        ▼
                   ToolRegistry (11 أداة، مهلة زمنية لكل استدعاء)
                   calculator · current_datetime · get_weather · wikipedia_search · web_search
                   list_files · read_file · write_file · save_memory · recall_memory · forget_memory
```

**كيف تعمل الحلقة؟** يرسل الوكيل المحادثة + تعريفات الأدوات إلى النموذج ← إما يجيب مباشرة أو يطلب استدعاء أداة ←
ينفّذ الوكيل الأداة ويعيد نتيجتها للنموذج ← يتكرر حتى الوصول لإجابة نهائية أو بلوغ الحد الأقصى للخطوات.
كل خطوة تظهر لك في لوحة «خطوات الوكيل» أسفل كل إجابة.

### 🔑 تفعيل نموذج لغوي حقيقي
1. اختر المزوّد من الشريط الجانبي (Groq سريع ومجاني، Gemini مجاني، OpenAI، OpenRouter، أو Ollama محلي).
2. الصق مفتاح API — أو ضعه في ملف `.env` (انظر `.env.example`) كمتغير `GROQ_API_KEY` مثلاً.
3. اضغط «اختبار الاتصال» ثم ابدأ المحادثة. لا حاجة لأي تعديل في الكود.

### 🧰 من قائمة LLM Engineer Toolkit
| الفئة | المكتبة | الاستخدام هنا |
|---|---|---|
| LLM Application Development | **LiteLLM** | طبقة النماذج الموحدة (100+ مزوّد) |
| UI | **Streamlit** | واجهة المحادثة ولوحات الملفات والذاكرة |
| LLM Agents (خارطة الطريق) | LangGraph · CrewAI · smolagents | ترقية الحلقة الحالية إلى وكلاء متعددين |
| Memory (خارطة الطريق) | mem0 · Supabase | ذاكرة سحابية بدل `memory.json` |

### ➕ إضافة أداة جديدة
```python
# agent_studio/tools/my_tool.py
from . import Tool

def hello(name: str) -> str:
    return f"Hello {{name}}!"

HELLO_TOOL = Tool(
    name="hello",
    description="Greets someone by name.",
    parameters={{"type": "object", "properties": {{"name": {{"type": "string"}}}}, "required": ["name"]}},
    func=hello,
)
```
ثم أضفها إلى `build_default_registry()` — ستظهر تلقائياً في الشريط الجانبي وتُرسل للنموذج.

### 📄 الترخيص
Apache-2.0 — مثل المستودع الأصلي.
"""
    )
