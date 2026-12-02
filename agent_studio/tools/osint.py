"""Digital-footprint check (OSINT) for a phone number or a username — PUBLIC sources only.

Inspired by the "Ghost tracker" terminal tools and by Sherlock (MIT, https://github.com/sherlock-project/sherlock)
whose site database is vendored in agent_studio/data/sherlock_sites.json.

What it does
  * phone   : number metadata (libphonenumber: country/region, carrier, type, timezone, formats) + public web search
              for the number's spellings + manual "dork" queries + a privacy checklist.
  * username: checks public profile pages on hundreds of sites (HTTP status / page text, Sherlock rules) and
              runs a public web search for the handle.
What it never does
  * people-search brokers (Truecaller/Getcontact…), unofficial WhatsApp/Telegram APIs, logged-in data, anything
    that is not a plain GET of a public page.  Meant for your own number/handle or with the owner's consent.
"""
from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from urllib.parse import urlparse

import phonenumbers
import requests
from phonenumbers import PhoneNumberFormat, carrier, geocoder, timezone as pn_timezone

from .. import config
from . import Tool

SITES_FILE = config.PROJECT_ROOT / "agent_studio" / "data" / "sherlock_sites.json"
_UA = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
SOCIAL_SITES = ["facebook.com", "instagram.com", "linkedin.com", "x.com", "tiktok.com", "t.me", "youtube.com", "reddit.com", "github.com", "pinterest.com"]
MAX_USERNAME = re.compile(r"^[A-Za-z0-9_.\-]{2,30}$")

GHOST_BANNER = """```
        .-.
       (o o)
       | O |     GHOST · فحص البصمة الرقمية
       |   |     digital footprint check — public sources only
       '~~~'     phone number · username
```"""

PRIVACY_TIPS = """### 🔒 كيف تقلّل بصمتك الرقمية / How to shrink your footprint
1. **راجع إعدادات الخصوصية** في WhatsApp/Telegram/Snapchat: من يرى رقمك، صورتك، "آخر ظهور"، وقم بتقييدها إلى جهات الاتصال.
2. **احذف رقمك من الملفات العامة** (Facebook، Instagram، LinkedIn، مواقع الإعلانات) ومن التعليقات والمنشورات القديمة.
3. **أخفِ رقمك من تطبيقات معرّف المتصل** (مثل Truecaller: Unlist phone number من إعدادات التطبيق).
4. **فعّل المصادقة الثنائية** ورمز PIN للتطبيقات/الشريحة حتى لا يُعاد تسجيل رقمك في مكان آخر.
5. **اطلب من Google إزالة النتائج** التي تعرض بياناتك الشخصية (أداة "Results about you").
6. **استخدم رقماً بديلاً** (VoIP/ثانٍ) للتسجيل في الخدمات غير المهمة.
> Use this tool on **your own** number/handle, or with the owner's consent. It reads public pages only — no people-search brokers, no unofficial APIs."""


# =============================================================================
# helpers
# =============================================================================
# Domains of people-search / caller-ID brokers. We never query these services directly
# and filter them out of generic web results: their "results" are unverifiable and
# using them is exactly what this tool is designed to avoid.
_BROKER_DOMAINS = frozenset((
    "truecaller.com", "getcontact.com", "411.com", "intelius.com", "whitepages.com",
    "beenverified.com", "spokeo.com", "radaris.com", "sync.me", "numlookup.net",
    "peekyou.com", "peoplefinders.com", "truthfinder.com", "fastpeoplesearch.com",
    "usphonebook.com", "callercomplaints.com", "shouldianswer.com", "infospace.com",
    "switchboard.com", "whocallsme.com", "nomorobo.com", "callerkit.com", "callfilter.app",
    "recycleyourbits.com", "anywho.com", "zabasearch.com", "phonesearchr.com",
))

def _is_broker(url: str) -> bool:
    host = (urlparse(url).netloc or "").lower().removeprefix("www.")
    return any(host == d or host.endswith("." + d) for d in _BROKER_DOMAINS)


def _web_search(query: str, max_results: int = 5) -> list[dict[str, str]]:
    try:
        from ddgs import DDGS

        with DDGS() as ddgs:
            results = ddgs.text(query, region="wt-wt", safesearch="moderate", max_results=max_results * 3)
    except Exception:  # noqa: BLE001
        return []
    out = []
    for r in results or []:
        url = str(r.get("href") or r.get("url") or "")
        if not url or _is_broker(url):
            continue
        out.append({"title": str(r.get("title") or r.get("h") or ""), "url": url, "snippet": str(r.get("body") or "").replace("\n", " ")[:220]})
        if len(out) >= max_results:
            break
    return out


