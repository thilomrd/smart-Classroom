"""Wetterdaten über die Open-Meteo-API (kostenlos, ohne API-Schlüssel)."""

from __future__ import annotations

import logging
import threading
import time

import httpx

log = logging.getLogger(__name__)

URL = "https://api.open-meteo.com/v1/forecast"
CURRENT_VARS = (
    "temperature_2m,relative_humidity_2m,apparent_temperature,"
    "precipitation,weather_code,wind_speed_10m,is_day"
)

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
    61: "Leichter Regen",
    63: "Regen",
    65: "Starker Regen",
    71: "Leichter Schneefall",
    73: "Schneefall",
    75: "Starker Schneefall",
    80: "Leichte Regenschauer",
    81: "Regenschauer",
    82: "Starke Regenschauer",
    95: "Gewitter",
    96: "Gewitter mit Hagel",
    99: "Gewitter mit starkem Hagel",
}


class WeatherClient:
    """Holt aktuelle Wetterdaten und merkt sie sich, damit nicht bei jedem Aufruf gefragt wird."""

    def __init__(self, latitude: float, longitude: float, refresh_s: int = 600) -> None:
        self._latitude = latitude
        self._longitude = longitude
        self._refresh_s = refresh_s
        self._lock = threading.Lock()
        self._cache: dict | None = None
        self._fetched_at = 0.0

    def current(self) -> dict | None:
        with self._lock:
            fresh = self._cache is not None and time.monotonic() - self._fetched_at < self._refresh_s
            if fresh:
                return self._cache
        try:
            data = self._fetch()
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            log.warning("Wetterdaten konnten nicht geladen werden: %s", exc)
            return self._cache  # notfalls die letzten bekannten Daten
        with self._lock:
            self._cache = data
            self._fetched_at = time.monotonic()
        return data

    def _fetch(self) -> dict:
        response = httpx.get(
            URL,
            params={
                "latitude": self._latitude,
                "longitude": self._longitude,
                "current": CURRENT_VARS,
                "timezone": "auto",
            },
            timeout=10,
        )
        response.raise_for_status()
        current = response.json()["current"]
        code = int(current.get("weather_code", -1))
        return {
            "time": current["time"],
            "temperature": current["temperature_2m"],
            "apparent_temperature": current["apparent_temperature"],
            "humidity": current["relative_humidity_2m"],
            "precipitation": current["precipitation"],
            "wind_speed": current["wind_speed_10m"],
            "weather_code": code,
            "is_day": current.get("is_day"),
            "description": WMO_TEXT.get(code, "Unbekannt"),
            "source": "Open-Meteo",
        }
