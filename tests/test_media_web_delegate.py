"""Media adapters, web tools and delegation — exercised with a fake HTTP layer (no network, no keys)."""
import base64
import json

import pytest
import requests

from agent_studio import config
from agent_studio.catalog import DELEGATES, MEDIA_CATALOG, media_model
from agent_studio.tools import build_default_registry
from agent_studio.tools.delegate import delegate
from agent_studio.tools.media import _urls, available_providers, comfyui_run, generate_image, generate_video
from agent_studio.tools.web import firecrawl_search, html_to_text, read_url


class FakeResponse:
    def __init__(self, status=200, json_data=None, content=b"", headers=None, text="", url="https://fake/"):
        self.status_code = status
        self.url = url
        self._json = json_data or {}
        self.content = content
        self.headers = headers or {}
        self.text = text or json.dumps(self._json)

    def json(self):
        return self._json

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")


def test_media_catalogue_is_consistent():
    for m in MEDIA_CATALOG:
        assert m["kind"] in ("image", "video") and m["repo"] and isinstance(m["endpoints"], dict)
        for provider, (slug, verified) in m["endpoints"].items():
            assert provider in ("replicate", "fal", "bfl", "fooocus") and slug and isinstance(verified, bool)
    assert media_model("flux2")["kind"] == "image" and media_model("LTX-Video (13B)")["kind"] == "video"


def test_urls_extraction():
    assert _urls("https://x/a.png") == ["https://x/a.png"]
    assert _urls(["https://x/1.mp4", "junk"]) == ["https://x/1.mp4"]
    assert _urls({"video": {"url": "https://x/v.mp4"}, "thumb": "nope"}) == ["https://x/v.mp4"]
    assert _urls({"images": [{"url": "https://x/i.png"}]}) == ["https://x/i.png"]
    assert _urls({"foo": 1}) == []


def test_generate_without_provider_explains(workspace, monkeypatch):
    monkeypatch.delenv("REPLICATE_API_TOKEN", raising=False)
    monkeypatch.delenv("FAL_KEY", raising=False)
    monkeypatch.delenv("BFL_API_KEY", raising=False)
    monkeypatch.setattr(config, "RUNTIME_KEYS", {})
    assert available_providers() == []
    out = generate_image("a cat")
    assert out["text"].startswith("ERROR") and "REPLICATE_API_TOKEN" in out["text"] and out["files"] == []


def test_generate_image_via_replicate(workspace, monkeypatch):
    monkeypatch.setattr(config, "RUNTIME_KEYS", {"REPLICATE_API_TOKEN": "r8_test"})
    calls = {}

    def fake_post(url, **kw):
        calls["post"] = url
        return FakeResponse(json_data={"id": "p1", "urls": {"get": "https://api.replicate.com/v1/predictions/p1"}})

    def fake_get(url, **kw):
        if "predictions" in url:
            return FakeResponse(json_data={"status": "succeeded", "output": "https://cdn.example/out.png"})
        return FakeResponse(content=b"\x89PNG fake", headers={"content-type": "image/png"})

    monkeypatch.setattr(requests, "post", fake_post)
    monkeypatch.setattr(requests, "get", fake_get)
    out = generate_image("a cat", model="flux2", provider="replicate")
    assert out["files"] and out["files"][0].endswith(".png") and "FLUX.2" in out["text"]
    assert "black-forest-labs/flux-2-pro" in calls["post"]
    with open(out["files"][0], "rb") as fh:
        assert fh.read().startswith(b"\x89PNG")


def test_generate_image_via_fal_and_bfl(workspace, monkeypatch):
    monkeypatch.setattr(config, "RUNTIME_KEYS", {"FAL_KEY": "k"})
    monkeypatch.setattr(requests, "post", lambda url, **kw: FakeResponse(json_data={"request_id": "r", "status_url": "https://q/s", "response_url": "https://q/r"}))
    seq = iter([{"status": "IN_PROGRESS"}, {"status": "COMPLETED"}])
    monkeypatch.setattr(requests, "get", lambda url, **kw: FakeResponse(json_data=next(seq)) if "q/s" in url else FakeResponse(json_data={"images": [{"url": "https://cdn/x.webp"}]}))
    monkeypatch.setattr("agent_studio.tools.media._download", lambda url: (b"WEBP", "image/webp"))
    out = generate_image("a cat", provider="fal")
    assert out["files"][0].endswith(".webp")

    monkeypatch.setattr(config, "RUNTIME_KEYS", {"BFL_API_KEY": "b"})
    monkeypatch.setattr(requests, "post", lambda url, **kw: FakeResponse(json_data={"id": "t1"}))
    seq2 = iter([{"status": "Pending"}, {"status": "Ready", "result": {"sample": "https://cdn/x.jpg"}}])
    monkeypatch.setattr(requests, "get", lambda url, **kw: FakeResponse(json_data=next(seq2)))
    monkeypatch.setattr("agent_studio.tools.media._download", lambda url: (b"JPG", "image/jpeg"))
    out = generate_image("a cat", provider="bfl", model="flux2")
    assert out["files"][0].endswith(".jpg") and "via bfl" in out["text"]


def test_generate_video_error_paths(workspace, monkeypatch):
    monkeypatch.setattr(config, "RUNTIME_KEYS", {"REPLICATE_API_TOKEN": "r8"})
    monkeypatch.setattr(requests, "post", lambda url, **kw: FakeResponse(status=401, text="unauthorized"))
    out = generate_video("a cat", model="wan2-1", provider="replicate")
    assert "Replicate 401" in out["text"]
    monkeypatch.setattr(requests, "post", lambda url, **kw: FakeResponse(json_data={"id": "p"}))
    monkeypatch.setattr(requests, "get", lambda url, **kw: FakeResponse(json_data={"status": "failed", "error": "boom"}))
    out = generate_video("a cat", model="wan2-1", provider="replicate")
    assert "failed" in out["text"] and "boom" in out["text"]


