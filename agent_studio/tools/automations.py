"""Automation & backend integrations: n8n webhooks and Supabase (PostgREST).

Both are **opt-in**: nothing is called until the user configures the endpoint in ``.env`` or the
sidebar keys (``N8N_WEBHOOK_BASE_URL`` / ``SUPABASE_URL`` + ``SUPABASE_KEY``).

* ``n8n_webhook``  – trigger one workflow of the user's own n8n instance (base URL is fixed in
  the environment; ``workflow`` is a single path segment, so the tool can never reach another host).
* ``supabase_query`` – read rows through PostgREST (RLS of the chosen key applies); an empty table
  name returns the schema so the agent can discover tables/columns before querying.
* ``supabase_insert`` – insert rows; refused unless ``SUPABASE_ALLOW_WRITE=1``.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any
from urllib.parse import urlparse

import requests

from .. import config
from . import Tool

_MAX_CHARS = 4000
# n8n: one webhook path (segments may contain "/", but no "..", "?" or "#")
_WEBHOOK_PATH = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-/]{0,120}$")
# Supabase: [schema.]table, column names, "col.asc|nullslast"
_TABLE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?$")
_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_ORDER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\.(?:asc|desc)(?:\.(?:nullsfirst|nullslast))?$")


def _clip(text: str, limit: int = _MAX_CHARS) -> str:
    return text if len(text) <= limit else text[:limit] + f"\n… [truncated, {len(text) - limit} more characters]"


def _pretty(body: str) -> str:
    try:
        return json.dumps(json.loads(body), ensure_ascii=False, indent=2)
    except ValueError:
        return body


# ----------------------------------------------------------------------------- n8n
def n8n_webhook(workflow: str, payload: dict[str, Any] | None = None, method: str = "POST") -> str:
    """Trigger an n8n workflow webhook (POST JSON or GET) on the configured n8n instance."""
    base = (config.get_key("N8N_WEBHOOK_BASE_URL") or "").rstrip("/")
    if not base:
        return (
            "ERROR: n8n is not configured. Set N8N_WEBHOOK_BASE_URL to your instance's webhook root "
            "(e.g. http://127.0.0.1:5678/webhook or https://n8n.example.com/webhook) in .env or the sidebar keys, "
            "then call n8n_webhook(workflow='<path>', payload={...})."
        )
    if not base.startswith(("http://", "https://")):
        return f"ERROR: N8N_WEBHOOK_BASE_URL must start with http:// or https:// (got '{base}')."
    workflow = (workflow or "").strip().strip("/")
    if not _WEBHOOK_PATH.match(workflow) or ".." in workflow:
        return "ERROR: workflow must be a webhook path like 'daily-report' or 'ops/backup' (letters, digits, '_', '-', '/')."
    method = (method or "POST").upper()
    if method not in ("GET", "POST"):
        return "ERROR: method must be GET or POST."
    headers = {"Accept": "application/json"}
    header_name, token = config.get_key("N8N_WEBHOOK_HEADER"), config.get_key("N8N_WEBHOOK_TOKEN")
    if header_name and token:
        headers[header_name] = token
    payload = payload or {}
    url = f"{base}/{workflow}"
    try:
        if method == "GET":
            r = requests.get(url, params=payload, headers=headers, timeout=60)
        else:
            r = requests.post(url, json=payload, headers={**headers, "Content-Type": "application/json"}, timeout=60)
    except requests.RequestException as exc:
        return f"ERROR: cannot reach n8n at {urlparse(url).netloc} ({type(exc).__name__}: {str(exc)[:160]}). Is n8n running?"
    if r.status_code == 404:
        return (
            f"ERROR: n8n answered 404 for `{url}` — the workflow is not active, or the path differs. "
            "Use the production path (/webhook/<path>) for active workflows; /webhook-test/<path> only works while "
            "listening in the editor. / السيناريو غير مفعّل أو المسار مختلف."
        )
    if r.status_code >= 400:
        return f"ERROR: n8n answered {r.status_code}: {r.text[:300]}"
    body = _pretty(r.text.strip()) if r.text.strip() else "(empty body — workflow accepted the call)"
    return f"✅ n8n workflow `{workflow}` → HTTP {r.status_code} ({method} {url})\n{body}"


# ----------------------------------------------------------------------------- Supabase
def _supabase() -> tuple[str, str] | str:
    url = (config.get_key("SUPABASE_URL") or "").rstrip("/")
    key = config.get_key("SUPABASE_KEY", "SUPABASE_ANON_KEY", "SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        return (
            "ERROR: Supabase is not configured. Set SUPABASE_URL (https://<project>.supabase.co) and SUPABASE_KEY "
            "(anon key = respects RLS, service_role key = bypasses RLS — prefer the anon key) in .env or the sidebar keys."
        )
    if not url.startswith(("http://", "https://")):
        return f"ERROR: SUPABASE_URL must start with http:// or https:// (got '{url}')."
    return url, key


def _sb_headers(key: str, extra: dict[str, str] | None = None) -> dict[str, str]:
    h = {"apikey": key, "Authorization": f"Bearer {key}", "Accept": "application/json"}
    if extra:
        h.update(extra)
    return h


def _sb_call(url: str, key: str, path: str, *, params: dict[str, Any] | None = None,
             method: str = "GET", body: Any = None, extra_headers: dict[str, str] | None = None) -> str:
    try:
        r = requests.request(method, f"{url}/rest/v1/{path}", params=params, json=body,
                             headers=_sb_headers(key, extra_headers), timeout=60)
    except requests.RequestException as exc:
        return f"ERROR: cannot reach Supabase at {urlparse(url).netloc} ({type(exc).__name__}: {str(exc)[:160]})."
    if r.status_code >= 400:
        hint = " (hint: 401 = wrong key, 403/empty = row-level security blocks this key, 404 = unknown table)" if r.status_code in (401, 403, 404) else ""
        return f"ERROR: Supabase answered {r.status_code}: {r.text[:300]}{hint}"
    return r.text


def _sb_schema(url: str, key: str) -> str:
    """Table/column overview from the PostgREST OpenAPI root (``GET /rest/v1/`` with Accept: application/openapi+json)."""
    try:
        r = requests.get(f"{url}/rest/v1/", headers=_sb_headers(key, {"Accept": "application/openapi+json"}), timeout=60)
    except requests.RequestException as exc:
        return f"ERROR: cannot reach Supabase at {urlparse(url).netloc} ({type(exc).__name__}: {str(exc)[:160]})."
    if r.status_code >= 400:
        return f"ERROR: Supabase answered {r.status_code}: {r.text[:300]}"
    try:
        defs = (r.json() or {}).get("definitions") or {}
    except ValueError:
        return f"ERROR: unexpected schema response: {r.text[:300]}"
    lines = [f"Supabase tables exposed through PostgREST ({len(defs)}):"]
    for name, spec in list(defs.items())[:80]:
        cols = spec.get("properties") or {}
        required = set(spec.get("required") or [])
        rendered = ", ".join(f"{c}{'' if c not in required else '*'}: {p.get('format') or p.get('type', '?')}" for c, p in list(cols.items())[:12])
        more = f" … +{len(cols) - 12}" if len(cols) > 12 else ""
        lines.append(f"- `{name}` ({len(cols)} cols{', * = required' if required else ''}): {rendered}{more}")
    return _clip("\n".join(lines))


def _check_cols(mapping: dict[str, Any]) -> str | None:
    for col in mapping:
        if not _IDENT.match(str(col)):
            return f"ERROR: invalid column name '{col}'."
    return None


def supabase_query(table: str = "", select: str = "*", eq: dict[str, Any] | None = None,
                   order: str | None = None, limit: int = 50, offset: int = 0) -> str:
    """Read rows from a Supabase table via PostgREST (empty `table` → list tables/columns)."""
    cfg = _supabase()
    if isinstance(cfg, str):
        return cfg
    url, key = cfg
    table = (table or "").strip()
    if not table:
        return _sb_schema(url, key)
    if not _TABLE.match(table):
        return "ERROR: table must look like 'contacts' or 'public.contacts' (letters, digits, '_')."
    eq = eq or {}
    bad = _check_cols(eq)
    if bad:
        return bad
    params: dict[str, Any] = {"select": select or "*"}
    for col, value in eq.items():
        params[col] = "is.null" if value is None else f"eq.{value}"
    if order:
        if not _ORDER.match(order):
            return "ERROR: order must look like 'created_at.desc' or 'name.asc.nullsfirst'."
        params["order"] = order
    try:
        limit, offset = max(1, min(int(limit), 1000)), max(0, min(int(offset), 100_000))
    except (TypeError, ValueError):
        return "ERROR: limit/offset must be integers."
    params["limit"], params["offset"] = limit, offset
    raw = _sb_call(url, key, table, params=params)
    if raw.startswith("ERROR"):
        return raw
    try:
        rows = json.loads(raw) if raw.strip() else []
    except ValueError:
        return f"Supabase `{table}` → non-JSON response:\n{_clip(raw)}"
    note = f"{len(rows)} row(s) in this window (limit {limit}, offset {offset})" if isinstance(rows, list) else "object response"
    body = json.dumps(rows, ensure_ascii=False, indent=2)
    text = f"Supabase `{table}` — {note}\n{body}"
    if isinstance(rows, list) and not rows and not eq:
        text += "\n(empty — the table may be empty, or row-level security hides it from this key)"
    return _clip(text)


def supabase_insert(table: str, rows: dict[str, Any] | list[dict[str, Any]]) -> str:
    """Insert one row (object) or several rows (list of objects) into a Supabase table. Requires SUPABASE_ALLOW_WRITE=1."""
    if os.getenv("SUPABASE_ALLOW_WRITE", "").strip() not in ("1", "true", "yes"):
        return (
            "ERROR: writes are disabled. Set SUPABASE_ALLOW_WRITE=1 in .env to let the agent insert rows "
            "(the anon key still respects your RLS policies). / الكتابة معطّلة افتراضياً."
        )
    cfg = _supabase()
    if isinstance(cfg, str):
        return cfg
    url, key = cfg
    table = (table or "").strip()
    if not _TABLE.match(table):
        return "ERROR: table must look like 'contacts' or 'public.contacts' (letters, digits, '_')."
    rows = [rows] if isinstance(rows, dict) else rows
    if not rows or not all(isinstance(r, dict) and r for r in rows):
        return "ERROR: rows must be a non-empty object or a list of non-empty objects."
    for r in rows:
        bad = _check_cols(r)
        if bad:
            return bad
    if len(rows) > 500:
        return "ERROR: at most 500 rows per call."
    raw = _sb_call(url, key, table, method="POST", body=rows, extra_headers={"Prefer": "return=representation"})
    if raw.startswith("ERROR"):
        return raw
    try:
        inserted = json.loads(raw)
        n = len(inserted) if isinstance(inserted, list) else 1
    except ValueError:
        n = len(rows)
    return f"✅ inserted {n} row(s) into Supabase `{table}`\n{_clip(_pretty(raw))}"


N8N_TOOL = Tool(
    name="n8n_webhook",
    description=(
        "Trigger one workflow of the user's own n8n instance through its webhook (automation: emails, sheets, "
        "CRM, Telegram bots…). Requires N8N_WEBHOOK_BASE_URL. `workflow` is the webhook path, e.g. 'daily-report'; "
        "pass a JSON object as `payload`. / شغّل سيناريو أتمتة في n8n."
    ),
    parameters={
        "type": "object",
        "properties": {
            "workflow": {"type": "string", "description": "Webhook path after the base URL, e.g. 'daily-report' (no leading slash)."},
            "payload": {"type": "object", "description": "JSON body sent to the workflow (its 'Webhook' node reads it)."},
            "method": {"type": "string", "enum": ["POST", "GET"], "description": "HTTP method the webhook node expects (default POST)."},
        },
        "required": ["workflow"],
    },
    func=n8n_webhook,
    category="automations",
    timeout=90,
)

SUPABASE_QUERY_TOOL = Tool(
    name="supabase_query",
    description=(
        "Read rows from the user's Supabase (Postgres) table through PostgREST. Call with an empty table first to "
        "list tables and columns. Filters are equality filters (`eq`), plus ordering and a limit window. "
        "Requires SUPABASE_URL + SUPABASE_KEY. / اقرأ بيانات من جدول Supabase."
    ),
    parameters={
        "type": "object",
        "properties": {
            "table": {"type": "string", "description": "Table name, e.g. 'contacts' (or 'public.contacts'). Empty = list tables/columns."},
            "select": {"type": "string", "description": "Columns to return, PostgREST syntax: '*' (default), 'id,name' or nested 'name,orders(id)'."},
            "eq": {"type": "object", "description": "Equality filters {column: value}; use null for IS NULL."},
            "order": {"type": "string", "description": "e.g. 'created_at.desc'."},
            "limit": {"type": "integer", "description": "Max rows (1–1000, default 50)."},
            "offset": {"type": "integer", "description": "Rows to skip for paging (default 0)."},
        },
        "required": [],
    },
    func=supabase_query,
    category="automations",
    timeout=60,
)

SUPABASE_INSERT_TOOL = Tool(
    name="supabase_insert",
    description=(
        "Insert one row (object) or several rows (array of objects) into the user's Supabase table. Refused unless "
        "SUPABASE_ALLOW_WRITE=1; the anon key still obeys RLS policies. / أضف صفاً أو أكثر إلى جدول Supabase."
    ),
    parameters={
        "type": "object",
        "properties": {
            "table": {"type": "string", "description": "Table name, e.g. 'leads'."},
            "rows": {"type": "array", "items": {"type": "object"}, "minItems": 1, "maxItems": 500,
                     "description": "Row objects to insert, e.g. [{\"name\": \"Sara\", \"city\": \"Tizi Ouzou\"}]."},
        },
        "required": ["table", "rows"],
    },
    func=supabase_insert,
    category="automations",
    timeout=60,
)
