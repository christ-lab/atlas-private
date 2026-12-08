from __future__ import annotations

import os
from pathlib import Path

from atlas.core.netlog import OutboundRequestLogger, redact


def test_key_patterns_are_redacted():
    assert "SECRET" not in redact("Authorization: Bearer SECRET")
    assert "SECRET" not in redact("api_key=SECRET")
    assert "nvapi-abcdefghijklmnop" not in redact("nvapi-abcdefghijklmnop")


def test_packaging_spec_excludes_sensitive_data():
    spec = Path("build/atlas.spec").read_text(encoding="utf-8")
    assert '".env", "secrets", "data", "config.yaml", "models.yaml"' in spec
    script = Path("scripts/build_exe.ps1").read_text(encoding="utf-8")
    assert "atlas/agents/specs" in script and "atlas/brain/prompts" in script
