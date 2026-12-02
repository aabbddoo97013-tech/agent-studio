"""Web search via DuckDuckGo (package ``ddgs``). Degrades gracefully if unavailable."""
from __future__ import annotations

from . import Tool


def web_search(query: str, max_results: int = 5) -> str:
    if not query or not query.strip():
        return "ERROR: empty query."
    max_results = max(1, min(int(max_results or 5), 8))
    try:
        from ddgs import DDGS  # imported lazily
    except ImportError:
        return "ERROR: web search is unavailable (package 'ddgs' not installed). Use wikipedia_search instead."
    try:
        with DDGS() as ddgs:
            results = ddgs.text(query.strip(), region="wt-wt", safesearch="moderate", max_results=max_results)
    except Exception as exc:  # noqa: BLE001 - network/provider errors vary widely
        # Graceful degradation: Wikipedia is key-less and reliable.
        from .wikipedia_tool import wikipedia_search

        fallback = wikipedia_search(query)
        note = f"(DuckDuckGo unavailable: {type(exc).__name__} — showing Wikipedia instead)\n\n"
        return note + fallback

    if not results:
        return f"No web results found for '{query}'."
    lines = [f"Web results for '{query}':"]
    for i, r in enumerate(results, 1):
        title = r.get("title") or r.get("h") or "(no title)"
        url = r.get("href") or r.get("url") or r.get("u") or ""
        body = (r.get("body") or r.get("snippet") or "").strip().replace("\n", " ")
        lines.append(f"{i}. {title}\n   {body[:250]}\n   {url}")
    return "\n".join(lines)


WEB_SEARCH_TOOL = Tool(
    name="web_search",
    description=(
        "Search the web (DuckDuckGo) and return titles, snippets and URLs. Use for recent events, "
        "prices, news or anything Wikipedia may not cover. / ابحث في الإنترنت."
    ),
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Search keywords."},
            "max_results": {"type": "integer", "description": "Number of results (1-8). Default 5.", "minimum": 1, "maximum": 8},
        },
        "required": ["query"],
    },
    func=web_search,
    category="web",
)

__all__ = ["web_search", "WEB_SEARCH_TOOL"]
