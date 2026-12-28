from datetime import datetime, timedelta

import pytest

from smart_classroom.analysis import Thresholds, recommend_ventilation
from smart_classroom.planner import Hour, absolute_humidity, make_plan, outdoor_advice
from smart_classroom.weather import DAILY_VARS, HOURLY_VARS, WeatherClient, parse_forecast

DAY = datetime(2026, 12, 28)


def hours(temps, **extra):
    """temps: Temperatur je Stunde; extra: Stunde -> Regen in mm."""
    rain = extra.get("rain", {})
    return [Hour(DAY + timedelta(hours=i), t, 80, rain_mm=rain.get(i, 0)) for i, t in enumerate(temps)]


def curve(low, high, peak=14):
    return [high - (high - low) * min(abs(i % 24 - peak), 12) / 12 for i in range(48)]


def plan(hs, hour, temp=21.0, hum=50.0):
    return make_plan(hs, DAY + timedelta(hours=hour), temp, hum, Thresholds())


def test_winter_airs_at_midday_and_heats_in_the_evening():
    p = plan(hours(curve(-4, 6)), 8)
    assert 11 <= datetime.fromisoformat(p["ventilation"]["from"]).hour <= 14
    assert p["ventilation"]["minutes"] == 10
    assert "stärker heizen" in p["heating"]["title"]
    assert datetime.fromisoformat(p["heating"]["from"]) >= datetime.fromisoformat(p["ventilation"]["to"])
    assert any("Frost" in n for n in p["notes"])


def test_mild_day_turns_heating_on_when_it_gets_cold():
    p = plan(hours(curve(6, 19)), 12)
    start = datetime.fromisoformat(p["heating"]["from"]).hour
    assert p["heating"]["title"] == f"Ab {start} Uhr heizen" and 16 <= start <= 19


def test_rain_moves_airing_and_is_announced():
    p = plan(hours(curve(4, 9), rain={h: 2 for h in range(12, 18)}), 8)
    assert datetime.fromisoformat(p["ventilation"]["to"]).hour <= 12
    assert p["notes"][0].startswith("Niederschlag ab etwa 12 Uhr")


def test_summer_airs_in_the_morning_without_heating():
    p = plan(hours(curve(17, 32, 15)), 6, temp=25, hum=50)
    assert datetime.fromisoformat(p["ventilation"]["from"]).hour == 7
    assert "abdunkeln" in p["ventilation"]["detail"]
    assert "herunterdrehen" in p["heating"]["title"] or "aus bleiben" in p["heating"]["title"]


def test_late_evening_plans_tomorrow():
    p = plan(hours(curve(-2, 5)), 21)
    assert p["ventilation"]["title"].startswith("Morgen ")
    assert datetime.fromisoformat(p["ventilation"]["from"]).day == 29
    assert plan([], 12) is None


def test_absolute_humidity():
    assert absolute_humidity(20, 50) == pytest.approx(8.6, abs=0.1)


def sample():
    times = [(DAY + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(48)]
    raw = {"utc_offset_seconds": 3600, "hourly": {"time": times}, "daily": {"time": ["2026-12-28", "2026-12-29"]}}
    raw["hourly"] |= {name: [1] * 48 for name in HOURLY_VARS.split(",")}
    raw["daily"] |= {name: [1, 2] for name in DAILY_VARS.split(",")}
    raw["current"] = {"time": times[0], "temperature_2m": 3, "apparent_temperature": 1, "relative_humidity_2m": 90,
                      "precipitation": 0.4, "wind_speed_10m": 9, "weather_code": 61, "is_day": 1, "snow_depth": 0.0}
    return raw


def test_parse_forecast():
    data = parse_forecast(sample())
    assert len(data["hours"]) == 48 and len(data["days"]) == 2
    assert data["current"]["description"] == "Leichter Regen"


def test_failed_fetch_is_not_repeated_immediately(monkeypatch):
    calls = []

    def broken(self):
        calls.append(1)
        raise ValueError("kaputt")

    monkeypatch.setattr(WeatherClient, "_fetch", broken)
    client = WeatherClient(52.5, 13.4)
    assert client.current() is None and client.forecast() is None
    assert len(calls) == 1


@pytest.mark.parametrize(
    ("indoor", "outdoor", "minutes", "helps", "warnings"),
    [
        ((30, 40), (35, 40), 5, False, 2),  # draußen heißer und feuchter: nur kurz
        ((22, 70), (-2, 80), 5, True, 0),  # Frost: hilft, aber kurz
        ((22, 70), (10, 80), 10, True, 0),
        ((29, 50), (20, 60), 20, True, 0),
        ((22, 70), (24, 40), 10, True, 1),  # wärmer, aber trockener: hilft gegen Feuchte
        ((22, 70), (21, 95), 5, False, 1),  # kühler, aber feuchter: hilft nicht
    ],
)
def test_outdoor_advice(indoor, outdoor, minutes, helps, warnings):
    th = Thresholds()
    advice = outdoor_advice(recommend_ventilation(*indoor, th), *outdoor)
    assert (advice["minutes"], advice["helps"], len(advice["warnings"])) == (minutes, helps, warnings)


def test_outdoor_advice_only_when_airing_is_recommended():
    th = Thresholds()
    assert outdoor_advice(recommend_ventilation(21, 45, th), 35, 50) is None  # grün
    assert outdoor_advice(recommend_ventilation(16, 45, th), 5, 50) is None  # zu kalt
    assert outdoor_advice(recommend_ventilation(22, 70, th), None, None) is None


def test_outdoor_advice_during_hysteresis():
    th = Thresholds()
    held = recommend_ventilation(22, 54, th, recommend_ventilation(22, 56, th))  # gelb gehalten, unter der Grenze
    assert held.level == "yellow"
    assert outdoor_advice(held, 10, 50)["helps"] is True
