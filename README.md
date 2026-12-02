# 🤖 Agent Studio — وكيل ذكاء اصطناعي ينفّذ المهام عبر الأدوات

**English summary below ↓**

وكيل (Agent) مبني بلغة Python يفهم مهمتك، يختار الأداة المناسبة، ينفّذها، ثم يقدّم إجابة نهائية —
مع واجهة ويب جاهزة (Streamlit) وطبقة نماذج موحّدة (LiteLLM) تسمح بالتبديل بين OpenAI وGroq وGemini وOpenRouter
وOllama وأي API متوافق مع OpenAI **بدون تعديل سطر واحد في الكود**.

> يعمل فوراً **بدون مفتاح API** عبر «الوضع التجريبي»، ويرقى تلقائياً إلى نموذج لغوي حقيقي بمجرد إدخال مفتاح.

بُني باستخدام مكتبات من قائمة [LLM Engineer Toolkit](https://github.com/KalyanKS-NLP/llm-engineer-toolkit).

---

## ✨ الميزات

| الميزة | التفاصيل |
|---|---|
| 🔁 حلقة Tool-calling كاملة | تفكير ← استدعاء أداة ← نتيجة ← … ← إجابة نهائية، مع حد أقصى للخطوات ولوحة تتبّع شفافة |
| 🧰 11 أداة حقيقية | حاسبة آمنة، ساعة حقيقية، طقس (Open-Meteo)، ويكيبيديا، بحث ويب، ملفات، ذاكرة دائمة |
| 🧪 وضع تجريبي بدون مفتاح | عقل قواعدي محلي (عربي/إنجليزي) يشغّل كل الأدوات — للتجربة الفورية |
| 🔌 أي مزوّد عبر LiteLLM | OpenAI · Groq · Gemini · OpenRouter · Ollama · مخصص |
| 💬 واجهة ويب عربية/إنجليزية | محادثة، تتبّع الخطوات، تنزيل الملفات، إدارة الذاكرة |
| 🧠 ذاكرة بين الجلسات | `memory.json` — احفظ واسترجع وانْسَ معلومات المستخدم |
| 🛡️ أمان | الحاسبة تعتمد على AST وليس `eval`، ملفات الوكيل محصورة في مجلد واحد، مهلة زمنية لكل أداة |
| ✅ اختبارات | 48 اختباراً (`pytest`) تغطي الأدوات، العقل التجريبي، والحلقة |

## 🚀 التشغيل

```bash
# 1) التثبيت
python -m venv .venv && source .venv/bin/activate     # اختياري
pip install -r requirements.txt

# 2) التشغيل
./run.sh                      # أو: streamlit run app.py
# → http://localhost:8501
```

افتح الرابط، وجرّب: «احسب 18% من 2450 ثم أضف 37»، «ما الطقس في تيزي وزو؟»، «من هو عبد الحميد بن باديس؟».

## 🔑 تفعيل نموذج لغوي حقيقي

**الطريقة أ — من الواجهة:** اختر المزوّد من الشريط الجانبي، الصق المفتاح، اضغط «اختبار الاتصال». (يبقى المفتاح في جلسة المتصفح فقط)

**الطريقة ب — ملف `.env` (موصى به):**
```bash
cp .env.example .env
# ضع مفتاحاً واحداً على الأقل:
GROQ_API_KEY=gsk_...          # مجاني: https://console.groq.com/keys
GEMINI_API_KEY=AI...          # مجاني: https://aistudio.google.com/apikey
```

**نموذج محلي (Ollama):** اختر «Ollama» — لا حاجة لمفتاح — مع `ollama pull llama3.2` على جهازك.

## 🧰 الأدوات

| الأداة | الوصف | المصدر |
|---|---|---|
| `calculator` | تعبيرات رياضية (+ − × ÷ % أس، دوال، جذور) — يقبل الأرقام والكلمات العربية | محلي (AST) |
| `current_datetime` | التاريخ والوقت الحقيقيان بأي منطقة زمنية | محلي |
| `get_weather` | الطقس الحالي + توقعات 1–3 أيام | Open-Meteo (بدون مفتاح) |
| `wikipedia_search` | ملخص أفضل مقال مطابق (ar/en/fr/…) | Wikipedia API |
| `web_search` | نتائج ويب بعناوين وروابط | DuckDuckGo (`ddgs`) ← تراجع لويكيبيديا |
| `list_files` / `read_file` / `write_file` | ملفات مساحة العمل (قابلة للتنزيل من الواجهة) | `agent_workspace/files/` |
| `save_memory` / `recall_memory` / `forget_memory` | ذاكرة دائمة بين الجلسات | `agent_workspace/memory.json` |

## 🏗️ البنية

```
app.py                          # واجهة Streamlit
agent_studio/
├── agent.py                    # حلقة الوكيل (ReAct / tool-calling) + تتبّع الخطوات
├── prompts.py                  # تعليمات النظام (ثنائية اللغة) + سياق التاريخ/المنطقة الزمنية
├── schemas.py                  # ToolCall · ToolResult · LLMResponse · StepTrace · AgentResult
├── config.py                   # مسارات، افتراضيات، إعدادات المزوّدين
├── providers/
│   ├── base.py                 # واجهة Provider موحّدة
│   ├── litellm_provider.py     # النماذج الحقيقية (OpenAI · Groq · Gemini · OpenRouter · Ollama · مخصص)
│   └── demo_provider.py        # العقل التجريبي بدون مفتاح
└── tools/                      # الأدوات + ToolRegistry (تنفيذ بمهلة زمنية)
tests/                          # pytest
agent_workspace/                # ملفات الوكيل وذاكرته
```

### ➕ إضافة أداة جديدة
```python
# agent_studio/tools/hello.py
from . import Tool

def hello(name: str) -> str:
    return f"Hello {name}!"

HELLO_TOOL = Tool(
    name="hello",
    description="Greets someone by name.",
    parameters={"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]},
    func=hello,
)
```
أضف `HELLO_TOOL` إلى قائمة `build_default_registry()` في `agent_studio/tools/__init__.py` — ستظهر في الشريط الجانبي وتُرسل للنموذج تلقائياً.

## 🧪 الاختبارات
```bash
pytest -q          # 48 passed
```

## ☁️ رفع المشروع إلى GitHub
```bash
cd agent-studio
git init && git add . && git commit -m "Agent Studio: tool-calling agent with Streamlit UI"
gh repo create agent-studio --public --source=. --push     # يحتاج GitHub CLI
# أو يدوياً:
git remote add origin git@github.com:<username>/agent-studio.git
git branch -M main && git push -u origin main
```
> لا ترفع ملف `.env` — إنه مُدرج في `.gitignore`.

## 🗺️ خارطة الطريق
- [ ] **RAG**: أضف مستنداتك (قسم *LLM RAG* في القائمة: LlamaIndex / Haystack / Chonkie).
- [ ] **وكلاء متعددون**: ترقية الحلقة إلى LangGraph أو CrewAI لتنفيذ مهام مركّبة.
- [ ] **ذاكرة سحابية**: استبدل `memory.json` بـ mem0 أو Supabase.
- [ ] **تقييم ومراقبة**: Ragas / Opik / AgentOps لقياس جودة الإجابات وتتبّع التكاليف.
- [ ] **مصادقة المستخدمين** ونشر على Streamlit Community Cloud.

## 📄 الترخيص
Apache-2.0 — مثل المستودع الأصلي [LLM Engineer Toolkit](https://github.com/KalyanKS-NLP/llm-engineer-toolkit).

---

## English summary

**Agent Studio** is a Python tool-calling agent with a Streamlit web UI. It plans, calls real tools (safe calculator, clock, Open-Meteo weather, Wikipedia, DuckDuckGo, sandboxed files, persistent memory), and returns a final answer with a transparent step trace. It runs **immediately without any API key** (rule-based demo brain) and upgrades to any LLM (OpenAI, Groq, Gemini, OpenRouter, Ollama or any OpenAI-compatible endpoint) through **LiteLLM** once a key is pasted in the sidebar or set in `.env`. Run with `pip install -r requirements.txt && ./run.sh`, test with `pytest -q`. Built with libraries from the *LLM Engineer Toolkit* awesome-list.
