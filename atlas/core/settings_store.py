from __future__ import annotations

from pathlib import Path

from atlas.core.config import load_config


class ConfigWriter:
    """Write only user-editable top-level known sections and never secret fields."""

    def __init__(self, path: Path | None = None):
        self.path = path or load_config().path

    def save_preference(self, section: str, key: str, value) -> None:
        allowed = {"voice", "sync", "privacy", "startup", "updates", "accessibility"}
        if section not in allowed:
            raise ValueError("Unknown settings section.")
        import yaml
        data = yaml.safe_load(self.path.read_text(encoding="utf-8") or "{}") if self.path.exists() else {}
        if not isinstance(data, dict):
            raise ValueError("config.yaml must be a mapping.")
        group = data.setdefault(section, {})
        if not isinstance(group, dict):
            raise ValueError(f"config section {section} must be a mapping.")
        group[key] = value
        self.path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
