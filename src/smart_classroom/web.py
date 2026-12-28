"""Weboberfläche und JSON-API (FastAPI). Erreichbar über Smartphone oder PC im Netzwerk."""

from __future__ import annotations

import json
import statistics
import time
from dataclasses import asdict
from pathlib import Path

import httpx
from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .analysis import Recommendation, Thresholds, describe, downsample, sea_level_pressure, share_above, trend_per_hour
from .collector import SharedState
from .models import METRICS
from .planner import make_plan, outdoor_advice
from .storage import Storage
from .weather import WMO_TEXT, WeatherClient, find_place

STATIC_DIR = Path(__file__).parent / "static"
MAX_HOURS = 24 * 366


def _check_metric(metric: str) -> None:
    if metric not in METRICS:
        raise HTTPException(status_code=400, detail=f"Unbekannte Messgröße (erlaubt: {', '.join(METRICS)})")


def _since(hours: int) -> int:
    return int(time.time()) - hours * 3600


def create_app(
    storage: Storage, state: SharedState, weather: WeatherClient, group_id: str = "", altitude_m: float = 0.0
) -> FastAPI:
    app = FastAPI(title="Smart Classroom", version="0.1.0")
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    def display(metric: str, value: float) -> float:
        """Luftdruck wird auf Meereshöhe angezeigt; Datenbank und MQTT behalten den Rohwert."""
        return round(sea_level_pressure(value, altitude_m), 1) if metric == "luftdruck" else value

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/latest")
    def latest() -> dict:
        snapshot = state.snapshot()
        for reading in snapshot["readings"]:
            reading["raw"] = reading["value"]
            reading["value"] = display(reading["metric"], reading["value"])
        snapshot["altitude_m"] = altitude_m
        outside = snapshot["weather"] = weather.current()
        rec = snapshot["recommendation"]
        snapshot["outdoor_advice"] = (
            outdoor_advice(
                Recommendation(**rec), outside.get("temperature"), outside.get("humidity"), storage.thresholds()
            )
            if rec and outside
            else None  # ohne Internet gelten nur die Raumwerte
        )
        snapshot["group"] = group_id
        snapshot["location"] = weather.location()
        return snapshot

    @app.get("/api/weather")
    def get_weather() -> dict:
        data = weather.current()
        if data is None:
            raise HTTPException(status_code=503, detail="Wetterdaten momentan nicht verfügbar")
        return data

    @app.get("/api/forecast")
    def forecast() -> dict:
        data = weather.forecast()
        if data is None:
            raise HTTPException(status_code=503, detail="Wettervorhersage momentan nicht verfügbar")
        readings = [r for r in state.snapshot()["readings"] if time.time() - r["ts"] < 900]

        def indoor(metric: str) -> float | None:
            values = [r["value"] for r in readings if r["metric"] == metric]
            return statistics.fmean(values) if values else None

        now = data["now"]
        start = now.replace(minute=0, second=0, microsecond=0)
        hours = [h for h in data["hours"] if h.time >= start][:24]
        return {
            "now": now.isoformat(timespec="minutes"),
            "location": weather.location(),
            "plan": make_plan(
                data["hours"], now, indoor("temperatur"), indoor("luftfeuchte"), storage.thresholds()
            ),
            "hours": [
                {
                    "time": h.time.isoformat(),
                    "temperature": h.temperature,
                    "precipitation": h.rain_mm,
                    "precipitation_probability": h.rain_prob,
                    "weather_code": h.code,
                    "description": WMO_TEXT.get(h.code, "Unbekannt"),
                    "is_day": h.is_day,
                }
                for h in hours
            ],
            "days": [d for d in data["days"] if d["date"] >= now.date().isoformat()],
        }

    @app.put("/api/location")
    def put_location(body: dict = Body(...)) -> dict:
        name = str(body.get("name", "")).strip()
        if not 2 <= len(name) <= 80:
            raise HTTPException(status_code=422, detail="Bitte einen Ort oder eine Postleitzahl eingeben")
        try:
            place = find_place(name)
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            raise HTTPException(status_code=503, detail="Ortssuche nicht erreichbar, bitte Internet prüfen") from exc
        if place is None:
            raise HTTPException(status_code=404, detail=f"Ort „{name}“ nicht gefunden")
        storage.set_setting("location", json.dumps(place))
        weather.set_location(place["latitude"], place["longitude"], place["name"])
        return place

    @app.get("/api/history")
    def history(metric: str = Query(...), hours: int = Query(24, ge=1, le=MAX_HOURS)) -> dict:
        _check_metric(metric)
        points = [(ts, s, display(metric, v)) for ts, s, v in storage.series(metric, _since(hours))]
        if hours > 48:
            data = downsample(points, bucket_s=3600)
            resolution = "stündlich gemittelt"
        else:
            data = [{"ts": ts, "sensor": sensor, "value": value} for ts, sensor, value in points]
            resolution = "Rohdaten"
        return {"metric": metric, "hours": hours, "resolution": resolution, "points": data}

    @app.get("/api/analysis")
    def analysis(metric: str = Query(...), hours: int = Query(24, ge=1, le=MAX_HOURS)) -> dict:
        _check_metric(metric)
        th = storage.thresholds()
        limit = {"luftfeuchte": th.humidity_red, "temperatur": th.temp_red}.get(metric)

        by_sensor: dict[str, list[tuple[int, float]]] = {}
        for ts, sensor, value in storage.series(metric, _since(hours)):
            by_sensor.setdefault(sensor, []).append((ts, display(metric, value)))

        result: dict[str, dict] = {}
        for sensor, pts in by_sensor.items():
            values = [v for _, v in pts]
            stats = describe(values)
            entry: dict = {
                "stats": asdict(stats) if stats else None,
                "trend_per_hour": trend_per_hour(pts),
            }
            if limit is not None:
                entry["red_limit"] = limit
                entry["share_above_red_pct"] = share_above(values, limit)
            result[sensor] = entry
        return {"metric": metric, "hours": hours, "sensors": result}

    @app.get("/api/thresholds")
    def get_thresholds() -> dict:
        return asdict(storage.thresholds())

    @app.put("/api/thresholds")
    def put_thresholds(body: dict = Body(...)) -> dict:
        try:
            th = Thresholds(**{key: float(value) for key, value in body.items()})
            th.validate()
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        storage.save_thresholds(th)
        return asdict(th)

    return app
