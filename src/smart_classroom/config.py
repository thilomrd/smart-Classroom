"""Konfiguration aus Umgebungsvariablen (zusätzlich wird eine Datei .env geladen)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


# Standort: Rudolf-Diesel-Fachschule Nürnberg, Äußere Bayreuther Straße 8, 90491 Nürnberg
SCHOOL = (49.4655, 11.0973)
ALTITUDE_M = 315.0  # Näherung für 90489 Nürnberg, Meter über dem Meeresspiegel
SCHOOL_NAME = "Rudolf-Diesel-Fachschule Nürnberg"
OLD_DEFAULT = (52.52, 13.41)  # früherer Platzhalter (Berlin) in alten .env-Dateien


def _env(name: str, default: str | None) -> str | None:
    value = os.getenv(name)
    return default if value in (None, "") else value


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value in (None, ""):
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _location() -> tuple[float, float]:
    place = (float(_env("LATITUDE", None) or SCHOOL[0]), float(_env("LONGITUDE", None) or SCHOOL[1]))
    return SCHOOL if place == OLD_DEFAULT else place


@dataclass(frozen=True)
class Settings:
    simulate: bool
    group_id: str
    mqtt_host: str | None
    mqtt_port: int
    mqtt_user: str | None
    mqtt_password: str | None
    mqtt_topic_prefix: str
    sample_interval_s: int
    dht22_pin: int
    bme280_address: int
    traffic_light_enabled: bool
    led_pins: dict[str, int]
    latitude: float
    longitude: float
    place_name: str
    altitude_m: float
    weather_refresh_s: int
    db_path: Path
    retention_days: int
    http_host: str
    http_port: int


def load_settings() -> Settings:
    latitude, longitude = _location()
    return Settings(
        simulate=_env_bool("SIMULATE", False),
        group_id=(_env("GROUP_ID", "01") or "01").zfill(2),
        mqtt_host=_env("MQTT_HOST", None),
        mqtt_port=int(_env("MQTT_PORT", "1883") or 1883),
        mqtt_user=_env("MQTT_USER", None),
        mqtt_password=_env("MQTT_PASSWORD", None),
        mqtt_topic_prefix=_env("MQTT_TOPIC_PREFIX", "ETV2628") or "ETV2628",
        sample_interval_s=int(_env("SAMPLE_INTERVAL_S", "60") or 60),
        dht22_pin=int(_env("DHT22_PIN", "4") or 4),
        bme280_address=int(_env("BME280_ADDRESS", "0x76") or "0x76", 0),
        traffic_light_enabled=_env_bool("TRAFFIC_LIGHT", True),
        led_pins={
            "green": int(_env("LED_GREEN_PIN", "22") or 22),
            "yellow": int(_env("LED_YELLOW_PIN", "27") or 27),
            "red": int(_env("LED_RED_PIN", "17") or 17),
        },
        latitude=latitude,
        longitude=longitude,
        altitude_m=float(_env("SENSOR_ALTITUDE_M", None) or ALTITUDE_M),
        place_name=SCHOOL_NAME if (latitude, longitude) == SCHOOL else "",
        weather_refresh_s=int(_env("WEATHER_REFRESH_S", "600") or 600),
        db_path=Path(_env("DB_PATH", "data/smart_classroom.db") or "data/smart_classroom.db"),
        retention_days=max(30, int(_env("RETENTION_DAYS", "365") or 365)),  # nie unter 30 Tage
        http_host=_env("HTTP_HOST", "0.0.0.0") or "0.0.0.0",
        http_port=int(_env("HTTP_PORT", "8000") or 8000),
    )
