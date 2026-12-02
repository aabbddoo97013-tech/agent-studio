# 🚀 ابدأ هنا — Agent Studio (دليل الاستخدام)

> الواجهة عربية، الأوامر الإنجليزية تُنسخ كما هي. كل المفاتيح **اختيارية** — التطبيق يعمل بدون أي مفتاح في «الوضع التجريبي».

---

## 1) جرّبه الآن (بدون تثبيت)

المعاينة الحية مفتوحة في المتصفح. اختر تبويب **💬 المحادثة** واكتب أحد الأوامر التالية — كلها تعمل فوراً بدون مفتاح:

| اكتب… | ماذا يحدث |
|---|---|
| `احسب 15% من 2400` أو `calc 12*(3+4)` | الأداة `calculator` |
| `ما هو طقس تيزي وزو اليوم؟` / `weather in Algiers` | `get_weather` |
| `من هو ابن خلدون؟` / `who is Ibn Khaldun` | `wikipedia_search` |
| `لخّص https://ar.wikipedia.org/wiki/تيزي_وزو` | `read_url` ثم تلخيص |
| `ابحث عن أخبار الذكاء الاصطناعي هذا الأسبوع` | `web_search` |
| `أنشئ ملف notes.txt يحتوي قائمة مشتريات` | `write_file` → نزّله من تبويب **📁 ملفات الوكيل** |
| `تذكّر أن لوني المفضل هو الأزرق` ثم `ما لوني المفضل؟` | الذاكرة الدائمة (تبويب **🧠 الذاكرة**) |
| `اشرح لي مهارة brainstorming` / `load seo-audit` | تحميل مهارة من 47 |
| `@torvalds` أو `افحص اسم المستخدم torvalds` | 👻 البصمة الرقمية |
| `+213555123456` أو `افحص الرقم 0555123456` | 👻 بيانات الرقم العام |
| `ولّد صورة قطة في الفضاء` | `generate_image` — يحتاج مفتاح مزوّد وسائط (§5) |
| `شغّل سيناريو n8n daily-report` | `n8n_webhook` — يحتاج n8n (§5) |

> **الوضع التجريبي** عقل قواعدي يفهم الصيغ الواضحة أعلاه (عربي/إنجليزي). للمحادثة الحرة والتفكير المفتوح أضف مفتاح نموذج (§2).

---

## 2) أضف مفتاح نموذج (يفتح المحادثة الحرة)

الشريط الجانبي (≈) → **المزوّد**:
1. **🐋 DeepSeek** (الخيار الأول بعد التجريبي) → مفتاح من https://platform.deepseek.com/api_keys → الصقه → اضغط **«اختبار الاتصال»**. النموذج الافتراضي `deepseek/deepseek-chat`؛ للتفكير العميق اكتب `deepseek/deepseek-reasoner` في حقل النموذج.
2. أو **Groq** (مجاني وسريع) → https://console.groq.com/keys
3. أو **Gemini** (مجاني) → https://aistudio.google.com/apikey
4. أو **OpenRouter / OpenAI** أو **مخصص** (أي endpoint متوافق مع OpenAI، مثل magpie).
5. أو **Ollama** — نموذج محلي بدون مفتاح وبدون إنترنت (§5).

> إذا كان المفتاح في `.env` (أو في أسرار الـ Space المنشور) يُختار مزوّده تلقائياً عند فتح التطبيق.

المفتاح الملصوق في الشريط الجانبي يُحفظ لهذه الجلسة فقط. لتثبيته: انسخ `.env.example` إلى `.env` واملأ ما تملك، ثم أعد التشغيل.

---

## 3) ثبّته على جهازك

**المتطلبات:** Python 3.10+ (مختبر على 3.13) · 2 GB RAM · لا يحتاج GPU.

```bash
unzip agent-studio.zip && cd agent-studio
python -m venv .venv && source .venv/bin/activate      # Windows:  .venv\Scripts\activate
pip install -r requirements.txt
./run.sh                                               # Windows:  streamlit run app.py
# ثم افتح  http://localhost:8501
```
- macOS/Linux إن رفض `./run.sh`: `chmod +x run.sh install_agents.sh`
- منفذ مشغول: `PORT=8502 ./run.sh`
- للاستخدام من الهاتف على نفس الشبكة: التطبيق يستمع على `0.0.0.0` — افتح `http://<IP-الجهاز>:8501`.
- الاختبارات (للمطورين): `pytest -q` → 98 اختباراً.

---

### 📱 من الهاتف: رابط دائم + تثبيت كتطبيق (مجاني)
1. حساب GitHub ← مستودع عام باسم `agent-studio` يضم ملفات المشروع (`app.py` و`requirements.txt` في الجذر).
2. `share.streamlit.io` ← **Continue with GitHub** ← **Create app** ← المستودع ← `app.py` ← **Deploy**.
3. Settings ← **Secrets**: `DEEPSEEK_API_KEY = "sk-…"` و`APP_PASSWORD = "…"` (التطبيق عام — كلمة المرور تحمي مفتاحك).
4. من الهاتف: افتح الرابط ← ⋮ ← **«إضافة إلى الشاشة الرئيسية»**.

## 4) الواجهة — 9 تبويبات

