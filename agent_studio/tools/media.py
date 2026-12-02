"""Image & video generation through hosted APIs (Replicate · fal.ai · BFL) or a local ComfyUI.

None of the models in ``catalog.MEDIA_CATALOG`` can run inside this app (they need 16–80GB of VRAM),
so generation is delegated to a provider that hosts them, or to a ComfyUI server *you* run on a GPU
machine.  Tools return ``{"text": ..., "files": [...]}``; the registry turns that into the LLM text
plus UI attachments (see tools/__init__.py).
"""
from __future__ import annotations

import base64
import json
import mimetypes
import time
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests

from .. import config
from ..catalog import MEDIA_CATALOG, media_model
from . import Tool

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO_EXTS = {".mp4", ".webm", ".mov", ".gif"}
POLL_IMAGE, POLL_VIDEO, POLL_COMFY = 180, 480, 900
_HEADERS = {"User-Agent": config.USER_AGENT}


class MediaError(RuntimeError):
    pass


# ----------------------------------------------------------------------------- helpers
def provider_keys() -> dict[str, str | None]:
    return {
        "replicate": config.get_key("REPLICATE_API_TOKEN"),
        "fal": config.get_key("FAL_KEY", "FAL_API_KEY"),
        "bfl": config.get_key("BFL_API_KEY"),
        "comfyui": config.get_key("COMFYUI_URL"),
        "fooocus": config.get_key("FOOOCUS_API_URL"),
    }


def available_providers() -> list[str]:
    return [p for p, v in provider_keys().items() if v]


def _no_provider_text(kind: str) -> str:
    ar = "صورة" if kind == "image" else "فيديو"
    return (
        f"No media provider configured — cannot generate the {kind} here (these models need a GPU with 16–80GB VRAM).\n"
        f"لا يوجد مزوّد وسائط مُهيّأ — لا يمكن توليد {ar} بدون أحد الخيارات التالية:\n"
        "1) Replicate  → set REPLICATE_API_TOKEN (https://replicate.com) — hosts FLUX.2, Wan, LTX-Video, HunyuanVideo, CogVideoX, Mochi…\n"
        "2) fal.ai     → set FAL_KEY (https://fal.ai)\n"
        "3) BFL API    → set BFL_API_KEY (https://docs.bfl.ai) for FLUX.2\n"
        "4) ComfyUI    → run ComfyUI on a GPU machine and set COMFYUI_URL (default http://127.0.0.1:8183) — runs ALL the open models locally\n"
        "5) Fooocus    → run Fooocus-API on a GPU machine (default http://127.0.0.1:8886) and set FOOCUS_API_URL — simplest local SDXL\n"
        "Keys can be pasted in the sidebar («مفاتيح إضافية») or put in .env."
    )


def _pick(kind: str, model: str | None, provider: str | None) -> tuple[dict[str, Any], str]:
    entry = media_model(model) if model and model != "auto" else None
    if entry is None:
        default = config.SETTINGS.get(f"{kind}_model", "auto")
        entry = media_model(default) if default and default != "auto" else None
    if entry is None:
        entry = next((e for e in MEDIA_CATALOG if e["kind"] == kind and e["endpoints"]), None)
    if entry is None:
        raise MediaError(f"no hosted {kind} model in the catalogue.")

    wanted = provider and provider != "auto"
    candidates: list[str] = []
    if wanted:
        candidates.append(provider)
    else:
        pref = config.SETTINGS.get("media_provider")
        if pref and pref != "auto":
            candidates.append(pref)
        candidates.extend(available_providers())
    keys = provider_keys()
    for p in candidates:
        if p == "comfyui" and keys["comfyui"]:
            return entry, p
        if entry["endpoints"].get(p) and keys.get(p):
            return entry, p
    if not available_providers():
        raise MediaError(_no_provider_text(kind))
    raise MediaError(
        f"model '{entry['name']}' has no endpoint for the configured providers {available_providers()}. "
        f"Pass provider= ({', '.join(entry['endpoints']) or 'none hosted'}) or use comfyui_run with a workflow."
    )


def _image_reference(image: str) -> tuple[str, str]:
    """Return ('url', url) or ('data', dataURI) for an http URL or a workspace file name."""
    if image.startswith(("http://", "https://")):
        return "url", image
    for folder in (config.FILES_DIR, config.MEDIA_DIR):
        p = folder / Path(image).name
        if p.is_file():
            mime = mimetypes.guess_type(p.name)[0] or "image/png"
            return "data", f"data:{mime};base64,{base64.b64encode(p.read_bytes()).decode()}"
    raise MediaError(f"image '{image}' is neither a URL nor a file in the agent workspace.")


