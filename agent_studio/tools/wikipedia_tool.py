"""Wikipedia lookup — free, key-less source of factual summaries (any language)."""
from __future__ import annotations

import re
import urllib.parse

import requests

from .. import config
from . import Tool


def has_arabic(text: str) -> bool:
    return re.search(r"[\u0600-\u06FF]", text) is not None


def wikipedia_search(query: str, lang: str = "auto", max_chars: int = 1000) -> str:
    if not query or not query.strip():
        return "ERROR: empty query."
    query = query.strip()
    if lang not in ("ar", "en", "fr", "es", "de", "tr"):
        lang = "ar" if has_arabic(query) else "en"

    def _lookup(language: str) -> str | None:
        url = f"https://{language}.wikipedia.org/w/api.php"
        params = {
            "action": "query",
            "generator": "search",
            "gsrsearch": query,
            "gsrlimit": 1,
            "prop": "extracts|info",
            "exintro": 1,
            "explaintext": 1,
            "inprop": "url",
            "redirects": 1,
            "format": "json",
            "formatversion": 2,
        }
        resp = requests.get(url, params=params, headers={"User-Agent": config.USER_AGENT}, timeout=config.HTTP_TIMEOUT_SECONDS)
        resp.raise_for_status()
        pages = (resp.json() or {}).get("query", {}).get("pages") or []
        if not pages:
            return None
        page = pages[0]
        extract = (page.get("extract") or "").strip()
        if not extract:
            return None
        title = page.get("title", query)
        link = page.get("fullurl") or f"https://{language}.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"
        if len(extract) > max_chars:
            extract = extract[:max_chars].rsplit(" ", 1)[0] + " …"
        return f"**{title}** ({language}.wikipedia.org)\n\n{extract}\n\n🔗 {link}"

    try:
        result = _lookup(lang)
        if result is None and lang != "en":
            result = _lookup("en")
        if result is None:
            return f"No Wikipedia article found for '{query}'. / لم يتم العثور على مقال بهذا الاسم."
        return result
    except requests.RequestException as exc:
        return f"ERROR: Wikipedia unreachable ({type(exc).__name__}). Try again later."


WIKIPEDIA_TOOL = Tool(
    name="wikipedia_search",
    description=(
        "Search Wikipedia and return the introduction of the best matching article (with URL). "
        "Use for facts about people, places, organisations, concepts and history. "
        "'lang' can be auto/ar/en/fr/es/de. / ابحث في ويكيبيديا وأعد ملخصاً."
    ),
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Short search query, e.g. 'Abdelhamid Ben Badis', 'الجزائر'."},
            "lang": {"type": "string", "enum": ["auto", "ar", "en", "fr", "es", "de", "tr"], "description": "Wikipedia language; 'auto' picks by the query's script."},
        },
        "required": ["query"],
    },
    func=wikipedia_search,
    category="web",
)

__all__ = ["wikipedia_search", "WIKIPEDIA_TOOL"]
