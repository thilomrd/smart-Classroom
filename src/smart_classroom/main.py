"""Einstiegspunkt: startet die Messschleife (Hintergrund-Thread) und den Webserver."""

from __future__ import annotations

import json
import logging
import threading

import uvicorn

from .collector import Collector, SharedState
from .config import load_settings
from .mqtt_publisher import MqttPublisher
from .sensors import build_sensors
from .storage import Storage
from .traffic_light import TrafficLight
from .weather import WeatherClient
from .web import create_app

log = logging.getLogger("smart_classroom")


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    settings = load_settings()

    storage = Storage(settings.db_path)
    state = SharedState()
    sensors = build_sensors(settings)

    publisher: MqttPublisher | None = None
    if settings.mqtt_host:
        publisher = MqttPublisher(
            host=settings.mqtt_host,
            port=settings.mqtt_port,
            prefix=settings.mqtt_topic_prefix,
            group_id=settings.group_id,
            username=settings.mqtt_user,
            password=settings.mqtt_password,
        )
    else:
        log.warning("MQTT_HOST ist nicht gesetzt – es wird nichts publiziert")

    traffic_pins = settings.led_pins if settings.traffic_light_enabled and not settings.simulate else None
    traffic = TrafficLight(traffic_pins)

    weather = WeatherClient(settings.latitude, settings.longitude, settings.weather_refresh_s, settings.place_name)
    saved_place = storage.get_setting("location")  # im Dashboard gewählter Ort hat Vorrang vor der .env
    if saved_place:
        place = json.loads(saved_place)
        weather.set_location(place["latitude"], place["longitude"], place["name"])
    collector = Collector(
        sensors=sensors,
        storage=storage,
        state=state,
        publisher=publisher,
        traffic_light=traffic,
        sample_interval_s=settings.sample_interval_s,
        retention_days=settings.retention_days,
    )

    stop = threading.Event()
    worker = threading.Thread(target=collector.run_forever, args=(stop,), name="collector", daemon=True)
    worker.start()

    app = create_app(storage, state, weather, settings.group_id, settings.altitude_m)
    log.info("Dashboard läuft auf http://%s:%d", settings.http_host, settings.http_port)
    try:
        uvicorn.run(app, host=settings.http_host, port=settings.http_port, log_level="info")
    finally:
        stop.set()
        worker.join(timeout=5)
        if publisher:
            publisher.close()
        traffic.close()
        for sensor in sensors:
            sensor.close()
        storage.close()


if __name__ == "__main__":
    main()
