"""File tools confined to the agent workspace folder (no path escapes)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from .. import config
from . import Tool

_MAX_READ = 6000


def _safe_path(filename: str) -> Path:
    name = Path(str(filename or "")).name.strip()
    if not name or name.startswith(".") or name in ("..", "."):
        raise ValueError(f"invalid file name: {filename!r}")
    return config.FILES_DIR / name


def list_files() -> str:
    config.ensure_dirs()
    files = sorted((p for p in config.FILES_DIR.iterdir() if p.is_file()), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        return "The agent workspace has no files yet. / لا توجد ملفات في مساحة العمل بعد."
    lines = [
        f"- {p.name}  ({p.stat().st_size} bytes, {datetime.fromtimestamp(p.stat().st_mtime):%Y-%m-%d %H:%M})"
        for p in files
    ]
    return f"Files in workspace ({len(files)}):\n" + "\n".join(lines)


def read_file(filename: str) -> str:
    try:
        path = _safe_path(filename)
    except ValueError as exc:
        return f"ERROR: {exc}"
    if not path.exists():
        return f"ERROR: file not found: '{path.name}'. Use list_files to see what exists."
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return f"ERROR: '{path.name}' is not a UTF-8 text file."
    truncated = len(text) > _MAX_READ
    body = text[:_MAX_READ] + ("\n…[truncated]" if truncated else "")
    return f"--- {path.name} ({path.stat().st_size} bytes) ---\n{body}"


def write_file(filename: str, content: str = "") -> str:
    try:
        path = _safe_path(filename)
    except ValueError as exc:
        return f"ERROR: {exc}"
    config.ensure_dirs()
    content = content or ""
    path.write_text(content, encoding="utf-8")
    return (
        f"Saved '{path.name}' ({path.stat().st_size} bytes, {len(content.splitlines())} lines) "
        f"to the agent workspace. / تم حفظ الملف."
    )


LIST_FILES_TOOL = Tool(
    name="list_files",
    description="List the files in the agent workspace with size and modification time. / اعرض الملفات.",
    parameters={"type": "object", "properties": {}},
    func=list_files,
    category="files",
)
READ_FILE_TOOL = Tool(
    name="read_file",
    description="Read a UTF-8 text file from the agent workspace and return its content. / اقرأ ملفاً.",
    parameters={
        "type": "object",
        "properties": {"filename": {"type": "string", "description": "File name, e.g. 'notes.md'."}},
        "required": ["filename"],
    },
    func=read_file,
    category="files",
)
WRITE_FILE_TOOL = Tool(
    name="write_file",
    description=(
        "Create or overwrite a UTF-8 text file in the agent workspace (the user can download it from the UI). "
        "/ أنشئ ملفاً نصياً."
    ),
    parameters={
        "type": "object",
        "properties": {
            "filename": {"type": "string", "description": "File name with extension, e.g. 'notes.md', 'data.csv'."},
            "content": {"type": "string", "description": "Full text content of the file."},
        },
        "required": ["filename", "content"],
    },
    func=write_file,
    category="files",
)

__all__ = ["list_files", "read_file", "write_file", "LIST_FILES_TOOL", "READ_FILE_TOOL", "WRITE_FILE_TOOL"]