def _urls(output: Any) -> list[str]:
    if isinstance(output, str):
        return [output] if output.startswith(("http://", "https://", "data:")) else []
    if isinstance(output, list):
        return [u for item in output for u in _urls(item)]
    if isinstance(output, dict):
        for key in ("video", "videos", "images", "image", "output", "sample", "result", "url", "uri", "file"):
            if output.get(key) is not None:
                found = _urls(output[key])
                if found:
                    return found
        for value in output.values():
            found = _urls(value)
            if found:
                return found
    if hasattr(output, "url"):
        return [str(output.url)]
    return []


def _download(url: str) -> tuple[bytes, str]:
    r = requests.get(url, headers=_HEADERS, timeout=180)
    r.raise_for_status()
    return r.content, r.headers.get("content-type", "").split(";")[0].strip().lower()


def _ext_for(ctype: str, url: str, kind: str) -> str:
    ext = Path(urlparse(url).path).suffix.lower()
    if ext in IMAGE_EXTS | VIDEO_EXTS:
        return ext
    guessed = mimetypes.guess_extension(ctype) if ctype else None
    if guessed in IMAGE_EXTS | VIDEO_EXTS:
        return guessed  # type: ignore[return-value]
    return ".png" if kind == "image" else ".mp4"


def _save(url: str, kind: str, model_id: str) -> Path:
    data, ctype = _download(url)
    config.ensure_dirs()
    path = config.MEDIA_DIR / f"{int(time.time())}_{model_id}_{uuid.uuid4().hex[:6]}{_ext_for(ctype, url, kind)}"
    path.write_bytes(data)
    return path


# ----------------------------------------------------------------------------- providers
def _replicate(endpoint: str, payload: dict[str, Any], poll: int) -> Any:
    key = config.get_key("REPLICATE_API_TOKEN")
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    r = requests.post(f"https://api.replicate.com/v1/models/{endpoint}/predictions", json={"input": payload}, headers=headers, timeout=60)
    if r.status_code >= 400:
        raise MediaError(f"Replicate {r.status_code}: {r.text[:300]}")
    pred = r.json()
    get_url = (pred.get("urls") or {}).get("get") or f"https://api.replicate.com/v1/predictions/{pred.get('id')}"
    deadline = time.time() + poll
    while time.time() < deadline:
        g = requests.get(get_url, headers={"Authorization": f"Bearer {key}"}, timeout=60).json()
        status = g.get("status")
        if status == "succeeded":
            return g.get("output")
        if status in ("failed", "canceled"):
            raise MediaError(f"Replicate prediction {status}: {g.get('error')}")
        time.sleep(3)
    raise MediaError("Replicate prediction timed out.")


def _fal(endpoint: str, payload: dict[str, Any], poll: int) -> Any:
    key = config.get_key("FAL_KEY", "FAL_API_KEY")
    headers = {"Authorization": f"Key {key}", "Content-Type": "application/json"}
    r = requests.post(f"https://queue.fal.run/{endpoint}", json=payload, headers=headers, timeout=60)
    if r.status_code >= 400:
        raise MediaError(f"fal.ai {r.status_code}: {r.text[:300]}")
    queued = r.json()
    deadline = time.time() + poll
    while time.time() < deadline:
        status = requests.get(queued["status_url"], headers=headers, timeout=60).json().get("status")
        if status == "COMPLETED":
            return requests.get(queued["response_url"], headers=headers, timeout=60).json()
        if status not in ("IN_QUEUE", "IN_PROGRESS"):
            raise MediaError(f"fal.ai status {status}")
        time.sleep(3)
    raise MediaError("fal.ai request timed out.")


def _bfl(endpoint: str, payload: dict[str, Any], poll: int) -> Any:
    key = config.get_key("BFL_API_KEY")
    headers = {"x-key": key or "", "Content-Type": "application/json", "Accept": "application/json"}
    r = requests.post(f"https://api.bfl.ml/v1/{endpoint}", json=payload, headers=headers, timeout=60)
    if r.status_code >= 400:
        raise MediaError(f"BFL API {r.status_code}: {r.text[:300]}")
    task_id = r.json().get("id")
    deadline = time.time() + poll
    while time.time() < deadline:
        g = requests.get("https://api.bfl.ml/v1/get_result", params={"id": task_id}, headers=headers, timeout=60).json()
        status = g.get("status")
        if status == "Ready":
            return g.get("result")
        if status and status != "Pending":
            raise MediaError(f"BFL API status {status}")
        time.sleep(3)
    raise MediaError("BFL API request timed out.")


