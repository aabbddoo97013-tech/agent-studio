"""Digital-footprint tools: phone metadata (offline) and username checks (mocked HTTP)."""
import pytest

from agent_studio.tools.osint import analyze_phone, check_site, load_sites, phone_dorks, phone_lookup, username_search


def test_analyze_phone_algerian_number():
    info = analyze_phone("0555123456", "DZ")
    assert info["e164"] == "+213555123456" and info["national"] == "0555 12 34 56"
    assert info["region"] == "DZ" and info["valid"] and "mobile" in info["type"]
    assert "+213555123456" in info["variants"] and "0555123456" in info["variants"] and "555123456" in info["variants"]


@pytest.mark.parametrize("number, region, expected", [("+33612345678", None, "FR"), ("+12125551234", None, "US"), ("+447400123456", None, "GB"), ("07400123456", "GB", "GB")])
def test_analyze_phone_countries(number, region, expected):
    assert analyze_phone(number, region)["region"] == expected


def test_analyze_phone_errors():
    with pytest.raises(ValueError):
        analyze_phone("123", None)
    with pytest.raises(ValueError):
        analyze_phone("", None)
    assert phone_lookup("abc").startswith("ERROR")


def test_phone_dorks_and_report(monkeypatch):
    monkeypatch.setattr("agent_studio.tools.osint._web_search", lambda q, n=5: [{"title": "Listing", "url": "https://x/y", "snippet": "s"}])
    info = analyze_phone("+213555123456")
    dorks = phone_dorks(info)
    assert any('"213555123456" site:facebook.com' in d for d in dorks)
    report = phone_lookup("+213555123456", web=True)
    assert "GHOST" in report and "+213555123456" in report and "Ooredoo" in report and "Listing" in report and "site:t.me" in report
    assert "ERROR" not in report


def test_sherlock_rules_status_code_and_message(monkeypatch):
    assert "GitHub" in load_sites()["sites"]

    class R:
        def __init__(self, code, text="", url=""):
            self.status_code, self._text, self.url = code, text, url
            self.raw = self
            self.encoding = "utf-8"
            self.content = text.encode()

        def read(self, n, decode_content=True):
            return self.content

        def close(self):
            pass

    def fake_request(method, url, **kw):
        if "github.com/torvalds" in url:
            return R(200)
        if "github.com/zzqx" in url:
            return R(404)
        if "t.me/torvalds":
            return R(200, "<div class='tgme_page_title'>Torvalds</div>")
        return R(500)

    import agent_studio.tools.osint as osint

    sites = load_sites()["sites"]
    monkeypatch.setattr(osint.requests, "request", fake_request)
    assert check_site("GitHub", sites["GitHub"], "torvalds")["status"] == "found"
    assert check_site("GitHub", sites["GitHub"], "zzqx9v7k2m")["status"] == "not_found"
    assert check_site("GitHub", sites["GitHub"], "zzqx9v7k2m")["profile_url"] == "https://www.github.com/zzqx9v7k2m"
    # message rule: Telegram's "not found" text present -> not_found
    monkeypatch.setattr(osint.requests, "request", lambda m, u, **kw: R(200, "<title>Telegram Messenger</title>"))
    assert check_site("Telegram", sites["Telegram"], "anyname")["status"] == "not_found"
    # regex rule: invalid handle for Telegram
    assert check_site("Telegram", sites["Telegram"], "ab")["status"] == "invalid"


def test_username_search_report(monkeypatch):
    import agent_studio.tools.osint as osint

    calls = []

    def fake_check(name, spec, username, timeout=12.0):
        calls.append(name)
        status = "found" if name in ("GitHub", "TikTok") else ("unknown" if name == "LinkedIn" else "not_found")
        return {"site": name, "status": status, "profile_url": spec["url"].format(username), "url_main": spec.get("urlMain", ""), "http": 200 if status == "found" else 404, "ms": 1.0}

    monkeypatch.setattr(osint, "check_site", fake_check)
    monkeypatch.setattr(osint, "_web_search", lambda q, n=5: [{"title": "T", "url": "https://t/x", "snippet": "s"}])
    report = username_search("@asep", scope="fast", web=True)
    assert "asep" in report and "✅ 2 حساب" in report and "github.com/asep" in report and "[T](https://t/x)" in report
    assert "LinkedIn" in report and "site:instagram.com" in report
    assert "ERROR" in username_search("bad name!", scope="fast")
