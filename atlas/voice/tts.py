from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path


def synthesize_edge(text: str, voice: str, destination: Path, *, outbound_enabled: bool, allowed_hosts: set[str], logger=None, timeout_s: float = 15, retries: int = 1) -> Path:
    """Optional Edge TTS synthesis. Requires explicit network consent and allowlisted hosts."""
    if not outbound_enabled or not ({"speech.platform.bing.com", "*.tts.speech.microsoft.com"} & set(allowed_hosts)):
        raise PermissionError("Cloud TTS is disabled by the outbound privacy policy.")
    if not text.strip() or len(text) > 1200:
        raise ValueError("Speech text must contain 1–1200 characters.")
    if timeout_s <= 0 or retries < 0 or retries > 3:
        raise ValueError("Invalid TTS timeout or retry limit.")
    try:
        import edge_tts
    except ImportError as exc:
        raise RuntimeError("Install the voice extra to use Edge TTS.") from exc
    destination.parent.mkdir(parents=True, exist_ok=True)
    last_error = None
    for attempt in range(retries + 1):
        try:
            async def save_audio():
                communicate = edge_tts.Communicate(text, voice)
                await asyncio.wait_for(communicate.save(str(destination)), timeout=timeout_s)
            asyncio.run(save_audio())
            if not destination.is_file() or destination.stat().st_size == 0:
                raise RuntimeError("TTS returned an empty audio file.")
            if logger:
                logger.log("https://speech.platform.bing.com/", status=200, purpose="edge-tts")
            return destination
        except Exception as exc:
            last_error = exc
            destination.unlink(missing_ok=True)
            if logger:
                logger.log("https://speech.platform.bing.com/", status=None, purpose="edge-tts")
            if attempt < retries:
                import time
                time.sleep(min(0.5 * (2**attempt), 2))
    raise RuntimeError(f"Cloud TTS failed: {type(last_error).__name__ if last_error else 'unknown error'}") from None


def speak_local(text: str, voice: str = "") -> None:
    """Offline system speech fallback; optional dependency is imported lazily."""
    if not text.strip():
        return
    try:
        import pyttsx3
        engine = pyttsx3.init()
        if voice:
            voices = engine.getProperty("voices")
            match = next((item for item in voices if voice.lower() in (item.id.lower() + " " + item.name.lower())), None)
            if match:
                engine.setProperty("voice", match.id)
        engine.say(text[:1200])
        engine.runAndWait()
        engine.stop()
    except Exception:
        return
