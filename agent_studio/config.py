"""Central configuration: paths, defaults, LLM provider presets, runtime keys/settings."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

APP_NAME = "Agent Studio"
VERSION = "0.2.0"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_DIR = PROJECT_ROOT / "agent_workspace"
FILES_DIR = WORKSPACE_DIR / "files"          # sandbox for the file tools
MEDIA_DIR = FILES_DIR / "media"              # generated images / videos
MEMORY_FILE = WORKSPACE_DIR / "memory.json"  # persistent key/value memory
SKILLS_DIR = PROJECT_ROOT / "skills"         # vendored Agent Skills (see scripts/fetch_skills.py)

DEFAULT_TIMEZONE = "Africa/Algiers"
DEFAULT_CITY = "Tizi Ouzou"

TOOL_TIMEOUT_SECONDS = 25.0
HTTP_TIMEOUT_SECONDS = 12.0
USER_AGENT = "AgentStudio/0.2 (educational demo; https://github.com/KalyanKS-NLP/llm-engineer-toolkit)"

#: API keys pasted in the UI live here for the session only (never persisted). Env vars win if set.
RUNTIME_KEYS: dict[str, str] = {}
#: UI-controlled tool defaults (media model/provider). Tools read these at call time.
SETTINGS: dict[str, Any] = {
    "image_model": "auto",
    "video_model": "auto",
    "media_provider": "auto",
    "skills_enabled": True,
}


def get_key(*names: str) -> Optional[str]:
    """First non-empty value among env vars / runtime keys / ``st.secrets``, in order.

    ``st.secrets`` covers Streamlit Community Cloud's «Secrets» (the ``[secrets]`` TOML file), so a
    deployed app can keep ``DEEPSEEK_API_KEY`` or ``APP_PASSWORD`` out of the repository.
    """
    secrets: dict[str, Any] = {}
    try:  # pragma: no cover - needs a Streamlit runtime with secrets.toml
        import streamlit as st

        secrets = dict(st.secrets)  # type: ignore[arg-type]
    except Exception:  # noqa: BLE001 - bare mode / no secrets file
        secrets = {}
    for name in names:
        value = os.getenv(name) or RUNTIME_KEYS.get(name) or secrets.get(name)
        if value:
            return str(value).strip()
    return None


def shell_delegation_enabled() -> bool:
    return os.getenv("AGENT_STUDIO_ENABLE_SHELL", "").strip() in ("1", "true", "yes")


def allow_private_urls() -> bool:
    return os.getenv("AGENT_STUDIO_ALLOW_PRIVATE_URLS", "").strip() in ("1", "true", "yes")


# Each preset is expressed in LiteLLM's model notation so one code path serves all.
PROVIDER_PRESETS: dict[str, dict[str, Any]] = {
    "demo": {
        "label": "🧪 وضع تجريبي (بدون مفتاح API)",
        "model": "demo-brain-v1",
        "requires_key": False,
        "needs_api_base": False,
        "api_base": "",
        "key_env": "",
        "key_url": "",
    },
    "deepseek": {
        "label": "🐋 DeepSeek — ذكي ورخيص · يدعم الأدوات",
        "model": "deepseek/deepseek-chat",
        "requires_key": True,
        "needs_api_base": False,
        "api_base": "https://api.deepseek.com",
        "key_env": "DEEPSEEK_API_KEY",
        "key_url": "https://platform.deepseek.com/api_keys",
        "hint": "deepseek-chat (V3) للسرعة · deepseek-reasoner (R1) للتفكير العميق — بدّله في حقل النموذج",
    },
    "groq": {
        "label": "⚡ Groq — سريع ومجاني",
        "model": "groq/llama-3.3-70b-versatile",
        "requires_key": True,
        "needs_api_base": False,
        "api_base": "",
        "key_env": "GROQ_API_KEY",
        "key_url": "https://console.groq.com/keys",
    },
    "gemini": {
        "label": "Google Gemini",
        "model": "gemini/gemini-2.5-flash",
        "requires_key": True,
        "needs_api_base": False,
        "api_base": "",
        "key_env": "GEMINI_API_KEY",
        "key_url": "https://aistudio.google.com/apikey",
    },
    "openai": {
        "label": "OpenAI",
        "model": "gpt-4o-mini",
        "requires_key": True,
        "needs_api_base": False,
        "api_base": "",
        "key_env": "OPENAI_API_KEY",
        "key_url": "https://platform.openai.com/api-keys",
    },
    "openrouter": {
        "label": "OpenRouter — مئات النماذج",
        "model": "openrouter/openai/gpt-4o-mini",
        "requires_key": True,
        "needs_api_base": False,
        "api_base": "",
        "key_env": "OPENROUTER_API_KEY",
        "key_url": "https://openrouter.ai/keys",
    },
    "magpie": {
        "label": "🧠 magpie — بوابة اشتراكاتك المحلية",
        "model": "openai/deepseek/deepseek-v4-pro",
        "requires_key": False,
        "needs_api_base": False,
        "api_base": "http://127.0.0.1:3425/v1",
        "key_env": "",
        "key_url": "https://github.com/yetone/magpie",
        "default_key": "magpie",
        "hint": "mgpie gateway speaks OpenAI Chat + tool calls on 127.0.0.1:3425 · model = provider/model from `magpie` list",
    },
    "ollama": {
        "label": "Ollama — نموذج محلي على جهازك",
        "model": "ollama/llama3.2",
        "requires_key": False,
        "needs_api_base": True,
        "api_base": "http://localhost:11434",
        "key_env": "",
        "key_url": "https://ollama.com",
    },
    "custom": {
        "label": "مخصص — أي API متوافق مع OpenAI",
        "model": "openai/my-model",
        "requires_key": False,
        "needs_api_base": True,
        "api_base": "http://localhost:8000/v1",
        "key_env": "CUSTOM_API_KEY",
        "key_url": "",
    },
}


def ensure_dirs() -> None:
    """Create the agent workspace directories if missing."""
    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    FILES_DIR.mkdir(parents=True, exist_ok=True)
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)


def env_key(name: Optional[str]) -> Optional[str]:
    return os.getenv(name) if name else None
