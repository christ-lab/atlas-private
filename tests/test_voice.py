from __future__ import annotations

from atlas.voice.assistant import WAKE_PHRASES, extract_wake_command


def test_friendly_wake_phrases_extract_command():
    assert extract_wake_command("Hello Atlas, take note buy milk") == "take note buy milk"
    assert extract_wake_command("Hi Friend!") == ""
    assert extract_wake_command("open notepad") is None
    assert set(WAKE_PHRASES) >= {"hello atlas", "hi friend"}
