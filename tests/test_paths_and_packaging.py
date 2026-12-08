from __future__ import annotations

import os
import sys
from pathlib import Path

from atlas.core import paths
from atlas.core.secrets import get_secret


def test_source_and_frozen_path_resolution(monkeypatch, tmp_path):
    monkeypatch.setattr(paths.sys, "frozen", False, raising=False)
    assert paths.application_dir().name == "atlas-private" or paths.application_dir().exists()
    monkeypatch.setattr(paths.sys, "frozen", True, raising=False)
    monkeypatch.setattr(paths.sys, "executable", str(tmp_path / "ATLAS.exe"))
    monkeypatch.setattr(paths.sys, "_MEIPASS", str(tmp_path / "_MEI"), raising=False)
    assert paths.application_dir() == tmp_path
    assert paths.resource_dir() == tmp_path / "_MEI"
    assert paths.external_path("config.yaml") == tmp_path / "config.yaml"


def test_external_path_rejects_parent_traversal():
    import pytest
    with pytest.raises(ValueError):
        paths.external_path("../.env")


def test_keyring_precedes_env_then_falls_back(monkeypatch):
    class Keyring:
        @staticmethod
        def get_password(service, name):
            assert service == "atlas"
            return "credential-value"
    monkeypatch.setenv("NVIDIA_API_KEY", "environment-value")
    assert get_secret("NVIDIA_API_KEY", keyring_module=Keyring) == "credential-value"
    class Empty:
        @staticmethod
        def get_password(*_args):
            return None
    assert get_secret("NVIDIA_API_KEY", keyring_module=Empty) == "environment-value"
