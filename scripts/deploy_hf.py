#!/usr/bin/env python3
"""Deploy Agent Studio to a Hugging Face Space (Streamlit SDK) → a permanent link usable from any phone.

    HF_TOKEN=hf_xxx python scripts/deploy_hf.py                 # private space  <user>/agent-studio
    HF_TOKEN=hf_xxx python scripts/deploy_hf.py --public        # anyone with the link can open it
    HF_TOKEN=hf_xxx python scripts/deploy_hf.py --secret GROQ_API_KEY=gsk_...   # set a Space secret

The token only needs the "Write" role on your account; delete it afterwards if you like.
Nothing from .git / caches / .env is uploaded. The Space README gets the HF frontmatter prepended.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDE_DIRS = {".git", "__pycache__", ".pytest_cache", ".venv", "node_modules", ".ruff_cache", ".mypy_cache"}
EXCLUDE_FILES = {".env", "agent-studio.zip", "secrets.toml"}

FRONTMATTER = """---
title: Agent Studio · وكيل الذكاء الاصطناعي
emoji: 🤖
colorFrom: indigo
colorTo: purple
sdk: docker
app_port: 8501
pinned: false
short_description: وكيل ينفّذ المهام عبر 25 أداة و47 مهارة — يعمل بدون مفتاح، ومع DeepSeek عند إضافة المفتاح
---

> 📱 **هذه نسخة منشورة من Agent Studio** — الواجهة عربية، اختر «💬 المحادثة» وابدأ. للمحادثة الحرة أضف مفتاحك من القائمة الجانبية (≈) ← المزوّد «DeepSeek».
> المفتاح يُحفظ لجلسة فقط؛ للتثبيت ضعه في Settings → Variables and secrets (Space خاص).
> للتثبيت كتطبيق: ⋮ ← «إضافة إلى الشاشة الرئيسية».

"""

# Hugging Face runs the container as uid 1000; the app writes to agent_workspace/, so it must own it.
DOCKERFILE = """FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential curl && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -m -u 1000 user && mkdir -p /app/agent_workspace/files/media && chown -R user:user /app
USER user
ENV HOME=/home/user STREAMLIT_SERVER_HEADLESS=true STREAMLIT_SERVER_ADDRESS=0.0.0.0 STREAMLIT_SERVER_PORT=8501 PYTHONUNBUFFERED=1
EXPOSE 8501
HEALTHCHECK CMD curl -f http://localhost:8501/_stcore/health || exit 1
CMD ["streamlit", "run", "app.py", "--server.address", "0.0.0.0", "--server.port", "8501", "--server.headless", "true", "--browser.gatherUsageStats", "false"]
"""


def stage() -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="agent-studio-hf-"))
    for path in ROOT.rglob("*"):
        rel = path.relative_to(ROOT)
        if any(part in EXCLUDE_DIRS for part in rel.parts) or path.name in EXCLUDE_FILES:
            continue
        if path.is_file() and not (rel.parts[0] == "agent_workspace" and path.name != ".gitkeep"):
            dest = tmp / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)
    (tmp / "agent_workspace" / "files" / "media").mkdir(parents=True, exist_ok=True)
    readme = tmp / "README.md"
    body = readme.read_text(encoding="utf-8") if readme.exists() else "# Agent Studio\n"
    readme.write_text(FRONTMATTER + body, encoding="utf-8")
    (tmp / "Dockerfile").write_text(DOCKERFILE, encoding="utf-8")
    for junk in ("tests", "run.sh"):
        target = tmp / junk
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()
    return tmp


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", default="agent-studio", help="Space name (default: agent-studio)")
    ap.add_argument("--public", action="store_true", help="anyone with the link can open the app")
    ap.add_argument("--secret", action="append", default=[], metavar="KEY=VALUE", help="Space secret (repeatable)")
    ap.add_argument("--dry-run", action="store_true", help="only build the upload folder and print what would be sent")
    args = ap.parse_args()


    folder = stage()
    files = sum(1 for p in folder.rglob("*") if p.is_file())
    size = sum(p.stat().st_size for p in folder.rglob("*") if p.is_file()) / 1e6
    print(f"staged {files} files ({size:.1f} MB) in {folder}")
    if args.dry_run:
        print((folder / "README.md").read_text(encoding="utf-8")[:600])
        return 0

    token = os.environ.get("HF_TOKEN", "").strip()
    if not token:
        print("ERROR: set HF_TOKEN (huggingface.co → Settings → Access Tokens → Create new token → role Write).", file=sys.stderr)
        return 2

    from huggingface_hub import HfApi

    api = HfApi(token=token)
    user = api.whoami()["name"]
    repo_id = f"{user}/{args.name}"
    api.create_repo(repo_id=repo_id, repo_type="space", space_sdk="docker", private=not args.public, exist_ok=True)
    for kv in args.secret:
        key, _, value = kv.partition("=")
        api.add_space_secret(repo_id=repo_id, key=key.strip(), value=value.strip())
    api.upload_folder(repo_id=repo_id, repo_type="space", folder_path=str(folder),
                      commit_message="Agent Studio: 25 tools · 47 skills · GHOST footprint · n8n/Supabase", ignore_patterns=["*.pyc"])
    shutil.rmtree(folder, ignore_errors=True)
    print(f"\n✅ Space: https://huggingface.co/spaces/{repo_id}")
    print(f"   البناء (build) يستغرق 3–8 دقائق أول مرة — تابع التقدم في تبويب «Building» في صفحة الـ Space.")
    print(f"📱 الرابط الدائم (يفتح من أي هاتف): https://{user}-{args.name}.hf.space")
    print("   أول تشغيل يستغرق 2–5 دقائق (تثبيت المتطلبات)، بعدها يعمل فوراً. يصمت بعد 48 ساعة بدون استخدام ويستيقظ عند أول زيارة.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
