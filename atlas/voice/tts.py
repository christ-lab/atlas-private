from __future__ import annotations

import threading

import pyttsx3


async def edge_speak(text: str, voice: str) -> None:
    """Async edge-tts path; local pyttsx3 remains the guaranteed offline fallback."""
    try:
        import edge_tts
        import asyncio
        communicate = edge_tts.Communicate(text[:1200], voice)
        await communicate.save("")
    except Exception:
        return


def speak_local(text: str, voice: str = "") -> None:
    try:
        engine = pyttsx3.init()
        if voice:
            voices = engine.getProperty("voices")
            match = next((item for item in voices if voice.lower() in (item.id.lower() + " " + item.name.lower())), None)
            if match:
                engine.setProperty("voice", match.id)
        engine.say(text[:1200])
        engine.runAndWait()
    except Exception:
        return
