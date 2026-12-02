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
from agent_studio.catalog import AGENTS_CATALOG, DELEGATES, MEDIA_CATALOG
from agent_studio.prompts import DEFAULT_SYSTEM_PROMPT, build_system_prompt
from agent_studio.pwa import default_provider_key, inject_pwa
from agent_studio.providers.base import BaseProvider
from agent_studio.providers.demo_provider import DemoProvider
from agent_studio.providers.litellm_provider import LiteLLMProvider
from agent_studio.schemas import AgentResult
from agent_studio.skills import get_library
from agent_studio.tools import build_default_registry
from agent_studio.tools.media import available_providers
from agent_studio.tools.osint import phone_lookup, username_search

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
inject_pwa()  # installable app («Add to Home screen» → full-screen) when served over HTTPS


def gate_with_password() -> None:
    """Optional password gate for public hosting (Streamlit Community Cloud): set APP_PASSWORD to enable.

    Protects API keys stored as app secrets from being used by strangers who find the public URL.
    """
    expected = config.get_key("APP_PASSWORD")
    if not expected or st.session_state.get("app_unlocked"):
        return
    st.markdown("## 🔒 Agent Studio")
    st.write("هذا التطبيق محمي بكلمة مرور. / This app is password protected.")
    pw = st.text_input("كلمة المرور / Password", type="password")
    if st.button("دخول / Unlock", type="primary"):
        if pw == expected:
            st.session_state["app_unlocked"] = True
            st.rerun()
        st.error("كلمة المرور غير صحيحة / Wrong password.")
    st.stop()


gate_with_password()

