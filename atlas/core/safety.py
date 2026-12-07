from __future__ import annotations

from dataclasses import dataclass

from .events import EventBus
from .models import Decision, Risk, Route, ToolCall


@dataclass
class SafetyPolicy:
    auto_execute_confidence: int = 85


class SafetyGate:
    def __init__(self, bus: EventBus, policy: SafetyPolicy | None = None) -> None:
        self.bus = bus
        self.policy = policy or SafetyPolicy()
        self.decisions: list[Decision] = []

    def evaluate(self, call: ToolCall) -> Decision:
        if call.risk is Risk.HIGH:
            route = Route.HUMAN_ONLY
        elif call.risk is Risk.MEDIUM or call.confidence < self.policy.auto_execute_confidence:
            route = Route.ASK
        else:
            route = Route.AUTO
        decision = Decision(call.tool, route, call.confidence, call.risk, call.reason)
        self.decisions.append(decision)
        self.bus.emit("safety.decision", decision=decision)
        return decision

    def approve(self, decision: Decision) -> Decision:
        if decision.route is Route.AUTO:
            approved = True
        elif decision.route is Route.ASK:
            approved = True
        else:
            approved = False
        result = Decision(**{**decision.__dict__, "approved": approved, "outcome": "approved" if approved else "blocked"})
        self.decisions[-1] = result
        self.bus.emit("safety.resolved", decision=result)
        return result
