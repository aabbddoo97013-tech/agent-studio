"""Installable-app (PWA) helpers: a web manifest + icons injected into the Streamlit page.

Streamlit serves only its own routes, so the manifest and the icons are shipped as ``data:`` URLs.
``start_url`` must be absolute for a data-URL manifest; it is derived from the request's ``Host``
header (``st.context.headers``) and the forwarded-proto header when the app runs behind a proxy
(Hugging Face Space, Streamlit Cloud…). When the host cannot be determined the manifest is skipped —
the browser's plain «Add to Home screen» shortcut still works.
"""
from __future__ import annotations

import base64
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

STATIC_DIR = Path(__file__).resolve().parent / "static"
THEME_COLOR = "#0e1117"


@lru_cache(maxsize=4)
def icon_b64(size: int = 512) -> str:
    return base64.b64encode((STATIC_DIR / f"icon-{size}.png").read_bytes()).decode("ascii")


def build_manifest(start_url: str, name: str = "Agent Studio") -> dict[str, Any]:
    """Web app manifest pointing at data-URI icons; ``start_url`` must be absolute."""
    icons = [{"src": f"data:image/png;base64,{icon_b64(s)}", "sizes": f"{s}x{s}", "type": "image/png", "purpose": "any maskable"} for s in (192, 512)]
    return {
        "name": f"{name} · وكيل الذكاء الاصطناعي",
        "short_name": name,
        "description": "وكيل ينفّذ المهام عبر الأدوات والمهارات — يعمل من الهاتف.",
        "start_url": start_url,
        "scope": start_url,
        "display": "standalone",
        "orientation": "any",
        "background_color": THEME_COLOR,
        "theme_color": THEME_COLOR,
        "lang": "ar",
        "dir": "auto",
        "icons": icons,
    }


def public_origin(headers: dict[str, Any]) -> str | None:
    """Best-effort absolute origin (``https://host``) from request headers; None when unknown."""
    host = (headers.get("host") or headers.get("Host") or "").strip()
    if not host or host.startswith(("localhost", "127.0.0.1", "0.0.0.0")):
        # Local dev: no public origin, but a manifest is still harmless — Chrome treats localhost as secure.
        return "http://localhost:8501/" if host.startswith(("localhost", "127.0.0.1")) else None
    proto = (headers.get("x-forwarded-proto") or headers.get("X-Forwarded-Proto") or "https").split(",")[0].strip()
    return f"{proto}://{host}/"


def manifest_html(start_url: str) -> str:
    payload = base64.b64encode(json.dumps(build_manifest(start_url), ensure_ascii=False).encode("utf-8")).decode("ascii")
    return (
        f'<link rel="manifest" href="data:application/manifest+json;base64,{payload}">'
        f'<meta name="theme-color" content="{THEME_COLOR}">'
        '<meta name="mobile-web-app-capable" content="yes">'
        '<meta name="apple-mobile-web-app-capable" content="yes">'
        '<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">'
        '<meta name="apple-mobile-web-app-title" content="Agent Studio">'
        f'<link rel="apple-touch-icon" href="data:image/png;base64,{icon_b64(192)}">'
        f'<link rel="icon" type="image/png" href="data:image/png;base64,{icon_b64(192)}">'
    )


def inject_pwa() -> None:
    """Inject manifest/meta tags into the running Streamlit page (no-op when headers are unavailable)."""
    try:
        import streamlit as st

        headers = dict(getattr(st.context, "headers", {}) or {})
        origin = public_origin(headers)
        if origin:
            st.markdown(manifest_html(origin), unsafe_allow_html=True)
    except Exception:  # noqa: BLE001 - never let the PWA layer break the app
        return


def default_provider_key(presets: dict[str, dict[str, Any]], env: dict[str, str] | None = None) -> str:
    """Pick the first preset whose key variable is set in the environment (so a deployed Space with a
    DEEPSEEK_API_KEY secret opens on DeepSeek directly); otherwise the first preset (demo)."""
    import os

    env = env if env is not None else dict(os.environ)
    for key, spec in presets.items():
        key_env = spec.get("key_env")
        if key_env and env.get(key_env):
            return key
    return next(iter(presets))
