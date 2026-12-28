import pytest

from smart_classroom import sensors
from smart_classroom.sensors import DHT22Sensor, SensorError


class FakeDHT:
    """Simuliert den DHT22: die ersten `fails` Lesungen schlagen fehl."""

    def __init__(self, fails: int) -> None:
        self.fails = fails
        self.calls = 0

    @property
    def temperature(self) -> float:
        self.calls += 1
        if self.calls <= self.fails:
            raise RuntimeError("A full buffer was not returned. Try again.")
        return 21.5

    @property
    def humidity(self) -> float:
        return 48.0


def make_sensor(fails: int, retries: int = 3) -> DHT22Sensor:
    sensor = DHT22Sensor.__new__(DHT22Sensor)  # ohne Hardware-Initialisierung
    sensor._retries = retries
    sensor._retry_delay_s = 0
    sensor._dev = FakeDHT(fails)
    return sensor


def test_dht22_succeeds_after_transient_failures():
    readings = make_sensor(fails=2).read()
    assert [(r.metric, r.value) for r in readings] == [("temperatur", 21.5), ("luftfeuchte", 48.0)]


def test_dht22_gives_up_after_all_retries():
    with pytest.raises(SensorError):
        make_sensor(fails=5).read()


def test_dht22_uses_exactly_the_configured_number_of_attempts():
    sensor = make_sensor(fails=10, retries=3)
    with pytest.raises(SensorError):
        sensor.read()
    assert sensor._dev.calls == 3


def test_missing_raspi_gpio_does_not_crash(monkeypatch):
    def not_installed(*args, **kwargs):
        raise FileNotFoundError("raspi-gpio")

    monkeypatch.setattr(sensors.subprocess, "run", not_installed)
    assert sensors.enable_internal_pullup(4) is False


def test_pullup_falls_back_to_raspi_gpio(monkeypatch):
    calls = []

    def only_raspi_gpio(cmd, **kwargs):
        calls.append(cmd)
        if cmd[0] == "pinctrl":
            raise FileNotFoundError("pinctrl")

    monkeypatch.setattr(sensors.subprocess, "run", only_raspi_gpio)
    assert sensors.enable_internal_pullup(4) is True
    assert calls == [["pinctrl", "set", "4", "pu"], ["raspi-gpio", "set", "4", "pu"]]
