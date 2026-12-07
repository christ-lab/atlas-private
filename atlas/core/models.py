from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class AvatarState(str, Enum):
    IDLE = "IDLE"
    LISTENING = "LISTENING"
    THINKING = "THINKING"
    SPEAKING = "SPEAKING"
    ACTING = "ACTING"
    ALERT = "ALERT"
    ERROR = "ERROR"
    SLEEP = "SLEEP"


class Risk(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class Route(str, Enum):
    AUTO = "AUTO"
    ASK = "ASK"
    HUMAN_ONLY = "HUMAN_ONLY"
    DENY = "DENY"


@dataclass(frozen=True)
class Intent:
    name: str
    args: dict[str, Any] = field(default_factory=dict)
    confidence: int = 0
    reason: str = ""


@dataclass(frozen=True)
class ToolCall:
    tool: str
    args: dict[str, Any]
    risk: Risk
    confidence: int
    reason: str


@dataclass(frozen=True)
class Decision:
    item: str
    route: Route
    confidence: int
    risk: Risk
    reason: str
    approved: bool = False
    outcome: str = "pending"


@dataclass(frozen=True)
class Event:
    name: str
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ToolResult:
    ok: bool
    message: str
    data: dict[str, Any] = field(default_factory=dict)
