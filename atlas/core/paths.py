from __future__ import annotations

import os
import sys
from pathlib import Path


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def application_dir() -> Path:
    """Writable install/source directory used for external editable settings."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def resource_dir() -> Path:
    """Read-only bundled asset root (PyInstaller one-file extraction or source tree)."""
    root = getattr(sys, "_MEIPASS", None)
    return Path(root).resolve() if root else application_dir()


def external_path(name: str) -> Path:
    if Path(name).is_absolute() or ".." in Path(name).parts:
        raise ValueError("External path must be a safe relative path.")
    return application_dir() / name


def data_dir() -> Path:
    override = os.getenv("ATLAS_DATA_DIR", "").strip()
    path = Path(override).expanduser() if override else application_dir() / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path.resolve()


def config_path() -> Path:
    return external_path("config.yaml")


def models_path() -> Path:
    return external_path("models.yaml")


def user_agent_specs_dir() -> Path:
    path = external_path("agents/specs")
    path.mkdir(parents=True, exist_ok=True)
    return path


def find_external_env() -> Path | None:
    """Find .env beside the executable or in its parent; never search bundled assets."""
    base = application_dir()
    for directory in (base, *base.parents):
        candidate = directory / ".env"
        if candidate.is_file():
            return candidate
    return None
