from smart_classroom.analysis import Thresholds
from smart_classroom.collector import Collector, SharedState
from smart_classroom.models import Reading
from smart_classroom.mqtt_publisher import build_topic, format_payload
from smart_classroom.sensors import SensorError, SimulatedSensor
from smart_classroom.storage import Storage


def test_storage_insert_and_series(tmp_path):
    storage = Storage(tmp_path / "test.db")
    storage.insert([
        Reading("dht22", "temperatur", 21.5, ts=1000),
        Reading("bme280", "temperatur", 21.7, ts=1010),
        Reading("bme280", "luftdruck", 1013.2, ts=1010),
    ])
    series = storage.series("temperatur", since=0)
    assert series == [(1000, "dht22", 21.5), (1010, "bme280", 21.7)]
    assert storage.series("temperatur", since=1005) == [(1010, "bme280", 21.7)]
    storage.close()


def test_storage_purge(tmp_path):
    storage = Storage(tmp_path / "test.db")
    storage.insert([Reading("dht22", "temperatur", 20.0, ts=100), Reading("dht22", "temperatur", 21.0, ts=900)])
    assert storage.purge_older_than(500) == 1
    assert len(storage.series("temperatur", since=0)) == 1
    storage.close()


def test_thresholds_roundtrip_and_defaults(tmp_path):
    storage = Storage(tmp_path / "test.db")
    assert storage.thresholds() == Thresholds()
    custom = Thresholds(humidity_yellow=50, humidity_red=60)
    storage.save_thresholds(custom)
    assert storage.thresholds() == custom
    storage.close()


def test_collector_run_once_stores_publishes_and_evaluates(tmp_path):
    storage = Storage(tmp_path / "test.db")
    state = SharedState()
    sensors = [
        SimulatedSensor("dht22", 21.5, 48.0, seed=1),
        SimulatedSensor("bme280", 21.7, 47.9, pressure=1013.2, seed=2),
    ]
    collector = Collector(sensors, storage, state)
    readings = collector.run_once()

    assert len(readings) == 5
    assert len(storage.series("temperatur", since=0)) == 2
    snapshot = state.snapshot()
    assert len(snapshot["readings"]) == 5
    assert snapshot["recommendation"]["level"] in {"green", "yellow", "red"}
    storage.close()


class BrokenSensor:
    name = "kaputt"

    def read(self):
        raise SensorError("Lesefehler")

    def close(self):
        pass


def test_collector_survives_a_broken_sensor(tmp_path):
    storage = Storage(tmp_path / "test.db")
    state = SharedState()
    collector = Collector([BrokenSensor(), SimulatedSensor("bme280", seed=3)], storage, state)
    readings = collector.run_once()
    assert len(readings) == 2  # BME280 ohne Druckwert: Temperatur + Luftfeuchte
    assert {r.sensor for r in readings} == {"bme280"}
    storage.close()


def test_mqtt_topic_and_payload_match_assignment():
    assert build_topic("ETV2628", "01", "dht22", "temperatur") == "ETV2628/01/dht22/temperatur"
    assert format_payload(21.5) == "21.5"
    assert format_payload(1013.2) == "1013.2"


class SwitchableSensor:
    name = "dht22"

    def __init__(self, humidity):
        self.humidity = humidity  # None = Ausfall

    def read(self):
        if self.humidity is None:
            raise SensorError("keine Antwort")
        return [Reading("dht22", "temperatur", 21.0), Reading("dht22", "luftfeuchte", self.humidity)]

    def close(self):
        pass


class FakeLight:
    level = None

    def show(self, level):
        self.level = level


def test_sensor_failure_switches_light_off_and_recovers(tmp_path):
    storage, state, light, sensor = Storage(tmp_path / "f.db"), SharedState(), FakeLight(), SwitchableSensor(45.0)
    collector = Collector([sensor], storage, state, traffic_light=light)
    collector.run_once()
    updated = state.snapshot()["updated"]
    assert light.level == "green"

    sensor.humidity = None
    collector.run_once()
    collector.run_once()
    assert light.level == "green"  # ein kurzer Aussetzer schaltet noch nichts ab
    collector.run_once()
    snapshot = state.snapshot()
    assert light.level == "unknown" and snapshot["recommendation"]["headline"] == "Sensorausfall"
    assert snapshot["updated"] == updated

    sensor.humidity = 70.0
    collector.run_once()
    assert light.level == "red" and state.snapshot()["recommendation"]["level"] == "red"
    storage.close()


def test_changed_thresholds_apply_without_hysteresis(tmp_path):
    storage, light = Storage(tmp_path / "h.db"), FakeLight()
    sensor = SwitchableSensor(66.0)
    collector = Collector([sensor], storage, SharedState(), traffic_light=light)
    collector.run_once()
    sensor.humidity = 64.0
    collector.run_once()
    assert light.level == "red"
    storage.save_thresholds(Thresholds(humidity_yellow=55, humidity_red=66))
    collector.run_once()
    assert light.level == "yellow"
    storage.close()


def test_traffic_light_unknown_turns_all_leds_off():
    from smart_classroom.traffic_light import TrafficLight

    class Led:
        lit = False

        def on(self):
            self.lit = True

        def off(self):
            self.lit = False

    light = TrafficLight(None)
    light._leds = {color: Led() for color in ("green", "yellow", "red")}
    light.show("green")
    assert light._leds["green"].lit
    light.show("unknown")
    assert not any(led.lit for led in light._leds.values())
