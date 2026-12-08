from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
import yaml

from atlas.core.config import AppConfig
from atlas.core.updater import UpdateError, Updater


def make_updater(root: Path, enabled=True):
    config = AppConfig({"privacy": {"outbound_requests_enabled": enabled, "allowed_hosts": ["api.github.com"]}, "updates": {"release_endpoint": "https://api.github.com/repos/example/app/releases/latest"}}, root / "config.yaml")
    return Updater(config, root=root, retries=0)


def test_checksum_verification():
    payload = b"valid archive"
    assert Updater.verify_sha256(payload, hashlib.sha256(payload).hexdigest())
    assert not Updater.verify_sha256(payload, "0" * 64)
    with pytest.raises(UpdateError):
        Updater.verify_sha256(payload, "not-a-hash")


def test_outbound_privacy_toggle_blocks_request(tmp_path):
    updater = make_updater(tmp_path, enabled=False)
    with pytest.raises(UpdateError, match="disabled"):
        updater.check_release()


def test_release_host_must_be_allowlisted(tmp_path):
    updater = make_updater(tmp_path)
    with pytest.raises(UpdateError, match="allowlisted"):
        updater._request("https://evil.example/release", purpose="test")


def test_backup_and_rollback_restore_protected_files(tmp_path):
    (tmp_path / "agents/specs").mkdir(parents=True)
    (tmp_path / "data").mkdir()
    (tmp_path / "config.yaml").write_text("old: true\n")
    (tmp_path / "models.yaml").write_text("model: old\n")
    (tmp_path / "agents/specs/a.yaml").write_text("id: a\n")
    (tmp_path / "data/atlas.db").write_bytes(b"old-db")
    (tmp_path / "ATLAS.exe").write_bytes(b"old-exe")
    updater = make_updater(tmp_path)
    backup = updater.create_backup("test-backup")
    (tmp_path / "config.yaml").write_text("new: true\n")
    (tmp_path / "agents/specs/a.yaml").write_text("id: changed\n")
    (tmp_path / "data/atlas.db").write_bytes(b"new-db")
    updater.rollback(backup)
    assert (tmp_path / "config.yaml").read_text() == "old: true\n"
    assert (tmp_path / "agents/specs/a.yaml").read_text() == "id: a\n"
    assert (tmp_path / "data/atlas.db").read_bytes() == b"old-db"


def test_failed_health_check_rolls_back_and_protected_specs_not_overwritten(tmp_path):
    (tmp_path / "agents/specs").mkdir(parents=True)
    (tmp_path / "config.yaml").write_text("mode: user\n")
    updater = make_updater(tmp_path)
    stage = tmp_path / "stage"
    (stage / "agents/specs").mkdir(parents=True)
    (stage / "agents/specs/a.yaml").write_text("id: bundled\n")
    (stage / "app.bin").write_bytes(b"new")
    with pytest.raises(UpdateError, match="health check"):
        updater.apply_staged(stage, lambda: False)
    assert (tmp_path / "config.yaml").read_text() == "mode: user\n"
    assert not (tmp_path / "app.bin").exists()
