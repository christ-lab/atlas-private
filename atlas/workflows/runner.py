from __future__ import annotations

import re
from typing import Any

from atlas.core.models import Risk, ToolCall
from atlas.workflows.models import Workflow


class WorkflowRunner:
    def __init__(self, workflow_store, tool_registry, safety_gate, kill_switch, connector_tools=None):
        self.store, self.tools, self.safety = workflow_store, tool_registry, safety_gate
        self.kill_switch, self.connector_tools = kill_switch, connector_tools

    @staticmethod
    def interpolate(value: Any, outputs: dict[str, Any]) -> Any:
        if isinstance(value, str):
            pattern = re.compile(r"{{\s*steps\.([^.}\s]+)\.output\s*}}")
            result = pattern.sub(lambda m: str(outputs.get(m.group(1), "")), value)
            return result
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
        if match:
            value = bool(outputs.get(match.group(1), {}).get("ok", False))
            wanted = match.group(3) == "true"
            return value == wanted if match.group(2) == "==" else value != wanted
        return False

    def preview(self, workflow: Workflow) -> list[dict]:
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
                call = ToolCall(step.tool, args, Risk[step.risk], 100 if step.risk == "LOW" else 80, f"workflow {workflow.id}")
                decision = self.safety.evaluate(call)
                resolved = self.safety.approve(decision)
                log.append({"step": step.id, "tool": step.tool, "route": resolved.route.value, "approved": resolved.approved})
                if dry_run:
                    continue
                if not resolved.approved:
                    raise RuntimeError(f"Step {step.id} requires human approval.")
                if step.tool in {"take_note", "open_app", "read_clipboard", "research", "weather"}:
                    result = self.tools.execute(call)
                elif self.connector_tools:
                    result = self.connector_tools.execute(step.tool.split(".", 1)[0], step.tool.split(".", 1)[1], args, risk=Risk[step.risk], confidence=call.confidence, reason=call.reason)
                else:
                    raise RuntimeError(f"Unknown workflow tool: {step.tool}")
                outputs[step.id] = {"ok": result.ok, "message": result.message, "data": result.data}
                log[-1]["status"] = "ok" if result.ok else "error"
                if not result.ok:
                    raise RuntimeError(result.message)
            self.store.finish_run(run_id, "dry_run" if dry_run else "completed", log)
            return {"run_id": run_id, "status": "dry_run" if dry_run else "completed", "outputs": outputs, "log": log}
        except Exception as exc:
            self.store.finish_run(run_id, "cancelled" if self.kill_switch.active else "failed", log)
            raise
