---
name: fooocus
description: Run Fooocus (local SDXL image generator, 4GB VRAM) on the user's own GPU machine and generate images from Agent Studio through Fooocus-API. Use when the user asks about Fooocus, local Midjourney alternatives, or generate_image fails because no hosted provider is configured.
---

# Fooocus — local image generation without the complexity

Fooocus (lllyasviel/Fooocus, GPL-3.0) wraps Stable Diffusion XL with prompt expansion and
sensible presets: the user types a prompt, picks a style, and gets a 1024px image. It is the
simplest "Midjourney-like" local option and runs on a 4GB GPU (Minimal mode).

> Status: upstream development is dormant (last substantive commits 2024–2025). It still works;
> for active development point the user to ComfyUI (`comfyui_run` tool) instead.

## Install (on the GPU machine — not inside this sandbox)

```bash
git clone https://github.com/lllyasviel/Fooocus
cd Fooocus
python launch.py            # first run downloads the default SDXL checkpoint (~6GB)
```

## Use it from Agent Studio

`generate_image(provider="fooocus", prompt=..., negative_prompt=..., width=, height=, seed=)`
talks to **Fooocus-API** (mrhan1993/Fooocus-API, FastAPI wrapper, default port 8886):

```bash
git clone https://github.com/mrhan1993/Fooocus-API
cd Fooocus-API
python main.py -p 8886      # then set FOOOCUS_API_URL=http://127.0.0.1:8886 in .env / sidebar keys
```

The adapter posts to `POST /api/v1/generation/text-to-image` with
`{"prompt", "negative_prompt", "image_number": 1, "image_seed": -1, "async_process": false}`
and expects `{"task_result": "success", "images": [{"url": "..."}]}`. The first image is saved
to the agent workspace and shown in the chat. If the user runs plain Fooocus (no API wrapper),
tell them to install Fooocus-API — the Gradio UI has no REST endpoint.

## Gotchas

- Fooocus needs a GPU; CPU generation takes minutes per image. This sandbox has no GPU.
- Styles: "Fooocus V2", "Fooocus Enhance", "Fooocus Sharp", "Sai Anime", "Photographic"… — the
  adapter currently sends no style (default "Fooocus V2"); for styles use ComfyUI workflows.
- `aspect_ratios_selection` is set from width*height (`1152*896`, `896*1152`, `1024*1024`…).
- Models: default Juggernaut XL; other SDXL checkpoints go in `Fooocus/models/checkpoints/`.
