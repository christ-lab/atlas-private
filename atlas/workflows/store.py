from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

import yaml

from atlas.workflows.models import Workflow, WorkflowStep


class WorkflowStore:
    def __init__(self, data_dir: Path):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.db = data_dir / "atlas.db"
        self.spec_dir = data_dir / "workflows"
        self.spec_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS workflow_runs(id INTEGER PRIMARY KEY AUTOINCREMENT, workflow_id TEXT NOT NULL, status TEXT NOT NULL, started_at TEXT NOT NULL, finished_at TEXT, log_json TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS workflow_undo(id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER NOT NULL, step_id TEXT NOT NULL, undo_payload TEXT NOT NULL, created_at TEXT NOT NULL);
            """)

    def _connect(self):
        db = sqlite3.connect(self.db, timeout=5)
        db.execute("PRAGMA busy_timeout=5000")
        db.row_factory = sqlite3.Row
        return db

    def save_yaml(self, workflow: Workflow) -> Path:
        workflow.validate()
        path = self.spec_dir / f"{workflow.id}.yaml"
        data = {"id": workflow.id, "name": workflow.name, "max_steps": workflow.max_steps,
                "steps": [{"id": s.id, "tool": s.tool, "args": s.args, "risk": s.risk, "when": s.when} for s in workflow.steps]}
        path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
        return path

    def load(self, workflow_id: str) -> Workflow:
        path = self.spec_dir / f"{workflow_id}.yaml"
        if not path.is_file():
            raise KeyError("Workflow not found.")
        data = yaml.safe_load(path.read_text(encoding="utf-8") or "{}")
        if not isinstance(data, dict):
            raise ValueError("Workflow YAML must be a mapping.")
        steps = tuple(WorkflowStep(str(s["id"]), str(s["tool"]), dict(s.get("args", {})), str(s.get("risk", "LOW")), s.get("when")) for s in data.get("steps", []))
        workflow = Workflow(str(data["id"]), str(data["name"]), steps, int(data.get("max_steps", 50)))
        workflow.validate()
        return workflow

    def list_workflows(self) -> list[dict]:
        with self._lock:
            result = []
            for path in sorted(self.spec_dir.glob("*.yaml")):
                data = yaml.safe_load(path.read_text(encoding="utf-8") or "{}")
                if isinstance(data, dict):
                    result.append({"id": str(data.get("id", path.stem)), "name": str(data.get("name", path.stem))})
            return result

    def start_run(self, workflow_id: str) -> int:
        stamp = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as db:
            cursor = db.execute("INSERT INTO workflow_runs(workflow_id,status,started_at,log_json) VALUES(?,?,?,?)", (workflow_id, "running", stamp, "[]"))
            return int(cursor.lastrowid)

    def finish_run(self, run_id: int, status: str, log: list[dict]) -> None:
        stamp = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as db:
            db.execute("UPDATE workflow_runs SET status=?,finished_at=?,log_json=? WHERE id=?", (status, stamp, json.dumps(log, ensure_ascii=False), run_id))

    def record_undo(self, run_id: int, step_id: str, payload: dict) -> None:
        stamp = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as db:
            db.execute("INSERT INTO workflow_undo(run_id,step_id,undo_payload,created_at) VALUES(?,?,?,?)", (run_id, step_id, json.dumps(payload), stamp))
