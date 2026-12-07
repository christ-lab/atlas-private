from pathlib import Path

import pytest

from atlas.brain.parser import CommandParser
from atlas.hands.research import ResearchFetcher
from atlas.core.models import Risk, Route, ToolCall
from atlas.core.orchestrator import Orchestrator
from atlas.core.safety import SafetyGate
from atlas.core.events import EventBus
from atlas.core.killswitch import KillSwitch
from atlas.core.state_machine import AvatarStateMachine


def test_parser_is_deterministic():
    intent = CommandParser().parse("take note buy milk")
    assert intent.name == "take_note"
    assert intent.args["text"] == "buy milk"
    assert intent.confidence >= 85


def test_safety_routes_low_confidence_to_ask():
    gate = SafetyGate(EventBus())
    decision = gate.evaluate(ToolCall("open_app", {"app": "x"}, Risk.LOW, 70, "uncertain"))
    assert decision.route is Route.ASK


def test_safety_never_auto_approves_high_risk():
    gate = SafetyGate(EventBus())
    decision = gate.evaluate(ToolCall("send_email", {}, Risk.HIGH, 100, "external side effect"))
    assert decision.route is Route.HUMAN_ONLY
    assert gate.approve(decision).approved is False


def test_state_machine_follows_events():
    bus = EventBus()
    machine = AvatarStateMachine(bus)
    bus.emit("stt.started")
    bus.emit("brain.started")
    bus.emit("pipeline.finished")
    assert machine.state.value == "IDLE"
    assert [item[2] for item in machine.transitions] == ["stt.started", "brain.started", "pipeline.finished"]


def test_take_note_round_trip(tmp_path: Path):
    result = Orchestrator(tmp_path).handle("take note buy milk")
    assert result.tool_result and result.tool_result.ok
    assert list((tmp_path / "notes").glob("*.txt"))[0].read_text(encoding="utf-8").strip() == "buy milk"


def test_kill_switch_stops_pipeline(tmp_path: Path):
    app = Orchestrator(tmp_path)
    app.kill_switch.trigger("test")
    with pytest.raises(RuntimeError):
        app.handle("help")


def test_research_parser_requires_explicit_url():
    intent = CommandParser().parse("research https://example.com")
    assert intent.name == "research"
    assert intent.confidence >= 85


def test_research_blocks_local_urls():
    result = ResearchFetcher().fetch("http://127.0.0.1:8000")
    assert result.ok is False


def test_notes_can_be_listed_read_and_deleted(tmp_path: Path):
    app = Orchestrator(tmp_path)
    app.handle("take note hello")
    notes = app.tools.list_notes()
    assert len(notes) == 1
    assert app.tools.read_note(notes[0]).strip() == "hello"
    app.tools.delete_note(notes[0])
    assert app.tools.list_notes() == []
