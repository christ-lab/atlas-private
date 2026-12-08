from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path


class PerfProfiler:
    def __init__(self, data_dir: Path):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.path = data_dir / "atlas.db"

    def measure(self, name: str, operation) -> dict:
        started = time.perf_counter()
        result = operation()
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        with sqlite3.connect(self.path, timeout=5) as db:
            db.execute("CREATE TABLE IF NOT EXISTS performance_metrics(name TEXT NOT NULL, elapsed_ms REAL NOT NULL, created_at TEXT NOT NULL)")
            db.execute("INSERT INTO performance_metrics VALUES(?,?,datetime('now'))", (name[:80], elapsed_ms))
        return {"name": name, "elapsed_ms": elapsed_ms, "result": result}