def _fooocus(endpoint: str, payload: dict[str, Any], poll: int) -> Any:
    """Fooocus-API (FastAPI wrapper around Fooocus, default port 8886). `endpoint` = 'text-to-image' | 'image-to-image'…"""
    base = (config.get_key("FOOOCUS_API_URL") or "http://127.0.0.1:8886").rstrip("/")
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if config.get_key("FOOOCUS_API_KEY"):
        headers["Authorization"] = f"Bearer {config.get_key('FOOOCUS_API_KEY')}"
    body: dict[str, Any] = {
        "prompt": payload.get("prompt", ""),
        "negative_prompt": payload.get("negative_prompt", ""),
        "image_number": 1,
        "image_seed": int(payload["seed"]) if payload.get("seed") is not None else -1,
        "async_process": False,
        "response_format": "url",
    }
    if payload.get("width") and payload.get("height"):
        body["aspect_ratios_selection"] = f"{int(payload['width'])}*{int(payload['height'])}"
    if payload.get("image") and endpoint != "text-to-image":
        body["image_prompt"] = [payload["image"]]
    try:
        r = requests.post(f"{base}/api/v1/generation/{endpoint}", json=body, headers=headers, timeout=30 + poll)
    except requests.RequestException as exc:
        raise MediaError(f"cannot reach Fooocus-API at {base} ({exc}). Start it with `python main.py` (port 8886) and set FOOOCUS_API_URL.") from exc
    if r.status_code >= 400:
        raise MediaError(f"Fooocus-API {r.status_code}: {r.text[:300]}")
    data = r.json()
    if data.get("task_result") not in (None, "success"):
        raise MediaError(f"Fooocus task {data.get('task_result')}: {str(data)[:200]}")
    images = data.get("images") or []
    out: list[dict[str, Any]] = []
    for img in images[:1]:
        if img.get("url"):
            out.append({"url": img["url"]})
        elif img.get("b64_json"):
            out.append({"url": "data:image/png;base64," + img["b64_json"]})
    if not out:
        raise MediaError(f"Fooocus-API returned no image: {str(data)[:300]}")
    return {"images": out}


_PROVIDERS = {"replicate": _replicate, "fal": _fal, "bfl": _bfl, "fooocus": _fooocus}


def _substitute(obj: Any, variables: dict[str, Any]) -> Any:
    if isinstance(obj, str):
        for key, value in variables.items():  # a whole-string placeholder keeps the typed value (ints stay ints)
            if obj.strip() == "{{" + key + "}}":
                return value
        for key, value in variables.items():
            obj = obj.replace("{{" + key + "}}", str(value))
        return obj
    if isinstance(obj, list):
        return [_substitute(x, variables) for x in obj]
    if isinstance(obj, dict):
        return {k: _substitute(v, variables) for k, v in obj.items()}
    return obj


def _load_workflow(workflow: Any) -> dict[str, Any]:
    if isinstance(workflow, dict):
        return workflow
    text = str(workflow).strip()
    if text.startswith("{"):
        return json.loads(text)
    for folder in (config.FILES_DIR, config.WORKSPACE_DIR / "comfy_workflows", config.MEDIA_DIR):
        p = folder / Path(text).name
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))
    raise MediaError(f"workflow '{text}' not found (JSON string or a .json file in the agent workspace).")


def _comfyui(workflow: Any, variables: dict[str, Any], image: str | None, poll: int) -> list[Path]:
    base = (config.get_key("COMFYUI_URL") or "http://127.0.0.1:8183").rstrip("/")
    wf = _load_workflow(workflow)
    if image:
        kind, value = _image_reference(image)
        if kind != "data":
            raise MediaError("ComfyUI image input must be a file in the agent workspace.")
        header, b64 = value.split(",", 1)
        name = f"agent_{uuid.uuid4().hex[:8]}.{_ext_for(header[5:], '', 'image').lstrip('.')}"
        up = requests.post(f"{base}/upload/image", files={"image": (name, base64.b64decode(b64), "application/octet-stream")}, timeout=60)
        if up.status_code >= 400:
            raise MediaError(f"ComfyUI upload failed {up.status_code}: {up.text[:200]}")
        variables = {**variables, "image_name": up.json().get("name", name)}
    try:
        r = requests.post(f"{base}/prompt", json={"prompt": _substitute(wf, variables), "client_id": "agent-studio"}, timeout=60)
        r.raise_for_status()
        prompt_id = r.json()["prompt_id"]
    except requests.RequestException as exc:
        raise MediaError(f"cannot reach ComfyUI at {base} ({exc}). Start it with `python main.py` on the GPU machine and set COMFYUI_URL.") from exc
    deadline = time.time() + poll
    while time.time() < deadline:
        history = requests.get(f"{base}/history/{prompt_id}", timeout=60).json()
        if prompt_id in history:
            outputs = history[prompt_id].get("outputs") or {}
            found = [f for node in outputs.values() for key in ("images", "gifs", "videos") for f in node.get(key, [])]
            if found:
                paths: list[Path] = []
                for f in found:
                    view = requests.get(f"{base}/view", params={"filename": f["filename"], "subfolder": f.get("subfolder", ""), "type": f.get("type", "output")}, timeout=180)
                    view.raise_for_status()
                    config.ensure_dirs()
                    dest = config.MEDIA_DIR / f"{int(time.time())}_comfyui_{f['filename']}"
                    dest.write_bytes(view.content)
                    paths.append(dest)
                return paths
        time.sleep(2)
    raise MediaError("ComfyUI job timed out.")


