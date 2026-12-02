"""Tests for the n8n / Supabase automation tools and the Cline delegation entries (fake HTTP layer)."""
from __future__ import annotations

import json

import pytest
import requests

from agent_studio import config
from agent_studio.catalog import AGENTS_CATALOG, DELEGATES
from agent_studio.providers.demo_provider import DemoProvider
from agent_studio.tools import automations as auto
from agent_studio.tools.delegate import delegate


class _Resp:
    def __init__(self, status: int, text: str = "", headers: dict | None = None):
        self.status_code, self.text, self.headers = status, text, headers or {}

    def json(self):
        return json.loads(self.text)


@pytest.fixture
def http(monkeypatch):
    """Capture every request made through `requests.request/get/post` and answer from a queue."""
    calls: list[dict] = []

    def _install(answer):
        def make(name):
            def fake(a, *args, **kwargs):
                if name == "request":
                    method, url = a, args[0]
                else:
                    method, url = name.upper(), a
                calls.append({"method": method, "url": url, "kwargs": kwargs})
                item = answer.pop(0) if isinstance(answer, list) else answer
                if isinstance(item, BaseException):
                    raise item
                return item
            return fake
        for name in ("request", "get", "post"):
            monkeypatch.setattr(auto.requests, name, make(name))
        return calls

    return _install


def _env(monkeypatch, **kv):
    for k, v in kv.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(config, "RUNTIME_KEYS", {})


# ----------------------------------------------------------------------------- n8n
def test_n8n_requires_configuration(monkeypatch):
    _env(monkeypatch)
    monkeypatch.delenv("N8N_WEBHOOK_BASE_URL", raising=False)
    assert "N8N_WEBHOOK_BASE_URL" in auto.n8n_webhook("daily")  and auto.n8n_webhook("daily").startswith("ERROR")


def test_n8n_rejects_paths_that_could_escape_the_base(monkeypatch):
    _env(monkeypatch, N8N_WEBHOOK_BASE_URL="http://127.0.0.1:5678/webhook")
    for bad in ("../admin", "http://evil", "flow?x=1", "", "a b"):
        out = auto.n8n_webhook(bad)
        assert out.startswith("ERROR"), bad


def test_n8n_posts_json_payload_and_pretty_prints(monkeypatch, http):
    _env(monkeypatch, N8N_WEBHOOK_BASE_URL="http://127.0.0.1:5678/webhook/", N8N_WEBHOOK_HEADER="X-API-Key", N8N_WEBHOOK_TOKEN="secret")
    calls = http(_Resp(200, '{"ok": true, "id": 7}'))
    out = auto.n8n_webhook("daily-report", {"city": "Tizi Ouzou"})
    assert out.startswith("✅ n8n workflow `daily-report` → HTTP 200") and '"ok": true' in out
    (call,) = calls
    assert call["method"] == "POST" and call["url"] == "http://127.0.0.1:5678/webhook/daily-report"
    assert call["kwargs"]["json"] == {"city": "Tizi Ouzou"} and call["kwargs"]["headers"]["X-API-Key"] == "secret"


def test_n8n_get_sends_params_and_404_explains(monkeypatch, http):
    _env(monkeypatch, N8N_WEBHOOK_BASE_URL="https://n8n.example.com/webhook")
    calls = http(_Resp(200, "done"))
    assert "GET https://n8n.example.com/webhook/ping" in auto.n8n_webhook("ping", {"a": 1}, method="GET")
    assert calls[0]["kwargs"]["params"] == {"a": 1}
    http(_Resp(404, "The requested webhook is not registered"))
    out = auto.n8n_webhook("missing")
    assert out.startswith("ERROR: n8n answered 404") and "webhook-test" in out


def test_n8n_network_failure_is_an_error_not_a_crash(monkeypatch, http):
    _env(monkeypatch, N8N_WEBHOOK_BASE_URL="http://127.0.0.1:5678/webhook")
    http(requests.ConnectionError("refused"))
    out = auto.n8n_webhook("x")
    assert out.startswith("ERROR: cannot reach n8n at 127.0.0.1:5678")


# ----------------------------------------------------------------------------- Supabase
def test_supabase_requires_configuration_and_write_flag(monkeypatch):
    _env(monkeypatch)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    assert "SUPABASE_URL" in auto.supabase_query("contacts") and "SUPABASE_KEY" in auto.supabase_query()
    assert "SUPABASE_ALLOW_WRITE=1" in auto.supabase_insert("contacts", [{"a": 1}])


def test_supabase_empty_table_lists_schema(monkeypatch, http):
    _env(monkeypatch, SUPABASE_URL="https://demo.supabase.co", SUPABASE_KEY="anon")
    calls = http(_Resp(200, json.dumps({"definitions": {
        "contacts": {"required": ["id"], "properties": {"id": {"type": "integer", "format": "int8"}, "name": {"type": "string"}}},
    }})))
    out = auto.supabase_query("")
    assert "`contacts` (2 cols" in out and "id*: int8" in out
    (call,) = calls
    assert call["url"] == "https://demo.supabase.co/rest/v1/" and call["kwargs"]["headers"]["Accept"] == "application/openapi+json"
    assert call["kwargs"]["headers"]["apikey"] == "anon"