def _format_results(results: list[dict[str, str]]) -> str:
    if not results:
        return "_(لا نتائج / no results)_"
    return "\n".join(f"- [{r['title'][:80]}]({r['url']}) — {r['snippet']}" for r in results if r["url"])


# =============================================================================
# phone
# =============================================================================
_TYPE_NAMES = {
    phonenumbers.PhoneNumberType.MOBILE: "هاتف محمول / mobile",
    phonenumbers.PhoneNumberType.FIXED_LINE: "هاتف ثابت / landline",
    phonenumbers.PhoneNumberType.FIXED_LINE_OR_MOBILE: "ثابت أو محمول / fixed or mobile",
    phonenumbers.PhoneNumberType.VOIP: "VoIP",
    phonenumbers.PhoneNumberType.PREMIUM_RATE: "رقم ممدوج / premium rate",
    phonenumbers.PhoneNumberType.TOLL_FREE: "مجاني / toll-free",
    phonenumbers.PhoneNumberType.SHARED_COST: "تكلفة مشتركة / shared cost",
    phonenumbers.PhoneNumberType.PERSONAL_NUMBER: "رقم شخصي / personal",
    phonenumbers.PhoneNumberType.PAGER: "Pager",
    phonenumbers.PhoneNumberType.UAN: "UAN",
    phonenumbers.PhoneNumberType.VOICEMAIL: "بريد صوتي / voicemail",
}


def analyze_phone(phone: str, region: str | None = None) -> dict[str, Any]:
    """Pure metadata from libphonenumber — no network."""
    raw = re.sub(r"[^\d+]", "", str(phone))
    if not raw:
        raise ValueError("empty phone number.")
    try:
        number = phonenumbers.parse(raw, (region or None) if not raw.startswith("+") else None)
    except phonenumbers.NumberParseException as exc:
        raise ValueError(f"cannot parse '{phone}' as a phone number ({exc}). Use E.164 like +213555123456 or pass region.") from exc
    national_digits = str(number.national_number)
    e164 = phonenumbers.format_number(number, PhoneNumberFormat.E164)
    intl = phonenumbers.format_number(number, PhoneNumberFormat.INTERNATIONAL)
    national = phonenumbers.format_number(number, PhoneNumberFormat.NATIONAL)
    variants: list[str] = []
    for v in (e164, e164.lstrip("+"), intl, re.sub(r"\D", "", intl), national, re.sub(r"\D", "", national), national_digits, national_digits[-8:]):
        if v and v not in variants:
            variants.append(v)
    location_ar = geocoder.description_for_number(number, "ar") if any("\u0600" <= c <= "\u06FF" for c in "ar") else ""
    location = location_ar or geocoder.description_for_number(number, "en") or ""
    return {
        "input": phone,
        "e164": e164,
        "international": intl,
        "national": national,
        "rfc3966": phonenumbers.format_number(number, PhoneNumberFormat.RFC3966),
        "country_code": number.country_code,
        "region": phonenumbers.region_code_for_number(number) or (region or "?"),
        "location": location,
        "carrier": carrier.name_for_number(number, "en") or "",
        "type": _TYPE_NAMES.get(phonenumbers.number_type(number), "غير معروف / unknown"),
        "timezones": list(pn_timezone.time_zones_for_number(number) or []),
        "valid": phonenumbers.is_valid_number(number),
        "possible": phonenumbers.is_possible_number(number),
        "variants": variants,
    }


def phone_dorks(info: dict[str, Any]) -> list[str]:
    base = [info["e164"], info["e164"].lstrip("+"), info["variants"][5] if len(info["variants"]) > 5 else info["national"]]
    return [f'"{v}" site:{site}' for v in base[:2] for site in SOCIAL_SITES] + [f'"{base[-1]}" "{info["region"]}"']


