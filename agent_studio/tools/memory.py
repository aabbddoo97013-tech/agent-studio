"""Persistent key/value memory stored in agent_workspace/memory.json (survives restarts)."""
from __future__ import annotations

import json
import re
import time
from datetime import datetime
from typing import Any

from .. import config
from . import Tool


def _load() -> dict[str, dict[str, Any]]:
    config.ensure_dirs()
    if not config.MEMORY_FILE.exists():
        return {}
    try:
        data = json.loads(config.MEMORY_FILE.read_text(encoding="utf-8") or "{}")
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def _save(data: dict[str, dict[str, Any]]) -> None:
    config.ensure_dirs()
    config.MEMORY_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _slug(text: str) -> str:
    words = re.findall(r"\w+", text.lower(), re.UNICODE)[:4]
    return "_".join(words) or f"note_{int(time.time())}"


def save_memory(content: str, key: str | None = None) -> str:
    if not content or not content.strip():
        return "ERROR: nothing to remember (empty content)."
    content = content.strip()
    k = (key or _slug(content)).strip().replace(" ", "_")[:60] or _slug(content)
    data = _load()
    existed = k in data
    data[k] = {"value": content, "saved_at": datetime.now().isoformat(timespec="seconds")}
    _save(data)
    verb = "Updated" if existed else "Saved"
    return f"{verb} memory '{k}': {content}  /  {'تم تحديث' if existed else 'تم حفظ'} الذاكرة."


def recall_memory(key: str | None = None) -> str:
    data = _load()
    if not data:
        return "Memory is empty. / الذاكرة فارغة."
    if key and key.strip():
        needle = key.strip().lower()
        matches = {k: v for k, v in data.items() if needle in k.lower() or needle in str(v.get("value", "")).lower()}
        if not matches:
            return f"No memory matches '{key}'. / لا توجد ذاكرة مطابقة."
    else:
        matches = data
    lines = [f"- **{k}**: {v.get('value', '')}  _(saved {str(v.get('saved_at', ''))[:10]})_" for k, v in matches.items()]
    return f"Memories ({len(matches)}):\n" + "\n".join(lines)


def forget_memory(key: str) -> str:
    data = _load()
    k = key.strip()
    if k in data:
        del data[k]
        _save(data)
        return f"Forgot memory '{k}'. / تم نسيان الذاكرة."
    matches = [kk for kk in data if k.lower() in kk.lower()]
    if len(matches) == 1:
        del data[matches[0]]
        _save(data)
        return f"Forgot memory '{matches[0]}'. / تم نسيان الذاكرة."
    return f"No memory named '{key}' to forget. / لا توجد ذاكرة بهذا الاسم."


SAVE_MEMORY_TOOL = Tool(
    name="save_memory",
    description=(
        "Store a fact about the user or the task for future conversations (persistent). "
        "'key' is optional and auto-generated. / احفظ معلومة في الذاكرة الدائمة."
    ),
    parameters={
        "type": "object",
        "properties": {
            "content": {"type": "string", "description": "The fact to remember, e.g. 'prefers Arabic answers'."},
            "key": {"type": "string", "description": "Optional short key, e.g. 'favourite_colour'."},
        },
        "required": ["content"],
    },
    func=save_memory,
    category="memory",
)
RECALL_MEMORY_TOOL = Tool(
    name="recall_memory",
    description="Recall stored memories — all of them, or only those matching a key/keyword. / استرجع من الذاكرة.",
    parameters={
        "type": "object",
        "properties": {"key": {"type": "string", "description": "Optional keyword to filter memories."}},
    },
    func=recall_memory,
    category="memory",
)
FORGET_MEMORY_TOOL = Tool(
    name="forget_memory",
    description="Delete a stored memory by key. / احذف من الذاكرة.",
    parameters={
        "type": "object",
        "properties": {"key": {"type": "string", "description": "Key of the memory to delete."}},
        "required": ["key"],
    },
    func=forget_memory,
    category="memory",
)

__all__ = ["save_memory", "recall_memory", "forget_memory", "SAVE_MEMORY_TOOL", "RECALL_MEMORY_TOOL", "FORGET_MEMORY_TOOL"]
