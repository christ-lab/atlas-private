from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from atlas.core.paths import config_path

_DEFAULT = {
    "privacy": {"outbound_requests_enabled": True, "allowed_hosts": []},
    "updates": {"enabled": False, "release_endpoint": ""},
    "startup": {"autostart": False},
}


@dataclass(frozen=True)
class AppConfig:
    values: dict[str, Any]
    path: Path

    def get(self, dotted_key: str, default=None):
        value: Any = self.values
        for key in dotted_key.split("."):
            if not isinstance(value, dict) or key not in value:
                return default
            value = value[key]
        return value


def load_config(path: Path | None = None) -> AppConfig:
    source = path or config_path()
    loaded: dict[str, Any] = {}
    if source.exists():
        with source.open("r", encoding="utf-8") as file:
            data = yaml.safe_load(file) or {}
        if not isinstance(data, dict):
            raise ValueError("config.yaml must contain a YAML mapping.")
        loaded = data
    merged = dict(loaded)
    for section, defaults in _DEFAULT.items():
        current = loaded.get(section, {})
        if not isinstance(current, dict):
            raise ValueError(f"config section '{section}' must be a mapping")
        merged[section] = {**defaults, **current}
    return AppConfig(merged, source)


def external_env() -> Path | None:
    from atlas.core.paths import find_external_env
    return find_external_env()


def load_secrets_into_environment() -> None:
    try:
        from dotenv import load_dotenv
        env_file = external_env()
        if env_file:
            load_dotenv(env_file, override=False)
    except ImportError:
        pass
    from atlas.core.secrets import load_provider_secrets
    load_provider_secrets()
