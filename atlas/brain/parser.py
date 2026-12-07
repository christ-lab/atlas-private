from __future__ import annotations

import re

from atlas.core.models import Intent


class CommandParser:
    """Small offline parser; an LLM parser can implement the same interface later."""

    def parse(self, text: str) -> Intent:
        raw = text.strip()
        lower = raw.lower()
        if lower.startswith("take note ") or lower.startswith("note "):
            value = re.sub(r"^(take note|note)\s*", "", raw, flags=re.I).strip()
            return Intent("take_note", {"text": value}, 98, "explicit note command")
        if lower in {"read clipboard", "clipboard"}:
            return Intent("read_clipboard", {}, 98, "explicit clipboard command")
        if lower.startswith("research "):
            url = raw[9:].strip()
            confidence = 98 if url.startswith(("http://", "https://")) else 70
            return Intent("research", {"url": url}, confidence, "explicit research URL")
        if lower.startswith("weather "):
            city = raw[8:].strip()
            confidence = 98 if city else 70
            return Intent("weather", {"city": city}, confidence, "explicit weather command")
        if lower.startswith("open "):
            app = raw[5:].strip().lower()
            confidence = 96 if app in {"notepad", "calculator", "browser"} else 70
            return Intent("open_app", {"app": app}, confidence, "explicit open command")
        if lower in {"help", "hello", "hi"}:
            return Intent("chat", {"text": raw}, 96, "conversation")
        return Intent("chat", {"text": raw}, 55, "unrecognized command")
