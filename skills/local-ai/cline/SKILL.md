---
name: cline
description: Cline (autonomous coding agent — VS Code/JetBrains extension or CLI, Apache-2.0) delegated from Agent Studio with the delegate tool ('cline' acts, 'cline-plan' only plans). Use when the user wants an AI pair-programmer to modify a codebase, asks about Cline, or needs headless coding runs.
---

# Cline — autonomous coding agent (CLI)

Cline (cline/cline, Apache-2.0) reads a codebase, edits files, runs terminal commands and
iterates until a task is done — in VS Code/JetBrains, as an SDK, or headless from the CLI.
The CLI runs headless automatically when stdout is captured (which is how `delegate` runs it).

## Install & auth (user's machine)

```bash
npm i -g cline
cline auth            # Cline Provider, ClinePass, or your own key (Anthropic/OpenAI/OpenRouter/Ollama…)
cline --help
```

## Delegate from Agent Studio

Requires `AGENT_STUDIO_ENABLE_SHELL=1` (opt-in) and `cline` on PATH.

- `delegate(agent="cline-plan", task="…")` → runs `cline -p "…"` in **Plan mode**: analyses the
  agent workspace (`agent_workspace/files`) and returns a plan **without modifying files**.
  Prefer this first for anything non-trivial.
- `delegate(agent="cline", task="…")` → `cline "…"`: acts immediately. Upstream `--auto-approve`
  defaults to **true**, so it can edit files and execute commands inside that working directory.

Task text should be self-contained: goal, files involved, constraints, how to verify (tests).

## CLI reference (from docs.cline.bot/cli)

```
cline "task"                         one-shot task (headless when piped/captured)
cline -p "task"                      plan mode
cline --json "task"                  newline-delimited JSON; final answer in the `run_result` line
cline --auto-approve false "task"    ask before each tool (interactive only)
cline -m <model> -P <provider>       override model/provider
cline -t 600 "task"                  timeout in seconds
cat diff | cline "review"            pipe context on stdin
```

## Gotchas

- No built-in allow/deny list for shell commands — use Plan mode for safety or a PreToolUse hook.
- Work inside the agent files folder; for a real repo, run Cline there directly (or symlink it).
- Costs tokens on the user's provider; mention this before long autonomous runs.
