# 🤖 Agent Studio — وكيل ذكاء اصطناعي ينفّذ المهام عبر الأدوات والمهارات

**English summary below ↓**

وكيل (Agent) بلغة Python يفهم مهمتك، يختار الأداة أو المهارة المناسبة، ينفّذها، ثم يقدّم إجابة نهائية — مع واجهة ويب
جاهزة (Streamlit) وطبقة نماذج موحّدة (LiteLLM) تسمح بالتبديل بين OpenAI وGroq وGemini وOpenRouter وOllama وmagpie
وأي API متوافق مع OpenAI **بدون تعديل في الكود**.

> يعمل فوراً **بدون مفتاح API** عبر «الوضع التجريبي»، ويرقى تلقائياً إلى نموذج لغوي حقيقي بمجرد إدخال مفتاح.

بُني باستخدام مكتبات من قائمة [LLM Engineer Toolkit](https://github.com/KalyanKS-NLP/llm-engineer-toolkit)،
ويُدمج مع 35+ مستودعاً من قائمتك (التفاصيل في [§ الوكلاء والمهارات المدمجة](#-الوكلاء-والمهارات-المدمجة)).

---

## ✨ الميزات

| الميزة | التفاصيل |
|---|---|
| 🔁 حلقة Tool-calling كاملة | تفكير ← استدعاء أداة ← نتيجة ← … ← إجابة نهائية، مع حد أقصى للخطوات ولوحة تتبّع شفافة |
| 🧰 25 أداة حقيقية | حاسبة آمنة، ساعة، طقس، ويكيبيديا، بحث ويب، قراءة الروابط، Firecrawl، ملفات، ذاكرة دائمة، توليد صور/فيديو، ComfyUI، Fooocus، فحص البصمة الرقمية، تشغيل سيناريوهات n8n، قراءة/كتابة Supabase، تفويض لوكلاء CLI |
| 👻 البصمة الرقمية (GHOST) | فحص رقم هاتف (البلد/المشغّل/النوع/المنطقة الزمنية من بيانات الرقم) واسم مستخدم عبر 34 موقعاً عاماً شائعاً (478 في الوضع الشامل، قواعد Sherlock) — **مصادر عامة فقط**: لا وسطاء بيانات (Truecaller…) ولا واجهات غير رسمية |
| 🧩 47 مهارة من 15 حزمة | Agent Skills (Anthropic) · superpowers · impeccable · hallmark · Stitch · Cloudflare security-audit · BugHunter · ffmpeg-skill · claude-seo · instagram · rea-video · HyperFrames · DeepTutor · CLI-Anything · **local-ai** (Fooocus · Ollama · OpenVoice · Penpot · AppFlowy · n8n · Cal.com · Supabase · Cline) — تُحمَّل تدريجياً (`load_skill`) |
| 🏠 10 أدوات مفتوحة المصدر مدمجة | Fooocus · ComfyUI · Ollama · OpenVoice · Penpot · AppFlowy · n8n · Cal.com · Supabase · Cline — أدوات حقيقية حيث توجد واجهة (n8n، Supabase، Fooocus، Cline، Ollama) ومهارات تثبيت/استخدام للباقي |
| 🧪 وضع تجريبي بدون مفتاح | عقل قواعدي محلي (عربي/إنجليزي) يشغّل كل الأدوات — للتجربة الفورية |
| 🔌 أي مزوّد عبر LiteLLM | **DeepSeek** (deepseek-chat / deepseek-reasoner) · OpenAI · Groq · Gemini · OpenRouter · Ollama · **magpie** (بوابة محلية باشتراكاتك) · مخصص |
| 📱 قابل للتثبيت كتطبيق (PWA) | عند النشر عبر HTTPS: «إضافة إلى الشاشة الرئيسية» تفتحه ملء الشاشة كتطبيق مستقل بأيقونته — والمزوّد صاحب المفتاح في البيئة يُختار تلقائياً عند الإقلاع |
| 🎨 توليد الصور والفيديو | FLUX.2 · HunyuanImage · OmniGen2 · BAGEL · Wan2.1 · LTX-Video · HunyuanVideo · CogVideoX · Mochi عبر Replicate / fal / BFL، وكل النماذج المفتوحة عبر ComfyUI على جهازك |
| 🤖 تفويض لوكلاء خارجيين | t3code · agent-browser · ffmpeg على جهازك (بتفعيل صريح) — انظر `install_agents.sh` |
| 💬 واجهة ويب عربية/إنجليزية | محادثة، تتبّع الخطوات، معاينة الوسائط، تنزيل الملفات، إدارة الذاكرة، فهرس الوكلاء والمهارات |
| 🛡️ أمان | الحاسبة تعتمد AST وليس `eval`، ملفات الوكيل محصورة في مجلد، `read_url` يرفض العناوين الخاصة، مهلة لكل أداة، التفويض معطّل افتراضياً |
| ✅ اختبارات | 98 اختباراً (`pytest`) تغطي الأدوات والمهارات والموائم والحلقة (بطبقة HTTP وهمية) |

## 🚀 التشغيل

```bash
pip install -r requirements.txt
./run.sh                      # أو: streamlit run app.py  →  http://localhost:8501
pytest -q                     # 65 passed
```

جرّب: «احسب 18% من 2450 ثم أضف 37» · «ما الطقس في تيزي وزو؟» · «من هو عبد الحميد بن باديس؟» · «ما هي المهارات؟» · «استخدم مهارة seo-audit» · «ولّد صورة لجبال جرجرة».

## 🔑 المفاتيح (كلها اختيارية)

| الغرض | المتغير | أين |
|---|---|---|
| نموذج لغوي | **`DEEPSEEK_API_KEY`** (مزوّد «DeepSeek» جاهز ويُختار تلقائياً عند وجود المفتاح) · `GROQ_API_KEY` / `GEMINI_API_KEY` / `OPENAI_API_KEY` / `OPENROUTER_API_KEY` | الشريط الجانبي أو `.env` |
| بوابة magpie | لا مفتاح — `api_base=http://127.0.0.1:3425/v1` | اختر المزوّد «magpie» |
| صور/فيديو | `REPLICATE_API_TOKEN` / `FAL_KEY` / `BFL_API_KEY` / `COMFYUI_URL` / `FOOOCUS_API_URL` | «مفاتيح إضافية» أو `.env` |
| n8n · Supabase | `N8N_WEBHOOK_BASE_URL` (+ `N8N_WEBHOOK_HEADER`/`TOKEN`) · `SUPABASE_URL` + `SUPABASE_KEY` (+ `SUPABASE_ALLOW_WRITE=1` للإدراج) | «مفاتيح إضافية» أو `.env` |
| نموذج محلي | لا مفتاح — اختر المزوّد «ollama» (`api_base=http://localhost:11434`) | الشريط الجانبي |
| ويب | `FIRECRAWL_API_KEY` | «مفاتيح إضافية» أو `.env` |
| تشغيل وكلاء CLI | `AGENT_STUDIO_ENABLE_SHELL=1` (t3code · cline · agent-browser · ffmpeg فقط) | `.env` (على جهازك فقط) |

```bash
cp .env.example .env
```

## 🧰 الأدوات

| الأداة | الوصف | يتطلب |
|---|---|---|
| `calculator` | تعبيرات رياستية آمنة (AST) — يقبل الأرقام والكلمات العربية | — |
| `current_datetime` | التاريخ والوقت الحقيقيان بأي منطقة زمنية | — |
| `read_url` | قراءة صفحة ويب عامة → نص | — |
| `firecrawl_scrape` / `firecrawl_search` | استخراج وبحث عبر Firecrawl | `FIRECRAWL_API_KEY` |
| `web_search` | بحث DuckDuckGo (تراجع لويكيبيديا) | — |
| `wikipedia_search` | ملخص أفضل مقال مطابق | — |
| `get_weather` | طقس + توقعات 1–3 أيام (Open-Meteo) | — |
| `list_files` / `read_file` / `write_file` | ملفات مساحة العمل (قابلة للتنزيل) | — |
| `save_memory` / `recall_memory` / `forget_memory` | ذاكرة دائمة بين الجلسات | — |
| `list_skills` / `load_skill` | فهرس المهارات وتحميل تعليماتها تدريجياً | — |
| `generate_image` / `generate_video` | FLUX.2 · Wan · LTX · Hunyuan · CogVideoX… · Fooocus (SDXL محلي) | مفتاح Replicate/fal/BFL أو `FOOOCUS_API_URL` |
| `comfyui_run` | تنفيذ سير عمل ComfyUI (كل النماذج المفتوحة) | ComfyUI على جهازك |
| `phone_lookup` | بيانات رقم هاتف عامة (libphonenumber) + بحث ويب + استعلامات يدوية + قائمة خصوصية | — |
| `username_search` | فحص اسم مستخدم في صفحات بروفايل عامة (سريع: 34 موقعاً · شامل: 478) | — |
| `n8n_webhook` | تشغيل سيناريو أتمتة في n8n الخاص بك (POST/GET مع JSON) | `N8N_WEBHOOK_BASE_URL` |
| `supabase_query` / `supabase_insert` | اكتشاف الجداول وقراءة صفوف Supabase (فلاتر، ترتيب، صفحات) · إدراج صفوف | `SUPABASE_URL` + `SUPABASE_KEY` (الإدراج: `SUPABASE_ALLOW_WRITE=1`) |
| `delegate` | t3code · cline / cline-plan · agent-browser · ffmpeg على جهازك | `AGENT_STUDIO_ENABLE_SHELL=1` |

## 🧩 الوكلاء والمهارات المدمجة

| المستودع | ما هو | كيف دُمج هنا |
|---|---|---|
| [anthropics/skills](https://github.com/anthropics/skills) | المهارات الرسمية | 4 مهارات: skill-creator · frontend-design · mcp-builder · webapp-testing |
| [obra/superpowers](https://github.com/obra/superpowers) | منهجية تطوير | 7 مهارات: brainstorming · writing-plans · systematic-debugging · TDD · verification · parallel/subagent-driven |
| [Nutlope/hallmark](https://github.com/Nutlope/hallmark) · [pbakaus/impeccable](https://github.com/pbakaus/impeccable) | تصميم واجهات ضد «الشكل الآلي» | مهارتان كاملتان مع المراجع (160+ ملفاً) |
| [google-labs-code/stitch-skills](https://github.com/google-labs-code/stitch-skills) | تصميم الواجهات عبر Stitch MCP | 4 مهارات (generate-design · design-md · enhance-prompt · remotion) |
| [cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill) · [Claude-BugHunter](https://github.com/elementalsouls/Claude-BugHunter) | تدقيق أمني وصيد ثغرات | security-audit كاملة · bb-methodology · evidence-hygiene |
| [kajisho5/ffmpeg-skill](https://github.com/kajisho5/ffmpeg-skill) · [JuneYaooo/rea-video](https://github.com/JuneYaooo/rea-video) · [heygen-com/hyperframes](https://heygen-com/hyperframes) · [remotion](https://github.com/remotion-dev/remotion) · [aftertake](https://github.com/ItsSNOWMOBILE/aftertake) · [Oyama](https://github.com/jamesk9526/Oyama-AI-Video-Studio) | فيديو: تحرير، هندسة عكسية، HTML→فيديو، React→فيديو، استوديوهات | 12 مهارة + أداة `delegate ffmpeg` + `comfyui_run` لـ aftertake |
| [AgriciDaniel/claude-seo](https://github.com/AgriciDaniel/claude-seo) · [instagram-agent-skill](https://github.com/Jakeschincariol/instagram-agent-skill) | SEO وInstagram | 4 + 4 مهارات |
| [HKUDS/DeepTutor](https://github.com/HKUDS/DeepTutor) · [HKUDS/CLI-Anything](https://github.com/HKUDS/CLI-Anything) | تعليم · تحويل البرامج إلى أدوات agent | deeptutor-cli · cli-hub-meta-skill · cli-anything-comfyui |
| [firecrawl/firecrawl](https://github.com/firecrawl/firecrawl) | زحف واستخراج الويب | أداتان `firecrawl_*` + بديل بدون مفتاح `read_url` |
| [pingdotgg/t3code](https://github.com/pingdotgg/t3code) · [stablyai/orca](https://github.com/stablyai/orca) · [yetone/magpie](https://github.com/yetone/magpie) · [claude-mem](https://github.com/thedotmack/claude-mem) · [plannotator](https://github.com/backnotprop/plannotator) · [agent-browser](https://github.com/vercel-labs/agent-browser) | وكلاء برمجة، بوابة اشتراكات، ذاكرة، مراجعة خطط، متصفح | `delegate: t3code` · preset «magpie» (OpenAI-compatible + tool calls) · agent-browser عبر `delegate` · الباقي في الفهرس |
| [jingyaogong/minimind](https://github.com/jingyaogong/minimind) | تدريب LLM صغير من الصفر | فهرس + خارطة طريق (يحتاج GPU) |
| FLUX.2 · HunyuanImage-3 · Boogu-Image · ERNIE-Image · OmniGen2 · BAGEL | نماذج صور (16–80GB VRAM) | `generate_image` عبر Replicate/fal/BFL أو ComfyUI |
| Open-Sora · Mochi · CogVideoX · HunyuanVideo · SkyReels-V3 · Wan2.1 · LTX-Video · [ComfyUI](https://github.com/comfyanonymous/ComfyUI) | نماذج فيديو | `generate_video` عبر Replicate/fal أو `comfyui_run` |

> المعرّفات (slugs) غير المؤكدة من المستندات الرسمية معلّمة بـ `*` في الواجهة — عدّلها في `agent_studio/catalog.py` عند الحاجة.

### 🧰 القائمة الثانية: 10 أدوات مفتوحة المصدر (Fooocus → Cline)

| # | المستودع | الترخيح | كيف دُمج هنا | التثبيت |
|---|---|---|---|---|
| 1 | [lllyasviel/Fooocus](https://github.com/lllyasviel/Fooocus) | GPL-3.0 | `generate_image(provider="fooocus")` عبر [Fooocus-API](https://github.com/mrhan1993/Fooocus-API) محلي (`FOOOCUS_API_URL`، المنفذ 8886) · مهارة `fooocus` · التطوير خامد منذ 2025 | `./install_agents.sh fooocus` |
| 2 | [Comfy-Org/ComfyUI](https://github.com/Comfy-Org/ComfyUI) | GPL-3.0 | **موجود مسبقاً** — أداة `comfyui_run` لتشغيل كل النماذج المفتوحة محلياً | `./install_agents.sh comfyui` |
| 3 | [ollama/ollama](https://github.com/ollama/ollama) | MIT | **موجود مسبقاً** كمزوّد «ollama» (نماذج محلية بدون مفتاح، تدعم tool calls) · مهارة `ollama` لاختيار النموذج حسب العتاد | `./install_agents.sh ollama` |
| 4 | [myshell-ai/OpenVoice](https://github.com/myshell-ai/OpenVoice) | MIT | مهارة `openvoice` (تثبيت + أمثلة ToneColorConverter) — يحتاج GPU ولا يُشغَّل هنا؛ V2 لا يدعم العربية | `./install_agents.sh openvoice` |
| 5 | [penpot/penpot](https://github.com/penpot/penpot) | MPL-2.0 | مهارة `penpot` (استضافة ذاتية بـ Docker، مؤشر إلى خادم Penpot MCP) — الوكيل يكتب SVG/HTML للتصميم | `./install_agents.sh penpot` |
| 6 | [AppFlowy-IO/AppFlowy](https://github.com/AppFlowy-IO/AppFlowy) | AGPL-3.0 | مهارة `appflowy` — الوكيل ينتج Markdown/CSV للاستيراد؛ يشارك Ollama نفسه للـ AI المحلي | تطبيق سطح المكتب من المستودع |
| 7 | [n8n-io/n8n](https://github.com/n8n-io/n8n) | Sustainable Use (fair-code) | أداة **`n8n_webhook`**: شغّل أي سيناريو من المحادثة (`N8N_WEBHOOK_BASE_URL`) · مهارة `n8n` لتصميم السيناريوهات | `./install_agents.sh n8n` |
| 8 | [calcom/cal.diy](https://github.com/calcom/cal.diy) | AGPL-3.0 (انظر المستودع) | مهارة `calcom` (API v2: slots/bookings/event types) — الحجز عبر جسر n8n_webhook أو سكربت بمفتاح المستخدم | استضافة ذاتية أو Cal.com Cloud |
| 9 | [supabase/supabase](https://github.com/supabase/supabase) | Apache-2.0 | أداتا **`supabase_query`** (اكتشاف المخطط + قراءة بفلاتر) و**`supabase_insert`** (الكتابة تتطلب `SUPABASE_ALLOW_WRITE=1`) · مهارة `supabase` | `./install_agents.sh supabase` |
| 🔟 | [cline/cline](https://github.com/cline/cline) | Apache-2.0 | `delegate: cline` (تنفيذ) / `cline-plan` (وضع الخطة فقط) خلف `AGENT_STUDIO_ENABLE_SHELL=1` · مهارة `cline` (مرجع CLI) | `./install_agents.sh cline` |

> كل ما يحتاج GPU (Fooocus، OpenVoice) أو خدمة تعمل على جهازك (n8n، Supabase، Ollama) لا يعمل داخل هذه البيئة التجريبية (بدون GPU/ذاكرة محدودة) — الأدوات تُرجع رسالة إعداد واضحة بدل الفشل الصامت.

### تثبيت الوكلاء الخارجية (اختياري)
```bash
./install_agents.sh          # قائمة (t3code · cline · ollama · n8n · fooocus · supabase · penpot · openvoice …)
./install_agents.sh cline    # تثبيت واحد
AGENT_STUDIO_ENABLE_SHELL=1 ./run.sh   # تفعيل التفويض على جهازك
```

### ☁️ رابط دائم من الهاتف — النشر المجاني
**الخيار المجاني: Streamlit Community Cloud** (يتطلب حساب GitHub):
1. ارفع المشروع إلى مستودع **عام** على GitHub (`github.com/new` ← الاسم `agent-studio` ← Create repository ← «uploading an existing file» أو ارفع `agent-studio.zip` بعد فكّه).
2. `share.streamlit.io` ← **Continue with GitHub** ← **Create app** ← اختر المستودع ← Branch `main` ← Main file path `app.py` ← **Deploy**.
3. في إعدادات التطبيق ← **Secrets** أضف:
   ```toml
   DEEPSEEK_API_KEY = "sk-…"
   APP_PASSWORD = "كلمة-سر-تختارها"   # التطبيق عام، فهذه تحمي مفتاحك
   ```
4. من الهاتف: افتح الرابط ← ⋮ ← **«إضافة إلى الشاشة الرئيسية»** ← تطبيق ملء الشاشة.

**خيار Hugging Face Space** (`scripts/deploy_hf.py`): يبقى متاحاً لحسابات PRO (HF صارت تطلب PRO لمساحات Docker/Gradio).

## 🏗️ البنية

```
app.py                          # واجهة Streamlit
agent_studio/
├── agent.py                    # حلقة الوكيل + تتبّع الخطوات + المرفقات
├── prompts.py                  # تعليمات النظام + سياق + فهرس المهارات
├── skills.py                   # محمّل Agent Skills (SKILL.md + frontmatter + مراجع)
├── catalog.py                  # فهرس المستودعات · نماذج الوسائط · وكلاء التفويض
├── schemas.py · config.py
├── providers/                  # base · litellm · demo
└── tools/                      # calculator · datetime · files · memory · weather · wikipedia · web_search
                                # web (read_url, firecrawl) · media (image/video/ComfyUI/Fooocus) · automations (n8n, Supabase) · delegate · skills_tools
skills/<pack>/<skill>/SKILL.md  # 47 مهارة: 38 مضمّنة من 14 حزمة (scripts/fetch_skills.py) + 9 في حزمة local-ai
scripts/fetch_skills.py         # يجلب المهارات من مصادرها (markdown فقط) ويولّد skills/index.json
tests/                          # pytest
```

### ➕ إضافة مهارة أو أداة
- **مهارة:** مجلد فيه `SKILL.md` (frontmatter: `name`, `description`) تحت `skills/<pack>/<name>/` ثم حدّث `PACKS` في `scripts/fetch_skills.py` وأعد تشغيله — ستظهر تلقائياً للنموذج.
- **أداة:** `Tool(name, description, parameters, func)` في `agent_studio/tools/` وأضفها إلى `build_default_registry()`.

## ☁️ رفع المشروع إلى GitHub
```bash
git init && git add . && git commit -m "Agent Studio"
gh repo create agent-studio --public --source=. --push
```

## 📄 الترخيص
Apache-2.0 — مثل المستودع الأصلي. المهارات المضمّنة تحتفظ بتراخيصها الأصلية (انظر `SOURCE.md` في كل مهارة).

---

## English summary

**Agent Studio** is a Python tool-calling agent with a Streamlit web UI. It plans, calls 25 real tools (safe calculator, clock, weather, Wikipedia, DuckDuckGo, URL reading, Firecrawl, sandboxed files, persistent memory, image/video generation via Replicate/fal/BFL/ComfyUI/Fooocus, **GHOST digital-footprint check** (phone-number metadata + username search on public profile pages, public sources only, no data brokers), **n8n** workflow webhooks, **Supabase** reads/inserts through PostgREST, shell delegation to t3code/cline/agent-browser/ffmpeg) and progressively loads 47 **Agent Skills** from 15 packs (38 vendored: Anthropic, superpowers, impeccable, hallmark, Stitch, Cloudflare security-audit, BugHunter, ffmpeg, claude-seo, instagram, rea-video, HyperFrames, DeepTutor, CLI-Anything; plus 9 written for the open-source apps Fooocus, Ollama, OpenVoice, Penpot, AppFlowy, n8n, Cal.com, Supabase, Cline). It runs **immediately without any API key** (rule-based demo brain) and upgrades to any LLM through **LiteLLM** (**DeepSeek** preset included — `deepseek-chat` / `deepseek-reasoner`, auto-selected when `DEEPSEEK_API_KEY` is set — OpenAI, Groq, Gemini, OpenRouter, Ollama, the local **magpie** gateway, or any OpenAI-compatible endpoint). Served over HTTPS it is installable as a **PWA** («Add to Home screen» → full-screen app). `scripts/deploy_hf.py` publishes it to a Hugging Face Space for a permanent link. `pip install -r requirements.txt && ./run.sh` · `pytest -q` (98 tests). The README tables map every repository in your list to how it is integrated.