def _finish(text: str, paths: list[Path]) -> dict[str, Any]:
    return {"text": text, "files": [str(p) for p in paths]}


def _run(kind: str, prompt: str, model: str, provider: str, payload: dict[str, Any]) -> dict[str, Any]:
    entry, prov = _pick(kind, model, provider)
    endpoint, verified = entry["endpoints"][prov]
    output = _PROVIDERS[prov](endpoint, payload, POLL_IMAGE if kind == "image" else POLL_VIDEO)
    urls = _urls(output)
    if not urls:
        raise MediaError(f"{prov} returned no {kind} URL. Raw output: {str(output)[:300]}")
    paths = [_save(u, kind, entry["id"]) for u in urls[:1]]
    emoji = "🖼️" if kind == "image" else "🎬"
    text = f"{emoji} {entry['name']} via {prov} ({endpoint}) → saved `{paths[0].name}` ({paths[0].stat().st_size // 1024} KB). / تم التوليد والحفظ في ملفات الوكيل."
    if not verified:
        text += "\n(endpoint slug is best-effort; if the provider rejected it, fix it in agent_studio/catalog.py)"
    return _finish(text, paths)


def _guard(func):  # noqa: ANN001, ANN201
    def wrapper(*args: Any, **kwargs: Any) -> dict[str, Any]:
        try:
            return func(*args, **kwargs)
        except MediaError as exc:
            return {"text": f"ERROR: {exc}", "files": []}
        except requests.RequestException as exc:
            return {"text": f"ERROR: network/provider failure ({type(exc).__name__}: {str(exc)[:200]})", "files": []}
        except (ValueError, KeyError, TypeError) as exc:
            return {"text": f"ERROR: {type(exc).__name__}: {exc}", "files": []}
    wrapper.__name__ = func.__name__
    wrapper.__doc__ = func.__doc__
    return wrapper


# ----------------------------------------------------------------------------- tool entry points
@_guard
def generate_image(
    prompt: str,
    model: str = "auto",
    provider: str = "auto",
    negative_prompt: str | None = None,
    width: int | None = None,
    height: int | None = None,
    seed: int | None = None,
    image: str | None = None,
) -> dict[str, Any]:
    """Text-to-image (or image reference) with FLUX.2 / HunyuanImage / OmniGen2 / BAGEL… via Replicate, fal or BFL."""
    payload: dict[str, Any] = {"prompt": prompt}
    if negative_prompt:
        payload["negative_prompt"] = negative_prompt
    if seed is not None:
        payload["seed"] = int(seed)
    if width and height:
        payload["width"], payload["height"] = int(width), int(height)
    if image:
        kind, value = _image_reference(image)
        if provider == "fal" or (provider == "auto" and not config.get_key("REPLICATE_API_TOKEN", "BFL_API_KEY") and config.get_key("FAL_KEY", "FAL_API_KEY")):
            payload["image_url"] = value
        elif provider == "bfl":
            if kind == "data":
                raise MediaError("BFL API image references must be public URLs.")
            payload["image_prompt"] = [value]
        else:
            payload["image"] = value
    return _run("image", prompt, model, provider, payload)


@_guard
def generate_video(
    prompt: str,
    model: str = "auto",
    provider: str = "auto",
    image: str | None = None,
    duration: int | None = None,
    seed: int | None = None,
    negative_prompt: str | None = None,
) -> dict[str, Any]:
    """Text-to-video / image-to-video with Wan2.1 / LTX-Video / HunyuanVideo / CogVideoX / Mochi via Replicate or fal."""
    payload: dict[str, Any] = {"prompt": prompt}
    if negative_prompt:
        payload["negative_prompt"] = negative_prompt
    if seed is not None:
        payload["seed"] = int(seed)
    if duration:
        payload["duration"] = int(duration)
    if image:
        kind, value = _image_reference(image)
        payload["image_url" if provider == "fal" else "image"] = value
    return _run("video", prompt, model, provider, payload)


