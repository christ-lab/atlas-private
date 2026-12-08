from __future__ import annotations

import pytest
from pathlib import Path

from atlas.agents.factory import AgentSpec
from atlas.agents.manager import AgentManager
from atlas.core.orchestrator import Orchestrator


def test_yaml_agent_add_dry_run_and_persist(tmp_path: Path):
    app = Orchestrator(tmp_path)
    manager = AgentManager(tmp_path, app)
    spec = AgentSpec("daily-note", "Daily note", "take note stretch and drink water", interval_minutes=30)
    manager.add(spec)
    assert "No action was performed" in manager.dry_run(spec.id)
    assert manager.list_agents()[0]["id"] == spec.id
    assert (tmp_path / "agents" / "specs" / "daily-note.yaml").exists()
    assert AgentManager(tmp_path, Orchestrator(tmp_path)).list_agents()[0]["name"] == "Daily note"


def test_scheduled_agent_waits_for_explicit_approval_and_kill_switch(tmp_path: Path):
    app = Orchestrator(tmp_path)
    manager = AgentManager(tmp_path, app)
    manager.add(AgentSpec("note-agent", "Note", "take note approved only", interval_minutes=5))
    request = manager.queue_approval("note-agent", manual=True)
    assert len(manager.list_approvals()) == 1
    assert not list((tmp_path / "notes").glob("*.txt"))
    app.kill_switch.trigger("test")
    with pytest.raises(RuntimeError):
        manager.approve(request.id)
    app.kill_switch.reset()
    assert "Saved note" in manager.approve(request.id)
    assert len(list((tmp_path / "notes").glob("*.txt"))) == 1


def test_agent_reject_pause_delete_and_unsafe_task(tmp_path: Path):
    manager = AgentManager(tmp_path, Orchestrator(tmp_path))
    with pytest.raises(ValueError):
        manager.add(AgentSpec("unsafe", "Unsafe", "run shell command", interval_minutes=5))
    manager.add(AgentSpec("review", "Review", "weather Nairobi", interval_minutes=5))
    request = manager.queue_approval("review", manual=True)
    manager.reject(request.id)
    manager.pause("review")
    assert manager.list_agents()[0]["paused"] is True
    manager.resume("review")
    manager.delete("review")
    assert manager.list_agents() == []


def test_agent_spec_limits_are_validated():
    with pytest.raises(ValueError):
        AgentSpec("../bad", "Bad", "take note x").validate()
    with pytest.raises(ValueError):
        AgentSpec("recursive", "Recursive", "take note x", recursion_limit=99).validate()
