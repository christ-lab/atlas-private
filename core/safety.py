from dataclasses import dataclass
from enum import Enum
from typing import Any


class Risk(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class Route(str, Enum):
    AUTO_EXECUTE = "AUTO-EXECUTE"
    ASK_FIRST = "ASK-FIRST"
    HUMAN_ONLY = "HUMAN-ONLY"


@dataclass(frozen=True)
class ToolCall:
    tool: str
    args: dict[str, Any]
    risk: Risk
    confidence: int
    reason: str


@dataclass(frozen=True)
class RoutingDecision:
    route: Route
    reason: str


def route_call(call: ToolCall, threshold: int = 85) -> RoutingDecision:
    if call.risk is Risk.HIGH:
        return RoutingDecision(Route.HUMAN_ONLY, "High-risk actions are never automatically executed.")
    if call.risk is Risk.MEDIUM:
        return RoutingDecision(Route.ASK_FIRST, "Medium-risk action requires approval.")
    if call.confidence < threshold:
        return RoutingDecision(Route.ASK_FIRST, f"Confidence {call.confidence}% is below the {threshold}% threshold.")
    return RoutingDecision(Route.AUTO_EXECUTE, "Low-risk action meets the confidence threshold.")
