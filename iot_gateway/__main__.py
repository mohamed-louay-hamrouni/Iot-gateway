"""Command line entry point: python -m iot_gateway --simulate"""
from __future__ import annotations

import argparse
import logging
import threading

from .frame import Decoder, parse_reading
from .publisher import MqttPublisher
from .sources import SerialSource, SimulatedSource
from .storage import Storage
from .web import create_app

log = logging.getLogger("iot_gateway")


def run_pipeline(source, storage: Storage, publisher, stats: dict, decoder: Decoder | None = None,
                 max_frames: int | None = None) -> None:
    """Reads bytes, decodes frames, stores and publishes readings."""
    decoder = decoder or Decoder()
    for chunk in source.chunks():
        for frame in decoder.feed(chunk):
            try:
                reading = parse_reading(frame)
            except ValueError as exc:
                log.warning("ignored frame: %s", exc)
                continue
            storage.save(reading)
            if publisher is not None:
                publisher.publish(reading)
            stats["frames_ok"] = stats.get("frames_ok", 0) + 1
            if max_frames is not None and stats["frames_ok"] >= max_frames:
                return
        stats["crc_errors"] = decoder.crc_errors


def main() -> None:
    parser = argparse.ArgumentParser(description="STM32 sensor frames -> MQTT + SQLite + dashboard")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--serial", metavar="PORT", help="serial port, e.g. /dev/ttyUSB0")
    src.add_argument("--simulate", action="store_true", help="generate frames, no hardware needed")
    parser.add_argument("--baudrate", type=int, default=115200)
    parser.add_argument("--mqtt-host", help="MQTT broker host (MQTT disabled if not set)")
    parser.add_argument("--mqtt-port", type=int, default=1883)
    parser.add_argument("--db", default="readings.db")
    parser.add_argument("--http-port", type=int, default=8000)
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    source = SimulatedSource() if args.simulate else SerialSource(args.serial, args.baudrate)
    storage = Storage(args.db)
    publisher = MqttPublisher(args.mqtt_host, args.mqtt_port) if args.mqtt_host else None
    stats: dict = {}

    threading.Thread(target=run_pipeline, args=(source, storage, publisher, stats), daemon=True).start()
    log.info("dashboard on http://0.0.0.0:%d", args.http_port)
    create_app(storage, stats).run(host="0.0.0.0", port=args.http_port)


if __name__ == "__main__":
    main()
