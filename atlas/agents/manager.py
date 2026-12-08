from __future__ import annotations

import json
import threading
import time
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from atlas.agents.factory import AgentSpec, load_spec, save_spec, validate_task


@dataclass(frozen=True)
class ApprovalRequest:
    id: str
    agent_id: str
    task: str
    created_at: str
    status: str = "pending"
    result: str = ""


class AgentManager:
    """Local agent registry. Scheduler ticks only enqueue approval requests; never execute tasks."""

    def __init__(self, data_dir: Path, orchestrator) -> None:
        self.root = data_dir / "agents"
        self.spec_dir = self.root / "specs"
        self.state_path = self.root / "state.json"
        self.spec_dir.mkdir(parents=True, exist_ok=True)
        self.orchestrator = orchestrator
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._agents: dict[str, AgentSpec] = {}
        self._paused: set[str] = set()
        self._runs: dict[str, int] = {}
        self._approvals: dict[str, ApprovalRequest] = {}
        self._last_run: dict[str, float] = {}
        self._load()

    def _load(self) -> None:
        for path in sorted(self.spec_dir.glob("*.yaml")):
            spec = load_spec(path)
            if path.stem != spec.id:
                raise ValueError(f"Agent filename must match its id: {path.name}")
            self._agents[spec.id] = spec
        if self.state_path.exists():
            state = json.loads(self.state_path.read_text(encoding="utf-8"))
            self._paused = set(state.get("paused", [])) & self._agents.keys()
            self._runs = {key: int(value) for key, value in state.get("runs", {}).items() if key in self._agents}
            self._approvals = {
                item["id"]: ApprovalRequest(**item)
                for item in state.get("approvals", [])
                if item.get("status") == "pending"
            }

    def _save_state(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        temp = self.state_path.with_suffix(".tmp")
        temp.write_text(json.dumps({
            "paused": sorted(self._paused),
            "runs": self._runs,
            "approvals": [asdict(item) for item in self._approvals.values() if item.status == "pending"],
        }, indent=2), encoding="utf-8")
        temp.replace(self.state_path)

    def list_agents(self) -> list[dict]:
        with self._lock:
            return [{
                **asdict(spec),
                "paused": spec.id in self._paused,
                "runs": self._runs.get(spec.id, 0),
                "pending": sum(item.agent_id == spec.id for item in self._approvals.values()),
            } for spec in sorted(self._agents.values(), key=lambda item: item.name.lower())]

    def list_approvals(self) -> list[ApprovalRequest]:
        with self._lock:
            return list(self._approvals.values())

    def add(self, spec: AgentSpec) -> None:
        spec.validate()
        validate_task(spec, self.orchestrator.parser)
        with self._lock:
            if spec.id in self._agents:
                raise ValueError(f"Agent already exists: {spec.id}")
            save_spec(spec, self.spec_dir / f"{spec.id}.yaml")
            self._agents[spec.id] = spec
            self._runs[spec.id] = 0
            self._save_state()

    def import_yaml(self, content: str) -> AgentSpec:
        import yaml
        spec = AgentSpec.from_mapping(yaml.safe_load(content))
        self.add(spec)
        return spec

    def export_yaml(self, agent_id: str) -> str:
        import yaml
        with self._lock:
            spec = self._agents[agent_id]
        return yaml.safe_dump(asdict(spec), sort_keys=False, allow_unicode=True)

    def dry_run(self, agent_id: str) -> str:
        with self._lock:
            spec = self._agents[agent_id]
        validate_task(spec, self.orchestrator.parser)
        intent = self.orchestrator.parser.parse(spec.task)
        risk = "LOW" if intent.name in {"take_note", "open_app"} else "MEDIUM"
        return f"Would queue {intent.name} ({risk}); scheduled tasks always wait for your approval. No action was performed."

    def pause(self, agent_id: str) -> None:
        with self._lock:
            self._require(agent_id)
            self._paused.add(agent_id)
            self._save_state()

    def resume(self, agent_id: str) -> None:
        with self._lock:
            self._require(agent_id)
            self._paused.discard(agent_id)
            self._last_run[agent_id] = time.monotonic()
            self._save_state()

    def delete(self, agent_id: str) -> None:
        with self._lock:
            self._require(agent_id)
            (self.spec_dir / f"{agent_id}.yaml").unlink(missing_ok=True)
            self._agents.pop(agent_id)
            self._paused.discard(agent_id)
            self._runs.pop(agent_id, None)
            self._last_run.pop(agent_id, None)
            self._approvals = {key: item for key, item in self._approvals.items() if item.agent_id != agent_id}
            self._save_state()

    def queue_approval(self, agent_id: str, manual: bool = False) -> ApprovalRequest:
        with self._lock:
            spec = self._require(agent_id)
            validate_task(spec, self.orchestrator.parser)
            if self.orchestrator.kill_switch.active:
                raise RuntimeError("Global kill switch is active; reset it before queuing agent work.")
            if not manual and (not spec.enabled or agent_id in self._paused):
                raise RuntimeError("Agent is disabled or paused.")
            if self._runs.get(agent_id, 0) >= spec.max_runs:
                raise RuntimeError("Agent reached its configured run limit.")
            request = ApprovalRequest(uuid.uuid4().hex[:12], agent_id, spec.task, datetime.now(timezone.utc).isoformat())
            self._approvals[request.id] = request
            self._last_run[agent_id] = time.monotonic()
            self._save_state()
            self.orchestrator.bus.emit("agent.approval_requested", agent_id=agent_id, approval_id=request.id)
            return request

    def approve(self, approval_id: str) -> str:
        with self._lock:
            request = self._approvals.get(approval_id)
            if request is None or request.status != "pending":
                raise ValueError("Approval request is missing or already resolved.")
            spec = self._require(request.agent_id)
            if self.orchestrator.kill_switch.active:
                raise RuntimeError("Global kill switch is active; reset it before approving work.")
            if self._runs.get(spec.id, 0) >= spec.max_runs:
                raise RuntimeError("Agent reached its configured run limit.")
            self._approvals.pop(approval_id)
            self._save_state()
        try:
            result = self.orchestrator.handle(request.task, approve_asked=True)
            message = result.message
        except Exception as exc:
            message = f"Agent task failed: {exc}"
        with self._lock:
            self._runs[spec.id] = self._runs.get(spec.id, 0) + 1
            self._save_state()
        self.orchestrator.bus.emit("agent.task_finished", agent_id=spec.id, approval_id=approval_id)
        return message

    def reject(self, approval_id: str) -> None:
        with self._lock:
            request = self._approvals.pop(approval_id, None)
            if request is None:
                raise ValueError("Approval request not found.")
            self._save_state()
        self.orchestrator.bus.emit("agent.approval_rejected", agent_id=request.agent_id, approval_id=approval_id)

    def start(self) -> None:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop.clear()
            self._last_run = {key: time.monotonic() for key in self._agents}
            self._thread = threading.Thread(target=self._scheduler_loop, name="atlas-agent-scheduler", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread and thread.is_alive():
            thread.join(timeout=2)

    def _scheduler_loop(self) -> None:
        while not self._stop.wait(1):
            if self.orchestrator.kill_switch.active:
                continue
            now = time.monotonic()
            with self._lock:
                due = [spec.id for spec in self._agents.values()
                       if spec.enabled and spec.id not in self._paused
                       and self._runs.get(spec.id, 0) < spec.max_runs
                       and now - self._last_run.get(spec.id, now) >= spec.interval_minutes * 60]
            for agent_id in due:
                try:
                    self.queue_approval(agent_id)
                except (KeyError, RuntimeError, ValueError):
                    continue

    def _require(self, agent_id: str) -> AgentSpec:
        try:
            return self._agents[agent_id]
        except KeyError as exc:
            raise KeyError(f"Unknown agent: {agent_id}") from exc
