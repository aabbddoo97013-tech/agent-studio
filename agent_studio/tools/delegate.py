"""Delegate a task to an external agent CLI (t3code, agent-browser, ffmpeg…) on the host machine.

Security: disabled unless the environment variable ``AGENT_STUDIO_ENABLE_SHELL=1`` is set, and only the
allow-listed binaries in ``catalog.DELEGATES`` can run (no free-form shell strings).
"""
from __future__ import annotations

import shutil
import shlex
import subprocess
from typing import Any

from .. import config
from ..catalog import DELEGATES
from . import Tool


def delegate(agent: str, task: str, timeout: int | None = None) -> str:
    """Run an allow-listed external CLI (see catalog.DELEGATES) with the user's task; never a free-form shell."""
    spec: dict[str, Any] | None = DELEGATES.get(agent)
    if spec is None:
        return f"ERROR: unknown agent '{agent}'. Delegatable: {', '.join(DELEGATES)}."
    if not config.shell_delegation_enabled():
        return (
            f"ERROR: shell delegation is disabled, so `{spec['binary']}` was not run. "
            f"Enable it with AGENT_STUDIO_ENABLE_SHELL=1 (only on your own machine), install the tool first "
            f"({spec['install']}) — {spec['hint']}."
        )
    binary = shutil.which(spec["binary"])
    if not binary:
        return f"ERROR: `{spec['binary']}` is not installed on this machine. Install: {spec['install']} ({spec['repo']})."
    argv = [binary] + list(spec.get("args", [])) + (
        shlex.split(spec["template"].replace("{task}", task)) if spec["split"] else [spec["template"].replace("{task}", task)]
    )
    cwd = config.FILES_DIR if spec.get("cwd") == "files" else (config.PROJECT_ROOT if spec.get("cwd") else None)
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout or spec.get("timeout", 180), cwd=cwd)  # noqa: S603
    except subprocess.TimeoutExpired:
        return f"ERROR: `{spec['binary']}` timed out after {timeout or spec.get('timeout', 180)}s."
    except OSError as exc:
        return f"ERROR: cannot start `{spec['binary']}`: {exc}"
    out, err = proc.stdout[-4000:], proc.stderr[-2000:]
    return f"$ {' '.join(argv[:3])}{' …' if len(argv) > 3 else ''}\nexit code {proc.returncode}\n\n--- stdout ---\n{out}" + (f"\n--- stderr ---\n{err}" if err.strip() else "")


DELEGATE_TOOL = Tool(
    name="delegate",
    description=(
        "Delegate a self-contained task to an external agent CLI installed on the user's machine: "
        "'t3code' (coding agent: Claude Code/Codex…), 'cline' / 'cline-plan' (autonomous coding agent — act / plan only), "
        "'agent-browser' (browser automation subcommand), 'ffmpeg' (arguments). Only works when the host enabled "
        "AGENT_STUDIO_ENABLE_SHELL=1. / فوّض مهمة لوكيل خارجي."
    ),
    parameters={
        "type": "object",
        "properties": {
            "agent": {"type": "string", "enum": list(DELEGATES)},
            "task": {"type": "string", "description": "Task description (t3code, cline) or CLI arguments (agent-browser, ffmpeg)."},
            "timeout": {"type": "integer", "description": "Seconds to wait (default per agent)."},
        },
        "required": ["agent", "task"],
    },
    func=delegate,
    category="agents",
    timeout=900,
)

__all__ = ["delegate", "DELEGATE_TOOL"]
