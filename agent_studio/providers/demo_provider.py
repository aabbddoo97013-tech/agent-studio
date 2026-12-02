"""Offline, rule-based "brain" used when no API key is configured.

It is **not** a language model.  It recognises a handful of clear intents
(Arabic + English), delegates to the *real* tools (calculator, clock, weather,
Wikipedia, files, memory) and formats the results, so the whole pipeline —
tools, agent loop, UI — runs end-to-end with zero setup.  As soon as an API key
is configured the LiteLLM provider replaces it with a genuine LLM.
"""
from __future__ import annotations

import re
import uuid
from typing import Any, Optional

from ..schemas import LLMResponse, ToolCall
from ..tools.calculator import extract_expression
from .base import BaseProvider, Message

# ----------------------------------------------------------------------------
# text helpers
# ----------------------------------------------------------------------------
_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def has_arabic(text: str) -> bool:
    return re.search(r"[\u0600-\u06FF]", text) is not None


def normalize(text: str) -> str:
    """Lower-case + fold Arabic variants so keyword matching is forgiving."""
    t = text.lower()
    t = _DIACRITICS.sub("", t)
    t = re.sub("[إأآٱ]", "ا", t).replace("ى", "ي").replace("ة", "ه")
    t = t.translate(_DIGITS).replace("٫", ".").replace("٬", ",")
    return t


def _has(text: str, *needles: str) -> bool:
    return any(n in text for n in needles)


def _strip_edges(s: str) -> str:
    return s.strip(" \t\r\n.,،؛;:!?؟؟\"'()[]«»-—_،")


def _today() -> str:
    from datetime import datetime

    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _strip_trigger(text: str, triggers: tuple[str, ...]) -> str:
    """Remove the generation trigger from a prompt: 'generate an image of a cat' -> 'a cat'."""
    low = text.lower()
    best = max((trig for trig in triggers if trig in low), key=len, default=None)
    if not best:
        return _strip_edges(text)
    idx = low.index(best) + len(best)
    rest = text[idx:]
    rest = re.sub(r"^\s*(?:لي|لي عن|عن|ل|ب|of|for|me|showing|depicting|with)\b\s*", "", rest, count=1, flags=re.IGNORECASE)
    rest = re.sub(r"^\s*ل(?=[\u0621-\u064A])", "", rest, count=1)  # attached Arabic lam: "لموج البحر" -> "موج البحر"
    return _strip_edges(rest) or _strip_edges(text)


# ----------------------------------------------------------------------------
# intent extraction
# ----------------------------------------------------------------------------
_HELP = (
    "ماذا تستطيع", "ما هي قدراتك", "ماذا يمكنك", "ماذا تفعل", "ما وظيفتك", "ما هي ادواتك",
    "ما الادوات", "ساعدني", "مساعده", "help", "what can you do", "your capabilities",
    "what are you able", "which tools", "what tools",
)
_GREET_AR = ("مرحبا", "السلام عليكم", "اهلا", "صباح الخير", "مساء الخير", "هاي", "كيف حالك")
_GREET_EN = re.compile(r"^\s*(hi|hello|hey|yo|howdy|good (morning|evening|afternoon))\b[^a-z]{0,10}$")
_RECALL = (
    "ماذا تتذكر", "ماذا تتذكرون", "ما الذي تتذكره", "ما الذي تحفظه", "ماذا تحفظ", "اذكر الذاكره",
    "اعرض الذاكره", "محتوى الذاكره", "الذاكره", "what do you remember", "what do you know about me",
    "recall", "your memory", "your memories", "show memory", "list memories",
)
_SAVE = re.compile(
    r"(?:تذكّر|تذكر|احفظ في الذاكره|احفظ ب ان|احفظ اني|احفظ انّي|احفظ|دوّن|دون|remember that|remember|"
    r"make a note|note that|keep in mind|don't forget|do not forget|memorize|memorise)\s*"
    r"(?:أن|أَنّي|اني|ان|أنّي|that|:)?\s*(.+)",
    re.IGNORECASE | re.DOTALL,
)
_FORGET = re.compile(r"(?:انس|أنس|احذف من الذاكره|احذف الذاكره|forget|delete memory)\s*(?:أن|ان|that)?\s*(.+)", re.IGNORECASE)
_WRITE = (
    "انشئ ملف", "أنشئ ملف", "اكتب ملف", "اكتب لي ملف", "احفظ هذا في ملف", "احفظها في ملف", "احفظه في ملف",
    "حفظ في ملف", "ملف جديد", "create a file", "create file", "write a file", "write file",
    "make a file", "save to a file", "save to file", "save it as a file", "save this to a file",
    "new file",
)
_READ = ("اقرا الملف", "إقرا الملف", "اقرأ الملف", "افتح الملف", "اعرض الملف", "اعرض محتوى", "محتوى الملف", "show me the file",
         "read the file", "read file", "open the file", "content of the file", "what's in the file", "what is in the file")