CSS = """
<style>
[data-testid="stChatMessageContent"] { direction: auto; }
[data-testid="stChatMessageContent"] p { text-align: start; }
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
header[data-testid="stHeader"] {background: linear-gradient(90deg, rgba(139,92,246,.25), transparent);}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

EXAMPLES = [
    ("🧮 احسب 18% من 2450 + 37", "احسب 18% من 2450 ثم أضف 37"),
    ("🕒 ما الوقت والتاريخ الآن؟", "ما هو الوقت والتاريخ الآن؟"),
    ("🌤️ طقس تيزي وزو", "ما هو الطقس في تيزي وزو اليوم؟"),
    ("📚 من هو عبد الحميد بن باديس؟", "من هو عبد الحميد بن باديس؟"),
    ("🧩 اعرض المهارات", "ما هي المهارات المتاحة؟"),
    ("📝 أنشئ ملفاً", "أنشئ ملفاً باسم ideas.md يحوي ثلاث أفكار لمشروع ذكاء اصطناعي"),
    ("🧠 تذكر معلومة", "تذكر أن لوني المفضل هو الأزرق"),
    ("🎨 ولّد صورة", "ولّد صورة لجبال جرجرة عند الغروب"),
    ("👻 افحص اسم مستخدم", "افحص اسم المستخدم asep"),
]

EXTRA_KEYS = [  # (env var, label, placeholder)
    ("GROQ_API_KEY", "Groq", "gsk_…"),
    ("GEMINI_API_KEY", "Google Gemini", "AI…"),
    ("OPENAI_API_KEY", "OpenAI", "sk-…"),
    ("OPENROUTER_API_KEY", "OpenRouter", "sk-or-…"),
    ("REPLICATE_API_TOKEN", "Replicate (صور/فيديو)", "r8_…"),
    ("FAL_KEY", "fal.ai (صور/فيديو)", "fal-key-…"),
    ("BFL_API_KEY", "BFL / FLUX.2", "…"),
    ("FIRECRAWL_API_KEY", "Firecrawl", "fc-…"),
    ("COMFYUI_URL", "ComfyUI URL", "http://127.0.0.1:8183"),
]
IMAGE_MODELS = ["auto"] + [m["id"] for m in MEDIA_CATALOG if m["kind"] == "image" and m["endpoints"]]
VIDEO_MODELS = ["auto"] + [m["id"] for m in MEDIA_CATALOG if m["kind"] == "video" and m["endpoints"]]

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


def show_media(p: Path, width: int | None = 420) -> None:
    """Render an image/video attachment; never let a broken file crash the app."""
    suffix = p.suffix.lower()
    try:
        if suffix in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
            st.image(str(p), caption=p.name, width=width)
        elif suffix in {".mp4", ".webm", ".mov"}:
            st.video(str(p))
        else:
            st.download_button(f"⬇️ {p.name}", data=p.read_bytes(), file_name=p.name, key=f"dl_{p.name}_{p.stat().st_size}")
    except Exception as exc:  # noqa: BLE001
        st.warning(f"تعذّرت معاينة {p.name} ({type(exc).__name__}) — يمكنك تنزيله.")
        st.download_button(f"⬇️ {p.name}", data=p.read_bytes(), file_name=p.name, key=f"dl_fallback_{p.name}_{p.stat().st_size}")


def render_attachments(paths: list[str]) -> None:
    shown = 0
    for raw in paths:
        p = Path(raw)
        if not p.is_file():
            continue
        shown += 1
        show_media(p)
    if shown:
        st.caption("📎 المحفوظات في تبويب «ملفات الوكيل»")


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
            render_attachments(getattr(trace, "attachments", []) or [])
            render_trace(trace)


def set_prompt(text: str) -> None:
    """Button callback: queue an example prompt to be sent on the next run."""
    st.session_state["pending_prompt"] = text


def reset_chat() -> None:
    st.session_state["messages"] = []


def clear_memory() -> None:
    if config.MEMORY_FILE.exists():
        config.MEMORY_FILE.unlink()
    st.toast("تم مسح الذاكرة")


# ---------------------------------------------------------------------------
# sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## ⚙️ الإعدادات")
    st.caption("Settings · أدخل مفتاح API لتفعيل نموذج لغوي حقيقي")

    provider_key = st.radio(
        "مزوّد النموذج / Provider",
        list(config.PROVIDER_PRESETS),
        index=list(config.PROVIDER_PRESETS).index(default_provider_key(config.PROVIDER_PRESETS)),
        format_func=lambda k: config.PROVIDER_PRESETS[k]["label"],
        label_visibility="collapsed",
        key="provider_key",
    )
    preset = config.PROVIDER_PRESETS[provider_key]
    is_demo = provider_key == "demo"

    env_value = os.getenv(preset["key_env"]) if preset.get("key_env") else None
    api_key = st.text_input(
        "🔑 مفتاح API",
        type="password",
        value=env_value or preset.get("default_key", "") or "",
        placeholder="sk-…  (يُحفظ في هذه الجلسة فقط)",
        disabled=not preset["requires_key"] and not preset.get("default_key"),
        help=(f"يُقرأ أيضاً من متغير البيئة {preset['key_env']}" if preset.get("key_env") else preset.get("hint")),
    )
    if preset.get("requires_key") and preset.get("key_url"):
        st.markdown(f"↳ [احصل على مفتاح API هنا]({preset['key_url']})")

    model = st.text_input(
        "🧠 النموذج / Model",
        value=preset["model"],
        disabled=is_demo,
        help="بصيغة LiteLLM، مثال: deepseek/deepseek-chat · deepseek/deepseek-reasoner · groq/llama-3.3-70b-versatile · gemini/gemini-2.5-flash · ollama/llama3.2",
    )
    api_base = preset.get("api_base", "")
    if preset.get("needs_api_base"):
        api_base = st.text_input("🌐 Base URL", value=api_base, help="عنوان الـ API المتوافق مع OpenAI")

    c1, c2 = st.columns(2)
    temperature = c1.slider("Temperature", 0.0, 1.5, 0.3, 0.1, disabled=is_demo, help="0 = دقيق، أعلى = أكثر إبداعاً")
    max_tokens = c2.slider("Max tokens", 256, 4096, 1024, 256, disabled=is_demo)
    max_steps = st.slider("🔁 أقصى عدد خطوات / Max steps", 1, 12, 6, help="عدد جولات «تفكير ← أداة» المسموح بها للمهمة")

    default_city = st.text_input("📍 المدينة الافتراضية", value=config.DEFAULT_CITY)
    default_timezone = st.text_input("🕐 المنطقة الزمنية الافتراضية", value=config.DEFAULT_TIMEZONE)

    if not is_demo:
        if st.button("🔌 اختبار الاتصال", help="يرسل طلباً صغيراً للتحقق من المفتاح والنموذج"):
            provider = make_provider(provider_key, model, api_key, api_base, temperature, max_tokens, default_city, default_timezone)
            with st.spinner("جارٍ الاختبار…"):
                ok, message = provider.ping()
            (st.success if ok else st.error)(message)

    st.divider()
    registry = build_default_registry()
    st.markdown("### 🛠️ الأدوات / Tools")
    all_tools = registry.names()
    enabled_tools = st.multiselect(
        f"الأدوات المفعّلة ({len(all_tools)})",
        all_tools,
        default=all_tools,
        format_func=lambda n: f"{n} — {registry.get(n).category}",
        help="اتركها كلها ممكّنة ليختار النموذج الأداة المناسبة بنفسه",
    )

    st.markdown("### 🧩 المهارات / Skills")
    library = get_library()
    skills_enabled = st.toggle(f"تفعيل المهارات ({len(library)} مهارة من {len(library.packs())} حزمة)", value=True,
                               help="تُعرض أسماء المهارات للنموذج ويحمّل التفاصيل عند الحاجة (progressive disclosure)")

    st.markdown("### 🎨 الوسائط / Media")
    found = available_providers()
    st.caption(("مزوّدو الوسائط المتاحون: " + ", ".join(found)) if found else
               "لا يوجد مزوّد وسائط — أضف REPLICATE_API_TOKEN أو FAL_KEY أو BFL_API_KEY أو COMFYUI_URL في «المفاتيح الإضافية»")
    config.SETTINGS["image_model"] = st.selectbox("نموذج الصور الافتراضي", IMAGE_MODELS, format_func=lambda m: m if m == "auto" else MEDIA_CATALOG[[x["id"] for x in MEDIA_CATALOG].index(m)]["name"])
    config.SETTINGS["video_model"] = st.selectbox("نموذج الفيديو الافتراضي", VIDEO_MODELS, format_func=lambda m: m if m == "auto" else MEDIA_CATALOG[[x["id"] for x in MEDIA_CATALOG].index(m)]["name"])
    config.SETTINGS["media_provider"] = st.selectbox("مزوّد الوسائط", ["auto", "replicate", "fal", "bfl", "comfyui", "fooocus"])

    with st.expander("🔑 مفاتيح إضافية (اختيارية)"):
        st.caption("تُحفظ في هذه الجلسة فقط · أو ضعها في .env")
        for env_name, label, placeholder in EXTRA_KEYS:
            existing = os.getenv(env_name)
            value = st.text_input(label, type="password", value="", placeholder=(placeholder if not existing else "•••• (من .env)"),
                                  key=f"key_{env_name}", help=env_name)
            if value:
                config.RUNTIME_KEYS[env_name] = value

    st.divider()
    system_prompt = st.text_area("🧬 تعليمات النظام / System prompt", value=DEFAULT_SYSTEM_PROMPT, height=200, key="system_prompt")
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
    f"وكيل ذكي ينفذ المهام عبر أدوات حقيقية ومهارات · v{__version__} · Streamlit + LiteLLM "
    "(من قائمة [LLM Engineer Toolkit](https://github.com/KalyanKS-NLP/llm-engineer-toolkit))"
)
m1, m2, m3, m4 = st.columns(4)
m1.metric("المزوّد", preset["label"].split("—")[0].strip())
m2.metric("النموذج", "demo-brain-v1" if is_demo else (model.split("/")[-1] if model else "—"))
m3.metric("الأدوات / المهارات", f"{len(enabled_tools)} / {len(library) if skills_enabled else 0}")
m4.metric("وسائط", ", ".join(found) or "—")

if is_demo:
    st.info(
        "🧪 **الوضع التجريبي:** الوكيل يستخدم «عقلاً قواعدياً» محلياً بدون نموذج لغوي — الأدوات حقيقية "
        "(حاسبة، ساعة، طقس، ويكيبيديا، قراءة روابط، ملفات، ذاكرة، توليد وسائط، مهارات) لكن فهم اللغة محدود بالصيغ الواضحة. "
        "اختر مزوّداً وأدخل مفتاح API من الشريط الجانبي لتفعيل الفهم الكامل (Groq وGemini مجانيان)."
    )
elif preset["requires_key"] and not (api_key or env_value):
    st.warning(f"⚠️ لم يُدخل مفتاح API بعد — أضفه من الشريط الجانبي أو عبر متغير البيئة `{preset['key_env']}` (ملف .env).")

tab_chat, tab_files, tab_memory, tab_hub, tab_ghost, tab_about = st.tabs(["💬 المحادثة", "📁 ملفات الوكيل", "🧠 الذاكرة", "🧩 الوكلاء والمهارات", "👻 البصمة الرقمية", "ℹ️ كيف يعمل"])

# ---------------------------------------------------------------------------
# chat tab
# ---------------------------------------------------------------------------
with tab_chat:
    if not ss.messages:
        st.markdown(
            "👋 **مرحباً!** أنا وكيل ينفذ المهام: يحسب، يقرأ الساعة والروابط، يجلب الطقس، يبحث في ويكيبيديا والويب، "
            "ينشئ ملفات، يتذكر معلوماتك، يولّد صوراً وفيديوهات (بمفتاح)، ويحمّل مهارات متخصصة (تصميم، SEO، أمن، فيديو…).\n\n"
            "جرّب أحد الأمثلة أو اكتب مهمتك:"
        )
        cols = st.columns(4)
        for i, (label, prompt_text) in enumerate(EXAMPLES):
            cols[i % 4].button(label, key=f"example_{i}", on_click=set_prompt, args=(prompt_text,))

    for msg in ss.messages:
        render_message(msg)

    prompt = st.chat_input(
        "اكتب مهمة للوكيل… مثال: احسب 18% من 2450 ثم احفظ النتيجة في الذاكرة · أو: استخدم مهارة seo-audit لموقعى",
        key="chat_input",
    )
    pending = ss.pop("pending_prompt", None)
    if pending or prompt:
        prompt = pending or prompt
        ss.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user", avatar="🧑‍💻"):
            st.markdown(prompt)

        provider = make_provider(provider_key, model, api_key, api_base, temperature, max_tokens, default_city, default_timezone)
        tools_for_run = list(enabled_tools)
        if not skills_enabled:
            tools_for_run = [t for t in tools_for_run if t not in ("list_skills", "load_skill")]
        agent = Agent(
            provider,
            registry,
            system_prompt=build_system_prompt(
                system_prompt, tools_for_run, default_timezone, default_city,
                skills_summary=library.summary_for_prompt() if skills_enabled and not is_demo else None,
            ),
            max_steps=max_steps,
            enabled_tools=tools_for_run,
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
            render_attachments(result.attachments)
            render_trace(result)
            if result.reached_limit:
                st.warning("زد «أقصى عدد خطوات» من الشريط الجانبي إن كانت المهمة تحتاج أدوات أكثر.")

        ss.messages.append({"role": "assistant", "content": result.answer, "trace": result})

# ---------------------------------------------------------------------------
# files tab
# ---------------------------------------------------------------------------
with tab_files:
    st.caption(f"المجلد: `{config.FILES_DIR}` — الملفات والوسائط التي ينشئها الوكيل")
    files = sorted((p for p in config.FILES_DIR.rglob("*") if p.is_file() and p.name != ".gitkeep"), key=lambda p: p.stat().st_mtime, reverse=True) if config.FILES_DIR.exists() else []
    if not files:
        st.info("لا توجد ملفات بعد. اطلب من الوكيل: «أنشئ ملف notes.md يحوي قائمة مشترياتي» أو «ولّد صورة لجبال جرجرة»")
    for p in files:
        rel = p.relative_to(config.FILES_DIR)
        c1, c2, c3 = st.columns([3, 2, 2])
        c1.write(f"📄 **{rel}**")
        c2.caption(f"{p.stat().st_size:,} bytes · {time.strftime('%Y-%m-%d %H:%M', time.localtime(p.stat().st_mtime))}")
        c3.download_button("⬇️ تنزيل", data=p.read_bytes(), file_name=p.name, key=f"dl_{rel}")
        if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".webm", ".mov"}:
            show_media(p, width=380)
        elif p.suffix.lower() in {".txt", ".md", ".csv", ".json", ".py", ".html", ".yml", ".yaml", ".log"}:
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
    st.button("🧹 مسح الذاكرة", on_click=clear_memory)

# ---------------------------------------------------------------------------
# hub tab: agents · skills · media models
# ---------------------------------------------------------------------------
with tab_hub:
    st.markdown("## 🧩 الوكلاء والمهارات المدمجة")
    st.caption("كل مستودع في القائمة موثّق هنا مع طريقة دمجه. المهارات تُحمّل للنموذج عند الحاجة عبر `load_skill`.")
    hub_skills, hub_media, hub_agents = st.tabs(["🧠 المهارات المثبتة", "🎨 نماذج الصور والفيديو", "🤖 الوكلاء والأدوات"])

    with hub_skills:
        skills = library.all()
        st.write(f"**{len(skills)} مهارة** من {len(library.packs())} حزمة — تُرسل أسماؤها للنموذج في تعليمات النظام، ويحمّل النموذج التفاصيل عند الحاجة.")
        pick = st.selectbox("عرض مهارة", [f"{s.pack} / {s.name} — {s.category}" for s in skills])
        s = skills[[f"{x.pack} / {x.name} — {x.category}" for x in skills].index(pick)]
        st.markdown(f"**{s.name}** · `{s.pack}` · {s.category} · [المصدر]({s.source_url or s.source_repo}) · الترخيص: {s.license or 'انظر المصدر'}")
        st.markdown(s.description or "_(لا يوجد وصف)_")
        st.code(s.read()[:6000] + ("\n…[truncated]" if len(s.read()) > 6000 else ""), language="markdown")
        refs = s.references()
        if refs:
            st.caption(f"ملفات مرجعية ({len(refs)}): " + ", ".join(refs[:25]) + (" …" if len(refs) > 25 else ""))

    with hub_media:
        st.write("نماذج توليد الصور والفيديو من القائمة. **لا تعمل داخل هذا التطبيق** (تحتاج GPU بذاكرة 16–80GB) — تُستدعى عبر Replicate / fal.ai / BFL بمفتاح، أو عبر ComfyUI على جهازك (`comfyui_run`).")
        st.dataframe(
            [{"النموذج": m["name"], "النوع": "صورة" if m["kind"] == "image" else "فيديو", "VRAM": m["vram"],
              "مستضيفون": ", ".join(f"{k}{'' if v[1] else '*'}" for k, v in m["endpoints"].items()) or "محلي/ComfyUI",
              "ترخيص": m["license"], "المستودع": m["repo"]} for m in MEDIA_CATALOG],
            width="stretch", hide_index=True,
        )
        st.caption("* = معرّف النقطة (slug) غير مؤكد من المستندات الرسمية — عدّله في `agent_studio/catalog.py` إن رفضه المزوّد.")
        st.write(f"**المزوّدون المتاحون الآن:** {', '.join(found) or 'لا شيء'} · المفاتيح في «المفاتيح الإضافية» أو `.env`.")

    with hub_agents:
        st.write("وكلاء، أطر ومكتبات من القائمة وكيف يُستخدم كل منها هنا.")
        st.dataframe(
            [{"الاسم": a["name"], "النوع": a["kind"], "الدمج في Agent Studio": a["integration"], "التثبيت": a.get("install", "—"),
              "ترخيص": a["license"], "المستودع": a["repo"]} for a in AGENTS_CATALOG],
            width="stretch", hide_index=True,
        )
        shell_on = config.shell_delegation_enabled()
        st.markdown(f"**تفويض المهام عبر CLI:** {'🟢 مفعّل' if shell_on else '🔴 معطّل'} — {'يمكن للوكيل تشغيل ' + ', '.join('`' + d['binary'] + '`' for d in DELEGATES.values()) if shell_on else 'فعّله بـ `AGENT_STUDIO_ENABLE_SHELL=1` على جهازك فقط'}")
        for name, d in DELEGATES.items():
            st.caption(f"`{name}` → `{d['binary']}` · {d['hint']} · التثبيت: {d['install']}")

# ---------------------------------------------------------------------------
# ghost tab: digital footprint (phone / username)
# ---------------------------------------------------------------------------
with tab_ghost:
    st.markdown("## 👻 Ghost — فحص البصمة الرقمية")
    st.caption("أدخل رقم هاتف أو اسم مستخدم وشاهد كم يعرفه الإنترنت عنه — من **المصادر العامة فقط**.")
    st.warning(
        "⚠️ **استخدام مسؤول:** افحص رقمك/اسم مستخدمك أنت، أو برضا صاحبه. الأداة تقرأ بيانات الرقم الوصفية وصفحات "
        "الحسابات العامة ونتائج البحث فقط — لا تستخدم وسطاء بيانات الأشخاص ولا واجهات غير رسمية، وتشير دائماً إلى "
        "«حسابات مرجّحة» تحتاج تحققاً يدوياً."
    )
    kind = st.radio("نوع الفحص", ["📱 رقم هاتف", "👻 اسم مستخدم"], horizontal=True, label_visibility="collapsed")
    col_a, col_b = st.columns([3, 1])
    if kind == "📱 رقم هاتف":
        phone_value = col_a.text_input("رقم الهاتف", placeholder="+213 555 12 34 56  (E.164) أو 0555123456", key="ghost_phone")
        region_value = col_b.text_input("رمز البلد إن لم يبدأ بـ +", value="DZ", key="ghost_region")
    else:
        user_value = col_a.text_input("اسم المستخدم (بدون @)", placeholder="مثال: asep", key="ghost_user")
        scope_label = col_b.selectbox("نطاق المواقع", ["سريع · المواقع الشائعة", "شامل · قاعدة Sherlock كاملة"], key="ghost_scope")
        web_search_on = st.checkbox("البحث في الويب أيضاً", value=True, key="ghost_web")
    if st.button("🔍 ابدأ الفحص", type="primary", key="ghost_run"):
        with st.status("👻 Ghost يعمل…", expanded=True) as gstatus:
            if kind == "📱 رقم هاتف":
                gstatus.update(label=f"تحليل الرقم {phone_value} + بحث عام")
                report = phone_lookup(phone_value.strip(), (region_value or None), web=True)
            else:
                gstatus.update(label=f"فحص الاسم {user_value} في {'كل' if scope_label.startswith('شامل') else 'المواقع الشائعة'}")
                report = username_search(user_value.strip(), scope="all" if scope_label.startswith("شامل") else "fast", web=web_search_on)
            gstatus.update(label="✅ اكتمل الفحص", state="complete")
        st.session_state["ghost_report"] = report
        st.session_state["ghost_kind"] = kind
    if "ghost_report" in st.session_state:
        st.markdown(st.session_state["ghost_report"])
        name = "phone" if st.session_state.get("ghost_kind", "").startswith("📱") else "username"
        st.download_button("⬇️ تنزيل التقرير (.md)", data=st.session_state["ghost_report"].encode("utf-8"), file_name=f"ghost-{name}-report.md", key="ghost_dl")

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
                        │                              └─ LiteLLMProvider : OpenAI · Groq · Gemini · OpenRouter · Ollama · magpie · مخصص
                        ▼
                   ToolRegistry ({len(all_tools)} أداة، مهلة زمنية لكل استدعاء)
                   core: calculator · current_datetime · files · memory
                   web : read_url · firecrawl_* · web_search · wikipedia_search · get_weather
                   media: generate_image · generate_video · comfyui_run   (Replicate · fal · BFL · ComfyUI · Fooocus)
                   skills: list_skills · load_skill   (47 مهارة من 15 حزمة — progressive disclosure)
                   agents: delegate → t3code · cline · agent-browser · ffmpeg  (على جهازك، بتفعيل صريح)
                   osint: phone_lookup · username_search  (بصمة رقمية من مصادر عامة — Sherlock rules + libphonenumber)
                   automations: n8n_webhook · supabase_query · supabase_insert  (n8n + Supabase — بعد ضبط العناوين)
```

**كيف تعمل الحلقة؟** يرسل الوكيل المحادثة + تعريفات الأدوات إلى النموذج ← إما يجيب مباشرة أو يطلب استدعاء أداة ←
ينفّذ الوكيل الأداة ويعيد نتيجتها للنموذج ← يتكرر حتى الوصول لإجابة نهائية أو بلوغ الحد الأقصى للخطوات.
كل خطوة تظهر لك في لوحة «خطوات الوكيل» أسفل كل إجابة.

### 🔑 تفعيل نموذج لغوي حقيقي
1. اختر المزوّد من الشريط الجانبي (Groq سريع ومجاني، Gemini مجاني، OpenAI، OpenRouter، magpie محلياً، أو Ollama).
2. الصق مفتاح API — أو ضعه في ملف `.env` (انظر `.env.example`).
3. اضغط «اختبار الاتصال» ثم ابدأ المحادثة. لا حاجة لأي تعديل في الكود.

### 🧰 من قائمة LLM Engineer Toolkit
| الفئة | المكتبة | الاستخدام هنا |
|---|---|---|
| LLM Application Development | **LiteLLM** | طبقة النماذج الموحدة (100+ مزوّد) |
| UI | **Streamlit** | واجهة المحادثة ولوحات الملفات والذاكرة والمهارات |

### ➕ إضافة أداة أو مهارة جديدة
- **أداة:** عرّف `Tool(name, description, parameters, func)` في `agent_studio/tools/` وأضفها إلى `build_default_registry()`.
- **مهارة:** ضع مجلداً فيه `SKILL.md` تحت `skills/<pack>/<name>/` ثم حدّث `scripts/fetch_skills.py` (أو أعد تشغيله) — ستظهر تلقائياً.

### 📄 الترخيص
Apache-2.0 — مثل المستودع الأصلي. المهارات المضمّنة تحتفظ بتراخيصها الأصلية (انظر `SOURCE.md` في كل مهارة).
"""
    )
