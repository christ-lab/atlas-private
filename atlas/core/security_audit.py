from __future__ import annotations

import os
import sqlite3
import sys
import time
from pathlib import Path

from atlas.core.paths import application_dir


class SecurityAudit:
    SECRET_NAMES = ("NVIDIA_API_KEY", "PIXABAY_API_KEY", "GEMINI_API_KEY", "OAUTH_TOKEN", "SYNC_KEY")

    def __init__(self, root: Path | None = None):
        self.root = root or application_dir()

    def scan_text(self, path: Path) -> list[str]:
        if not path.is_file():
            return []
        findings = []
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return []
        for name in self.SECRET_NAMES:
            if name + "=" in text and not text.lower().lstrip().startswith("#"):
                findings.append(f"Secret-like assignment in {path.name}")
        return findings

    def run(self) -> dict:
        findings = []
        for relative in (".env", "config.yaml", "outbound.jsonl", "data/outbound.jsonl"):
            findings += self.scan_text(self.root / relative)
        return {"passed": not findings, "findings": findings, "platform": sys.platform, "python": sys.version.split()[0]}
