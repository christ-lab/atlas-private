from __future__ import annotations

import re
import threading
from collections.abc import Callable


WAKE_PHRASES = ("hello atlas", "hi atlas", "hey atlas", "hello friend", "hi friend", "hey friend")


def extract_wake_command(text: str) -> str | None:
    normalized = re.sub(r"[^a-z0-9 ]+", " ", text.lower()).strip()
    for phrase in WAKE_PHRASES:
        match = re.search(rf"\b{re.escape(phrase)}\b[ ,.!:;-]*(.*)$", normalized)
        if match:
            return match.group(1).strip()
    return None


class VoiceAssistant:
    """Optional local microphone listener with an offline wake phrase and STT."""

    def __init__(self, on_command: Callable[[str], None], on_status: Callable[[str], None], model_name: str = "tiny.en"):
        self.on_command = on_command
        self.on_status = on_status
        self.model_name = model_name
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._model = None

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def start(self) -> None:
        if self.running:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._listen, name="atlas-voice-listener", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)

    def _listen(self) -> None:
        try:
            import numpy as np
            import sounddevice as sd
            from faster_whisper import WhisperModel
        except ImportError:
            self.on_status("Voice requires optional dependencies: pip install -e '.[voice]'")
            return
        try:
            self._model = WhisperModel(self.model_name, device="cpu", compute_type="int8")
            self.on_status("Listening for Hello Atlas / Hi Friend…")
            while not self._stop.is_set():
                audio = sd.rec(int(3 * 16000), samplerate=16000, channels=1, dtype="float32")
                sd.wait()
                if self._stop.is_set():
                    break
                text = self._transcribe(np.asarray(audio).reshape(-1))
                if text is None:
                    continue
                command = extract_wake_command(text)
                if command is None:
                    continue
                if not command:
                    self.on_status("I’m listening — go ahead!")
                    audio = sd.rec(int(7 * 16000), samplerate=16000, channels=1, dtype="float32")
                    sd.wait()
                    command = self._transcribe(np.asarray(audio).reshape(-1)) or ""
                if command.strip():
                    self.on_command(command.strip())
                    self.on_status("Listening for Hello Atlas / Hi Friend…")
        except Exception as exc:
            self.on_status(f"Microphone unavailable: {exc}")

    def _transcribe(self, audio) -> str | None:
        segments, _info = self._model.transcribe(audio, vad_filter=True, beam_size=1)
        text = " ".join(segment.text.strip() for segment in segments).strip()
        return text or None


def speak(text: str, voice: str = "") -> None:
    """Best-effort local TTS; never sends speech to a cloud provider."""
    try:
        import pyttsx3
        engine = pyttsx3.init()
        if voice:
            voices = engine.getProperty("voices")
            match = next((item.id for item in voices if voice.lower() in item.id.lower() or voice.lower() in item.name.lower()), None)
            if match:
                engine.setProperty("voice", match)
        engine.setProperty("rate", 175)
        engine.say(text[:1200])
        engine.runAndWait()
        engine.stop()
    except Exception:
        return
