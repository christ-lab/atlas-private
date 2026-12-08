from __future__ import annotations

from pathlib import Path

from atlas.core.config import load_config


class VoiceConfig:
    def __init__(self, config=None):
        config = config or load_config()
        self.language = str(config.get("voice.language", "en") or "en").lower()
        self.vad = bool(config.get("voice.vad_enabled", True))
        self.wake_words = tuple(config.get("voice.wake_words", ["hello atlas", "hi friend"]))

    def validate(self):
        if self.language not in {"en", "sw"}:
            raise ValueError("Voice language must be en or sw.")
        if len(self.wake_words) > 12:
            raise ValueError("No more than 12 wake words may be configured.")