def phone_lookup(phone: str, region: str | None = None, web: bool = True) -> str:
    """Markdown report: number metadata + public web results + manual dorks + privacy tips."""
    try:
        info = analyze_phone(phone, region)
    except ValueError as exc:
        return f"ERROR: {exc}"
    web_text = ""
    if web:
        seen: list[dict[str, str]] = []
        for variant in (info["e164"], info["e164"].lstrip("+"), info["variants"][5] if len(info["variants"]) > 5 else info["national"]):
            for r in _web_search(f'"{variant}"', 5):
                if r["url"] and r["url"] not in [x["url"] for x in seen]:
                    seen.append(r)
            if len(seen) >= 8:
                break
        web_text = _format_results(seen[:8]) + "\n_ملاحظة: تُستبعد تلقائيًا نتائج مواقع البحث عن الأشخاص (Truecaller، Getcontact…)._"
    validity = "✅ صحيح" if info["valid"] else ("⚠️ ممكن لكن غير مؤكد" if info["possible"] else "❌ غير صالح")
    dorks = "\n".join(f"`{d}`" for d in phone_dorks(info))
    tz = ", ".join(info["timezones"]) or "—"
    lines = [
        GHOST_BANNER,
        f"\n## 📱 تقرير الرقم `{info['international']}`",
        "| البند | القيمة |",
        "|---|---|",
        f"| الصيغة الدولية (E.164) | `{info['e164']}` |",
        f"| الصيغة المحلية | `{info['national']}` |",
        f"| البلد / المنطقة | {info['location'] or '—'} ({info['region']}, +{info['country_code']}) |",
        f"| المشغّل (من بيانات الرقم) | {info['carrier'] or '— (غير متوفر لهذا البلد)'} |",
        f"| النوع | {info['type']} |",
        f"| المنطقة الزمنية | {tz} |",
        f"| الصلاحية | {validity} |",
        f"| صيغ البحث | {', '.join('`' + v + '`' for v in info['variants'][:5])} |",
        "\n### 🌐 نتائج البحث العام عن الرقم\n" + (web_text if web else "_(البحث معطّل)_"),
        "\n### 🔎 استعلامات للفحص اليدوي (انسخها إلى Google)\n" + dorks,
        "\n" + PRIVACY_TIPS,
    ]
    return "\n".join(lines)


# =============================================================================
# username
# =============================================================================
_sites_cache: dict[str, Any] | None = None


def load_sites() -> dict[str, Any]:
    global _sites_cache
    if _sites_cache is None:
        data = json.loads(SITES_FILE.read_text(encoding="utf-8"))
        _sites_cache = data
    return _sites_cache


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    return [str(value)] if isinstance(value, (str, int)) else [str(v) for v in value]


def check_site(name: str, spec: dict[str, Any], username: str, timeout: float = 12.0) -> dict[str, Any]:
    """Apply one Sherlock rule (status_code / message / response_url) with a single GET."""
    regex = spec.get("regexCheck")
    if regex and not re.match(regex, username):
        return {"site": name, "status": "invalid", "profile_url": spec["url"].format(username), "url_main": spec.get("urlMain", ""), "http": None, "ms": 0.0}
    probe = spec.get("urlProbe") or spec["url"]
    target = probe.format(username)
    profile_url = spec["url"].format(username)
    headers = {**_UA, **{k: str(v) for k, v in (spec.get("headers") or {}).items()}}
    started = time.perf_counter()
    try:
        r = requests.request((spec.get("request_method") or "GET").upper(), target, headers=headers, timeout=timeout, allow_redirects=True, stream=True)
        try:
            code = r.status_code
            final_url = str(r.url)
            body = ""
            if spec.get("errorType") == "message" and code < 500:
                chunk = r.raw.read(400_000, decode_content=True) or b""
                body = chunk.decode(r.encoding or "utf-8", errors="replace")
        finally:
            r.close()
    except requests.RequestException as exc:
        return {"site": name, "status": "unknown", "profile_url": profile_url, "url_main": spec.get("urlMain", ""), "http": None, "ms": (time.perf_counter() - started) * 1000, "note": type(exc).__name__}

    error_type = spec.get("errorType", "status_code")
    error_codes = {int(c) for c in _as_list(spec.get("errorCode")) if str(c).lstrip("-").isdigit()}
    status = "unknown"
    if error_type == "status_code":
        if code == 200:
            status = "found"
        elif code in (404, 410, 400) or code in error_codes:
            status = "not_found"
    elif error_type == "message":
        messages = _as_list(spec.get("errorMsg"))
        if code == 200:
            status = "not_found" if any(m and m in body for m in messages) else "found"
        elif code in (404, 410):
            status = "not_found"
    elif error_type == "response_url":
        error_url = str(spec.get("errorUrl") or spec.get("urlMain") or "")
        if code == 200:
            status = "not_found" if (error_url and (final_url.rstrip("/") == error_url.rstrip("/") or final_url.startswith(error_url))) else "found"
        elif code in (404, 410):
            status = "not_found"
    return {"site": name, "status": status, "profile_url": profile_url, "url_main": spec.get("urlMain", ""), "http": code, "ms": (time.perf_counter() - started) * 1000}


