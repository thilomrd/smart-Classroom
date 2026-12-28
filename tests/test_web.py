from fastapi.testclient import TestClient

from smart_classroom.collector import SharedState
from smart_classroom.models import Reading
from smart_classroom.storage import Storage
from smart_classroom.weather import WeatherClient
from smart_classroom.web import create_app


def make_client(tmp_path):
    storage = Storage(tmp_path / "test.db")
    state = SharedState()
    weather = WeatherClient(52.52, 13.41)
    return TestClient(create_app(storage, state, weather)), storage


def test_health_and_index(tmp_path):
    client, _ = make_client(tmp_path)
    assert client.get("/health").json() == {"status": "ok"}
    response = client.get("/")
    assert response.status_code == 200
    assert "Smart Classroom" in response.text


def test_history_and_analysis(tmp_path):
    import time

    client, storage = make_client(tmp_path)
    now = int(time.time())
    storage.insert([Reading("dht22", "luftfeuchte", 60.0, ts=now - 60), Reading("dht22", "luftfeuchte", 70.0, ts=now)])
    history = client.get("/api/history", params={"metric": "luftfeuchte", "hours": 1}).json()
    assert len(history["points"]) == 2
    analysis = client.get("/api/analysis", params={"metric": "luftfeuchte", "hours": 1}).json()
    assert analysis["sensors"]["dht22"]["stats"]["mean"] == 65.0
    assert analysis["sensors"]["dht22"]["share_above_red_pct"] == 50.0


def test_unknown_metric_is_rejected(tmp_path):
    client, _ = make_client(tmp_path)
    assert client.get("/api/history", params={"metric": "co2"}).status_code == 400


def test_thresholds_get_put_and_validation(tmp_path):
    client, _ = make_client(tmp_path)
    assert client.get("/api/thresholds").json()["humidity_red"] == 65.0
    ok = client.put("/api/thresholds", json={"humidity_yellow": "50", "humidity_red": "60", "temp_min": 18,
                                             "temp_yellow": 25, "temp_red": 28})
    assert ok.status_code == 200
    assert client.get("/api/thresholds").json()["humidity_yellow"] == 50.0
    bad = client.put("/api/thresholds", json={"humidity_yellow": 70, "humidity_red": 60, "temp_min": 18,
                                              "temp_yellow": 25, "temp_red": 28})
    assert bad.status_code == 422


def test_dashboard_files_are_served(tmp_path):
    client, _ = make_client(tmp_path)
    for name in ("style.css", "app.js", "scene.js", "vendor/chart.umd.js"):
        assert client.get(f"/static/{name}").status_code == 200


def test_forecast_and_location(tmp_path, monkeypatch):
    from datetime import datetime, timedelta

    from smart_classroom import web
    from smart_classroom.planner import Hour

    base = datetime.now().replace(minute=0, second=0, microsecond=0)
    data = {"utc_offset": 0, "current": {}, "days": [], "hours": [Hour(base + timedelta(hours=i - 3), 5, 80) for i in range(60)]}
    monkeypatch.setattr(WeatherClient, "_fetch", lambda self: data)
    client, storage = make_client(tmp_path)
    body = client.get("/api/forecast").json()
    assert len(body["hours"]) == 24 and body["plan"]["ventilation"]["title"]

    monkeypatch.setattr(web, "find_place", lambda name: {"name": "Köln", "latitude": 50.9, "longitude": 6.9})
    assert client.put("/api/location", json={"name": "Köln"}).json()["name"] == "Köln"
    assert client.get("/api/latest").json()["location"]["name"] == "Köln"
    assert "50.9" in storage.get_setting("location")
    monkeypatch.setattr(web, "find_place", lambda name: None)
    assert client.put("/api/location", json={"name": "Xyzzy"}).status_code == 404


def test_pressure_is_shown_at_sea_level_but_stored_raw(tmp_path, monkeypatch):
    import time

    from smart_classroom.analysis import Recommendation

    monkeypatch.setattr(WeatherClient, "current", lambda self: None)
    storage, state, now = Storage(tmp_path / "p.db"), SharedState(), int(time.time())
    reading = Reading("bme280", "luftdruck", 977.7, ts=now)
    storage.insert([reading])
    state.update([reading], Recommendation("green", "ok", [], None, None))
    client = TestClient(create_app(storage, state, WeatherClient(49.5, 11.1), "02", 315))
    shown = client.get("/api/latest").json()["readings"][0]
    assert shown["raw"] == 977.7 and shown["value"] == 1015.0
    assert client.get("/api/history", params={"metric": "luftdruck", "hours": 1}).json()["points"][0]["value"] == 1015.0
    assert storage.series("luftdruck", now - 10)[0][2] == 977.7


def test_outdoor_advice_leaves_traffic_light_unchanged(tmp_path, monkeypatch):
    from smart_classroom.analysis import Thresholds, recommend_ventilation

    storage, state = Storage(tmp_path / "o.db"), SharedState()
    state.update([], recommend_ventilation(30.0, 40.0, Thresholds()))
    client = TestClient(create_app(storage, state, WeatherClient(49.5, 11.1)))
    monkeypatch.setattr(WeatherClient, "current", lambda self: {"temperature": 35.0, "humidity": 30})
    body = client.get("/api/latest").json()
    assert body["recommendation"]["level"] == "red"
    assert "nicht kühler" in body["outdoor_advice"]["warnings"][0]
    monkeypatch.setattr(WeatherClient, "current", lambda self: None)  # ohne Internet
    body = client.get("/api/latest").json()
    assert body["outdoor_advice"] is None and body["recommendation"]["level"] == "red"
