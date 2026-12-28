"""Wetterdaten über die Open-Meteo-API (kostenlos, ohne API-Schlüssel)."""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timedelta, timezone

import httpx

from .planner import Hour

log = logging.getLogger(__name__)

URL = "https://api.open-meteo.com/v1/forecast"
CURRENT_VARS = (
    "temperature_2m,relative_humidity_2m,apparent_temperature,"
    "precipitation,weather_code,wind_speed_10m,is_day,snow_depth,pressure_msl"
)
HOURLY_VARS = (
    "temperature_2m,relative_humidity_2m,precipitation_probability,"
    "precipitation,weather_code,wind_speed_10m,is_day"
)
DAILY_VARS = "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max"
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
RETRY_S = 60  # nach einem Fehler so lange nicht erneut fragen
MAX_AGE_S = 7200  # ältere Daten nicht mehr als „aktuell“ anzeigen

# WMO-Wettercodes (Auszug) als deutscher Text
WMO_TEXT = {
    0: "Klarer Himmel",
    1: "Überwiegend klar",
    2: "Teilweise bewölkt",
    3: "Bedeckt",
    45: "Nebel",
    48: "Reifnebel",
    51: "Leichter Nieselregen",
    53: "Nieselregen",
    55: "Starker Nieselregen",
    56: "Gefrierender Nieselregen",
    57: "Starker gefrierender Nieselregen",
    61: "Leichter Regen",
    63: "Regen",
    65: "Starker Regen",
    66: "Gefrierender Regen",
    67: "Starker gefrierender Regen",
    71: "Leichter Schneefall",
    73: "Schneefall",
    75: "Starker Schneefall",
    77: "Schneegriesel",
    80: "Leichte Regenschauer",
    81: "Regenschauer",
    82: "Starke Regenschauer",
    85: "Leichte Schneeschauer",
    86: "Starke Schneeschauer",
    95: "Gewitter",
    96: "Gewitter mit Hagel",
    97: "Starkes Gewitter",
    99: "Gewitter mit starkem Hagel",
}


class WeatherClient:
    """Holt Wetter und Vorhersage und merkt sie sich, damit nicht bei jedem Aufruf gefragt wird."""

    def __init__(self, latitude: float, longitude: float, refresh_s: int = 600, place: str = "") -> None:
        self._refresh_s = refresh_s
        self._lock = threading.Lock()
        self.set_location(latitude, longitude, place)

    def set_location(self, latitude: float, longitude: float, place: str) -> None:
        with self._lock:
            self._latitude, self._longitude, self._place = latitude, longitude, place
            self._cache: dict | None = None
            self._fetched_at = 0.0
            self._next_try = 0.0

    def location(self) -> dict:
        return {"name": self._place, "latitude": self._latitude, "longitude": self._longitude}

    def current(self) -> dict | None:
        data = self._data()
        return data["current"] if data else None

    def forecast(self) -> dict | None:
        """Stunden (Ortszeit), Tage und die aktuelle Ortszeit am Standort."""
        data = self._data()
        if not data:
            return None
        now = datetime.now(timezone.utc) + timedelta(seconds=data["utc_offset"])
        return {"now": now.replace(tzinfo=None), "hours": data["hours"], "days": data["days"]}

    def _data(self) -> dict | None:
        with self._lock:  # nur eine Abfrage gleichzeitig
            now = time.monotonic()
            if now >= self._next_try:
                try:
                    self._cache = self._fetch()
                    self._fetched_at = now
                    self._next_try = now + self._refresh_s
                except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
                    log.warning("Wetterdaten konnten nicht geladen werden: %s", exc)
                    self._next_try = now + RETRY_S
            if self._cache and now - self._fetched_at > max(MAX_AGE_S, 2 * self._refresh_s):
                return None
            return self._cache

    def _fetch(self) -> dict:
        response = httpx.get(
            URL,
            params={
                "latitude": self._latitude,
                "longitude": self._longitude,
                "current": CURRENT_VARS,
                "hourly": HOURLY_VARS,
                "daily": DAILY_VARS,
                "timezone": "auto",
                "forecast_days": 4,
            },
            timeout=6,
        )
        response.raise_for_status()
        return parse_forecast(response.json())


def parse_forecast(raw: dict) -> dict:
    current, hourly, daily = raw["current"], raw["hourly"], raw["daily"]
    code = int(current["weather_code"] if current.get("weather_code") is not None else -1)
    hours = [
        Hour(datetime.fromisoformat(t), temp, hum, prob or 0, rain or 0, int(c or 0), wind or 0, day)
        for t, temp, hum, prob, rain, c, wind, day in zip(
            hourly["time"], *(hourly[name] for name in HOURLY_VARS.split(","))
        )
        if temp is not None and hum is not None
    ]
    days = [
        {
            "date": date,
            "weather_code": int(c or 0),
            "description": WMO_TEXT.get(int(c or 0), "Unbekannt"),
            "max": high,
            "min": low,
            "precipitation": rain or 0,
            "precipitation_probability": prob or 0,
        }
        for date, c, high, low, rain, prob in zip(daily["time"], *(daily[name] for name in DAILY_VARS.split(",")))
        if high is not None and low is not None
    ]
    return {
        "utc_offset": int(raw.get("utc_offset_seconds", 0)),
        "hours": hours,
        "days": days,
        "current": {
            "time": current["time"],
            "temperature": current["temperature_2m"],
            "apparent_temperature": current["apparent_temperature"],
            "humidity": current["relative_humidity_2m"],
            "precipitation": current["precipitation"],
            "wind_speed": current["wind_speed_10m"],
            "weather_code": code,
            "is_day": current.get("is_day"),
            "snow_depth": current.get("snow_depth"),
            "pressure_msl": current.get("pressure_msl"),
            "description": WMO_TEXT.get(code, "Unbekannt"),
            "source": "Open-Meteo",
        },
    }


def find_place(name: str) -> dict | None:
    """Sucht einen Ort oder eine Postleitzahl und liefert Name und Koordinaten."""
    response = httpx.get(
        GEOCODING_URL, params={"name": name, "count": 1, "language": "de", "format": "json"}, timeout=6
    )
    response.raise_for_status()
    results = response.json().get("results")
    if not results:
        return None
    hit = results[0]
    label = ", ".join(dict.fromkeys(x for x in (hit["name"], hit.get("admin1") or hit.get("country")) if x))
    return {"name": label, "latitude": hit["latitude"], "longitude": hit["longitude"]}