_LIST = ("ما الملفات", "ما هي الملفات", "اعرض الملفات", "قائمه الملفات", "قائمة الملفات", "الملفات الموجوده", "اي ملفات", "الملفات التي",
         "list files", "list the files", "show files", "show me the files", "show the files", "display files", "list directory",
         "what files", "which files", "what's in the workspace", "what is in the workspace")
_WEATHER = (
    "الطقس", "الجو في", "الجو اليوم", "حراره", "درجات الحراره", "امطار", "ثلوج", "رطوبه",
    "weather", "temperature", "forecast", "rain in", "snow in", "how hot", "how cold", "humidity",
)
_TIME = (
    "ما هو الوقت", "ما الوقت", "كم الساعه", "الساعه الان", "الوقت الان", "ما هو التاريخ", "ما التاريخ", "تاريخ اليوم",
    "ما هو اليوم", "ما اليوم", "اليوم هو", "اي يوم", "ما هو تاريخ اليوم",
    "what time", "what's the time", "whats the time", "current time", "time now", "what is the date",
    "what's the date", "whats the date", "todays date", "today's date", "current date", "date today",
    "what day is", "what is today", "what's today",
)
_WEB = (
    "ابحث في الانترنت", "ابحث في الإنترنت", "بحث في الانترنت", "من الانترنت", "في الانترنت", "اخبار اليوم", "اخر اخبار",
    "search the web", "web search", "google", "on the internet", "from the internet", "look up online",
    "latest news", "news today", "browse",
)
_WIKI = (
    "من هو", "من هي", "من هم", "ما هو", "ما هي", "ما هما", "ماهو", "ماهي", "اخبرني عن", "أخبرني عن", "حدثني عن",
    "عرف لي", "تعريف", "ماذا تعرف عن", "معلومات عن", "معلومات حول", "معلومات بخصوص", "ابحث عن", "إبحث عن", "اعرف عن",
    "who is", "who was", "who are", "what is", "what was", "what are", "what does", "tell me about", "define",
    "definition of", "explain", "look up", "search for", "search", "information about", "info about",
    "history of", "meaning of", "what do you know about",
)
_FILE_RE = re.compile(r"([\w\-.][\w\-. ]*\.(?:txt|md|csv|json|py|html|yml|yaml|log))", re.IGNORECASE)
# ---- media / web / skills -------------------------------------------------
_IMAGE_TRIG = (
    "ارسم", "رسم ل", "صوره ل", "صورة ل", "ولد صوره", "ولّد صوره", "ولد لي صوره", "انشئ صوره", "أنشئ صورة", "صمم شعار", "صمم لي",
    "صوره عن", "صورة عن", "generate an image", "generate image", "create an image", "create a picture", "draw me", "draw a",
    "draw an", "make an image", "image of", "picture of", "logo for", "logo of", "illustration of", "text to image", "text-to-image",
)
_VIDEO_TRIG = (
    "ولد فيديو", "ولّد فيديو", "انشئ فيديو", "أنشئ فيديو", "اصنع فيديو", "صنع فيديو", "فيديو ل", "فيديو عن", "حرك صوره", "حرك صورة",
    "generate a video", "generate video", "create a video", "make a video", "video of", "animate", "text to video", "text-to-video",
)
_SKILLS_LIST = (
    "ما هي المهارات", "ما المهارات", "ماذا لديك من مهارات", "ما هي مهاراتك", "اعرض المهارات", "اعرض قائمه المهارات", "قائمه المهارات",
    "قائمة المهارات", "list skills", "show skills", "what skills", "available skills", "skills list", "which skills",
)
_SKILL_LOAD = re.compile(
    r"(?:افتح|احمل|حمّل|استخدم|شغل|اشغل|load|open|activate|use|show|read)\s+(?:the\s+)?(?:مهارة|مهاره|المهارة|المهاره|skill)\s+"
    r"(?:باسم|اسم|named|called|:)?\s*[\"'“]?(?!باسم|اسم)([A-Za-z0-9_\-\u0600-\u06FF:]+)"
    r"|(?:load|use|open|activate|show)\s+(?:the\s+)?([A-Za-z0-9_\-]+)\s+skill\b",
    re.IGNORECASE,
)
_URL_RE = re.compile(r"https?://[^\s<>\"'()]+", re.IGNORECASE)
# ---- digital footprint (phone / username) --------------------------------
_PHONE_RE = re.compile(r"(?<!\d)(\+?\d[\d\s\-().]{7,}\d)(?!\d)")
_PHONE_HINT = ("رقم", "هاتف", "phone", "telephone", "رقمه", "رقمي", "بصمه", "بصمة", "footprint", "اوسنت")
_USERNAME_RE = re.compile(
    r"(?:افحص|فحص|تحقق من|ابحث عن|تتبع|تتبّع|check|lookup|track|find|search|scan|investigate)\s+"
    r"(?:اسم\s+المستخدم|اسم\s+حساب|اليوزر|اليوزرنيم|الحساب|username|user\s*name|user|profile|handle)\s*[:=]?\s*[@\"]?([A-Za-z0-9_.\-]{2,30})",
    re.IGNORECASE,
)
_USERNAME_AT = re.compile(r"^\s*@([A-Za-z0-9_.\-]{2,30})\s*$")
_USERNAME_KV = re.compile(r"(?:username|user|handle|يوزر|اليوزر)\s*[:=]\s*[@\"]?([A-Za-z0-9_.\-]{2,30})", re.IGNORECASE)
_PHONE_DIAL_RE = re.compile(r"(?:رقم|هاتف|phone|number|tel)\s*[:=]?\s*(\+?\d[\d\s\-().]{7,}\d)", re.IGNORECASE)
# ---- automations: n8n webhooks / Supabase tables -----------------------------------
_N8N_KW_RE = re.compile(r"n8n|workflow|سيناريو|سير العمل|الأتمتة", re.IGNORECASE)
_N8N_STOP = {"n8n", "workflow", "workflows", "run", "trigger", "fire", "execute", "call", "start", "please", "the", "called", "named", "name", "id", "for", "and", "my", "with", "this"}
_SB_KW = ("supabase", "سوابا", "سوبابا", "postgrest", "قاعده البيانات", "database")
_SB_TABLE_RE = re.compile(r"(?:table|tables|جدول|from|من|in|في|عرض|اعرض|show|select)\s+([A-Za-z_][A-Za-z0-9_]{1,40})", re.IGNORECASE)
_SB_STOP = {"me", "the", "all", "my", "in", "from", "supabase", "database", "db", "rows", "row", "table", "tables", "data", "please", "of", "and", "for", "show", "select", "schema", "are", "is", "do", "does", "can", "you", "i", "we", "list", "get", "fetch", "read", "query", "many", "there", "what", "which", "has", "have", "be", "to", "on", "at", "by"}
_IDENT_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_\-/]{1,80}")


