from __future__ import annotations

import re
import sqlite3
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

_MAX_TEXT = 4000
_MAX_CONTEXT_MESSAGES = 40


class MemoryStore:
    """Private, local SQLite memory. Personal facts are written only by explicit commands."""

    def __init__(self, data_dir: Path, bus=None) -> None:
        data_dir.mkdir(parents=True, exist_ok=True)
        self.path = data_dir / "atlas_memory.sqlite3"
        self.bus = bus
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._reminder_thread: threading.Thread | None = None
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=5000")
        connection.execute("PRAGMA journal_mode=WAL")
        return connection

    def _initialize(self) -> None:
        with self._lock, self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS profile (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS preferences (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS conversation (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS reminders (
                    id TEXT PRIMARY KEY,
                    content TEXT NOT NULL,
                    due_at TEXT NOT NULL,
                    delivered INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
            """)
            db.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('memory_enabled','1')")
            db.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('context_enabled','0')")

    @staticmethod
    def _clean(value: str, limit: int = _MAX_TEXT) -> str:
        cleaned = " ".join(str(value).replace("\x00", "").split())
        if not cleaned:
            raise ValueError("Please provide some text.")
        if len(cleaned) > limit:
            raise ValueError(f"Text is too long (maximum {limit} characters).")
        return cleaned

    def _setting(self, key: str) -> bool:
        with self._lock, self._connect() as db:
            row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return bool(row and row["value"] == "1")

    @property
    def enabled(self) -> bool:
        return self._setting("memory_enabled")

    @property
    def context_enabled(self) -> bool:
        return self._setting("context_enabled")

    def set_privacy(self, *, memory: bool | None = None, context: bool | None = None) -> str:
        with self._lock, self._connect() as db:
            if memory is not None:
                db.execute("INSERT INTO settings(key,value) VALUES('memory_enabled',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", ("1" if memory else "0",))
            if context is not None:
                db.execute("INSERT INTO settings(key,value) VALUES('context_enabled',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", ("1" if context else "0",))
                if not context:
                    db.execute("DELETE FROM conversation")
        return f"Personal memory is {'on' if self.enabled else 'off'}; chat history is {'on' if self.context_enabled else 'off'}."

    def remember(self, content: str) -> int:
        if not self.enabled:
            raise RuntimeError("Personal memory is off. Turn it on with ‘privacy memory on’ first.")
        content = self._clean(content)
        stamp = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as db:
            cursor = db.execute("INSERT INTO memories(content,created_at) VALUES(?,?)", (content, stamp))
            return int(cursor.lastrowid)

    def memories(self) -> list[dict[str, Any]]:
        if not self.enabled:
            return []
        with self._lock, self._connect() as db:
            rows = db.execute("SELECT id,content,created_at FROM memories ORDER BY id DESC LIMIT 100").fetchall()
        return [dict(row) for row in rows]

    def forget(self, memory_id: int) -> bool:
        with self._lock, self._connect() as db:
            cursor = db.execute("DELETE FROM memories WHERE id=?", (memory_id,))
        return cursor.rowcount > 0

    def set_profile(self, key: str, value: str) -> None:
        self._set_kv("profile", key, value)

    def set_preference(self, key: str, value: str) -> None:
        self._set_kv("preferences", key, value)

    def _set_kv(self, table: str, key: str, value: str) -> None:
        if not self.enabled:
            raise RuntimeError("Personal memory is off. Turn it on with ‘privacy memory on’ first.")
        key = self._clean(key, 80).lower()
        value = self._clean(value, 500)
        if table not in {"profile", "preferences"}:
            raise ValueError("Unsupported profile table.")
        stamp = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as db:
            db.execute(f"INSERT INTO {table}(key,value,updated_at) VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_at=excluded.updated_at", (key, value, stamp))

    def profile(self) -> dict[str, str]:
        if not self.enabled:
            return {}
        with self._lock, self._connect() as db:
            result: dict[str, str] = {}
            for table in ("profile", "preferences"):
                rows = db.execute(f"SELECT key,value FROM {table} ORDER BY key").fetchall()
                result.update({f"{table}.{row['key']}": row["value"] for row in rows})
        return result

    def context(self) -> str:
        if not self.enabled:
            return ""
        sections: list[str] = []
        facts = self.memories()
        profile = self.profile()
        if facts:
            sections.append("User-approved memories: " + "; ".join(item["content"] for item in facts[:15]))
        if profile:
            sections.append("User profile/preferences: " + "; ".join(f"{key}={value}" for key, value in profile.items()))
        if self.context_enabled:
            with self._lock, self._connect() as db:
                rows = db.execute("SELECT role,content FROM conversation ORDER BY id DESC LIMIT 12").fetchall()
            rows = list(reversed(rows))
            if rows:
                sections.append("Recent conversation (locally retained with user consent): " + " | ".join(f"{row['role']}: {row['content']}" for row in rows))
        return "\n".join(sections)

    def record_turn(self, user_text: str, assistant_text: str) -> None:
        if not self.enabled or not self.context_enabled:
            return
        user_text = self._clean(user_text, _MAX_TEXT)
        assistant_text = self._clean(assistant_text, _MAX_TEXT)
        stamp = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as db:
            db.executemany("INSERT INTO conversation(role,content,created_at) VALUES(?,?,?)", [("user", user_text, stamp), ("assistant", assistant_text, stamp)])
            db.execute("DELETE FROM conversation WHERE id NOT IN (SELECT id FROM conversation ORDER BY id DESC LIMIT ?)", (_MAX_CONTEXT_MESSAGES,))

    def add_reminder(self, content: str, due_at: datetime) -> str:
        content = self._clean(content, 500)
        if due_at.tzinfo is None:
            due_at = due_at.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        if due_at <= now or due_at > now + timedelta(days=365):
            raise ValueError("Reminder time must be in the future and within one year.")
        reminder_id = uuid.uuid4().hex[:12]
        with self._lock, self._connect() as db:
            db.execute("INSERT INTO reminders(id,content,due_at,created_at) VALUES(?,?,?,?)", (reminder_id, content, due_at.astimezone(timezone.utc).isoformat(), now.isoformat()))
        return reminder_id

    def list_reminders(self, *, include_delivered: bool = False) -> list[dict[str, Any]]:
        query = "SELECT id,content,due_at,delivered FROM reminders" + ("" if include_delivered else " WHERE delivered=0") + " ORDER BY due_at"
        with self._lock, self._connect() as db:
            return [dict(row) for row in db.execute(query).fetchall()]

    def due_reminders(self, now: datetime | None = None) -> list[dict[str, Any]]:
        now = now or datetime.now(timezone.utc)
        with self._lock, self._connect() as db:
            rows = db.execute("SELECT id,content,due_at FROM reminders WHERE delivered=0 AND due_at<=? ORDER BY due_at", (now.astimezone(timezone.utc).isoformat(),)).fetchall()
            db.executemany("UPDATE reminders SET delivered=1 WHERE id=?", [(row["id"],) for row in rows])
        reminders = [dict(row) for row in rows]
        for reminder in reminders:
            if self.bus:
                self.bus.emit("memory.reminder_due", reminder=reminder)
        return reminders

    def delete_reminder(self, reminder_id: str) -> bool:
        with self._lock, self._connect() as db:
            cursor = db.execute("DELETE FROM reminders WHERE id=?", (reminder_id,))
        return cursor.rowcount > 0

    def clear_all(self) -> None:
        with self._lock, self._connect() as db:
            db.execute("DELETE FROM memories")
            db.execute("DELETE FROM profile")
            db.execute("DELETE FROM preferences")
            db.execute("DELETE FROM conversation")
            db.execute("DELETE FROM reminders")

    def handle_command(self, text: str) -> str | None:
        raw = text.strip()
        lower = raw.lower()
        if lower == "privacy status":
            return f"Personal memory: {'on' if self.enabled else 'off'}. Chat history: {'on' if self.context_enabled else 'off'}. All data is stored locally in {self.path.name}."
        match = re.fullmatch(r"privacy\s+(memory|context)\s+(on|off)", lower)
        if match:
            if match.group(1) == "memory":
                return self.set_privacy(memory=match.group(2) == "on")
            return self.set_privacy(context=match.group(2) == "on")
        if lower == "what do you remember":
            items = self.memories()
            if not self.enabled:
                return "Personal memory is off; stored items are not used."
            return "I remember: " + "; ".join(f"[{item['id']}] {item['content']}" for item in items) if items else "I don’t have any saved memories yet. Say ‘remember …’ to save something explicitly."
        if lower == "show my profile":
            values = self.profile()
            return "Your profile: " + "; ".join(f"{key} = {value}" for key, value in values.items()) if values else "No profile or preferences saved."
        if lower == "list reminders":
            reminders = self.list_reminders()
            return "Reminders: " + "; ".join(f"{item['id']} — {item['content']} (due {item['due_at']})" for item in reminders) if reminders else "No pending reminders."
        if lower == "clear all memory":
            return "This deletes your saved memories, profile, preferences, chat context, and reminders. Type ‘confirm clear all memory’ to continue."
        if lower == "confirm clear all memory":
            self.clear_all()
            return "All saved personal data and reminders have been deleted. Privacy settings were kept."
        match = re.fullmatch(r"remember\s+(.+)", raw, flags=re.IGNORECASE)
        if match:
            memory_id = self.remember(match.group(1))
            return f"Saved that as memory #{memory_id}. You can say ‘forget {memory_id}’ to remove it."
        match = re.fullmatch(r"forget\s+(\d+)", lower)
        if match:
            return "Memory deleted." if self.forget(int(match.group(1))) else "I couldn’t find that memory."
        match = re.fullmatch(r"my\s+name\s+is\s+(.+)", raw, flags=re.IGNORECASE)
        if match:
            self.set_profile("name", match.group(1))
            return "Got it — I’ll remember your name on this device."
        match = re.fullmatch(r"set preference\s+(.+?)\s+to\s+(.+)", raw, flags=re.IGNORECASE)
        if match:
            self.set_preference(match.group(1), match.group(2))
            return f"Saved your preference for {match.group(1).strip()}."
        match = re.fullmatch(r"remind me in\s+(\d{1,5})\s+(minutes?|hours?|days?)\s+to\s+(.+)", raw, flags=re.IGNORECASE)
        if match:
            amount = int(match.group(1))
            unit = match.group(2).lower().rstrip("s")
            if amount < 1:
                raise ValueError("Reminder duration must be at least one minute.")
            delta = {"minute": timedelta(minutes=amount), "hour": timedelta(hours=amount), "day": timedelta(days=amount)}[unit]
            due = datetime.now(timezone.utc) + delta
            reminder_id = self.add_reminder(match.group(3), due)
            return f"Reminder set for {due.astimezone().strftime('%Y-%m-%d %H:%M %Z')}: {match.group(3)} (#{reminder_id})."
        if lower == "check reminders":
            due = self.due_reminders()
            return "Due reminders: " + "; ".join(item["content"] for item in due) if due else "No reminders are due."
        match = re.fullmatch(r"forget reminder\s+([a-f0-9]{12})", lower)
        if match:
            return "Reminder deleted." if self.delete_reminder(match.group(1)) else "Reminder not found."
        return None

    def start_reminder_scheduler(self, interval_seconds: int = 15) -> None:
        if self._reminder_thread and self._reminder_thread.is_alive():
            return
        if interval_seconds < 1:
            raise ValueError("Reminder check interval must be positive.")
        self._stop.clear()
        self._reminder_thread = threading.Thread(target=self._reminder_loop, args=(interval_seconds,), daemon=True, name="atlas-reminders")
        self._reminder_thread.start()

    def stop_reminder_scheduler(self) -> None:
        self._stop.set()
        if self._reminder_thread and self._reminder_thread.is_alive():
            self._reminder_thread.join(timeout=2)

    def _reminder_loop(self, interval: int) -> None:
        while not self._stop.wait(interval):
            try:
                self.due_reminders()
            except sqlite3.Error:
                continue
