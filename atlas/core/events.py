from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from typing import Any

from .models import Event


Subscriber = Callable[[Event], None]


class EventBus:
    """Simple in-process event bus; replaceable by an async bridge later."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[Subscriber]] = defaultdict(list)
        self.history: list[Event] = []

    def subscribe(self, event_name: str, callback: Subscriber) -> None:
        self._subscribers[event_name].append(callback)

    def publish(self, event: Event) -> None:
        self.history.append(event)
        for callback in tuple(self._subscribers.get(event.name, [])):
            callback(event)
        for callback in tuple(self._subscribers.get("*", [])):
            callback(event)

    def emit(self, name: str, **payload: Any) -> None:
        self.publish(Event(name=name, payload=payload))
