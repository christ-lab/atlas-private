from __future__ import annotations

import hashlib
import os
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

from atlas.core.models import Risk, ToolCall


class ConnectorError(RuntimeError):
    pass


class ConnectorBase:
    def __init__(self, name: str, capabilities: set[str], *, logger=None, timeout_s: float = 10, min_interval_s: float = 1):
        self.name, self.capabilities = name, frozenset(capabilities)
        self.logger = logger
        self.timeout_s = max(1, timeout_s)
        self.min_interval_s = max(0, min_interval_s)
        self._last_request = 0.0
        self._failures = 0
        self._opened_at: float | None = None

    def authorize(self, capability: str, call: ToolCall) -> None:
        if capability not in self.capabilities:
            raise PermissionError(f"Connector {self.name} does not have capability {capability!r}.")
        if call.risk is Risk.HIGH:
            raise PermissionError("HIGH-risk connector actions require human-only handling and are not executed by connectors.")

    def rate_limit(self) -> None:
        import time
        delay = self.min_interval_s - (time.monotonic() - self._last_request)
        if delay > 0:
            time.sleep(min(delay, 5))
        self._last_request = time.monotonic()

    def record_request(self, url: str, status: int | None, purpose: str) -> None:
        if self.logger:
            self.logger.log(url, status=status, purpose=f"{self.name}:{purpose}")


class LocalWorkspaceConnector(ConnectorBase):
    def __init__(self, workspace: Path, **kwargs):
        super().__init__("local-workspace", {"fs.read", "git.status", "git.diff"}, **kwargs)
        self.workspace = workspace.resolve()

    def _path(self, relative: str) -> Path:
        target = (self.workspace / relative).resolve()
        if self.workspace not in target.parents and target != self.workspace:
            raise PermissionError("Path escapes the configured workspace.")
        return target

    def read_text(self, relative: str, call: ToolCall) -> str:
        self.authorize("fs.read", call)
        path = self._path(relative)
        if not path.is_file() or path.stat().st_size > 1_000_000:
            raise ConnectorError("File is unavailable or exceeds the 1 MiB read limit.")
        return path.read_text(encoding="utf-8")

    def git(self, operation: str, call: ToolCall) -> str:
        capability = {"status": "git.status", "diff": "git.diff"}.get(operation)
        if not capability:
            raise ValueError("Only git status and diff are supported.")
        self.authorize(capability, call)
        result = subprocess.run(["git", "-C", str(self.workspace), operation, "--", "."] if operation == "diff" else ["git", "-C", str(self.workspace), "status", "--short"], check=False, capture_output=True, text=True, timeout=self.timeout_s, shell=False)
        if result.returncode:
            raise ConnectorError("Git command failed.")
        return result.stdout[:20000]
