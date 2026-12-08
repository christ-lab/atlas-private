from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path


class SyncStateStore:
    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.path = db_path
        self._lock = threading.RLock()
        with self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS sync_entities(entity_id TEXT PRIMARY KEY, entity_type TEXT NOT NULL, payload BLOB NOT NULL, device_id TEXT NOT NULL, seq INTEGER NOT NULL, updated_at TEXT NOT NULL, base_version INTEGER NOT NULL, content_hash TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS sync_outbox(id INTEGER PRIMARY KEY AUTOINCREMENT, envelope BLOB NOT NULL, created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS sync_audit(id INTEGER PRIMARY KEY AUTOINCREMENT, action TEXT NOT NULL, entity_id TEXT, detail TEXT NOT NULL, created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS sync_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            """)

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.execute("PRAGMA busy_timeout=5000")
        return db

    def put(self, entity: dict) -> None:
        required = {"entity_id", "entity_type", "payload", "device_id", "seq", "updated_at", "base_version", "content_hash"}
        if not required <= entity.keys():
            raise ValueError("Sync entity is missing causal metadata.")
        payload = entity["payload"] if isinstance(entity["payload"], bytes) else json.dumps(entity["payload"], ensure_ascii=False).encode()
        with self._lock, self._connect() as db:
            db.execute("INSERT INTO sync_entities VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(entity_id) DO UPDATE SET entity_type=excluded.entity_type,payload=excluded.payload,device_id=excluded.device_id,seq=excluded.seq,updated_at=excluded.updated_at,base_version=excluded.base_version,content_hash=excluded.content_hash", (entity["entity_id"], entity["entity_type"], payload, entity["device_id"], int(entity["seq"]), entity["updated_at"], int(entity["base_version"]), entity["content_hash"]))

    def get(self, entity_id: str) -> dict | None:
        with self._lock, self._connect() as db:
            db.row_factory = sqlite3.Row
            row = db.execute("SELECT * FROM sync_entities WHERE entity_id=?", (entity_id,)).fetchone()
        if not row:
            return None
        result = dict(row)
        try:
            result["payload"] = json.loads(result["payload"])
        except (UnicodeDecodeError, json.JSONDecodeError):
            pass
        return result

    def entities(self) -> list[dict]:
        with self._lock, self._connect() as db:
            db.row_factory = sqlite3.Row
            ids = [row[0] for row in db.execute("SELECT entity_id FROM sync_entities ORDER BY entity_id")]
        return [self.get(item) for item in ids]

    def enqueue(self, envelope: bytes, timestamp: str) -> int:
        with self._lock, self._connect() as db:
            cursor = db.execute("INSERT INTO sync_outbox(envelope,created_at) VALUES(?,?)", (envelope, timestamp))
            return int(cursor.lastrowid)

    def outbox(self, limit: int = 100) -> list[tuple[int, bytes]]:
        with self._lock, self._connect() as db:
            return [(int(row[0]), bytes(row[1])) for row in db.execute("SELECT id,envelope FROM sync_outbox ORDER BY id LIMIT ?", (max(1, min(limit, 500)),))]

    def remove_outbox(self, item_id: int) -> None:
        with self._lock, self._connect() as db:
            db.execute("DELETE FROM sync_outbox WHERE id=?", (item_id,))

    def audit(self, action: str, entity_id: str | None, detail: str, timestamp: str) -> None:
        with self._lock, self._connect() as db:
            db.execute("INSERT INTO sync_audit(action,entity_id,detail,created_at) VALUES(?,?,?,?)", (action, entity_id, detail[:200], timestamp))

    def audit_rows(self) -> list[tuple]:
        with self._lock, self._connect() as db:
            return db.execute("SELECT action,entity_id,detail,created_at FROM sync_audit ORDER BY id").fetchall()
