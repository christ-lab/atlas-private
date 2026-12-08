from __future__ import annotations

from atlas.core.events import EventBus
from atlas.core.killswitch import KillSwitch
from atlas.core.models import Risk, Route, ToolCall
from atlas.core.safety import SafetyGate
from atlas.core.netlog import OutboundRequestLogger


def test_high_risk_is_never_auto_approved():
    gate = SafetyGate(EventBus())
    decision = gate.evaluate(ToolCall("external_action", {}, Risk.HIGH, 100, "risk"))
    assert decision.route is Route.HUMAN_ONLY
    assert not gate.approve(decision).approved


def test_kill_switch_halts_tools():
    switch = KillSwitch(EventBus())
    switch.trigger("test")
    try:
        switch.check()
        assert False, "kill switch should stop execution"
    except RuntimeError as exc:
        assert "kill switch" in str(exc).lower()


def test_outbound_logs_redact_secrets_and_omit_query(tmp_path):
    path = tmp_path / "outbound.jsonl"
    logger = OutboundRequestLogger(path)
    logger.log("https://api.example.test/v1?api_key=SECRET_VALUE", status=200, purpose="Authorization: Bearer abcdefghijklmnop")
    contents = path.read_text()
    assert "SECRET_VALUE" not in contents
    assert "abcdefghijklmnop" not in contents
    assert "api_key" not in contents
    assert "api.example.test" in contents
