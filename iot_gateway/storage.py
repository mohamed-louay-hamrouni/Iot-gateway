"""SQLite storage for readings."""
from __future__ import annotations

import sqlite3
import threading
import time

from .frame import Reading

_SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ts            REAL    NOT NULL,
    node_id       INTEGER NOT NULL,
    seq           INTEGER NOT NULL,
    temperature_c REAL,
    humidity_pct  REAL,
    light_lux     REAL
);
CREATE INDEX IF NOT EXISTS idx_readings_node_ts ON readings(node_id, ts);
"""


class Storage:
    def __init__(self, path: str = "readings.db") -> None:
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(_SCHEMA)

    def save(self, r: Reading, ts: float | None = None) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO readings (ts, node_id, seq, temperature_c, humidity_pct, light_lux)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (ts if ts is not None else time.time(), r.node_id, r.seq,
                 r.temperature_c, r.humidity_pct, r.light_lux),
            )
            self._conn.commit()

    def latest(self, limit: int = 100, node_id: int | None = None) -> list[dict]:
        query = "SELECT * FROM readings"
        args: tuple = ()
        if node_id is not None:
            query += " WHERE node_id = ?"
            args = (node_id,)
        query += " ORDER BY ts DESC, id DESC LIMIT ?"
        with self._lock:
            rows = self._conn.execute(query, args + (limit,)).fetchall()
        return [dict(row) for row in reversed(rows)]

    def nodes(self) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT node_id, COUNT(*) AS count, MAX(ts) AS last_seen"
                " FROM readings GROUP BY node_id ORDER BY node_id"
            ).fetchall()
        return [dict(row) for row in rows]