def _n8n_workflow(raw: str) -> str | None:
    """First path-like identifier after the n8n keyword (else before it) that is not a keyword itself."""
    m = _N8N_KW_RE.search(raw)
    if not m:
        return None
    before = _IDENT_RE.findall(raw[: m.start()])
    after = _IDENT_RE.findall(raw[m.end():])
    for ident in after + before[::-1]:
        if ident.lower() not in _N8N_STOP:
            return ident.strip("-/")
    return None


def _sb_table(raw: str) -> str:
    """First identifier after a table/from/show keyword that is not a stop word; empty = list the schema."""
    for m in _SB_TABLE_RE.finditer(raw):
        ident = m.group(1)
        if ident.lower() not in _SB_STOP:
            return ident
    return ""
_READ_HINT = ("اقرا", "اقرأ", "افتح", "لخص", "لخّص", "summari", "read", "open", "fetch", "scrape", "ماذا في", "محتوى", "ماذا يقول", "what does")
_NAME_RE = re.compile(
    r"(?:باسم|اسمه|اسمها|اسم الملف|اسم|called|named|name it|name the file|file name|filename)\s*:?\s+([^\s,،]+)",
    re.IGNORECASE,
)
_CONTENT_RE = re.compile(
    r"(?:يحوي|يحتوي|تحتوي|بمحتوى|بمحتوي|مكتوب فيه|مكتوب فيها|\bwith content\b|\bcontaining\b|\bthat contains\b|\bwith the text\b|\bwith\b|\bcontaining the text\b)\s*:?\s*(.+)",
    re.IGNORECASE | re.DOTALL,
)
_WEATHER_WORDS = re.compile(
    r"(?:ما هو |ما هي |كيف |هل |كم |what's |what is |how is |the )?"
    r"(?:درجات الحراره|درجه الحراره|الطقس|الجو|الحراره|التنبؤ|الامطار|الثلوج|weather|temperature|forecast|rain|snow|humidity|like)"
)
_TIME_WORDS = re.compile(r"\b(?:today|tomorrow|now|currently|right now|tonight|this (?:morning|evening|afternoon)|please|الان|اليوم|غدا|غداً|الليله|الان)\b")


