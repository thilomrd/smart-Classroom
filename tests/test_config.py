import pytest

from smart_classroom.config import SCHOOL, load_settings


@pytest.mark.parametrize(
    ("lat", "lon", "expected", "named"),
    [("", "", SCHOOL, True), ("52.52", "13.41", SCHOOL, True), ("50.0", "8.0", (50.0, 8.0), False)],
)
def test_location_defaults_to_school(monkeypatch, lat, lon, expected, named):
    monkeypatch.setenv("LATITUDE", lat)
    monkeypatch.setenv("LONGITUDE", lon)
    settings = load_settings()
    assert (settings.latitude, settings.longitude) == expected
    assert bool(settings.place_name) == named


def test_retention_is_at_least_30_days(monkeypatch):
    monkeypatch.setenv("RETENTION_DAYS", "7")
    assert load_settings().retention_days == 30
