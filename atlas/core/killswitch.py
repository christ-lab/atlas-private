from __future__ import annotations

from threading import Lock

from .events import EventBus


class KillSwitch:
    def __init__(self, bus: EventBus) -> None:
        self._active = False
        self._lock = Lock()
        self._bus = bus

    @property
    def active(self) -> bool:
        with self._lock:
            return self._active

    def trigger(self, reason: str = "manual") -> None:
        with self._lock:
            self._active = True
        self._bus.emit("safety.kill_switch", reason=reason)

    def reset(self) -> None:
        with self._lock:
            self._active = False
        self._bus.emit("safety.kill_switch_reset")

    def check(self) -> None:
        if self.active:
            raise RuntimeError("ATLAS kill switch is active")
