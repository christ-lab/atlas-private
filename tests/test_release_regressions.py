from __future__ import annotations

from pathlib import Path

from atlas.memory.store import MemoryStore


def test_memory_database_initializes_and_persists(tmp_path: Path):
    store = MemoryStore(tmp_path)
    assert store.handle_command("remember QA verified")
    reopened = MemoryStore(tmp_path)
    assert reopened.memories()[0]["content"] == "QA verified"


def test_preferences_and_reminders_survive_reopen(tmp_path: Path):
    from datetime import datetime, timedelta, timezone
    store = MemoryStore(tmp_path)
    store.set_profile("name", "Taylor")
    due = datetime.now(timezone.utc) + timedelta(days=1)
    reminder_id = store.add_reminder("test reminder", due)
    reopened = MemoryStore(tmp_path)
    assert reopened.profile()["profile.name"] == "Taylor"
    assert reopened.list_reminders()[0]["id"] == reminder_id
