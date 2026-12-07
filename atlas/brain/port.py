from __future__ import annotations

from typing import Protocol


class BrainPort(Protocol):
    def respond(self, text: str) -> str: ...


class OfflineBrain:
    def respond(self, text: str) -> str:
        lower = text.lower().strip()
        if lower in {"hello", "hi"}:
            return "Hello. I am ATLAS, running in offline mode."
        if lower == "help":
            return "Try: take note <text>, read clipboard, open notepad, weather <city>, or research <url>."
        return "I can handle notes, clipboard reading, and allowlisted app launching in this increment."