_EN_FILLER = re.compile(r"\b(?:the|capital|city|of|metropolitan|downtown|center|centre|area|region)\b", re.IGNORECASE)


def _clean_city(city: str) -> str:
    """Drop English filler words: 'the capital Algiers' -> 'Algiers'."""
    cleaned = _strip_edges(re.sub(r"\s+", " ", _EN_FILLER.sub(" ", city)))
    return cleaned or _strip_edges(city)


def extract_city(text: str, default: Optional[str] = None) -> Optional[str]:
    """Pull a city name out of a weather question (Arabic or English)."""
    t = normalize(text)
    t = _WEATHER_WORDS.sub(" ", t)

    m = re.search(
        r"(?:في|بمدينه|مدينه|ب)\s+([\u0600-\u06FF][\u0600-\u06FF\s'’-]{1,40}?)"
        r"(?=\s+(?:اليوم|الان|غدا|الليله|الان|الطقس|الجو|الحراره|الصباح|المساء|الليل)\b|\s*[?؟!.]|$)",
        t,
    )
    if m and _strip_edges(m.group(1)):
        return _clean_city(m.group(1))

    m = re.search(
        r"\b(?:in|for|at|of)\s+([a-z][a-z .'’-]{1,40}?)"
        r"(?=\s+(?:today|tomorrow|now|currently|tonight|this|right|weather|temperature|forecast)\b|\s*[?!.]|$)",
        t,
    )
    if m and _strip_edges(m.group(1)):
        return _clean_city(m.group(1))

    m = re.search(r"(?:weather|forecast|temperature)\s+(?:in|for|at)?\s*([a-z][a-z .'’-]{1,40})", t)
    if m and _strip_edges(m.group(1)):
        return _clean_city(m.group(1))

    rest = _strip_edges(_TIME_WORDS.sub(" ", t))
    rest = _strip_edges(
        re.sub(r"\b(?:what|how|is|the|in|for|like|now|please|ما|هو|هي|في|كيف|الان|الرجاء|لو سمحت)(?:'s|'re|'t|’s|’re|’t)?\b", " ", rest)
    )
    rest = _strip_edges(re.sub(r"^['’]s\b", "", rest))
    if len(rest) >= 2 and len(rest.split()) <= 3 and any(c.isalpha() for c in rest):
        return rest
    return default


