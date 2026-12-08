from __future__ import annotations

import re
from typing import Any, Callable

from atlas.core.models import Risk, ToolCall
from atlas.workflows.models import Workflow


class WorkflowRunner:
    def __init__(self, workflow_store, tool_registry, safety_gate, kill_switch, connector_tools=None, ask_approval: Callable[[ToolCall], bool] | None = None):
        self.store, self.tools, self.safety = workflow_store, tool_registry, safety_gate
        self.kill_switch, self.connector_tools = kill_switch, connector_tools
        self.ask_approval = ask_approval or (lambda _call: False)

    @staticmethod
    def interpolate(value: Any, outputs: dict[str, Any]) -> Any:
        if isinstance(value, str):
            pattern = re.compile(r"{{\s*steps\.([^.}\s]+)\.output\s*}}")
            return pattern.sub(lambda match: str(outputs.get(match.group(1), "")), value)
        if isinstance(value, list):
            return [WorkflowRunner.interpolate(item, outputs) for item in value]
        if isinstance(value, dict):
            return {key: WorkflowRunner.interpolate(item, outputs) for key, item in value.items()}
        return value

    @staticmethod
    def condition_true(expression: str | None, outputs: dict[str, Any]) -> bool:
        if expression is None:
            return True
        expression = expression.strip().lower()
        if expression in {"true", "yes", "1"}:
            return True
        match = re.fullmatch(r"steps\.([^.\s]+)\.ok\s*(==|!=)\s*(true|false)", expression)
        if not match:
            return False
        value = bool(outputs.get(match.group(1), {}).get("ok", False))
        expected = match.group(3) == "true"
        return value == expected if match.group(2) == "==" else value != expected

    def preview(self, workflow: Workflow) -> list[dict]:
        workflow.validate()
        return [{"step": step.id, "tool": step.tool, "risk": step.risk, "args": step.args, "action": "would execute"} for step in workflow.steps]

    def run(self, workflow: Workflow, *, dry_run: bool = False) -> dict:
        workflow.validate()
        run_id = self.store.start_run(workflow.id)
        log: list[dict] = []
        outputs: dict[str, Any] = {}
        try:
            for step in workflow.steps:
                self.kill_switch.check()
                if not self.condition_true(step.when, outputs):
                    log.append({"step": step.id, "status": "skipped", "reason": "condition false"})
                    continue
                args = self.interpolate(step.args, outputs)
                risk = Risk[step.risk]
                call = ToolCall(step.tool, args, risk, 100 if risk is Risk.LOW else 80, f"workflow {workflow.id}")
                decision = self.safety.evaluate(call)
                if risk is Risk.HIGH:
                    raise PermissionError(f"Step {step.id} is HIGH risk and requires a separate human-only execution path.")
                approved = decision.route.value == "AUTO" or (decision.route.value == "ASK" and self.ask_approval(call))
                log.append({"step": step.id, "tool": step.tool, "route": decision.route.value, "approved": approved})
                if dry_run:
                    continue
                if not approved:
                    raise PermissionError(f"Step {step.id} needs explicit user approval.")
                self.kill_switch.check()
                if step.tool in {"take_note", "open_app", "read_clipboard", "research", "weather"}:
                    result = self.tools.execute(call)
                elif self.connector_tools and "." in step.tool:
                    connector_name, operation = step.tool.split(".", 1)
                    result = self.connector_tools.execute(connector_name, operation, args, risk=risk, confidence=call.confidence, reason=call.reason, approved=True)
                else:
                    raise RuntimeError(f"Unknown workflow tool: {step.tool}")
                self.kill_switch.check()
                outputs[step.id] = {"ok": result.ok, "message": result.message, "data": result.data}
                log[-1]["status"] = "ok" if result.ok else "error"
                if not result.ok:
                    raise RuntimeError(result.message)
            status = "dry_run" if dry_run else "completed"
            self.store.finish_run(run_id, status, log)
            return {"run_id": run_id, "status": status, "outputs": outputs, "log": log}
        except Exception:
            self.store.finish_run(run_id, "cancelled" if self.kill_switch.active else "failed", log)
            raise
