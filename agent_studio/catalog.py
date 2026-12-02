"""Catalogue of every repository the agent integrates with, and of media models.

``AGENTS_CATALOG``  – coding agents / skills / services from the user's list and how each one is wired in.
``MEDIA_CATALOG``   – image & video generation models with VRAM needs and hosted endpoints.
``DELEGATES``       – CLIs the agent can run on *your* machine (gated by AGENT_STUDIO_ENABLE_SHELL=1).

Endpoint slugs marked ``verified=False`` are best-effort: if a provider answers "model not found",
edit the slug here (or pass ``model=<custom endpoint>`` to the tool).
"""
from __future__ import annotations

from typing import Any, Optional

TOOLKIT_URL = "https://github.com/KalyanKS-NLP/llm-engineer-toolkit"

# kind: agent | skill-pack | cli | service | framework | model
AGENTS_CATALOG: list[dict[str, Any]] = [
    # --- coding agents / orchestrators -------------------------------------------------
    dict(id="t3code", name="t3code", repo="pingdotgg/t3code", kind="agent", license="MIT",
         description="التحكم في Claude Code وCodex وغيرها من أي حاسوب أو هاتف (orchestration).",
         integration="delegate: t3code — تفويض مهام برمجية عبر CLI على جهازك (يتطلب AGENT_STUDIO_ENABLE_SHELL=1)",
         install="curl -fsSL https://t3.codes/install.sh | sh   ·   brew install --cask t3-code   ·   npx t3@latest"),
    dict(id="orca", name="Orca", repo="stablyai/orca", kind="agent", license="MIT",
         description="تشغيل أسطول من البوتات (Claude Code، Codex…) باشتراكك الخاص — تطبيق سطح مكتب.",
         integration="catalog فقط (تطبيق مستقل) — يمكن الاتصال به عبر preset «مخصص» إذا وفّر API محلياً",
         install="brew install --cask stablyai/orca/orca"),
    dict(id="superpowers", name="superpowers", repo="obra/superpowers", kind="skill-pack", license="MIT",
         description="إطار مهارات ومنهجية تطوير فعّالة (brainstorming, TDD, systematic debugging…).",
         integration="skills: 7 مهارات مثبتة (حزمة superpowers)", install="npx skills add obra/superpowers"),
    dict(id="cli-anything", name="CLI-Anything / CLI-Hub", repo="HKUDS/CLI-Anything", kind="cli", license="Apache-2.0",
         description="تحويل أي برنامج إلى أداة agent-native عبر CLI/MCP — CLI-Hub لمئات الأدوات (ComfyUI, Blender…).",
         integration="skills: cli-hub-meta-skill + cli-anything-comfyui · قابل للتفويض بعد التثبيت",
         install="pip install cli-anything-hub   ثم   cli-hub install <name>"),
    dict(id="hallmark", name="hallmark", repo="Nutlope/hallmark", kind="skill-pack", license="MIT",
         description="مهارة تصميم ضد «الشكل الآلي» للواجهات (Claude Code/Cursor/Codex).",
         integration="skills: hallmark (SKILL.md + 100+ مرجع)", install="see repo"),
    dict(id="bughunter", name="Claude-BugHunter", repo="elementalsouls/Claude-BugHunter", kind="skill-pack", license="MIT",
         description="حزمة 85 مهارة لصيد الثغرات واختبار الاختراق المصرّح به.",
         integration="skills: bb-methodology + evidence-hygiene (بقية الحزمة في المستودع)", install="see INSTALL.md"),
    dict(id="magpie", name="magpie", repo="yetone/magpie", kind="service", license="MIT",
         description="بوابة محلية تجمع اشتراكاتك (Claude، ChatGPT، Copilot، GLM…) وتكشفها كـ API متوافق مع OpenAI/Anthropic/Gemini.",
         integration="provider preset «magpie» — api_base http://127.0.0.1:3425/v1 (يدعم tool calls)",
         install="curl -fsSL https://usemagpie.ai/install.sh | sh"),
    dict(id="claude-mem", name="claude-mem", repo="thedotmack/claude-mem", kind="cli", license="Apache-2.0",
         description="ذاكرة سياق دائمة عبر الجلسات لكل الوكلاء (MCP + CLI).",
         integration="catalog — ذاكرة Agent Studio المدمجة تغطي الحاجة الأساسية (memory.json)", install="npx claude-mem install"),
    dict(id="plannotator", name="plannotator", repo="backnotprop/plannotator", kind="framework", license="Apache-2.0",
         description="مساحة عمل لمراجعة خطط الوكلاء والتعليق عليها قبل التنفيذ.",
         integration="catalog — استخدم مهارة writing-plans لكتابة الخطة في ملف ثم راجعها", install="curl -fsSL https://plannotator.ai/install.sh | bash"),
    dict(id="agent-browser", name="agent-browser", repo="vercel-labs/agent-browser", kind="cli", license="Apache-2.0",
         description="أتمتة متصفح عبر CLI لوكلاء الـ AI.",
         integration="delegate: agent-browser <subcommand> (يتطلب AGENT_STUDIO_ENABLE_SHELL=1)",
         install="npm install -g agent-browser && agent-browser install"),
    dict(id="deeptutor", name="DeepTutor", repo="HKUDS/DeepTutor", kind="agent", license="Apache-2.0",
         description="نظام تعليمي مخصص مدى الحياة (DeepResearch + tutoring) بواجهة ويب وCLI.",
         integration="skills: deeptutor-cli — الوكيل يقرأ دليل CLI ويستخدمه عند التثبيت", install='pip install -U "deeptutor[full]"'),
    dict(id="minimind", name="MiniMind", repo="jingyaogong/minimind", kind="model", license="Apache-2.0",
         description="تدريب نموذج LLM صغير (64M) من الصفر في ساعتين — تعليمي.",
         integration="catalog — يحتاج GPU؛ انظر خارطة الطريق (ضبط النماذج)"),
    # --- services ----------------------------------------------------------------------
    dict(id="firecrawl", name="Firecrawl", repo="firecrawl/firecrawl", kind="service", license="AGPL-3.0",
         description="بنية معرفية تربط الوكلاء بالويب: زحف واستخراج وبحث.",
         integration="tools: firecrawl_scrape + firecrawl_search (FIRECRAWL_API_KEY) · بديل بدون مفتاح: read_url",
         install="pip install firecrawl-py   ·   مفتاح مجاني: https://firecrawl.dev"),
    # --- design / frontend skills ------------------------------------------------------
    dict(id="anthropics-skills", name="Agent Skills (Anthropic)", repo="anthropics/skills", kind="skill-pack", license="Apache-2.0",
         description="المستودع الرسمي لمهارات الوكلاء (document skills, skill-creator, mcp-builder…).",
         integration="skills: skill-creator · frontend-design · mcp-builder · webapp-testing"),
    dict(id="impeccable", name="impeccable", repo="pbakaus/impeccable", kind="skill-pack", license="Apache-2.0",
         description="مفردات التصميم لوكلاء البرمجة: صياغة، نقد، تدقيق، تحريك للواجهات.",
         integration="skills: impeccable (SKILL.md + 50 مرجعاً)"),
    dict(id="stitch-skills", name="Stitch Skills (Google)", repo="google-labs-code/stitch-skills", kind="skill-pack", license="Apache-2.0",
         description="مهارات للعمل مع خادم Stitch MCP لتصميم الواجهات وبناؤها (React, Remotion, shadcn…).",
         integration="skills: generate-design · design-md · enhance-prompt · remotion (تتطلب Stitch MCP لتنفيذ التصميم)"),
    dict(id="security-audit-skill", name="security-audit-skill (Cloudflare)", repo="cloudflare/security-audit-skill", kind="skill-pack", license="MIT",
         description="مهارة تدقيق أمني متعدد المراحل بنتائج قابلة للتحقق.",
         integration="skills: security-audit"),
    # --- SEO / social ------------------------------------------------------------------
    dict(id="claude-seo", name="claude-seo", repo="AgriciDaniel/claude-seo", kind="skill-pack", license="MIT",
         description="مهارة SEO شاملة: 29 مهارة فرعية + 20 وكيلاً (تقني، E-E-A-T، schema، GEО).",
         integration="skills: seo-audit · seo-content-brief · seo-agentic · seo-cluster"),
    dict(id="instagram-agent-skill", name="instagram-agent-skill", repo="Jakeschincariol/instagram-agent-skill", kind="skill-pack", license="MIT",
         description="13 مهارة لإدارة حساب Instagram (Reels، Captions، Viral research…).",
         integration="skills: ig-plan · ig-reel · ig-caption · ig-viral"),
    # --- media: editing / video-code frameworks ----------------------------------------
    dict(id="remotion", name="Remotion", repo="remotion-dev/remotion", kind="framework", license="see repo (Remotion License)",
         description="صناعة الفيديوهات برمجياً بـ React.",
         integration="skills: stitch/remotion + hyperframes/remotion-to-hyperframes — الوكيل يكتب كود Remotion؛ التشغيل يحتاج Node",
         install="npm i remotion @remotion/cli"),
    dict(id="hyperframes", name="HyperFrames", repo="heygen-com/hyperframes", kind="framework", license="Apache-2.0",
         description="محرر فيديو مفتوح المصدر يعمل بالـ HTML/CSS مع Claude Code/Codex — مهارات جاهزة.",
         integration="skills: hyperframes · hyperframes-cli · slideshow · media-use · remotion-to-hyperframes",
         install="npx skills add heygen-com/hyperframes"),
    dict(id="ffmpeg-skill", name="ffmpeg-skill", repo="kajisho5/ffmpeg-skill", kind="skill-pack", license="MIT",
         description="41 أداة FFmpeg بعقد مقروء آلياً + خادم MCP لمحرري الفيديو.",
         integration="skills: ffmpeg-skill + delegate: ffmpeg <args> (يتطلب AGENT_STUDIO_ENABLE_SHELL=1 وتثبيت ffmpeg)",
         install="نظامك: apt install ffmpeg / brew install ffmpeg"),
    dict(id="rea-video", name="rea-video", repo="JuneYaooo/rea-video", kind="skill-pack", license="Apache-2.0",
         description="هندسة عكسية لأي فيديو لقطة بلقطة (实拍/AI/كود) وكيفية إعادة إنتاجه.",
         integration="skills: rea-video"),
    dict(id="aftertake", name="aftertake", repo="ItsSNOWMOBILE/aftertake", kind="framework", license="MIT",
         description="استوديو فيديو AI مفتوح المصدر يعمل على GPU الخاص بك (ComfyUI + LTX-Video + MCP).",
         integration="catalog — شغّله محلياً ووجّه أداة comfyui_run إليه"),
    dict(id="oyama", name="Oyama AI Video Studio", repo="jamesk9526/Oyama-AI-Video-Studio", kind="framework", license="see repo",
         description="استوديو فيديو AI (TypeScript).",
         integration="catalog"),
    dict(id="comfyui", name="ComfyUI", repo="comfyanonymous/ComfyUI", kind="framework", license="GPL-3.0",
         description="واجهة عقدية لتشغيل نماذج الانتشار — تشغّل كل نماذج الصور/الفيديو في القائمة.",
         integration="tools: comfyui_run(workflow) — اضبط COMFYUI_URL (افتراضي http://127.0.0.1:8183)",
         install="git clone https://github.com/comfyanonymous/ComfyUI && cd ComfyUI && pip install -r requirements.txt"),
]