def username_search(username: str, scope: str = "fast", web: bool = True, include_nsfw: bool = False, max_workers: int = 12, timeout: float = 12.0) -> str:
    """Markdown report: which public sites expose a profile for `username`."""
    username = str(username or "").strip().lstrip("@")
    if not MAX_USERNAME.match(username):
        return f"ERROR: '{username}' is not a valid username (letters, digits, '_', '.', '-', 2–30 chars)."
    data = load_sites()
    sites: dict[str, dict[str, Any]] = data["sites"]
    names = data["_meta"]["default_sites"] if scope != "all" else list(sites)
    selected = [(n, sites[n]) for n in names if n in sites and (include_nsfw or not sites[n].get("isNSFW"))]
    started = time.perf_counter()
    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [pool.submit(check_site, n, spec, username, timeout) for n, spec in selected]
        for fut in futures:
            results.append(fut.result())
    elapsed = time.perf_counter() - started
    found = sorted((r for r in results if r["status"] == "found"), key=lambda r: r["site"].lower())
    missing = [r for r in results if r["status"] == "not_found"]
    unknown = sorted((r for r in results if r["status"] == "unknown"), key=lambda r: r["site"].lower())

    web_text = (_format_results(_web_search(f'"{username}" profile', 6)) + "\n_ملاحظة: تُستبعد تلقائيًا نتائج مواقع البحث عن الأشخاص._") if web else "_(معطّل)_"
    dorks = "\n".join(f'`"{username}" site:{s}`' for s in SOCIAL_SITES)
    lines = [
        GHOST_BANNER,
        f"\n## 👻 تقرير اسم المستخدم `{username}`",
        f"**الملخص:** ✅ {len(found)} حساب مرجّح · ❌ {len(missing)} غير موجود · ⚠️ {len(unknown)} تعذّر التحقق · "
        f"فُحص {len(results)} موقعاً في {elapsed:.1f} ثانية (النطاق: {'شامل' if scope == 'all' else 'سريع'})",
    ]
    if found:
        lines.append("\n### ✅ الحسابات المرجّحة — تحقق منها يدوياً\n| الموقع | الرابط | HTTP |\n|---|---|---|")
        lines += [f"| {r['site']} | [{r['profile_url']}]({r['profile_url']}) | {r['http']} |" for r in found]
    if unknown:
        preview = ", ".join(f"{r['site']} ({r['http'] or r.get('note', '')})" for r in unknown[:40])
        lines.append(f"\n### ⚠️ تعذّر التحقق ({len(unknown)}) — حجب/تقييد/انتهاء مهلة\n{preview}" + (" …" if len(unknown) > 40 else ""))
    lines += [
        "\n### 🌐 البحث العام عن الاسم\n" + web_text,
        "\n### 🔎 استعلامات للفحص اليدوي\n" + dorks,
        "\n" + PRIVACY_TIPS,
    ]
    return "\n".join(lines)


PHONE_LOOKUP_TOOL = Tool(
    name="phone_lookup",
    description=(
        "Digital-footprint check for a PHONE NUMBER using public sources only: country/region, carrier and type "
        "(libphonenumber), public web search for the number's spellings, manual search queries and a privacy checklist. "
        "Use only for the user's own number or with the owner's consent — no people-search brokers. / افحص بصمة رقم هاتف."
    ),
    parameters={
        "type": "object",
        "properties": {
            "phone": {"type": "string", "description": "Phone number, ideally E.164 (+213555123456)."},
            "region": {"type": "string", "description": "ISO country code (e.g. DZ) when the number has no '+' prefix."},
            "web": {"type": "boolean", "description": "Also run a public web search (default true)."},
        },
        "required": ["phone"],
    },
    func=phone_lookup,
    category="osint",
    timeout=60,
)
USERNAME_SEARCH_TOOL = Tool(
    name="username_search",
    description=(
        "Check which public sites expose a profile for a USERNAME (Sherlock rules: HTTP status / page text / redirect), "
        "plus a public web search for the handle. scope=fast (≈40 popular sites) or all (≈450). "
        "Use only for the user's own handle or with the owner's consent. / افحص أين استُخدم اسم مستخدم."
    ),
    parameters={
        "type": "object",
        "properties": {
            "username": {"type": "string", "description": "Handle without '@', e.g. 'asep'."},
            "scope": {"type": "string", "enum": ["fast", "all"], "description": "fast = popular sites (~10 s); all = full database (~2 min)."},
            "web": {"type": "boolean", "description": "Also run a public web search (default true)."},
        },
        "required": ["username"],
    },
    func=username_search,
    category="osint",
    timeout=300,
)

__all__ = ["analyze_phone", "check_site", "load_sites", "phone_dorks", "phone_lookup", "username_search", "PHONE_LOOKUP_TOOL", "USERNAME_SEARCH_TOOL"]
