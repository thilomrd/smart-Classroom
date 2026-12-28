"""Auswertung der Messreihen und Lüftungsempfehlung (reine Funktionen, gut testbar)."""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import Literal, Sequence

Level = Literal["green", "yellow", "red", "unknown"]
# Was zu tun ist; das Dashboard wählt danach die Animation aus
Action = Literal["ok", "soon", "open", "close", "unknown"]
Band = Literal["ok", "yellow", "red", "cold"]  # Einordnung einer einzelnen Messgröße

# Abstand beim Zurückschalten (Hysterese), damit die Ampel an einer Grenze nicht flackert
HUMIDITY_GAP = 2.0  # Prozentpunkte
TEMP_GAP = 0.5  # °C


@dataclass(frozen=True)
class Thresholds:
    """Einstellbare Grenzwerte für die Lüftungsempfehlung."""

    humidity_yellow: float = 55.0  # relative Feuchte in %: ab hier „bald lüften“
    humidity_red: float = 65.0  # ab hier „jetzt lüften“
    temp_min: float = 18.0  # darunter: zu kalt (gelb)
    temp_yellow: float = 25.0  # ab hier gelb
    temp_red: float = 28.0  # ab hier rot

    def validate(self) -> None:
        if not 0 <= self.humidity_yellow < self.humidity_red <= 100:
            raise ValueError("Luftfeuchte: 0 <= gelb < rot <= 100 erforderlich")
        if not self.temp_min < self.temp_yellow < self.temp_red:
            raise ValueError("Temperatur: min < gelb < rot erforderlich")


@dataclass(frozen=True)
class Stats:
    count: int
    mean: float
    median: float
    minimum: float
    maximum: float
    stdev: float | None


@dataclass(frozen=True)
class Recommendation:
    level: Level
    headline: str
    reasons: list[str]
    temperature: float | None
    humidity: float | None
    action: Action = "unknown"
    temp_band: Band | None = None
    humidity_band: Band | None = None


def sea_level_pressure(pressure: float, altitude_m: float) -> float:
    """Rechnet den gemessenen Luftdruck (hPa) auf Meereshöhe um (Standardatmosphäre)."""
    return pressure / (1 - altitude_m / 44330) ** 5.255


def describe(values: Sequence[float]) -> Stats | None:
    """Deskriptive Statistik einer Messreihe."""
    if not values:
        return None
    return Stats(
        count=len(values),
        mean=round(statistics.fmean(values), 2),
        median=round(statistics.median(values), 2),
        minimum=round(min(values), 2),
        maximum=round(max(values), 2),
        stdev=round(statistics.stdev(values), 2) if len(values) > 1 else None,
    )


def trend_per_hour(points: Sequence[tuple[int, float]]) -> float | None:
    """Lineare Regression: Veränderung der Messgröße pro Stunde."""
    if len(points) < 2:
        return None
    t0 = points[0][0]
    xs = [(ts - t0) / 3600 for ts, _ in points]
    ys = [value for _, value in points]
    if len(set(xs)) < 2:
        return None
    return round(statistics.linear_regression(xs, ys).slope, 3)


def share_above(values: Sequence[float], limit: float) -> float | None:
    """Anteil der Messwerte in Prozent, die über einem Grenzwert liegen."""
    if not values:
        return None
    return round(100 * sum(v > limit for v in values) / len(values), 1)


def downsample(points: Sequence[tuple[int, str, float]], bucket_s: int) -> list[dict]:
    """Mittelt Messwerte je Sensor in Zeitfenstern (z. B. stündlich) für lange Diagramme."""
    buckets: dict[tuple[str, int], list[float]] = {}
    for ts, sensor, value in points:
        start = ts - ts % bucket_s
        buckets.setdefault((sensor, start), []).append(value)
    ordered = sorted(buckets.items(), key=lambda kv: (kv[0][1], kv[0][0]))
    return [
        {"ts": start, "sensor": sensor, "value": round(statistics.fmean(vals), 2)}
        for (sensor, start), vals in ordered
    ]


def _band(value: float, yellow: float, red: float, gap: float, before: Band | None) -> Band:
    """Ordnet einen Wert ein. Zurückgeschaltet wird erst, wenn er `gap` unter der Grenze liegt."""
    if value >= red - (gap if before == "red" else 0):
        return "red"
    if value >= yellow - (gap if before in ("yellow", "red") else 0):
        return "yellow"
    return "ok"


def _reason(name: str, unit: str, value: float, band: Band, limit: float, gap: float) -> str:
    color = "Rot" if band == "red" else "Gelb"
    if value >= limit:
        return f"{name} {value:.1f} {unit} ≥ {limit:g} {unit} ({color}-Grenze)"
    return f"{name} {value:.1f} {unit}, noch nicht unter {limit - gap:g} {unit} ({color}-Grenze {limit:g} {unit})"


def recommend_ventilation(
    temperature: float | None, humidity: float | None, th: Thresholds, previous: Recommendation | None = None
) -> Recommendation:
    """Ampel-Logik: rot = jetzt lüften, gelb = bald lüften, grün = in Ordnung.

    Mit der vorherigen Empfehlung schaltet die Ampel verzögert zurück (Hysterese) und
    flackert nicht, wenn ein Messwert um eine Grenze schwankt.
    """
    if temperature is None and humidity is None:
        return Recommendation("unknown", "Keine aktuellen Messwerte", [], None, None)

    reasons: dict[str, list[str]] = {"red": [], "yellow": []}
    temp_band: Band | None = None
    humidity_band: Band | None = None
    if humidity is not None:
        humidity_band = _band(
            humidity, th.humidity_yellow, th.humidity_red, HUMIDITY_GAP, previous.humidity_band if previous else None
        )
        if humidity_band != "ok":
            limit = th.humidity_red if humidity_band == "red" else th.humidity_yellow
            reasons[humidity_band].append(_reason("Luftfeuchte", "%", humidity, humidity_band, limit, HUMIDITY_GAP))
    if temperature is not None:
        before = previous.temp_band if previous else None
        temp_band = _band(temperature, th.temp_yellow, th.temp_red, TEMP_GAP, before)
        if temp_band != "ok":
            limit = th.temp_red if temp_band == "red" else th.temp_yellow
            reasons[temp_band].append(_reason("Temperatur", "°C", temperature, temp_band, limit, TEMP_GAP))
        elif temperature <= th.temp_min:
            temp_band = "cold"
            reasons["yellow"].append(f"Temperatur {temperature:.1f} °C ≤ {th.temp_min:g} °C (zu kalt)")
        elif before == "cold" and temperature <= th.temp_min + TEMP_GAP:
            temp_band = "cold"
            reasons["yellow"].append(
                f"Temperatur {temperature:.1f} °C, noch nicht über {th.temp_min + TEMP_GAP:g} °C (zu kalt bis {th.temp_min:g} °C)"
            )

    def result(level: Level, headline: str, action: Action) -> Recommendation:
        return Recommendation(
            level, headline, reasons["red"] + reasons["yellow"], temperature, humidity, action, temp_band, humidity_band
        )

    if reasons["red"]:
        return result("red", "Jetzt lüften", "open")
    if temp_band == "cold" and humidity_band in (None, "ok"):  # nur zu kalt: nicht lüften
        return result("yellow", "Zu kalt – Fenster schließen", "close")
    if reasons["yellow"]:
        return result("yellow", "Bald lüften", "soon")
    return result("green", "Raumluft in Ordnung", "ok")