def test_supabase_query_builds_postgrest_params(monkeypatch, http):
    _env(monkeypatch, SUPABASE_URL="https://demo.supabase.co/", SUPABASE_KEY="anon")
    calls = http(_Resp(200, json.dumps([{"id": 1, "name": "Sara"}])))
    out = auto.supabase_query("contacts", select="id,name", eq={"city": "Tizi Ouzou", "deleted_at": None}, order="created_at.desc", limit=10)
    assert "1 row(s) in this window (limit 10, offset 0)" in out and "Sara" in out
    (call,) = calls
    assert call["url"] == "https://demo.supabase.co/rest/v1/contacts"
    assert call["kwargs"]["params"] == {"select": "id,name", "city": "eq.Tizi Ouzou", "deleted_at": "is.null", "order": "created_at.desc", "limit": 10, "offset": 0}


def test_supabase_query_validates_identifiers(monkeypatch):
    _env(monkeypatch, SUPABASE_URL="https://demo.supabase.co", SUPABASE_KEY="anon")
    assert auto.supabase_query("contacts; drop table x").startswith("ERROR")
    assert auto.supabase_query("contacts", eq={"a=b": 1}).startswith("ERROR")
    assert auto.supabase_query("contacts", order="name; drop").startswith("ERROR")
    assert auto.supabase_query("contacts", limit="many").startswith("ERROR")


def test_supabase_error_hints(monkeypatch, http):
    _env(monkeypatch, SUPABASE_URL="https://demo.supabase.co", SUPABASE_KEY="anon")
    http(_Resp(401, "Invalid API key"))
    out = auto.supabase_query("contacts")
    assert out.startswith("ERROR: Supabase answered 401") and "wrong key" in out


def test_supabase_insert_posts_rows_with_representation(monkeypatch, http):
    _env(monkeypatch, SUPABASE_URL="https://demo.supabase.co", SUPABASE_KEY="service", SUPABASE_ALLOW_WRITE="1")
    calls = http(_Resp(201, json.dumps([{"id": 5, "name": "Sara"}])))
    out = auto.supabase_insert("contacts", {"name": "Sara"})  # a single object is wrapped into a list
    assert out.startswith("✅ inserted 1 row(s)")
    (call,) = calls
    assert call["method"] == "POST" and call["url"] == "https://demo.supabase.co/rest/v1/contacts"
    assert call["kwargs"]["json"] == [{"name": "Sara"}] and call["kwargs"]["headers"]["Prefer"] == "return=representation"
    assert auto.supabase_insert("contacts", []).startswith("ERROR")
    assert auto.supabase_insert("contacts", [{"bad col": 1}]).startswith("ERROR")


# ----------------------------------------------------------------------------- delegate (Cline)
def test_cline_delegates_are_allow_listed_but_gated(monkeypatch):
    _env(monkeypatch)
    monkeypatch.delenv("AGENT_STUDIO_ENABLE_SHELL", raising=False)
    assert set(DELEGATES) >= {"cline", "cline-plan"}
    assert DELEGATES["cline"]["args"] == [] and DELEGATES["cline-plan"]["args"] == ["-p"]
    assert DELEGATES["cline"]["binary"] == "cline" and DELEGATES["cline"]["cwd"] == "files"
    out = delegate("cline-plan", "plan a refactor")
    assert "disabled" in out and "npm i -g cline" in out
    assert "unknown agent" in delegate("cline --auto-approve", "x")  # whole-string names never reach a shell


def test_catalog_lists_the_ten_open_source_apps():
    ids = {a["id"] for a in AGENTS_CATALOG}
    assert {"fooocus", "comfyui", "ollama", "openvoice", "penpot", "appflowy", "n8n", "calcom", "supabase", "cline"} <= ids
    for a in AGENTS_CATALOG:
        assert a["repo"] and a["license"] and a["integration"] and a["description"], a["id"]


# ----------------------------------------------------------------------------- demo intents
@pytest.mark.parametrize("text, tool, args", [
    ("شغّل سيناريو n8n daily-report", "n8n_webhook", {"workflow": "daily-report"}),
    ("run n8n workflow ops/backup", "n8n_webhook", {"workflow": "ops/backup"}),
    ("run the backup workflow please", "n8n_webhook", {"workflow": "backup"}),
    ("اعرض جدول contacts من supabase", "supabase_query", {"table": "contacts"}),
    ("show me the supabase database tables", "supabase_query", {"table": ""}),
    ("show leads table", "supabase_query", {"table": "leads"}),
])
def test_demo_intents_for_automations(text, tool, args):
    resp = DemoProvider().chat([{"role": "user", "content": text}])
    assert [(c.name, c.arguments) for c in resp.tool_calls] == [(tool, args)]


def test_demo_n8n_without_a_workflow_name_asks_for_it():
    resp = DemoProvider().chat([{"role": "user", "content": "n8n"}])
    assert not resp.tool_calls and "N8N_WEBHOOK_BASE_URL" in resp.content
