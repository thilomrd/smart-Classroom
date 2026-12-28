"""Sensoranbindung: DHT22, BME280 und ein Simulator für Tests am Laptop."""

from __future__ import annotations

import logging
import random
import subprocess
import time
from typing import Protocol

from .config import Settings
from .models import Reading

log = logging.getLogger(__name__)


class SensorError(Exception):
    """Eine einzelne Messung ist fehlgeschlagen (der DHT22 liefert dies gelegentlich)."""


class Sensor(Protocol):
    name: str

    def read(self) -> list[Reading]: ...

    def close(self) -> None: ...


def enable_internal_pullup(pin: int) -> bool:
    """Aktiviert den internen Pull-up eines GPIO-Pins (gilt bis zum Neustart).

    Neuere Systeme bringen `pinctrl` mit, ältere `raspi-gpio`.
    """
    problem: Exception | None = None
    for tool in ("pinctrl", "raspi-gpio"):
        try:
            subprocess.run([tool, "set", str(pin), "pu"], check=True, capture_output=True, text=True, timeout=5)
            return True
        except (OSError, subprocess.SubprocessError) as exc:
            problem = exc
    log.warning("Interner Pull-up für GPIO %d nicht gesetzt: %s", pin, problem)
    return False


class DHT22Sensor:
    """DHT22 (AM2302) an einem GPIO-Pin, Bibliothek: adafruit-circuitpython-dht."""

    name = "dht22"

    def __init__(
        self,
        pin: int,
        retries: int = 3,
        retry_delay_s: float = 2.0,
        internal_pullup: bool = True,
    ) -> None:
        import adafruit_dht  # Import erst hier, damit der Simulator ohne Pi läuft
        import board

        self._retries = retries
        self._retry_delay_s = retry_delay_s
        if internal_pullup:
            enable_internal_pullup(pin)
        self._dev = adafruit_dht.DHT22(getattr(board, f"D{pin}"), use_pulseio=False)

    def read(self) -> list[Reading]:
        """Liest bis zu `retries` Mal. Der DHT22 scheitert oft nur einmal kurz."""
        last_error: RuntimeError | None = None
        for attempt in range(1, self._retries + 1):
            try:
                temperature = self._dev.temperature
                humidity = self._dev.humidity
            except RuntimeError as exc:
                last_error = exc
                log.debug("DHT22 Versuch %d/%d fehlgeschlagen: %s", attempt, self._retries, exc)
                if attempt < self._retries:
                    time.sleep(self._retry_delay_s)
                continue
            return [
                Reading(self.name, "temperatur", float(temperature)),
                Reading(self.name, "luftfeuchte", float(humidity)),
            ]
        raise SensorError(
            f"DHT22 ohne Antwort nach {self._retries} Versuchen: {last_error}"
        ) from last_error

    def close(self) -> None:
        self._dev.exit()


class BME280Sensor:
    """BME280 über I2C: Temperatur, Luftfeuchte und Luftdruck."""

    name = "bme280"

    def __init__(self, address: int = 0x76) -> None:
        import adafruit_bme280.basic as adafruit_bme280
        import board
        import busio

        i2c = busio.I2C(board.SCL, board.SDA)
        self._dev = adafruit_bme280.Adafruit_BME280_I2C(i2c, address=address)

    def read(self) -> list[Reading]:
        try:
            return [
                Reading(self.name, "temperatur", float(self._dev.temperature)),
                Reading(self.name, "luftfeuchte", float(self._dev.relative_humidity)),
                Reading(self.name, "luftdruck", float(self._dev.pressure)),
            ]
        except OSError as exc:
            raise SensorError(f"BME280 I2C-Fehler: {exc}") from exc

    def close(self) -> None:
        pass


class SimulatedSensor:
    """Erzeugt plausible, leicht schwankende Werte – zum Testen ohne Hardware."""

    def __init__(
        self,
        name: str,
        temperature: float = 21.5,
        humidity: float = 48.0,
        pressure: float | None = None,
        seed: int | None = None,
    ) -> None:
        self.name = name
        self._temperature = temperature
        self._humidity = humidity
        self._pressure = pressure
        self._rng = random.Random(seed)

    def read(self) -> list[Reading]:
        rng = self._rng
        self._temperature = min(max(self._temperature + rng.uniform(-0.2, 0.2), 15.0), 32.0)
        self._humidity = min(max(self._humidity + rng.uniform(-0.8, 0.8), 20.0), 90.0)
        readings = [
            Reading(self.name, "temperatur", round(self._temperature, 1)),
            Reading(self.name, "luftfeuchte", round(self._humidity, 1)),
        ]
        if self._pressure is not None:
            self._pressure += rng.uniform(-0.1, 0.1)
            readings.append(Reading(self.name, "luftdruck", round(self._pressure, 1)))
        return readings

    def close(self) -> None:
        pass


def build_sensors(settings: Settings) -> list[Sensor]:
    """Erstellt alle Sensoren. Ein defekter Sensor stoppt nicht das ganze System."""
    if settings.simulate:
        log.info("Simulationsmodus aktiv – es werden keine echten Sensoren gelesen")
        return [
            SimulatedSensor("dht22", 21.5, 48.0, seed=1),
            SimulatedSensor("bme280", 21.7, 47.9, pressure=977.0, seed=2),
        ]

    sensors: list[Sensor] = []
    try:
        sensors.append(DHT22Sensor(settings.dht22_pin))
    except Exception:
        log.exception("DHT22 konnte nicht initialisiert werden (Verkabelung prüfen)")
    try:
        sensors.append(BME280Sensor(settings.bme280_address))
    except Exception:
        log.exception("BME280 konnte nicht initialisiert werden (I2C aktiv? 'i2cdetect -y 1' prüfen)")
    return sensors
