"""Central configuration: paths, defaults and LLM provider presets."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

APP_NAME = "Agent Studio"
VERSION = "0.1.0"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_DIR = PROJECT_ROOT / "agent_workspace"
FILES_DIR = WORKSPACE_DIR / "files"          # sandbox for the file tools
MEMORY_FILE = WORKSPACE_DIR / "memory.json"  # persistent key/value memory

DEFAULT_TIMEZONE = "Africa/Algiers"
DEFAULT_CITY = "Tizi Ouzou"

TOOL_TIMEOUT_SECONDS = 25.0
HTTP_TIMEOUT_SECONDS = 12.0
USER_AGENT = "AgentStudio/0.1 (educational demo; https://github.com/KalyanKS-NLP/llm-engineer-toolkit)"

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


def env_key(name: Optional[str]) -> Optional[str]:
    return os.getenv(name) if name else None
