# IoT Gateway

![CI](https://github.com/mohamed-louay-hamrouni/iot-gateway/actions/workflows/ci.yml/badge.svg)

Gateway for a Raspberry Pi: it reads the binary frames sent by [stm32-sensor-node](https://github.com/mohamed-louay-hamrouni/stm32-sensor-node) on the UART, checks their CRC, then **publishes the readings over MQTT**, **stores them in SQLite** and shows them on a **web dashboard**.

A **simulation mode** generates the same frames as the firmware, so the whole chain can run on a laptop without any hardware.

```
STM32 node ──UART──► Decoder ──► Storage (SQLite) ──► REST API + dashboard
                        │
                        └──────► MQTT  sensors/<node>/reading  (JSON)
```

![Dashboard](docs/dashboard.png)
*Dashboard fed by the simulator (two nodes).*

## Features

- Byte-by-byte **frame decoder**, same state machine as the firmware, with CRC-16 check and resynchronisation after noise
- **MQTT** publishing with QoS 1 and automatic reconnection (paho-mqtt)
- **SQLite** storage and a small **REST API** (`/api/readings`, `/api/nodes`, `/api/health`)
- **Dashboard** with live charts (Chart.js served locally, works without internet)
- **Simulator** with configurable number of nodes and corrupted frames, to test the CRC path
- Runs as a **systemd** service on a Raspberry Pi, or with **Docker Compose** next to a Mosquitto broker

## Quick start (no hardware)

```bash
pip install -r requirements.txt
python -m iot_gateway --simulate
# open http://localhost:8000
```

With an MQTT broker:

```bash
docker compose up --build
mosquitto_sub -h localhost -t 'sensors/#' -v     # watch the messages
```

Example message on `sensors/1/reading`:

```json
{"node_id": 1, "seq": 42, "temperature_c": 24.3, "humidity_pct": 55.0, "light_lux": 250.0}
```

## With the STM32 node on a Raspberry Pi

1. Wire STM32 **PA2 (TX)** to Raspberry Pi **GPIO15 (RXD)**, and GND to GND (both are 3.3 V).
2. Enable the UART: `sudo raspi-config` → Interface Options → Serial Port → login shell **No**, hardware **Yes**.
3. Run:
   ```bash
   python -m iot_gateway --serial /dev/serial0 --mqtt-host localhost
   ```
4. To start it at boot, use `deploy/iot-gateway.service`.

## Tests

```bash
pip install -r requirements-dev.txt
pytest -v
```

The tests include a frame **produced by the C firmware**, to check that the Python decoder and the C encoder agree byte for byte.

## Project structure

```
iot_gateway/
  frame.py       protocol: CRC-16, encoder, streaming decoder, reading payload
  sources.py     serial port source and simulator
  storage.py     SQLite storage
  publisher.py   MQTT publisher
  web.py         Flask API + dashboard
  __main__.py    command line and processing pipeline
tests/           pytest
deploy/          systemd service
```

## Possible improvements

- TLS and authentication on the MQTT broker
- Store the data in a time-series database (InfluxDB) and use Grafana
- Send commands back to the node (e.g. change the sampling period)