def extract_query(text: str) -> str:
    """Remove the question trigger and return the search query."""
    t = text.lower().strip()
    for trig in sorted(_WIKI + _WEB, key=len, reverse=True):
        if trig in t:
            q = t.split(trig, 1)[1]
            q = re.sub(r"^(?:عن|لي|\bthe\b|\ba\b|\ban\b|\babout\b)\s+", "", q.strip())
            q = _strip_edges(q)
            if 2 <= len(q) <= 120:
                return q
    return _strip_edges(t)[:100] or t


def extract_filename(text: str) -> Optional[str]:
    m = _FILE_RE.search(text)
    if m:
        return m.group(1).strip().split()[-1]  # last token only ("باسم ideas.md" -> "ideas.md")
    m = _NAME_RE.search(text)
    if m:
        return m.group(1).strip() + ".md"
    return None


def extract_file_content(text: str) -> str:
    m = _CONTENT_RE.search(text)
    if m:
        return _strip_edges(m.group(1))
    return ""


# ----------------------------------------------------------------------------
# canned answers
# ----------------------------------------------------------------------------
def _help_text(ar: bool) -> str:
    if ar:
        return (
            "أنا **Agent Studio** 🤖 — وكيل ينفذ المهام عبر أدوات حقيقية:\n\n"
            "| الأداة | ماذا تفعل | مثال |\n|---|---|---|\n"
            "| 🧮 `calculator` | حساب تعبيرات رياضية | «احسب 15% من 240 + 37» |\n"
            "| 🕒 `current_datetime` | التاريخ والوقت الحقيقيان | «ما الوقت الآن؟» |\n"
            "| 🌤️ `get_weather` | طقس أي مدينة (Open-Meteo) | «ما الطقس في تيزي وزو؟» |\n"
            "| 📚 `wikipedia_search` | ملخص من ويكيبيديا | «من هو عبد الحميد بن باديس؟» |\n"
            "| 🌐 `web_search` | بحث في الإنترنت | «ابحث في الإنترنت عن …» |\n"
            "| 📁 `list_files` / 📄 `read_file` / 📝 `write_file` | إدارة ملفات مساحة العمل | «أنشئ ملف notes.md» |\n"
            "| 🧠 `save_memory` / `recall_memory` / `forget_memory` | ذاكرة دائمة بين الجلسات | «تذكر أن …» |\n\n"
            "في الوضع التجريبي أفهم الصيغ الواضحة فقط؛ أضف مفتاح API من الشريط الجانبي ليفهم النموذج اللغوي أي صياغة."
        )
    return (
        "I'm **Agent Studio** 🤖 — an agent that completes tasks with real tools:\n\n"
        "| Tool | What it does | Example |\n|---|---|---|\n"
        "| 🧮 `calculator` | Evaluates math expressions | “calculate 15% of 240 + 37” |\n"
        "| 🕒 `current_datetime` | Real date & time | “what time is it?” |\n"
        "| 🌤️ `get_weather` | Weather for any city (Open-Meteo) | “weather in Tizi Ouzou” |\n"
        "| 📚 `wikipedia_search` | Wikipedia summary | “who is Albert Einstein?” |\n"
        "| 🌐 `web_search` | Web search | “search the web for …” |\n"
        "| 📁 `list_files` / 📄 `read_file` / 📝 `write_file` | Manage workspace files | “create a file notes.md” |\n"
        "| 🧠 `save_memory` / `recall_memory` / `forget_memory` | Persistent memory | “remember that …” |\n\n"
        "Demo mode only understands clear patterns — add an API key in the sidebar for full language understanding."
    )


