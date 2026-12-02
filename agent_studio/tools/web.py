"""Web reading: key-less URL → text (read_url) and Firecrawl (scrape/search, needs FIRECRAWL_API_KEY)."""
from __future__ import annotations

import html as html_module
import ipaddress
import re
import socket
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlparse

import requests

from .. import config
from . import Tool

FIRECRAWL_API = "https://api.firecrawl.dev/v1"
_SKIP = {"script", "style", "noscript", "svg", "head", "iframe", "canvas", "nav", "aside", "form", "button", "select", "footer", "header"}
_BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article", "header", "footer", "blockquote", "pre", "ul", "ol", "table"}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0
        self.title = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:  # noqa: D401
        if tag in _SKIP:
            self._skip += 1
        if tag in _BLOCK:
            self.parts.append("\n")
        if tag == "li":
            self.parts.append("- ")

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP and self._skip:
            self._skip -= 1
        if tag in _BLOCK:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)


def html_to_text(html: str, max_chars: int = 6000) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
    title = re.sub(r"\s+", " ", html_module.unescape(m.group(1))).strip() if m else ""
    parser = _TextExtractor()
    try:
        parser.feed(html)
    except Exception:  # noqa: BLE001 - never fail on malformed HTML
        pass
    text = "".join(parser.parts)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    if title:
        text = f"# {title}\n\n{text}"
    return text[:max_chars] + ("\n…[truncated]" if len(text) > max_chars else "")


def _is_public_host(host: str) -> bool:
    if not host or host.endswith(".local") or host == "localhost":
        return False
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            return False
    return True


def _check_url(url: str) -> str | None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return f"ERROR: '{url}' is not an http(s) URL."
    if not config.allow_private_urls() and not _is_public_host(parsed.hostname):
        return f"ERROR: '{parsed.hostname}' resolves to a private/local address — blocked (set AGENT_STUDIO_ALLOW_PRIVATE_URLS=1 to allow)."
    return None


def read_url(url: str, max_chars: int = 6000) -> str:
    """Fetch a public web page and return its readable text (no API key)."""
    error = _check_url(url)
    if error:
        return error
    try:
        r = requests.get(url, headers={"User-Agent": config.USER_AGENT, "Accept": "text/html,application/xhtml+xml,application/json,text/plain;q=0.9,*/*;q=0.8"}, timeout=config.HTTP_TIMEOUT_SECONDS)
    except requests.RequestException as exc:
        return f"ERROR: could not fetch {url} ({type(exc).__name__})."
    if r.status_code >= 400:
        return f"ERROR: {url} returned HTTP {r.status_code}."
    ctype = r.headers.get("content-type", "")
    if "html" in ctype:
        text = html_to_text(r.text, max_chars)
    elif ctype.startswith(("text/", "application/json")) or "xml" in ctype:
        text = r.text[:max_chars]
    else:
        return f"ERROR: {url} is {ctype or 'binary'} — not readable text."
    return f"URL: {r.url}\n\n{text}"


def firecrawl_scrape(url: str, format: str = "markdown", max_chars: int = 8000) -> str:
    """Firecrawl /scrape — clean markdown (or HTML) for LLMs. Requires FIRECRAWL_API_KEY."""
    key = config.get_key("FIRECRAWL_API_KEY")
    if not key:
        return "ERROR: FIRECRAWL_API_KEY is not set (free key: https://firecrawl.dev). Falling back is possible with read_url."
    fmt = "html" if format == "html" else "markdown"
    try:
        r = requests.post(f"{FIRECRAWL_API}/scrape", json={"url": url, "formats": [fmt]}, headers={"Authorization": f"Bearer {key}"}, timeout=60)
    except requests.RequestException as exc:
        return f"ERROR: Firecrawl unreachable ({type(exc).__name__})."
    if r.status_code >= 400 or not r.json().get("success", True):
        return f"ERROR: Firecrawl {r.status_code}: {r.text[:300]}"
    data: dict[str, Any] = r.json().get("data", {})
    meta = data.get("metadata", {})
    body = str(data.get(fmt) or "")[:max_chars]
    return f"URL: {meta.get('url', url)}\nTitle: {meta.get('title', '')}\n\n{body}"


def firecrawl_search(query: str, limit: int = 5) -> str:
    """Firecrawl /search — web search with page content. Requires FIRECRAWL_API_KEY."""
    key = config.get_key("FIRECRAWL_API_KEY")
    if not key:
        return "ERROR: FIRECRAWL_API_KEY is not set (free key: https://firecrawl.dev). Use web_search instead."
    try:
        r = requests.post(f"{FIRECRAWL_API}/search", json={"query": query, "limit": max(1, min(int(limit), 10))}, headers={"Authorization": f"Bearer {key}"}, timeout=60)
    except requests.RequestException as exc:
        return f"ERROR: Firecrawl unreachable ({type(exc).__name__})."
    if r.status_code >= 400 or not r.json().get("success", True):
        return f"ERROR: Firecrawl {r.status_code}: {r.text[:300]}"
    results = r.json().get("data") or []
    if not results:
        return f"No results for '{query}'."
    lines = [f"Firecrawl results for '{query}':"]
    for i, item in enumerate(results, 1):
        snippet = (item.get("markdown") or item.get("description") or "").replace("\n", " ")[:250]
        lines.append(f"{i}. {item.get('title', '')}\n   {snippet}\n   {item.get('url', '')}")
    return "\n".join(lines)


READ_URL_TOOL = Tool(
    name="read_url",
    description="Fetch a public web page (HTML/JSON/text) and return its readable text — no API key. Use for articles, docs, APIs. / اقرأ محتوى رابط.",
    parameters={
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "http(s) URL."},
            "max_chars": {"type": "integer", "description": "Max characters to return (default 6000)."},
        },
        "required": ["url"],
    },
    func=read_url,
    category="web",
    timeout=30,
)
FIRECRAWL_SCRAPE_TOOL = Tool(
    name="firecrawl_scrape",
    description="Scrape one URL into clean markdown via Firecrawl (handles JS pages, better than read_url). Needs FIRECRAWL_API_KEY. / استخرج محتوى صفحة عبر Firecrawl.",
    parameters={
        "type": "object",
        "properties": {
            "url": {"type": "string"},
            "format": {"type": "string", "enum": ["markdown", "html"]},
            "max_chars": {"type": "integer"},
        },
        "required": ["url"],
    },
    func=firecrawl_scrape,
    category="web",
    timeout=90,
)
FIRECRAWL_SEARCH_TOOL = Tool(
    name="firecrawl_search",
    description="Web search with page content via Firecrawl. Needs FIRECRAWL_API_KEY; otherwise use web_search. / ابحث عبر Firecrawl.",
    parameters={
        "type": "object",
        "properties": {"query": {"type": "string"}, "limit": {"type": "integer", "minimum": 1, "maximum": 10}},
        "required": ["query"],
    },
    func=firecrawl_search,
    category="web",
    timeout=90,
)

__all__ = ["read_url", "firecrawl_scrape", "firecrawl_search", "html_to_text", "READ_URL_TOOL", "FIRECRAWL_SCRAPE_TOOL", "FIRECRAWL_SEARCH_TOOL"]
