from __future__ import annotations

from pathlib import Path

from atlas.core.netlog import redact
from atlas.core.security_audit import SecurityAudit
from atlas.core.safety import SafetyGate
from atlas.core.events import EventBus
from atlas.core.models import Risk, ToolCall
from atlas.sync.crypto import SyncCrypto
from atlas.sync.conflicts import ConflictResolver
from atlas.sync.state_store import SyncStateStore
from atlas.workflows.models import Workflow, WorkflowStep
from atlas.workflows.runner import WorkflowRunner
from atlas.memory.preferences import CompanionPreferences


def test_phase7_crypto_envelope_round_trip():
    crypto = SyncCrypto(b"s" * 32, b"salt" * 4)
    envelope = crypto.encrypt(b"private continuation", b"entity|checkpoint")
    assert crypto.decrypt(envelope) == b"private continuation"


def test_phase7_opt_in_and_conflicts(tmp_path: Path):
    store = SyncStateStore(tmp_path / "atlas.db")
    resolver = ConflictResolver(store, "keep_both_branch")
    remote = {"entity_id": "note-1", "entity_type": "note", "payload": {"text": "remote"}, "device_id": "b", "seq": 2, "updated_at": "2026-01-02T00:00:00Z", "base_version": 0, "content_hash": "remotehash"}
    assert resolver.apply_remote(remote) == "pulled"


def test_phase8_workflow_dry_run_and_kill(tmp_path: Path):
    from atlas.core.killswitch import KillSwitch
    from atlas.agents.manager import AgentManager
    from atlas.core.orchestrator import Orchestrator
    app = Orchestrator(tmp_path)
    gate = app.safety
    store = __import__("atlas.workflows.store", fromlist=["WorkflowStore"]).WorkflowStore(tmp_path)
    workflow = Workflow("briefing", "Daily briefing", (WorkflowStep("note", "take_note", {"text": "hello"}),))
    runner = WorkflowRunner(store, app.tools, gate, app.kill_switch)
    preview = runner.preview(workflow)
    assert preview[0]["tool"] == "take_note"
    app.kill_switch.trigger("test")
    try:
        runner.run(workflow)
        assert False
    except RuntimeError:
        pass


def test_phase9_preferences_and_secret_redaction(tmp_path: Path):
    preferences = CompanionPreferences(tmp_path)
    preferences.set("language", "sw")
    preferences.set("verbosity", "concise")
    assert "language=sw" in preferences.prompt_context()
    assert "[REDACTED]" in redact("Authorization: Bearer NVIDIA_API_KEY_VALUE")


def test_phase10_high_risk_and_security_audit(tmp_path: Path):
    gate = SafetyGate(EventBus())
    call = ToolCall("send_email", {}, Risk.HIGH, 100, "external side effect")
    decision = gate.evaluate(call)
    assert gate.approve(decision).approved is False
    audit = SecurityAudit(tmp_path)
    assert audit.run()["passed"] is True
