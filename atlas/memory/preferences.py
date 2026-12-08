from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path


class CompanionPreferences:
    def __init__(self, data_dir: Path):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.db = data_dir / "atlas.db"
        self._lock = threading.RLock()
        with self._connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS companion_preferences(key TEXT PRIMARY KEY,value TEXT NOT NULL,updated_at TEXT NOT NULL)")

    def _connect(self):
        db = sqlite3.connect(self.db, timeout=5)
        db.execute("PRAGMA busy_timeout=5000")
        return db

    def set(self, key: str, value: str) -> None:
        allowed = {"verbosity", "tone", "persona", "confirmation_strictness", "language", "quiet_from", "quiet_until", "high_contrast", "reduced_motion", "captions"}
        if key not in allowed:
            raise ValueError("Unknown companion preference.")
        if len(value) > 500:
            raise ValueError("Preference value is too long.")
        with self._lock, self._connect() as db:
            db.execute("INSERT INTO companion_preferences VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_at=excluded.updated_at", (key, value, datetime.now(timezone.utc).isoformat()))

    def get_all(self) -> dict[str, str]:
        with self._lock, self._connect() as db:
            return dict(db.execute("SELECT key,value FROM companion_preferences").fetchall())

    def prompt_context(self) -> str:
        values = self.get_all()
        if not values:
            return ""
        safe = "; ".join(f"{key}={value}" for key, value in sorted(values.items()) if "\n" not in value)
        return "Private local companion preferences: " + safe
