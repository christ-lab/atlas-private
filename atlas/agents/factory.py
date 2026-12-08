from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml


_AGENT_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")
_ALLOWED_TASKS = {"take_note", "open_app", "read_clipboard", "research", "weather"}


@dataclass(frozen=True)
class AgentSpec:
    id: str
    name: str
    task: str
    interval_minutes: int = 60
    enabled: bool = True
    max_runs: int = 100
    recursion_limit: int = 1

    @classmethod
    def from_mapping(cls, value: dict[str, Any]) -> "AgentSpec":
        if not isinstance(value, dict):
            raise ValueError("Agent YAML must contain a mapping.")
        spec = cls(
            id=str(value.get("id", "")).strip().lower(),
            name=str(value.get("name", "")).strip(),
            task=str(value.get("task", "")).strip(),
            interval_minutes=int(value.get("interval_minutes", 60)),
            enabled=bool(value.get("enabled", True)),
            max_runs=int(value.get("max_runs", 100)),
            recursion_limit=int(value.get("recursion_limit", 1)),
        )
        spec.validate()
        return spec

    def validate(self) -> None:
        if not _AGENT_ID.fullmatch(self.id):
            raise ValueError("Agent id must be a short lowercase slug (letters, digits, _ or -).")
        if not self.name or len(self.name) > 80:
            raise ValueError("Agent name must be 1–80 characters.")
        if not self.task or len(self.task) > 2000:
            raise ValueError("Agent task must be 1–2000 characters.")
        if not 1 <= self.interval_minutes <= 10080:
            raise ValueError("interval_minutes must be between 1 and 10080.")
        if not 1 <= self.max_runs <= 10000:
            raise ValueError("max_runs must be between 1 and 10000.")
        if not 0 <= self.recursion_limit <= 3:
            raise ValueError("recursion_limit must be between 0 and 3.")


def load_spec(path: Path) -> AgentSpec:
    with path.open("r", encoding="utf-8") as file:
        return AgentSpec.from_mapping(yaml.safe_load(file))


def save_spec(spec: AgentSpec, path: Path) -> None:
    spec.validate()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(asdict(spec), sort_keys=False, allow_unicode=True), encoding="utf-8")


def validate_task(spec: AgentSpec, parser) -> None:
    """Only known ATLAS tools can be scheduled; free-form shell/code is never accepted."""
    intent = parser.parse(spec.task)
    if intent.name not in _ALLOWED_TASKS:
        raise ValueError("Agent task must be a supported ATLAS tool command, not free-form code or chat.")
    if intent.name == "open_app" and str(intent.args.get("app", "")).lower() not in {"notepad", "calculator", "browser"}:
        raise ValueError("Agent can only open an allowlisted application.")
    if intent.name == "research":
        url = str(intent.args.get("url", ""))
        if not url.startswith("https://"):
            raise ValueError("Scheduled research must use an explicit HTTPS URL.")