# kind: image | video · endpoints: provider -> slug (verified = taken from the repo README)
MEDIA_CATALOG: list[dict[str, Any]] = [
    dict(id="flux2", kind="image", name="FLUX.2", repo="black-forest-labs/flux2", license="Apache-2.0",
         vram="klein: 16–24GB · dev: 32GB+ · pro/flex: 64–80GB", local="diffusers / ComfyUI",
         endpoints={"bfl": ("flux-2-pro", False), "replicate": ("black-forest-labs/flux-2-pro", False), "fal": ("fal-ai/flux-2/pro", False)},
         note="BFL API: docs.bfl.ai"),
    dict(id="hunyuanimage-3", kind="image", name="HunyuanImage-3.0", repo="Tencent-Hunyuan/HunyuanImage-3.0", license="see repo (Tencent)",
         vram="80GB", local="ComfyUI / Transformers", endpoints={"replicate": ("tencent/hunyuan-image-3", False)}, note="API عبر Tencent Cloud"),
    dict(id="boogu-image", kind="image", name="Boogu-Image-0.1", repo="boogu-project/Boogu-Image", license="Apache-2.0",
         vram="32–80GB حسب الإعداد", local="ComfyUI", endpoints={}, note="محلي فقط"),
    dict(id="ernie-image", kind="image", name="ERNIE-Image", repo="baidu/ERNIE-Image", license="Apache-2.0",
         vram="انظر المستودع", local="ComfyUI · HF Space", endpoints={}, note="محلي فقط"),
    dict(id="omnigen2", kind="image", name="OmniGen2", repo="VectorSpaceLab/OmniGen2", license="Apache-2.0",
         vram="≈17GB (أقل مع CPU offload)", local="ComfyUI · diffusers · HF Space",
         endpoints={"replicate": ("vectorspacelab/omnigen2", False), "fal": ("fal-ai/omnigen2", False)}),
    dict(id="bagel", kind="image", name="BAGEL", repo="ByteDance-Seed/Bagel", license="Apache-2.0",
         vram="32GB+", local="ComfyUI · HF Space", endpoints={"replicate": ("bytedance/bagel", False)}),
    dict(id="wan2-1", kind="video", name="Wan2.1", repo="Wan-Video/Wan2.1", license="Apache-2.0",
         vram="8GB (1.3B) · 24GB+ (14B)", local="ComfyUI · diffusers",
         endpoints={"replicate": ("wan-video/wan-2.1-i2v-14-b", False), "fal": ("fal-ai/wan-i2v", False)}, note="Alibaba DashScope API أيضاً"),
    dict(id="ltx-video", kind="video", name="LTX-Video (13B)", repo="Lightricks/LTX-Video", license="Apache-2.0",
         vram="12–24GB", local="ComfyUI · diffusers",
         endpoints={"replicate": ("lightricks/ltx-video", True), "fal": ("fal-ai/ltx-video-13b-distilled/image-to-video", True)}),
    dict(id="hunyuanvideo", kind="video", name="HunyuanVideo", repo="Tencent-Hunyuan/HunyuanVideo", license="see repo (Tencent)",
         vram="60–80GB (أقل بـ FP8)", local="ComfyUI",
         endpoints={"replicate": ("zsxkib/hunyuan-video", True), "fal": ("fal-ai/hunyuan-video", False)}),
    dict(id="cogvideox", kind="video", name="CogVideoX-5B", repo="zai-org/CogVideo", license="Apache-2.0",
         vram="6–10GB", local="ComfyUI · diffusers · HF Space",
         endpoints={"replicate": ("zai-org/cogvideox-5b", False), "fal": ("fal-ai/cogvideox", False)}),
    dict(id="mochi", kind="video", name="Mochi 1", repo="genmoai/mochi", license="Apache-2.0",
         vram="60–80GB (20GB بتنفيذ محسّن)", local="ComfyUI",
         endpoints={"replicate": ("genmo/mochi-1", False), "fal": ("fal-ai/mochi-v1", False)}),
    dict(id="open-sora", kind="video", name="Open-Sora", repo="hpcaitech/Open-Sora", license="Apache-2.0",
         vram="انظر المستودع", local="PyTorch · HF Space", endpoints={}, note="محلي فقط"),
    dict(id="skyreels-v3", kind="video", name="SkyReels-V3", repo="SkyworkAI/SkyReels-V3", license="see repo",
         vram="24GB (FP8)", local="PyTorch · HF Space", endpoints={}, note="محلي فقط"),
]


