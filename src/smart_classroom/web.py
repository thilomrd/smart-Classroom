"""Weboberfläche und JSON-API (FastAPI). Erreichbar über Smartphone oder PC im Netzwerk."""

from __future__ import annotations

import time
from dataclasses import asdict
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .analysis import Thresholds, describe, downsample, share_above, trend_per_hour
from .collector import SharedState
from .models import METRICS
from .storage import Storage
from .weather import WeatherClient

STATIC_DIR = Path(__file__).parent / "static"
MAX_HOURS = 24 * 366


def _check_metric(metric: str) -> None:
    if metric not in METRICS:
        raise HTTPException(status_code=400, detail=f"Unbekannte Messgröße (erlaubt: {', '.join(METRICS)})")


def _since(hours: int) -> int:
    return int(time.time()) - hours * 3600


def create_app(
    storage: Storage, state: SharedState, weather: WeatherClient, group_id: str = ""
) -> FastAPI:
    app = FastAPI(title="Smart Classroom", version="0.1.0")
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/latest")
    def latest() -> dict:
        snapshot = state.snapshot()
        snapshot["weather"] = weather.current()
        snapshot["group"] = group_id
        return snapshot

    @app.get("/api/weather")
    def get_weather() -> dict:
        data = weather.current()
        if data is None:
            raise HTTPException(status_code=503, detail="Wetterdaten momentan nicht verfügbar")
        return data

    @app.get("/api/history")
    def history(metric: str = Query(...), hours: int = Query(24, ge=1, le=MAX_HOURS)) -> dict:
        _check_metric(metric)
        points = storage.series(metric, _since(hours))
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
            by_sensor.setdefault(sensor, []).append((ts, value))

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
