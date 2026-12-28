import pytest

from smart_classroom.analysis import (
    Thresholds,
    describe,
    downsample,
    recommend_ventilation,
    share_above,
    trend_per_hour,
)


def test_describe_basic_statistics():
    stats = describe([1, 2, 3, 4])
    assert stats.count == 4
    assert stats.mean == 2.5
    assert stats.median == 2.5
    assert stats.minimum == 1
    assert stats.maximum == 4
    assert stats.stdev == pytest.approx(1.29, abs=0.01)


def test_describe_empty_and_single_value():
    assert describe([]) is None
    assert describe([5.0]).stdev is None


def test_trend_per_hour_linear_series():
    points = [(0, 20.0), (1800, 20.5), (3600, 21.0)]  # +1 °C pro Stunde
    assert trend_per_hour(points) == pytest.approx(1.0)


def test_trend_needs_two_points():
    assert trend_per_hour([(0, 20.0)]) is None


def test_share_above():
    assert share_above([60, 70, 80, 50], 65) == 50.0
    assert share_above([], 65) is None


def test_downsample_buckets_per_sensor():
    points = [(0, "dht22", 20.0), (1800, "dht22", 22.0), (3600, "dht22", 30.0)]
    result = downsample(points, bucket_s=3600)
    assert result == [
        {"ts": 0, "sensor": "dht22", "value": 21.0},
        {"ts": 3600, "sensor": "dht22", "value": 30.0},
    ]


def test_recommendation_levels():
    th = Thresholds()
    assert recommend_ventilation(22.0, 45.0, th).level == "green"
    assert recommend_ventilation(22.0, 58.0, th).level == "yellow"
    assert recommend_ventilation(22.0, 70.0, th).level == "red"
    assert recommend_ventilation(29.0, 40.0, th).level == "red"
    assert recommend_ventilation(26.0, 40.0, th).level == "yellow"
    assert recommend_ventilation(16.0, 40.0, th).level == "yellow"


def test_recommendation_unknown_without_values():
    assert recommend_ventilation(None, None, Thresholds()).level == "unknown"


def test_recommendation_reasons_are_listed():
    rec = recommend_ventilation(22.0, 70.0, Thresholds())
    assert rec.headline == "Jetzt lüften"
    assert any("Luftfeuchte" in reason for reason in rec.reasons)


def test_thresholds_validation():
    Thresholds().validate()
    with pytest.raises(ValueError):
        Thresholds(humidity_yellow=70, humidity_red=60).validate()
    with pytest.raises(ValueError):
        Thresholds(temp_min=30, temp_yellow=25, temp_red=28).validate()


def test_too_cold_does_not_recommend_ventilation():
    th = Thresholds()
    assert "lüften" not in recommend_ventilation(16.0, 40.0, th).headline.lower()
    assert recommend_ventilation(16.0, 60.0, th).headline == "Bald lüften"  # zu feucht geht vor


@pytest.mark.parametrize(
    ("temperature", "humidity", "action"),
    [(21.0, 45.0, "ok"), (21.0, 60.0, "soon"), (21.0, 70.0, "open"), (16.0, 45.0, "close"), (None, None, "unknown")],
)
def test_action_selects_animation(temperature, humidity, action):
    assert recommend_ventilation(temperature, humidity, Thresholds()).action == action


def test_sea_level_pressure():
    from smart_classroom.analysis import sea_level_pressure

    assert sea_level_pressure(1000.0, 0) == 1000.0
    assert sea_level_pressure(977.7, 315) == pytest.approx(1015.0, abs=0.1)


def levels(values, th=Thresholds()):
    """Ampelfarben für eine Folge von (Temperatur, Luftfeuchte)."""
    rec, out = None, []
    for temperature, humidity in values:
        rec = recommend_ventilation(temperature, humidity, th, rec)
        out.append(rec.level)
    return out


def test_no_flicker_around_humidity_limits():
    assert levels([(21, h) for h in (65.1, 64.9, 65.2, 63.0, 62.8)]) == ["red", "red", "red", "red", "yellow"]
    assert levels([(21, h) for h in (54.9, 55.0, 53.5, 52.9)]) == ["green", "yellow", "yellow", "green"]


def test_no_flicker_around_temperature_limits():
    assert levels([(t, 40) for t in (28.0, 27.6, 27.4, 24.6, 24.4)]) == ["red", "red", "yellow", "yellow", "green"]
    assert levels([(t, 40) for t in (18.0, 18.4, 18.6)]) == ["yellow", "yellow", "green"]


def test_hysteresis_is_separate_per_metric():
    # Rot wegen Luftfeuchte darf die Temperatur (27,8 °C, unter der Rot-Grenze) nicht auf Rot halten
    assert levels([(27.8, 70), (27.8, 50)]) == ["red", "yellow"]


def test_held_level_explains_itself():
    th = Thresholds()
    rec = recommend_ventilation(21, 64.0, th, recommend_ventilation(21, 66.0, th))
    assert rec.reasons == ["Luftfeuchte 64.0 %, noch nicht unter 63 % (Rot-Grenze 65 %)"]