def _greet_text(ar: bool) -> str:
    if ar:
        return "مرحباً 👋 أنا **Agent Studio**. اطلب مني مهمة وسأستخدم الأدوات لإنجازها — اكتب «مساعدة» لترى ما أستطيع فعله."
    return "Hello 👋 I'm **Agent Studio**. Give me a task and I'll use my tools to get it done — type “help” to see what I can do."


def _ask_city_text(ar: bool) -> str:
    return "أي مدينة تريد طقسها؟ 🌤️ مثال: «ما الطقس في الجزائر العاصمة؟»" if ar else "Which city's weather would you like? 🌤️ e.g. “weather in Paris?”"


def _fallback_text(text: str, ar: bool) -> str:
    sample = _strip_edges(text[:120])
    if ar:
        return (
            f"أنا في **الوضع التجريبي** (عقل قواعدي محلي بدون نموذج لغوي) فأفهم المهام الواضحة فقط، "
            f"ولم أتعرّف على نية واضحة في: «{sample}»\n\n"
            "**جرّب أحد الأمثلة:**\n"
            "- 🧮 احسب 15% من 240 + 37\n"
            "- 🕒 ما هو الوقت الآن؟\n"
            "- 🌤️ ما هو الطقس في تيزي وزو؟\n"
            "- 📚 من هو عبد الحميد بن باديس؟\n"
            "- 📝 أنشئ ملف notes.md يحوي قائمة مشترياتي\n"
            "- 🧠 تذكر أن لوني المفضل هو الأزرق\n\n"
            "للفهم الكامل للغة أضف مفتاح API من الشريط الجانبي (Groq وGemini يوفران مفاتيح مجانية)."
        )
    return (
        f"I'm in **demo mode** (a local rule-based brain, no language model), so I only recognise clear "
        f"tasks — I couldn't parse: “{sample}”\n\n"
        "**Try one of these:**\n"
        "- 🧮 calculate 15% of 240 + 37\n"
        "- 🕒 what time is it?\n"
        "- 🌤️ weather in Tizi Ouzou\n"
        "- 📚 who is Albert Einstein?\n"
        "- 📝 create a file notes.md with my shopping list\n"
        "- 🧠 remember that my favourite colour is blue\n\n"
        "Add an API key in the sidebar (Groq and Gemini offer free keys) for full language understanding."
    )


