from __future__ import annotations

from atlas.core.models import Risk, ToolCall, ToolResult


class ConnectorTools:
    """Dispatch connector actions only after typed safety-gate approval."""
    def __init__(self, safety_gate, connectors: dict):
        self.safety_gate, self.connectors = safety_gate, connectors

    def execute(self, connector_name: str, operation: str, args: dict, *, risk: Risk, confidence: int, reason: str) -> ToolResult:
        call = ToolCall(f"{connector_name}.{operation}", dict(args), risk, confidence, reason)
        decision = self.safety_gate.evaluate(call)
        resolved = self.safety_gate.approve(decision)
        if not resolved.approved:
            return ToolResult(False, f"Blocked by safety policy: {call.tool}")
        connector = self.connectors.get(connector_name)
        if connector is None:
            return ToolResult(False, f"Connector is not configured: {connector_name}")
        try:
            handler = getattr(connector, operation)
            result = handler(**args, call=call)
            return ToolResult(True, "Connector operation completed.", {"result": result})
        except Exception as exc:
            return ToolResult(False, f"Connector operation failed: {type(exc).__name__}: {exc}")
