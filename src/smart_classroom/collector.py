"""Messschleife: Sensoren lesen, speichern, publizieren, bewerten, Ampel schalten."""

from __future__ import annotations

import logging
import statistics
import threading
import time
from dataclasses import asdict

from .analysis import Recommendation, Thresholds, recommend_ventilation
from .models import Reading
from .mqtt_publisher import MqttPublisher
from .sensors import Sensor, SensorError
from .storage import Storage
from .traffic_light import TrafficLight

log = logging.getLogger(__name__)
DAY_S = 86400
MAX_FAILED_CYCLES = 3  # so viele Messrunden ohne jeden Wert, dann gilt „Sensorausfall“


class SharedState:
    """Letzter Stand für das Dashboard (wird vom Messthread geschrieben, vom Webserver gelesen)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._latest: dict[tuple[str, str], Reading] = {}
        self._recommendation: Recommendation | None = None
        self._updated: int | None = None

    def update(self, readings: list[Reading], recommendation: Recommendation) -> None:
        with self._lock:
            for reading in readings:
                self._latest[(reading.sensor, reading.metric)] = reading
            self._recommendation = recommendation
            self._updated = int(time.time())

    def mark_failed(self, recommendation: Recommendation) -> None:
        """Sensorausfall: neue Empfehlung, der Zeitpunkt der letzten Messung bleibt stehen."""
        with self._lock:
            self._recommendation = recommendation

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "updated": self._updated,
                "readings": [
                    {"sensor": r.sensor, "metric": r.metric, "value": r.value, "ts": r.ts}
                    for r in self._latest.values()
                ],
                "recommendation": asdict(self._recommendation) if self._recommendation else None,
            }


class Collector:
    def __init__(
        self,
        sensors: list[Sensor],
        storage: Storage,
        state: SharedState,
        publisher: MqttPublisher | None = None,
        traffic_light: TrafficLight | None = None,
        sample_interval_s: int = 60,
        retention_days: int = 365,
    ) -> None:
        self._sensors = sensors
        self._storage = storage
        self._state = state
        self._publisher = publisher
        self._traffic = traffic_light
        self._interval = sample_interval_s
        self._retention_days = retention_days
        self._failed_cycles = 0
        self._previous: tuple[Thresholds, Recommendation] | None = None  # für die Hysterese

    def run_once(self) -> list[Reading]:
        readings: list[Reading] = []
        for sensor in self._sensors:
            try:
                readings.extend(sensor.read())
            except SensorError as exc:
                log.warning("%s: %s", sensor.name, exc)
            except Exception:
                log.exception("Sensor %s ist unerwartet fehlgeschlagen", sensor.name)

        if not readings:
            log.warning("Keine Messwerte in diesem Zyklus")
            self._cycle_failed()
            return []

        self._storage.insert(readings)
        if self._publisher:
            self._publisher.publish(readings)

        recommendation = self._evaluate(readings)
        self._state.update(readings, recommendation)
        if self._traffic:
            self._traffic.show(recommendation.level)
        self._failed_cycles = 0
        return readings

    def _cycle_failed(self) -> None:
        """Nach mehreren Runden ohne Werte Ampel ausschalten, statt eine alte Farbe zu zeigen."""
        self._failed_cycles += 1
        if self._failed_cycles != MAX_FAILED_CYCLES:
            return
        log.error("Sensorausfall: %d Messrunden ohne Werte, Ampel wird ausgeschaltet", self._failed_cycles)
        self._previous = None
        self._state.mark_failed(Recommendation("unknown", "Sensorausfall", [], None, None))
        if self._traffic:
            self._traffic.show("unknown")

    def _evaluate(self, readings: list[Reading]) -> Recommendation:
        temps = [r.value for r in readings if r.metric == "temperatur"]
        hums = [r.value for r in readings if r.metric == "luftfeuchte"]
        th = self._storage.thresholds()
        # Nach geänderten Grenzwerten gilt sofort die neue Einstellung, ohne Abstand zur alten Farbe
        previous = self._previous[1] if self._previous and self._previous[0] == th else None
        recommendation = recommend_ventilation(
            statistics.fmean(temps) if temps else None,
            statistics.fmean(hums) if hums else None,
            th,
            previous,
        )
        self._previous = (th, recommendation)
        return recommendation

    def run_forever(self, stop: threading.Event) -> None:
        last_purge: float | None = None
        while not stop.is_set():
            started = time.monotonic()
            try:
                self.run_once()
            except Exception:
                log.exception("Messzyklus fehlgeschlagen")
                self._cycle_failed()

            if last_purge is None or time.monotonic() - last_purge > DAY_S:
                cutoff = int(time.time()) - self._retention_days * DAY_S
                removed = self._storage.purge_older_than(cutoff)
                if removed:
                    log.info("%d alte Messwerte gelöscht (Aufbewahrung %d Tage)", removed, self._retention_days)
                last_purge = time.monotonic()

            elapsed = time.monotonic() - started
            stop.wait(max(0.0, self._interval - elapsed))
