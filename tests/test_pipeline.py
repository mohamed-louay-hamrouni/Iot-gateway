import json

from iot_gateway.__main__ import run_pipeline
from iot_gateway.frame import Reading
from iot_gateway.publisher import MqttPublisher, topic_for
from iot_gateway.sources import SimulatedSource
from iot_gateway.storage import Storage
from iot_gateway.web import create_app


class FakeMqttClient:
    def __init__(self):
        self.messages = []

    def publish(self, topic, payload, qos=0):
        self.messages.append((topic, json.loads(payload), qos))


class ListSource:
    def __init__(self, chunks):
        self._chunks = chunks

    def chunks(self):
        yield from self._chunks


def test_topic_name():
    assert topic_for(Reading(3, 0, 20.0, 50.0, 100.0)) == "sensors/3/reading"


def test_simulated_frames_flow_to_storage_and_mqtt(tmp_path):
    sim = SimulatedSource(nodes=2, corrupt_rate=0.0, seed=1)
    chunks = [sim.frame_for(n, t) for t in range(5) for n in range(2)]
    storage = Storage(str(tmp_path / "db.sqlite"))
    client = FakeMqttClient()
    stats = {}

    run_pipeline(ListSource(chunks), storage, MqttPublisher("unused", client=client), stats)

    assert stats["frames_ok"] == 10
    assert len(storage.latest(limit=100)) == 10
    assert {n["node_id"] for n in storage.nodes()} == {1, 2}
    topic, payload, qos = client.messages[0]
    assert topic == "sensors/1/reading" and qos == 1
    assert set(payload) == {"node_id", "seq", "temperature_c", "humidity_pct", "light_lux"}


def test_corrupted_frames_are_not_stored(tmp_path):
    sim = SimulatedSource(nodes=1, corrupt_rate=1.0, seed=2)
    storage = Storage(str(tmp_path / "db.sqlite"))
    stats = {}
    run_pipeline(ListSource([sim.frame_for(0, t) for t in range(5)]), storage, None, stats)
    assert storage.latest() == []
    assert stats["crc_errors"] == 5


def test_api_endpoints(tmp_path):
    storage = Storage(str(tmp_path / "db.sqlite"))
    storage.save(Reading(1, 0, 21.5, 40.0, 300.0), ts=1.0)
    storage.save(Reading(2, 0, 19.0, 60.0, None), ts=2.0)
    client = create_app(storage, {"frames_ok": 2}).test_client()

    assert len(client.get("/api/readings").get_json()) == 2
    assert client.get("/api/readings?node=2").get_json()[0]["light_lux"] is None
    assert [n["node_id"] for n in client.get("/api/nodes").get_json()] == [1, 2]
    assert client.get("/api/health").get_json() == {"status": "ok", "frames_ok": 2}
    assert b"IoT Gateway" in client.get("/").data
