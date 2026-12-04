import pytest

from iot_gateway.frame import Decoder, Frame, crc16, encode, encode_reading, parse_reading

# Bytes produced by the C encoder of stm32-sensor-node for:
# node 1, seq 42, 24.3 C, 55.0 %, 250.0 lx, both sensors OK
FIRMWARE_FRAME = bytes.fromhex("aa55012a0a01f3002602c409000003e177")


def test_crc_reference_value():
    assert crc16(b"123456789") == 0x29B1


def test_decodes_frame_produced_by_the_firmware():
    frames = Decoder().feed(FIRMWARE_FRAME)
    assert len(frames) == 1
    r = parse_reading(frames[0])
    assert (r.node_id, r.seq) == (1, 42)
    assert r.temperature_c == pytest.approx(24.3)
    assert r.humidity_pct == pytest.approx(55.0)
    assert r.light_lux == pytest.approx(250.0)


def test_python_encoder_matches_firmware_bytes():
    assert encode_reading(1, 42, 24.3, 55.0, 250.0) == FIRMWARE_FRAME


def test_negative_temperature_round_trip():
    r = parse_reading(Decoder().feed(encode_reading(2, 0, -5.2, 30.0, 0.0))[0])
    assert r.temperature_c == pytest.approx(-5.2)


def test_bad_crc_is_counted_and_dropped():
    data = bytearray(FIRMWARE_FRAME)
    data[8] ^= 0x01
    d = Decoder()
    assert d.feed(bytes(data)) == []
    assert d.crc_errors == 1


def test_resync_and_split_chunks():
    stream = b"\x00\xaa\x13" + FIRMWARE_FRAME + FIRMWARE_FRAME
    d = Decoder()
    frames = d.feed(stream[:7]) + d.feed(stream[7:20]) + d.feed(stream[20:])
    assert len(frames) == 2


def test_missing_sensor_gives_none():
    raw = encode_reading(1, 0, 0, 0, 120.0, status=0x02)   # DHT11 failed, light OK
    r = parse_reading(Decoder().feed(raw)[0])
    assert r.temperature_c is None and r.humidity_pct is None
    assert r.light_lux == pytest.approx(120.0)


def test_unknown_frame_type_is_rejected():
    with pytest.raises(ValueError):
        parse_reading(Frame(type=0x7F, seq=0, payload=b""))


def test_payload_too_long():
    with pytest.raises(ValueError):
        encode(Frame(1, 0, bytes(33)))
