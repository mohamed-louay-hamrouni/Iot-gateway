"""Python side of the binary protocol defined in stm32-sensor-node/protocol/frame.h.

Frame: 0xAA 0x55 | type | seq | len | payload | crc16 (little-endian)
CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF) over type..payload.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, asdict
from enum import IntEnum

SYNC = b"\xAA\x55"
MAX_PAYLOAD = 32
TYPE_READING = 0x01

STATUS_DHT_OK = 0x01
STATUS_LIGHT_OK = 0x02

# node_id, temperature (0.1 C), humidity (0.1 %), light (0.1 lx), status
_READING = struct.Struct("<BhHIB")


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


@dataclass(frozen=True)
class Frame:
    type: int
    seq: int
    payload: bytes


@dataclass(frozen=True)
class Reading:
    node_id: int
    seq: int
    temperature_c: float | None
    humidity_pct: float | None
    light_lux: float | None

    def to_dict(self) -> dict:
        return asdict(self)


def encode(frame: Frame) -> bytes:
    if len(frame.payload) > MAX_PAYLOAD:
        raise ValueError("payload too long")
    body = bytes([frame.type, frame.seq, len(frame.payload)]) + frame.payload
    return SYNC + body + struct.pack("<H", crc16(body))


def encode_reading(node_id: int, seq: int, temperature_c: float, humidity_pct: float,
                   light_lux: float, status: int = STATUS_DHT_OK | STATUS_LIGHT_OK) -> bytes:
    payload = _READING.pack(node_id, round(temperature_c * 10), round(humidity_pct * 10),
                            round(light_lux * 10), status)
    return encode(Frame(TYPE_READING, seq & 0xFF, payload))


def parse_reading(frame: Frame) -> Reading:
    if frame.type != TYPE_READING or len(frame.payload) != _READING.size:
        raise ValueError(f"not a reading frame (type={frame.type}, len={len(frame.payload)})")
    node_id, t, h, lux, status = _READING.unpack(frame.payload)
    dht_ok = bool(status & STATUS_DHT_OK)
    light_ok = bool(status & STATUS_LIGHT_OK)
    return Reading(
        node_id=node_id,
        seq=frame.seq,
        temperature_c=t / 10 if dht_ok else None,
        humidity_pct=h / 10 if dht_ok else None,
        light_lux=lux / 10 if light_ok else None,
    )


class _State(IntEnum):
    SYNC1 = 0
    SYNC2 = 1
    TYPE = 2
    SEQ = 3
    LEN = 4
    PAYLOAD = 5
    CRC_LO = 6
    CRC_HI = 7


class Decoder:
    """Byte-by-byte decoder, same state machine as the firmware."""

    def __init__(self) -> None:
        self.crc_errors = 0
        self._reset()

    def _reset(self) -> None:
        self._state = _State.SYNC1
        self._type = self._seq = self._len = 0
        self._payload = bytearray()
        self._crc = 0

    def feed(self, data: bytes) -> list[Frame]:
        frames = []
        for byte in data:
            frame = self._push(byte)
            if frame is not None:
                frames.append(frame)
        return frames

    def _push(self, b: int) -> Frame | None:
        s = self._state
        if s == _State.SYNC1:
            if b == 0xAA:
                self._state = _State.SYNC2
        elif s == _State.SYNC2:
            self._state = _State.TYPE if b == 0x55 else (_State.SYNC2 if b == 0xAA else _State.SYNC1)
        elif s == _State.TYPE:
            self._type, self._state = b, _State.SEQ
        elif s == _State.SEQ:
            self._seq, self._state = b, _State.LEN
        elif s == _State.LEN:
            if b > MAX_PAYLOAD:
                self._reset()
            else:
                self._len, self._payload = b, bytearray()
                self._state = _State.PAYLOAD if b else _State.CRC_LO
        elif s == _State.PAYLOAD:
            self._payload.append(b)
            if len(self._payload) >= self._len:
                self._state = _State.CRC_LO
        elif s == _State.CRC_LO:
            self._crc, self._state = b, _State.CRC_HI
        elif s == _State.CRC_HI:
            crc = self._crc | (b << 8)
            body = bytes([self._type, self._seq, self._len]) + bytes(self._payload)
            frame = Frame(self._type, self._seq, bytes(self._payload))
            self._reset()
            if crc == crc16(body):
                return frame
            self.crc_errors += 1
        return None
