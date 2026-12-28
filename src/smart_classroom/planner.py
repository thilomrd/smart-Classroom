"""Tagesplan: wann lüften und wann heizen? Reine Funktionen auf Basis der Wettervorhersage."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from .analysis import Recommendation, Thresholds

HEATING_LIMIT = 15.0  # Heizgrenze: unter dieser Außentemperatur wird üblicherweise geheizt (°C)
RAIN_MM = 0.3  # ab dieser Menge pro Stunde gilt eine Stunde als nass
RAIN_PROB = 60  # oder ab dieser Regenwahrscheinlichkeit (%)
WIND_KMH = 45  # ab hier Fenster besser nicht offen stehen lassen
DAY_START, DAY_END = 7, 20  # Stunden, in denen gelüftet werden kann


@dataclass(frozen=True)
class Hour:
    time: datetime  # Ortszeit
    temperature: float
    humidity: float
    rain_prob: float = 0.0
    rain_mm: float = 0.0
    code: int = 0
    wind: float = 0.0
    is_day: int | None = None

    @property
    def wet(self) -> bool:
        return self.rain_mm >= RAIN_MM or self.rain_prob >= RAIN_PROB

    @property
    def rough(self) -> bool:
        return self.wet or self.wind >= WIND_KMH


def absolute_humidity(temperature: float, humidity: float) -> float:
    """Wassergehalt der Luft in g/m³ (Magnus-Formel)."""
    pressure = 6.112 * math.exp(17.62 * temperature / (243.12 + temperature)) * humidity / 100
    return 216.7 * pressure / (273.15 + temperature)


def deg(value: float) -> str:
    return f"{round(value) + 0} °C".replace("-", "−")


def airing_minutes(outdoor_t: float) -> int:
    """Je kälter es draußen ist, desto schneller ist die Luft ausgetauscht."""
    return 5 if outdoor_t < 5 else 10 if outdoor_t < 15 else 20


def outdoor_advice(
    rec: Recommendation, outdoor_t: float | None, outdoor_h: float | None, th: Thresholds
) -> dict | None:
    """Ergänzt die Lüftungsempfehlung um Dauer und Warnungen nach dem Wetter draußen.

    Die Farbe der Ampel ändert sich dadurch nicht, sie folgt nur den Grenzwerten.
    """
    if rec.action not in ("open", "soon") or outdoor_t is None:
        return None
    indoor_t, indoor_h = rec.temperature, rec.humidity
    warnings = []
    warmer = indoor_t is not None and outdoor_t >= indoor_t
    if warmer:
        warnings.append(
            f"Draußen ist es mit {_comma(outdoor_t)} °C nicht kühler als im Raum ({_comma(indoor_t)} °C), "
            "Lüften kühlt den Raum nicht."
        )
    wetter = False
    if None not in (indoor_t, indoor_h, outdoor_h):
        outside, inside = absolute_humidity(outdoor_t, outdoor_h), absolute_humidity(indoor_t, indoor_h)
        wetter = outside >= inside
        if wetter:
            warnings.append(
                f"Die Luft draußen enthält nicht weniger Wasser als die im Raum ({_comma(outside)} zu "
                f"{_comma(inside)} g/m³), die Luftfeuchte sinkt dadurch nicht."
            )

    # Hilft Lüften gegen mindestens einen der Gründe, aus denen die Ampel anschlägt?
    too_warm = indoor_t is not None and indoor_t >= th.temp_yellow
    too_damp = indoor_h is not None and indoor_h >= th.humidity_yellow
    helps = (too_warm and not warmer) or (too_damp and not wetter)
    minutes = airing_minutes(outdoor_t)
    if not helps:
        minutes = 5
        step = "Nur kurz lüften, höchstens 5 Minuten, danach die Fenster wieder schließen."
    else:
        if warnings:
            minutes = min(minutes, 10)
        cold = f" Draußen sind es {deg(outdoor_t)}, länger kühlt nur den Raum aus." if outdoor_t < 5 else ""
        step = (
            f"Fenster ganz öffnen, etwa {minutes} Minuten lang."
            if rec.action == "open"
            else f"In der nächsten Pause {minutes} Minuten lüften."
        ) + cold
    return {"minutes": minutes, "helps": helps, "step": step, "warnings": warnings}


def _comma(value: float) -> str:
    return f"{value:.1f}".replace(".", ",").replace("-", "−")


def _ventilation(day: list[Hour], when: str, indoor_t: float | None, indoor_h: float | None) -> dict:
    inside = indoor_t if indoor_t is not None else 21.0
    top = max(h.temperature for h in day)
    warm = top >= max(24.0, inside)  # Sommerfall: Wärme draußen halten
    pairs = [(a, b) for a, b in zip(day, day[1:]) if b.time - a.time == timedelta(hours=1)] or [(day[0], day[0])]

    def score(pair: tuple[Hour, Hour]) -> float:
        mean = (pair[0].temperature + pair[1].temperature) / 2
        value = -mean if warm else mean - 0.15 * abs(pair[0].time.hour - 12)
        return value - 6 * sum(h.rough for h in pair) / 2

    first, last = max(pairs, key=score)
    end = last.time + timedelta(hours=1)
    mean = (first.temperature + last.temperature) / 2
    minutes = airing_minutes(mean)
    span = f"{when}zwischen {first.time.hour} und {end.hour or 24} Uhr"

    if warm:
        detail = f"Dann ist es mit {deg(mean)} am kühlsten. Danach Fenster schließen und abdunkeln, draußen werden es bis zu {deg(top)}."
        if mean >= inside:
            detail = f"Draußen bleibt es wärmer als drinnen. Nur kurz lüften und abdunkeln, es werden bis zu {deg(top)}."
            minutes = 5
    elif not (first.rough or last.rough):
        detail = f"Dann ist es mit {deg(mean)} am mildesten und voraussichtlich trocken. So geht am wenigsten Wärme verloren."
    else:
        detail = f"Dann ist es mit {deg(mean)} am günstigsten. Regen oder Wind sind möglich, deshalb dabeibleiben."
    if indoor_t is not None and indoor_h is not None:
        if absolute_humidity(mean, last.humidity) >= absolute_humidity(indoor_t, indoor_h):
            detail += " Die Luft draußen enthält mehr Wasser als die im Raum, die Luftfeuchte sinkt dadurch nicht."
    return {
        "title": f"{span[0].upper()}{span[1:]} lüften",
        "detail": detail,
        "minutes": minutes,
        "from": first.time.isoformat(),
        "to": end.isoformat(),
    }


def _heating(day: list[Hour], when: str, vent_end: datetime, indoor_t: float | None, th: Thresholds) -> dict:
    low = min(h.temperature for h in day)
    runs: list[tuple[bool, Hour]] = []  # Wechsel zwischen „heizen“ und „nicht heizen“
    for h in day:
        needed = h.temperature < HEATING_LIMIT
        if not runs or runs[-1][0] != needed:
            runs.append((needed, h))
    start: datetime | None = None
    end = day[-1].time + timedelta(hours=1)

    if not when and indoor_t is not None and indoor_t >= th.temp_yellow:
        title, detail = "Heizung herunterdrehen", f"Im Raum sind es schon {deg(indoor_t)}."
    elif not any(needed for needed, _ in runs):
        title, detail = "Heizung kann aus bleiben", f"Draußen bleibt es mit mindestens {deg(low)} mild genug."
    elif runs[-1][0] and len(runs) > 1:
        start = runs[-1][1].time
        title = f"{when.capitalize()}ab {start.hour} Uhr heizen"
        detail = f"Dann fällt es draußen unter {deg(HEATING_LIMIT)}, bis Mitternacht auf {deg(day[-1].temperature)}. Vorher kann die Heizung aus bleiben."
        if runs[0][0]:
            detail = f"Morgens heizen, ab {runs[1][1].time.hour} Uhr kann die Heizung aus. Abends fällt es wieder unter {deg(HEATING_LIMIT)}."
    elif len(runs) > 1:
        title = f"{when.capitalize()}ab {runs[-1][1].time.hour} Uhr Heizung aus"
        detail = f"Danach bleibt es über {deg(HEATING_LIMIT)}."
    else:
        peak = max(day, key=lambda h: h.temperature)
        after = max(vent_end, peak.time)
        drop = next((h for h in day if h.time >= after and h.temperature <= peak.temperature - 3), None)
        if drop:
            start = drop.time
            title = f"{when.capitalize()}ab {start.hour} Uhr stärker heizen"
            detail = f"Draußen wird es von {deg(peak.temperature)} auf {deg(low)} kälter. Tagsüber reicht Stufe 2 bis 3, dann Stufe 3 (etwa 20 °C)."
        else:
            title = f"{when.capitalize()}gleichmäßig heizen"
            detail = f"Draußen bleibt es bei {deg(low)} bis {deg(peak.temperature)}. Stufe 3 hält den Raum bei etwa 20 °C."
        detail += " Beim Lüften das Thermostat zudrehen."
    return {
        "title": title[0].upper() + title[1:],
        "detail": detail,
        "from": start.isoformat() if start else None,
        "to": end.isoformat() if start else None,
    }


def _notes(ahead: list[Hour]) -> list[str]:
    notes = []
    if ahead[0].wet:
        dry = next((h for h in ahead if not h.wet), None)
        notes.append(f"Niederschlag bis etwa {dry.time.hour} Uhr. Fenster nicht unbeaufsichtigt lassen." if dry else "Niederschlag in den nächsten 24 Stunden fast durchgehend möglich.")
    else:
        wet = next((h for h in ahead if h.wet), None)
        if wet:
            notes.append(f"Niederschlag ab etwa {wet.time.hour} Uhr. Fenster vorher schließen.")
    windy = next((h for h in ahead if h.wind >= WIND_KMH), None)
    if windy:
        notes.append(f"Starker Wind ab etwa {windy.time.hour} Uhr, bis {round(max(h.wind for h in ahead))} km/h.")
    cold = min(ahead, key=lambda h: h.temperature)
    if cold.temperature <= 0:
        notes.append(f"Frost bis {deg(cold.temperature)}. Heizung nicht ganz ausschalten und über Nacht alle Fenster schließen.")
    return notes


def make_plan(
    hours: list[Hour], now: datetime, indoor_t: float | None, indoor_h: float | None, th: Thresholds
) -> dict | None:
    """Erstellt Lüftungs- und Heizempfehlung für heute, am späten Abend für morgen."""
    current = now.replace(minute=0, second=0, microsecond=0)
    ahead = [h for h in hours if h.time >= current]
    if not ahead:
        return None
    date, when = current.date(), ""
    airing = [h for h in ahead if h.time.date() == date and DAY_START <= h.time.hour < DAY_END]
    if len(airing) < 2:
        date, when = date + timedelta(days=1), "morgen "
        airing = [h for h in ahead if h.time.date() == date and DAY_START <= h.time.hour < DAY_END]
    if not airing:
        return None
    ventilation = _ventilation(airing, when, indoor_t, indoor_h)
    heating_day = [h for h in ahead if h.time.date() == date and (not when or h.time.hour >= 6)]
    return {
        "ventilation": ventilation,
        "heating": _heating(heating_day, when, datetime.fromisoformat(ventilation["to"]), indoor_t, th),
        "notes": _notes(ahead[:24]),
    }