# ----------------------------------------------------------------------------
# provider
# ----------------------------------------------------------------------------
class DemoProvider(BaseProvider):
    name = "demo"
    include_tool_name = True

    def __init__(
        self,
        model: str = "demo-brain-v1",
        default_city: Optional[str] = None,
        default_timezone: Optional[str] = None,
    ) -> None:
        super().__init__(model, temperature=0.0, max_tokens=0)
        self.default_city = default_city
        self.default_timezone = default_timezone

    # -- public ------------------------------------------------------------
    def chat(self, messages: list[Message], tools: Optional[list[dict]] = None) -> LLMResponse:
        last = messages[-1] if messages else {}
        if last.get("role") == "tool":
            return self._answer_from_tools(messages)

        user_text = self._last_user_text(messages)
        ar = has_arabic(user_text)
        calls, text = self._plan(user_text, ar)
        if calls:
            tool_calls = [
                ToolCall(id=f"demo_{uuid.uuid4().hex[:8]}", name=name, arguments=args)
                for name, args in calls
            ]
            return LLMResponse(content=text, tool_calls=tool_calls, finish_reason="tool_calls", model=self.model)
        return LLMResponse(content=text, finish_reason="stop", model=self.model)

    # -- planning ----------------------------------------------------------
    @staticmethod
    def _last_user_text(messages: list[Message]) -> str:
        for m in reversed(messages):
            if m.get("role") == "user":
                return str(m.get("content") or "")
        return ""

    def _plan(self, text: str, ar: bool) -> tuple[list[tuple[str, dict[str, Any]]], str]:
        """Return ([(tool, args)], thought-or-final-answer)."""
        raw = text.strip()
        t = normalize(raw)
        short = len(t) <= 60
        calls: list[tuple[str, dict[str, Any]]] = []

        def thought(names: list[str]) -> str:
            joined = "، ".join(f"`{n}`" for n in names)
            return f"سأستخدم الأداة {joined} لإنجاز المهمة." if ar else f"I'll use {joined} to complete this."

        if _has(t, *_HELP):
            return [], _help_text(ar)
        if short and (_has(t, *_GREET_AR) or _GREET_EN.match(t)):
            return [], _greet_text(ar)

        # ---- skills ---------------------------------------------------------
        if _has(t, *_SKILLS_LIST):
            return [("list_skills", {})], thought(["list_skills"])
        m = _SKILL_LOAD.search(raw)
        if m:
            return [("load_skill", {"name": (m.group(1) or m.group(2) or "").strip(":")})], thought(["load_skill"])

        # ---- automations: n8n / Supabase ----------------------------------------
        if _N8N_KW_RE.search(raw):
            workflow = _n8n_workflow(raw)
            if workflow:
                return [("n8n_webhook", {"workflow": workflow})], thought(["n8n_webhook"])
            return [], ("n8n جاهز — اكتب اسم السيناريو (webhook path) بعد الكلمة، مثلاً: «شغّل سيناريو n8n daily-report». "
                        "تأكد من ضبط N8N_WEBHOOK_BASE_URL في المفاتيح." if ar else
                        "n8n is wired — name the workflow after the keyword, e.g. 'run n8n daily-report'. Set N8N_WEBHOOK_BASE_URL in the keys first.")
        if _has(t, *_SB_KW) or re.search(r"\b(?:table|جدول)\b", t):
            return [("supabase_query", {"table": _sb_table(raw)})], thought(["supabase_query"])

        # ---- digital footprint ------------------------------------------------
        m = _USERNAME_AT.match(raw) or _USERNAME_RE.search(raw) or _USERNAME_KV.search(raw)
        if m:
            return [("username_search", {"username": m.group(1)})], thought(["username_search"])
        m = _PHONE_DIAL_RE.search(raw) or (_PHONE_RE.search(raw) if _has(t, *_PHONE_HINT) or re.fullmatch(r"[\d\s+\-().]{9,}", t) else None)
        if m:
            return [("phone_lookup", {"phone": m.group(1).strip(), "region": "DZ"})], thought(["phone_lookup"])

        # ---- media generation -------------------------------------------------
        if _has(t, *_VIDEO_TRIG) and not _has(t, *_IMAGE_TRIG):
            return [("generate_video", {"prompt": _strip_trigger(raw, _VIDEO_TRIG) or raw})], thought(["generate_video"])
        if _has(t, *_IMAGE_TRIG):
            return [("generate_image", {"prompt": _strip_trigger(raw, _IMAGE_TRIG) or raw})], thought(["generate_image"])

        # ---- read a URL -------------------------------------------------------
        url = _URL_RE.search(raw)
        if url:
            return [("read_url", {"url": url.group(0).rstrip(".,;،")})], thought(["read_url"])

        # ---- memory -------------------------------------------------------
        if _has(t, *_RECALL):
            calls.append(("recall_memory", {}))
        else:
            m = _FORGET.search(raw)
            if m and _strip_edges(m.group(1)):
                return [("forget_memory", {"key": _strip_edges(m.group(1))})], thought(["forget_memory"])
            m = _SAVE.search(raw)
            if m and _strip_edges(m.group(1)):
                return [("save_memory", {"content": _strip_edges(m.group(1))})], thought(["save_memory"])
        if calls:
            return calls, thought([c[0] for c in calls])

        # ---- files --------------------------------------------------------
        if _has(t, *_WRITE):
            filename = extract_filename(raw) or "note.md"
            content = extract_file_content(raw)
            if len(content) < 40:  # demo mode cannot "write" prose — keep the request as the note body
                stem = filename.rsplit(".", 1)[0].replace("_", " ").replace("-", " ")
                content = f"# {stem}\n\n{content or _strip_edges(raw)}\n\n_أُنشئ بواسطة Agent Studio في الوضع التجريبي — {_today()}_\n"
            return [("write_file", {"filename": filename, "content": content})], thought(["write_file"])
        if _has(t, *_LIST):
            return [("list_files", {})], thought(["list_files"])
        if _has(t, *_READ):
            filename = extract_filename(raw)
            if not filename:
                return [], ("أي ملف تريد قراءته؟ اكتب اسمه مثلاً: «اقرأ الملف notes.md»" if ar else "Which file should I read? e.g. “read the file notes.md”")
            return [("read_file", {"filename": filename})], thought(["read_file"])

        # ---- weather ------------------------------------------------------
        if _has(t, *_WEATHER):
            city = extract_city(raw, default=self.default_city)
            if not city:
                return [], _ask_city_text(ar)
            days = 3 if _has(t, "غدا", "طوال", "الايام القادمه", "tomorrow", "forecast", "days") else 1
            calls.append(("get_weather", {"city": city, "days": days}))

        # ---- calculator ---------------------------------------------------
        expr = extract_expression(raw)
        if expr:
            calls.append(("calculator", {"expression": expr}))

        # ---- clock --------------------------------------------------------
        if _has(t, *_TIME):
            args: dict[str, Any] = {}
            if self.default_timezone:
                args["timezone"] = self.default_timezone
            calls.append(("current_datetime", args))

        if calls:
            return calls, thought([c[0] for c in calls])

        # ---- knowledge ----------------------------------------------------
        query = extract_query(raw)
        if _has(t, *_WEB):
            return [("web_search", {"query": query})], thought(["web_search"])
        if _has(t, *_WIKI):
            lang = "ar" if ar else "en"
            return [("wikipedia_search", {"query": query, "lang": lang})], thought(["wikipedia_search"])

        return [], _fallback_text(raw, ar)

    # -- composing the final answer from tool outputs ------------------------
    def _answer_from_tools(self, messages: list[Message]) -> LLMResponse:
        trailing: list[Message] = []
        for m in reversed(messages):
            if m.get("role") == "tool":
                trailing.append(m)
            else:
                break
        trailing.reverse()
        ar = has_arabic(self._last_user_text(messages))
        result_label = "النتيجة" if ar else "Result"
        parts: list[str] = []
        for m in trailing:
            name = m.get("name") or ""
            content = str(m.get("content") or "").strip()
            if name == "calculator":
                parts.append(f"🧮 **{result_label}:** `{content}`")
            elif name in ("generate_image", "generate_video", "comfyui_run"):
                parts.append("🎨 " + content)
            elif name in ("list_skills", "load_skill"):
                parts.append("🧩 " + content)
            elif name == "delegate":
                parts.append("🤖 " + content)
            elif name in ("phone_lookup", "username_search"):
                parts.append("👻 " + content)
            elif name in ("n8n_webhook", "supabase_query", "supabase_insert"):
                parts.append("⚡ " + content)
            elif name in ("read_url", "firecrawl_scrape"):
                parts.append("🌐 " + content)
            elif name == "firecrawl_search":
                parts.append("📚 " + content)
            elif name == "wikipedia_search" or name == "web_search":
                parts.append("📚 " + content)
            elif name == "write_file":
                parts.append("📝 " + content)
            elif name == "read_file":
                parts.append("📄 " + content)
            elif name == "list_files":
                parts.append("📁 " + content)
            elif name in ("save_memory", "recall_memory", "forget_memory"):
                parts.append("🧠 " + content)
            else:
                parts.append(content)
        answer = "\n\n".join(p for p in parts if p) or ("(لا توجد نتائج)" if ar else "(no results)")
        return LLMResponse(content=answer, finish_reason="stop", model=self.model)
