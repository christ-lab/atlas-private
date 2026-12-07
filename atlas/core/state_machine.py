from __future__ import annotations

from .events import EventBus
from .models import AvatarState, Event


class AvatarStateMachine:
    """The only component allowed to change the avatar's logical state."""

    _TRANSITIONS: dict[str, AvatarState] = {
        "app.ready": AvatarState.IDLE,
        "stt.started": AvatarState.LISTENING,
        "brain.started": AvatarState.THINKING,
        "tool.started": AvatarState.ACTING,
        "tts.started": AvatarState.SPEAKING,
        "pipeline.alert": AvatarState.ALERT,
        "pipeline.error": AvatarState.ERROR,
        "app.sleep": AvatarState.SLEEP,
        "pipeline.finished": AvatarState.IDLE,
    }

    def __init__(self, bus: EventBus) -> None:
        self.state = AvatarState.IDLE
        self.transitions: list[tuple[AvatarState, AvatarState, str]] = []
        bus.subscribe("*", self._on_event)

    def _on_event(self, event: Event) -> None:
        next_state = self._TRANSITIONS.get(event.name)
        if next_state is None or next_state == self.state:
            return
        previous = self.state
        self.state = next_state
        self.transitions.append((previous, next_state, event.name))
