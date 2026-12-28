"""Hardware-Check: prüft DHT22, BME280 und die LED-Ampel einzeln.

Aufruf auf dem Pi (im Projektordner):
    uv run python scripts/hardware_check.py
"""

from __future__ import annotations

import time

from smart_classroom.config import load_settings
from smart_classroom.sensors import BME280Sensor, DHT22Sensor, SensorError
from smart_classroom.traffic_light import TrafficLight


def check_dht22(pin: int) -> bool:
    print("== DHT22 ==")
    try:
        sensor = DHT22Sensor(pin)
    except Exception as exc:
        print(f"[FEHLER] Initialisierung: {exc}")
        return False
    try:
        # Jeder Durchgang liest selbst schon bis zu drei Mal.
        for attempt in range(1, 6):
            try:
                readings = sensor.read()
            except SensorError as exc:
                print(f"[WARTEN] Durchgang {attempt}: {exc}")
                time.sleep(2)
                continue
            for r in readings:
                print(f"[OK] {r.metric}: {r.value:.1f}")
            return True
        print("[FEHLER] Keine Werte nach 5 Durchgängen – Verkabelung und Pull-up prüfen")
        return False
    finally:
        sensor.close()


def check_bme280(address: int) -> bool:
    print("== BME280 ==")
    try:
        sensor = BME280Sensor(address)
        readings = sensor.read()
    except Exception as exc:
        print(f"[FEHLER] {exc}")
        print("        Prüfen: I2C aktiviert? 'sudo i2cdetect -y 1' zeigt 76 oder 77?")
        return False
    for r in readings:
        print(f"[OK] {r.metric}: {r.value:.1f}")
    return True


def check_leds(pins: dict[str, int]) -> bool:
    print("== LED-Ampel ==")
    light = TrafficLight(pins)
    try:
        for level in ("green", "yellow", "red"):
            light.show(level)
            print(f"Leuchtet: {level} (Sichtprüfung)")
            time.sleep(1.5)
        light.show("unknown")
    except Exception as exc:
        print(f"[FEHLER] {exc}")
        return False
    finally:
        light.close()
    print("Jede LED sollte einmal aufgeleuchtet haben. Falls nicht: Polung und Verkabelung prüfen.")
    return True


def main() -> None:
    settings = load_settings()
    results = [
        check_dht22(settings.dht22_pin),
        check_bme280(settings.bme280_address),
        check_leds(settings.led_pins),
    ]
    print()
    print("ALLES OK" if all(results) else "Mindestens ein Test ist fehlgeschlagen – siehe oben.")


if __name__ == "__main__":
    main()