| التبويب | الوظيفة |
|---|---|
| 💬 المحادثة | المحادثة + تتبّع خطوات الوكيل (كل استدعاء أداة ظاهر) + معاينة الصور/الملفات |
| 📁 ملفات الوكيل | الملفات التي أنشأها الوكيل — معاينة وتنزيل |
| 🧠 الذاكرة | ما حفظه الوكيل عنك (إضافة/حذف) |
| 🧩 الوكلاء والمهارات | فهرس الـ 47 مهارة (15 حزمة) — اختر واحدة لقراءة تعليماتها |
| 🧠 المهارات المثبتة | تثبيت الحزم داخل Claude Code / Codex (`./install_agents.sh`) |
| 🎨 نماذج الصور والفيديو | 13 نموذجاً مع احتياجات VRAM والمزوّدين |
| 🤖 الوكلاء والأدوات | فهرس 35 مستودعاً وكيف دُمج كل منها + شجرة الأدوات الـ 25 |
| 👻 البصمة الرقمية | فحص رقم هاتف / اسم مستخدم (مصادر عامة فقط) — مع تنزيل التقرير `.md` |
| ℹ️ كيف يعمل | شرح الحلقة والبنية |

---

## 5) تفعيل التكاملات (كلها اختيارارية)

| الميزة | ما تحتاجه على جهازك | الإعداد في Agent Studio |
|---|---|---|
| **نموذج محلي (Ollama)** | `curl -fsSL https://ollama.com/install.sh \| sh` ثم `ollama pull qwen3:8b` | مزوّد «ollama»، api_base `http://localhost:11434`، النموذج `ollama/qwen3:8b` |
| **n8n** (تشغيل سيناريوهات) | `npm i -g n8n && n8n start` → سيناريو بعقدة **Webhook** (POST) + **Respond to Webhook** → فعّله | `N8N_WEBHOOK_BASE_URL=http://127.0.0.1:5678/webhook` (واختيارياً `N8N_WEBHOOK_HEADER` + `N8N_WEBHOOK_TOKEN`) |
| **Supabase** (قراءة/إدراج) | مشروع على https://supabase.com/dashboard → Settings → API | `SUPABASE_URL=…` و`SUPABASE_KEY=<anon>` — للإدراج فقط `SUPABASE_ALLOW_WRITE=1` |
| **صور/فيديو سحابية** | حساب Replicate أو fal.ai أو BFL | `REPLICATE_API_TOKEN` / `FAL_KEY` / `BFL_API_KEY` |
| **صور محلية** (كل النماذج المفتوحة) | GPU: شغّل ComfyUI أو Fooocus-API | `COMFYUI_URL=http://127.0.0.1:8183` أو `FOOOCUS_API_URL=http://127.0.0.1:8886` |
| **Cline / t3code / agent-browser / ffmpeg** | `./install_agents.sh cline` (أو غيرها) | `AGENT_STUDIO_ENABLE_SHELL=1` في `.env` — ثم في المحادثة: «فوّض لمهمة …» |
| **Firecrawl** (زحف أدق) | مفتاح مجاني https://firecrawl.dev | `FIRECRAWL_API_KEY` |
| **بوابة magpie** (اشتراكاتك كـ API) | `curl -fsSL https://usemagpie.ai/install.sh \| sh` | مزوّد «magpie» (api_base `http://127.0.0.1:3425/v1`، المفتاح `magpie`) |

كل هذه المتغيرات توضع في ملف `.env` بجوار `app.py` (ابدأ من `.env.example`) أو في «مفاتيح إضافية» بالشريط الجانبي.

---

## 6) حل المشاكل الشائعة

| العرض | السبب والحل |
|---|---|
| «لا يوجد مزوّد وسائط مُهيّأ» | طبيعي بدون مفتاح/ComfyUI — النماذج تحتاج GPU لدى المزوّد. أضف أحد مفاتيح §5. |
| النموذج المحلي يجيب ولا يستدعي الأدوات | اختر نموذجاً يدعم tool calls (`qwen3:8b` فأعلى، `gemma3:12b`، `gpt-oss:20b`). جرّب: «احسب 12*12». |
| Ollama على جهاز آخر في الشبكة | على جهاز Ollama: `OLLAMA_HOST=0.0.0.0 ollama serve`؛ هنا api_base = `http://<IP>:11434`. |
| «⚠️ تعذّر التحقق» في البصمة الرقمية | مواقع (Reddit، Instagram…) تحجب عناوين مراكز البيانات — افتح الرابط يدوياً. |
| n8n يعيد 404 | السيناريو غير مفعّل، أو استخدمت مسار `webhook-test` (يعمل فقط أثناء الاستماع في المحرر). |
| المفتاح ضاع بعد إعادة التشغيل | المفاتيح في الشريط الجانبي للجلسة فقط — ضعها في `.env`. |
| «أداة غير معروفة» أو إجابة عامة في الوضع التجريبي | الوضع التجريبي يفهم الصيغ في §1؛ أضف مفتاح نموذج للفهم الحر. |

---

## 7) بنية المشروع (للمطورين)

```
app.py                 واجهة Streamlit      run.sh  تشغيل         install_agents.sh  تثبيت الوكلاء الخارجية
agent_studio/
  agent.py             حلقة tool-calling    prompts.py  تعليمات النظام + سياق
  skills.py            محمّل SKILL.md        catalog.py  فهرس المستودعات/النماذج/التفويض
  providers/           litellm · demo        tools/   25 أداة (calculator … osint, automations)
skills/<pack>/<skill>/SKILL.md   47 مهارة   tests/   pytest   scripts/  fetch_skills / fetch_sherlock_sites
```
المزيد في `README.md` (الجدول الكامل للمستودعات، التراخيص، طريقة إضافة أداة أو مهارة، والرفع إلى GitHub).