def media_model(model_id: str) -> Optional[dict[str, Any]]:
    for entry in MEDIA_CATALOG:
        if entry["id"] == model_id or entry["name"].lower() == model_id.lower():
            return entry
    return None


# Delegate CLIs: binary, argument template, whether the task is split into separate argv tokens.
DELEGATES: dict[str, dict[str, Any]] = {
    "t3code": dict(binary="t3", template="{task}", split=False, cwd=None, timeout=600,
                   install="curl -fsSL https://t3.codes/install.sh | sh", repo="https://github.com/pingdotgg/t3code",
                   hint="coding-agent orchestrator — pass a self-contained task description"),
    "agent-browser": dict(binary="agent-browser", template="{task}", split=True, cwd=None, timeout=180,
                          install="npm install -g agent-browser && agent-browser install", repo="https://github.com/vercel-labs/agent-browser",
                          hint="browser automation — task = subcommand, e.g. 'open https://example.com' or 'snapshot'"),
    "ffmpeg": dict(binary="ffmpeg", template="-hide_banner -y {task}", split=True, cwd="files", timeout=300,
                   install="apt install ffmpeg  /  brew install ffmpeg", repo="https://github.com/kajisho5/ffmpeg-skill",
                   hint="video/audio processing — task = ffmpeg arguments (load the ffmpeg-skill first); runs inside the agent files folder"),
}
