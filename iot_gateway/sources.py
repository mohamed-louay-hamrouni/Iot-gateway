"""Where the bytes come from: a real serial port, or a simulator for development."""
from __future__ import annotations

import math
import random
import time
from typing import Iterator, Protocol

from .frame import encode_reading


class ByteSource(Protocol):
    def chunks(self) -> Iterator[bytes]: ...


class SerialSource:
    """Reads the STM32 node on a UART (e.g. /dev/ttyUSB0 or /dev/serial0 on a Raspberry Pi)."""

    def __init__(self, port: str, baudrate: int = 115200) -> None:
        import serial  # imported here so the simulator works without pyserial

        self._serial = serial.Serial(port, baudrate, timeout=1)

    def chunks(self) -> Iterator[bytes]:
        while True:
            data = self._serial.read(64)
            if data:
                yield data


class SimulatedSource:
    """Generates the same frames as the firmware, with slowly varying values and some noise.

    `corrupt_rate` flips one byte in some frames to exercise the CRC check.
    """

    def __init__(self, nodes: int = 2, period_s: float = 2.0, corrupt_rate: float = 0.02,
                 seed: int | None = None) -> None:
        self.nodes = nodes
        self.period_s = period_s
        self.corrupt_rate = corrupt_rate
        self._rng = random.Random(seed)
        self._seq = [0] * nodes

    def frame_for(self, node: int, t: float) -> bytes:
        day = math.sin(2 * math.pi * t / 600)          # one "day" every 10 minutes
        temp = 22 + 4 * day + self._rng.gauss(0, 0.2) + node
        hum = 55 - 10 * day + self._rng.gauss(0, 1)
        lux = max(0.0, 400 + 350 * day + self._rng.gauss(0, 15))
        seq = self._seq[node]
        self._seq[node] = (seq + 1) & 0xFF
        data = bytearray(encode_reading(node + 1, seq, temp, hum, lux))
        if self._rng.random() < self.corrupt_rate:
            data[self._rng.randrange(5, len(data))] ^= 0xFF
        return bytes(data)

    def chunks(self) -> Iterator[bytes]:
        start = time.monotonic()
        while True:
            t = time.monotonic() - start
            for node in range(self.nodes):
                yield self.frame_for(node, t)
            time.sleep(self.period_s)
