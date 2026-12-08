from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from atlas.memory.store import MemoryStore


def test_explicit_memory_persists_and_can_be_forgotten(tmp_path: Path):
    store = MemoryStore(tmp_path)
    response = store.handle_command("remember I like green tea")
    assert "Saved" in response
    assert store.memories()[0]["content"] == "I like green tea"
    reopened = MemoryStore(tmp_path)
    assert reopened.memories()[0]["content"] == "I like green tea"
    assert "deleted" in reopened.handle_command(f"forget {reopened.memories()[0]['id']}")
    assert reopened.memories() == []


def test_profile_preferences_and_privacy_controls(tmp_path: Path):
    store = MemoryStore(tmp_path)
    assert "remember your name" in store.handle_command("my name is Alex")
    assert "Saved your preference" in store.handle_command("set preference language to English")
    assert store.profile()["profile.name"] == "Alex"
    assert store.profile()["preferences.language"] == "English"
    store.handle_command("privacy context on")
    store.record_turn("hello there", "hi")
    assert "hello there" in store.context()
    store.handle_command("privacy context off")
    assert "hello there" not in store.context()
    store.handle_command("privacy memory off")
    assert store.memories() == []
    assert "off" in store.handle_command("privacy status")


def test_reminders_are_persistent_and_due_once(tmp_path: Path):
    store = MemoryStore(tmp_path)
    reminder_id = store.add_reminder("drink water", datetime.now(timezone.utc) + timedelta(days=1))
    store2 = MemoryStore(tmp_path)
    assert store2.list_reminders()[0]["id"] == reminder_id
    with store2._connect() as db:
        db.execute("UPDATE reminders SET due_at=? WHERE id=?", ((datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat(), reminder_id))
    assert store2.due_reminders()[0]["content"] == "drink water"
    assert store2.due_reminders() == []


def test_clear_all_requires_explicit_confirmation(tmp_path: Path):
    store = MemoryStore(tmp_path)
    store.handle_command("remember keep me")
    assert "Type ‘confirm" in store.handle_command("clear all memory")
    assert store.memories()
    assert "deleted" in store.handle_command("confirm clear all memory")
    assert store.memories() == []
