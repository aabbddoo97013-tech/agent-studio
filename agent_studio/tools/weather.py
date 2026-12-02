"""Weather via Open-Meteo — free, no API key (geocoding + forecast)."""
from __future__ import annotations

import re
from typing import Any

import requests

from .. import config
from . import Tool

_GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# WMO weather interpretation codes -> (arabic, english)
_CODES: dict[int, tuple[str, str]] = {
    0: ("صافٍ", "Clear sky"),
    1: ("صافٍ غالباً", "Mainly clear"),
    2: ("غائم جزئياً", "Partly cloudy"),
    3: ("غائم", "Overcast"),
    45: ("ضباب", "Fog"),
    48: ("ضباب متجمد", "Depositing rime fog"),
    51: ("رذاذ خفيف", "Light drizzle"),
    53: ("رذاذ", "Moderate drizzle"),
    55: ("رذاذ كثيف", "Dense drizzle"),
    56: ("رذاذ متجمد خفيف", "Light freezing drizzle"),
    57: ("رذاذ متجمد كثيف", "Dense freezing drizzle"),
    61: ("مطر خفيف", "Slight rain"),
    63: ("مطر", "Moderate rain"),
    65: ("مطر غزير", "Heavy rain"),
    66: ("مطر متجمد خفيف", "Light freezing rain"),
    67: ("مطر متجمد غزير", "Heavy freezing rain"),
    71: ("ثلج خفيف", "Slight snowfall"),
    73: ("ثلج", "Moderate snowfall"),
    75: ("ثلج كثيف", "Heavy snowfall"),
    77: ("حبيبات ثلجية", "Snow grains"),
    80: ("زخات مطر خفيفة", "Slight rain showers"),
    81: ("زخات مطر", "Moderate rain showers"),
    82: ("زخات مطر عنيفة", "Violent rain showers"),
    85: ("زخات ثلجية خفيفة", "Slight snow showers"),
    86: ("زخات ثلجية ثقيلة", "Heavy snow showers"),
    95: ("عاصفة رعدية", "Thunderstorm"),
    96: ("عاصفة رعدية مع بَرَد خفيف", "Thunderstorm with slight hail"),
    99: ("عاصفة رعدية مع بَرَد شديد", "Thunderstorm with heavy hail"),
}
_DAY_LABELS = ("اليوم/Today", "غداً/Tomorrow", "بعد غد/Day after")


def _describe(code: int) -> str:
    ar, en = _CODES.get(code, ("غير معروف", "Unknown"))
    return f"{ar} / {en}"


def _session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": config.USER_AGENT})
    return s


_QUALIFIERS = re.compile(r"\b(?:العاصمة|العاصمه|مدينة|بلدية|city\s+of|the\s+city\s+of|city)\b", re.IGNORECASE)


def _candidates(city: str) -> list[str]:
    """Name variants to try: as-is, without leading 'ال', without qualifier words."""
    out: list[str] = []
    for variant in (city, city.removeprefix("ال").strip(), _QUALIFIERS.sub(" ", city).strip()):
        variant = re.sub(r"\s+", " ", variant).strip()
        if variant and variant not in out:
            out.append(variant)
    return out or [city]


def geocode(city: str) -> dict[str, Any] | None:
    """Open-Meteo geocoding; Arabic names resolve with language=ar, Latin ones with en."""
    languages = ("ar", "en") if re.search(r"[\u0600-\u06FF]", city) else ("en", "ar")
    with _session() as s:
        for language in languages:
            for candidate in _candidates(city.strip()):
                resp = s.get(
                    _GEO_URL,
                    params={"name": candidate, "count": 1, "language": language, "format": "json"},
                    timeout=config.HTTP_TIMEOUT_SECONDS,
                )
                resp.raise_for_status()
                results = resp.json().get("results") or []
                if results:
                    return results[0]
    return None


def get_weather(city: str, days: int = 1) -> str:
    if not city or not city.strip():
        return "ERROR: no city given."
    days = max(1, min(int(days or 1), 3))
    try:
        place = geocode(city.strip())
    except requests.RequestException as exc:
        return f"ERROR: weather service unreachable ({type(exc).__name__}). Try again later."
    if not place:
        return f"ERROR: city not found: '{city}'. Try the English name (e.g. Algiers, Paris, Tokyo). / لم يتم العثور على المدينة."

    lat, lon = place["latitude"], place["longitude"]
    name = place.get("name", city)
    country = place.get("country", "")
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone": place.get("timezone") or "auto",
        "forecast_days": days,
    }
    try:
        with _session() as s:
            resp = s.get(_FORECAST_URL, params=params, timeout=config.HTTP_TIMEOUT_SECONDS)
            resp.raise_for_status()
            data = resp.json()
    except requests.RequestException as exc:
        return f"ERROR: weather service unreachable ({type(exc).__name__}). Try again later."

    cur = data.get("current") or {}
    daily = data.get("daily") or {}
    lines = [
        f"🌤️ {name}, {country} — {cur.get('time', '')}",
        f"🌡️ {cur.get('temperature_2m', '?')}°C (feels {cur.get('apparent_temperature', '?')}°C) · {_describe(int(cur.get('weather_code', -1)))}",
        f"💧 humidity {cur.get('relative_humidity_2m', '?')}% · 🌧️ precipitation {cur.get('precipitation', '?')} mm · 💨 wind {cur.get('wind_speed_10m', '?')} km/h",
    ]
    codes = daily.get("weather_code") or []
    tmax = daily.get("temperature_2m_max") or []
    tmin = daily.get("temperature_2m_min") or []
    prob = daily.get("precipitation_probability_max") or []
    dates = daily.get("time") or []
    for i in range(min(days, len(codes))):
        label = _DAY_LABELS[min(i, len(_DAY_LABELS) - 1)]
        rain = f" · ☔ {prob[i]}%" if i < len(prob) and prob[i] is not None else ""
        lines.append(f"📅 {label} ({dates[i] if i < len(dates) else ''}): {tmin[i] if i < len(tmin) else '?'}°C … {tmax[i] if i < len(tmax) else '?'}°C · {_describe(int(codes[i]))}{rain}")
    lines.append(f"📍 {lat:.2f}, {lon:.2f} · source: open-meteo.com")
    return "\n".join(lines)


WEATHER_TOOL = Tool(
    name="get_weather",
    description=(
        "Current weather and a 1-3 day forecast for a city (Open-Meteo, no API key). "
        "City names in Arabic or English work. / الطقس الحالي وتوقعاته لأي مدينة."
    ),
    parameters={
        "type": "object",
        "properties": {
            "city": {"type": "string", "description": "City name, e.g. 'Tizi Ouzou', 'الجزائر العاصمة', 'Paris'."},
            "days": {"type": "integer", "description": "Forecast days (1-3). Default 1.", "minimum": 1, "maximum": 3},
        },
        "required": ["city"],
    },
    func=get_weather,
    category="web",
)

__all__ = ["get_weather", "geocode", "WEATHER_TOOL"]
