from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class WorkflowStep:
    id: str
    tool: str
    args: dict[str, Any] = field(default_factory=dict)
    risk: str = "LOW"
    when: str | None = None


@dataclass(frozen=True)
class Workflow:
    id: str
    name: str
    steps: tuple[WorkflowStep, ...]
    max_steps: int = 50

    def validate(self) -> None:
        if not self.id or len(self.id) > 80:
            raise ValueError("Workflow id is required and must be <=80 characters.")
        if not self.name or len(self.name) > 120:
            raise ValueError("Workflow name is required and must be <=120 characters.")
        if not 1 <= len(self.steps) <= self.max_steps:
            raise ValueError("Workflow step count exceeds the configured limit.")
        ids = [step.id for step in self.steps]
        if len(set(ids)) != len(ids):
            raise ValueError("Workflow step ids must be unique.")
        if len(ids) > 25:
            raise ValueError("A workflow cannot contain more than 25 steps.")
        for step in self.steps:
            if step.risk not in {"LOW", "MEDIUM", "HIGH"}:
                raise ValueError(f"Invalid risk for workflow step {step.id}.")