def test_comfyui_run_with_fake_server(workspace, monkeypatch):
    monkeypatch.setattr(config, "RUNTIME_KEYS", {"COMFYUI_URL": "http://127.0.0.1:8183"})
    monkeypatch.setattr("agent_studio.tools.media._check_url", lambda *a: None, raising=False)
    posted = {}

    def fake_post(url, **kw):
        posted["prompt"] = kw.get("json", {}).get("prompt")
        return FakeResponse(json_data={"prompt_id": "abc"})

    def fake_get(url, params=None, **kw):
        if "/history/" in url:
            return FakeResponse(json_data={"abc": {"outputs": {"9": {"images": [{"filename": "x.png", "subfolder": "", "type": "output"}]}}}})
        return FakeResponse(content=b"\x89PNG", headers={})

    monkeypatch.setattr(requests, "post", fake_post)
    monkeypatch.setattr(requests, "get", fake_get)
    workflow = {"3": {"class_type": "KSampler", "inputs": {"seed": "{{seed}}", "text": "{{prompt}}"}}}
    out = comfyui_run(json.dumps(workflow), "a cat", seed=7)
    assert out["files"] and out["files"][0].endswith("_comfyui_x.png")
    assert posted["prompt"]["3"]["inputs"]["text"] == "a cat" and posted["prompt"]["3"]["inputs"]["seed"] == 7


def test_media_tool_results_flow_through_registry(workspace, monkeypatch):
    monkeypatch.setattr(config, "RUNTIME_KEYS", {"REPLICATE_API_TOKEN": "r8"})
    monkeypatch.setattr(requests, "post", lambda url, **kw: FakeResponse(json_data={"id": "p", "urls": {"get": "u"}}))
    monkeypatch.setattr(requests, "get", lambda url, **kw: FakeResponse(json_data={"status": "succeeded", "output": "https://c/a.png"}))
    monkeypatch.setattr("agent_studio.tools.media._download", lambda url: (b"PNG", "image/png"))
    from agent_studio.schemas import ToolCall

    res = build_default_registry().execute(ToolCall(id="1", name="generate_image", arguments={"prompt": "cat", "provider": "replicate", "model": "flux2"}), timeout=5)
    assert res.ok and res.files and "Generated" in res.output or "via replicate" in res.output
    bad = build_default_registry().execute(ToolCall(id="2", name="generate_image", arguments={"prompt": "cat", "model": "bagel", "provider": "fal"}), timeout=5)
    assert bad.ok is False and "ERROR" in bad.output and bad.files == []


# ---------------------------------------------------------------- web
def test_html_to_text():
    html = "<html><head><title>Hi &amp; bye</title><style>x{}</style></head><body><h1>T</h1><p>Hello <b>world</b></p><script>bad()</script></body></html>"
    text = html_to_text(html)
    assert text.startswith("# Hi & bye") and "Hello world" in text and "bad()" not in text and "x{}" not in text


def test_read_url_blocks_private_and_non_http(monkeypatch):
    assert "not an http(s) URL" in read_url("ftp://x")
    assert "private/local" in read_url("http://127.0.0.1:8000/")
    assert "private/local" in read_url("http://localhost:8501/")


def test_read_url_fetches_html(monkeypatch):
    def fake_get(url, **kw):
        return FakeResponse(content=b"", headers={"content-type": "text/html; charset=utf-8"}, text="<title>Doc</title><p>Body text</p>")

    monkeypatch.setattr("agent_studio.tools.web._is_public_host", lambda host: True)
    monkeypatch.setattr(requests, "get", fake_get)
    out = read_url("https://example.com/x")
    assert "# Doc" in out and "Body text" in out


def test_firecrawl_requires_key_and_calls_api(monkeypatch):
    monkeypatch.setattr(config, "RUNTIME_KEYS", {})
    monkeypatch.delenv("FIRECRAWL_API_KEY", raising=False)
    assert "FIRECRAWL_API_KEY" in firecrawl_search("x")
    monkeypatch.setattr(config, "RUNTIME_KEYS", {"FIRECRAWL_API_KEY": "fc"})
    seen = {}

    def fake_post(url, **kw):
        seen["url"], seen["json"], seen["headers"] = url, kw.get("json"), kw.get("headers")
        return FakeResponse(json_data={"success": True, "data": [{"title": "T", "url": "https://a", "description": "d"}]})

    monkeypatch.setattr(requests, "post", fake_post)
    out = firecrawl_search("algiers", limit=3)
    assert "1. T" in out and seen["url"].endswith("/search") and seen["headers"]["Authorization"] == "Bearer fc" and seen["json"]["limit"] == 3


# ---------------------------------------------------------------- delegation
def test_delegate_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("AGENT_STUDIO_ENABLE_SHELL", raising=False)
    out = delegate("ffmpeg", "-version")
    assert "disabled" in out and "AGENT_STUDIO_ENABLE_SHELL=1" in out
    assert "unknown agent" in delegate("rm", "-rf /")
    assert set(DELEGATES) == {"t3code", "agent-browser", "ffmpeg", "cline", "cline-plan"}  # allow-list, nothing else can run


def test_delegate_runs_allowlisted_binary(monkeypatch):
    monkeypatch.setenv("AGENT_STUDIO_ENABLE_SHELL", "1")
    out = delegate("ffmpeg", "-version")
    assert ("exit code" in out and "ffmpeg version" in out) or "not installed" in out  # depends on the host having ffmpeg
