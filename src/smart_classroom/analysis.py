"""Auswertung der Messreihen und Lüftungsempfehlung (reine Funktionen, gut testbar)."""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import Literal, Sequence

Level = Literal["green", "yellow", "red", "unknown"]
# Was zu tun ist; das Dashboard wählt danach die Animation aus
Action = Literal["ok", "soon", "open", "close", "unknown"]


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


def recommend_ventilation(
    temperature: float | None, humidity: float | None, th: Thresholds
) -> Recommendation:
    """Ampel-Logik: rot = jetzt lüften, gelb = bald lüften, grün = in Ordnung."""
    if temperature is None and humidity is None:
        return Recommendation("unknown", "Keine aktuellen Messwerte", [], None, None)

    red: list[str] = []
    yellow: list[str] = []
    if humidity is not None:
        if humidity >= th.humidity_red:
            red.append(f"Luftfeuchte {humidity:.1f} % ≥ {th.humidity_red:g} % (Rot-Grenze)")
        elif humidity >= th.humidity_yellow:
            yellow.append(f"Luftfeuchte {humidity:.1f} % ≥ {th.humidity_yellow:g} % (Gelb-Grenze)")
    if temperature is not None:
        if temperature >= th.temp_red:
            red.append(f"Temperatur {temperature:.1f} °C ≥ {th.temp_red:g} °C (Rot-Grenze)")
        elif temperature >= th.temp_yellow:
            yellow.append(f"Temperatur {temperature:.1f} °C ≥ {th.temp_yellow:g} °C (Gelb-Grenze)")
        elif temperature <= th.temp_min:
            yellow.append(f"Temperatur {temperature:.1f} °C ≤ {th.temp_min:g} °C (zu kalt)")

    too_cold = temperature is not None and temperature <= th.temp_min
    if red:
        return Recommendation("red", "Jetzt lüften", red + yellow, temperature, humidity, "open")
    if too_cold and len(yellow) == 1:  # nur zu kalt, Luftfeuchte in Ordnung: nicht lüften
        return Recommendation("yellow", "Zu kalt – Fenster schließen", yellow, temperature, humidity, "close")
    if yellow:
        return Recommendation("yellow", "Bald lüften", yellow, temperature, humidity, "soon")
    return Recommendation("green", "Raumluft in Ordnung", [], temperature, humidity, "ok")
