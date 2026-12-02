---
name: ollama
description: Run local LLMs with Ollama (Llama, Qwen, Gemma, DeepSeek, gpt-oss, Kimi, GLM…) and plug them into Agent Studio as the «ollama» provider preset (no API key, works offline). Use when the user wants a free/offline model, asks about Ollama, or has no cloud API key.
---

# Ollama — local models as the agent's brain

Ollama (ollama/ollama, MIT) serves open-weight models on an OpenAI-compatible endpoint
(`http://localhost:11434/v1`) with tool-calling support on recent models. Agent Studio talks
to it through LiteLLM using the **ollama** provider preset — no key needed.

## Install (user's machine; macOS/Linux/Windows)

```bash
curl -fsSL https://ollama.com/install.sh | sh        # or the macOS/Windows app
ollama pull qwen3:8b        # pick a model that supports tools (Qwen3, Llama 3.1+, Gemma 3, gpt-oss:20b…)
ollama serve                # usually already running
```

## Use it from Agent Studio

1. Sidebar → provider **«Ollama — نموذج محلي على جهازك»**, api_base `http://localhost:11434`.
2. Model field = `ollama/<tag>`, e.g. `ollama/qwen3:8b`, `ollama/gemma3:12b`, `ollama/gpt-oss:20b`.
3. Talk to the agent — the full tool loop (calculator, files, web…) runs through the local model.

## Picking a model

| Hardware | Suggested tags | Notes |
|---|---|---|
| 8 GB RAM | `qwen3:4b`, `gemma3:4b`, `llama3.2:3b` | small models often skip tool calls; test with «احسب 12*12» |
| 16 GB RAM | `qwen3:8b`, `gemma3:12b`, `gpt-oss:20b` | good tool-calling |
| 32 GB+ / GPU | `qwen3:30b-a3b`, `gpt-oss:120b`, `deepseek-v3.1:397b` (MoE) | best quality |

## Gotchas

- Tool calling needs a model that supports it; if the agent answers instead of calling tools,
  try `qwen3:8b` or newer, or set the model to a tool-capable tag.
- Ollama must listen on the same host the app runs on; in Docker set `OLLAMA_HOST=0.0.0.0`.
- `ollama list`, `ollama ps`, `ollama rm <tag>` manage models; `ollama show <tag>` prints capabilities.