@_guard
def comfyui_run(workflow: Any, prompt: str, image: str | None = None, negative_prompt: str | None = None, seed: int | None = None) -> dict[str, Any]:
    """Run an API-format ComfyUI workflow on a ComfyUI server you host (runs every open model locally)."""
    variables = {"prompt": prompt, "negative_prompt": negative_prompt or "", "seed": seed if seed is not None else int(time.time()) % 1_000_000_000}
    paths = _comfyui(workflow, variables, image, POLL_COMFY)
    return _finish(f"🎛️ ComfyUI job finished → {len(paths)} file(s): {', '.join(p.name for p in paths)}", paths)


GENERATE_IMAGE_TOOL = Tool(
    name="generate_image",
    description=(
        "Generate an image from a text prompt (optionally guided by a reference image) using FLUX.2, HunyuanImage-3.0, "
        "OmniGen2 or BAGEL through Replicate/fal/BFL. `model` picks a catalogue id (flux2, hunyuanimage-3, omnigen2, bagel) or 'auto'; "
        "`provider` = auto|replicate|fal|bfl. The PNG is saved to the agent workspace and shown to the user. / ولّد صورة."
    ),
    parameters={
        "type": "object",
        "properties": {
            "prompt": {"type": "string", "description": "Detailed image description (English works best for most models)."},
            "model": {"type": "string", "enum": ["auto", "flux2", "hunyuanimage-3", "omnigen2", "bagel", "fooocus"], "description": "Model id; 'auto' uses the UI default."},
            "provider": {"type": "string", "enum": ["auto", "replicate", "fal", "bfl", "fooocus"]},
            "negative_prompt": {"type": "string"},
            "width": {"type": "integer", "description": "e.g. 1024"},
            "height": {"type": "integer", "description": "e.g. 1024"},
            "seed": {"type": "integer"},
            "image": {"type": "string", "description": "Optional reference: http(s) URL or a file name in the agent workspace."},
        },
        "required": ["prompt"],
    },
    func=generate_image,
    category="media",
    timeout=POLL_IMAGE + 120,
)
GENERATE_VIDEO_TOOL = Tool(
    name="generate_video",
    description=(
        "Generate a short video (text-to-video or image-to-video) with Wan2.1, LTX-Video, HunyuanVideo, CogVideoX or Mochi "
        "through Replicate/fal. The MP4 is saved to the agent workspace and shown to the user. / ولّد فيديو."
    ),
    parameters={
        "type": "object",
        "properties": {
            "prompt": {"type": "string"},
            "model": {"type": "string", "enum": ["auto", "wan2-1", "ltx-video", "hunyuanvideo", "cogvideox", "mochi"]},
            "provider": {"type": "string", "enum": ["auto", "replicate", "fal"]},
            "image": {"type": "string", "description": "Optional first frame: URL or workspace file name."},
            "duration": {"type": "integer", "description": "Seconds (if the model supports it)."},
            "seed": {"type": "integer"},
            "negative_prompt": {"type": "string"},
        },
        "required": ["prompt"],
    },
    func=generate_video,
    category="media",
    timeout=POLL_VIDEO + 120,
)
COMFYUI_TOOL = Tool(
    name="comfyui_run",
    description=(
        "Run an API-format ComfyUI workflow (JSON string or a .json file saved in the agent workspace) on a ComfyUI server "
        "the user hosts. Placeholders {{prompt}}, {{negative_prompt}}, {{seed}}, {{image_name}} are filled in. "
        "Use for models without a hosted API (Open-Sora, SkyReels-V3, Boogu-Image, ERNIE-Image…). / شغّل سير عمل ComfyUI."
    ),
    parameters={
        "type": "object",
        "properties": {
            "workflow": {"type": "string", "description": "Workflow JSON (API/save-api format) or the name of a .json file in the workspace."},
            "prompt": {"type": "string"},
            "image": {"type": "string", "description": "Optional input image file name in the workspace."},
            "negative_prompt": {"type": "string"},
            "seed": {"type": "integer"},
        },
        "required": ["workflow", "prompt"],
    },
    func=comfyui_run,
    category="media",
    timeout=POLL_COMFY + 120,
)

__all__ = ["generate_image", "generate_video", "comfyui_run", "available_providers", "GENERATE_IMAGE_TOOL", "GENERATE_VIDEO_TOOL", "COMFYUI_TOOL"]
