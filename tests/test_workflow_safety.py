from __future__ import annotations

from pathlib import Path

from atlas.core.events import EventBus
from atlas.core.killswitch import KillSwitch
from atlas.core.models import Risk
from atlas.core.safety import SafetyGate
from atlas.core.orchestrator import Orchestrator
from atlas.workflows.models import Workflow, WorkflowStep
from atlas.workflows.runner import WorkflowRunner
from atlas.workflows.store import WorkflowStore


def test_medium_workflow_requires_explicit_confirmation(tmp_path: Path):
    app = Orchestrator(tmp_path)
    runner = WorkflowRunner(WorkflowStore(tmp_path), app.tools, SafetyGate(EventBus()), app.kill_switch)
    workflow = Workflow("medium", "Needs confirmation", (WorkflowStep("weather", "weather", {"city": "Nairobi"}, "MEDIUM"),))
    try:
        runner.run(workflow)
        assert False, "medium-risk step must require explicit consent"
    except PermissionError as exc:
        assert "approval" in str(exc).lower()


def test_high_risk_workflow_is_never_run(tmp_path: Path):
    app = Orchestrator(tmp_path)
    runner = WorkflowRunner(WorkflowStore(tmp_path), app.tools, SafetyGate(EventBus()), app.kill_switch)
    workflow = Workflow("high", "Never execute", (WorkflowStep("send", "send_email", {}, "HIGH"),))
    try:
        runner.run(workflow)
        assert False, "high-risk work must not execute"
    except PermissionError:
        pass
