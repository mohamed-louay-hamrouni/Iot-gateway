"""MQTT publishing (paho-mqtt). Topic: sensors/<node_id>/reading, JSON payload."""
from __future__ import annotations

import json
import logging

from .frame import Reading

log = logging.getLogger(__name__)


def topic_for(r: Reading, prefix: str = "sensors") -> str:
    return f"{prefix}/{r.node_id}/reading"


class MqttPublisher:
    def __init__(self, host: str, port: int = 1883, prefix: str = "sensors", client=None) -> None:
        self.prefix = prefix
        if client is None:
            import paho.mqtt.client as mqtt

            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="iot-gateway")
            client.connect_async(host, port)
            client.loop_start()           # reconnects automatically if the broker restarts
        self._client = client

    def publish(self, r: Reading) -> None:
        payload = json.dumps(r.to_dict())
        self._client.publish(topic_for(r, self.prefix), payload, qos=1)
        log.debug("published %s", payload)

    def close(self) -> None:
        self._client.loop_stop()
        self._client.disconnect()
