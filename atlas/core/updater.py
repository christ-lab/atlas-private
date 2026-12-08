from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from atlas.core.config import AppConfig, load_config
from atlas.core.netlog import OutboundRequestLogger
from atlas.core.paths import application_dir, data_dir


class UpdateError(RuntimeError):
    pass


class Updater:
    PROTECTED = ("config.yaml", "models.yaml", "agents/specs", "data/atlas.db")

    def __init__(self, config: AppConfig | None = None, *, root: Path | None = None, logger: OutboundRequestLogger | None = None, timeout_s: float = 10.0, retries: int = 2):
        self.config = config or load_config()
        self.root = root or application_dir()
        self.data = self.root / "data"
        self.logger = logger or OutboundRequestLogger(self.data / "outbound.jsonl")
        self.timeout_s = max(1.0, timeout_s)
        self.retries = max(0, min(retries, 5))

    def _authorize(self, url: str) -> None:
        if not self.config.get("privacy.outbound_requests_enabled", False):
            raise UpdateError("Outbound requests are disabled in privacy settings.")
        host = (urlsplit(url).hostname or "").lower()
        allowed = {str(item).lower() for item in self.config.get("privacy.allowed_hosts", [])}
        if host not in allowed or host not in {"api.github.com", "github.com"}:
            raise UpdateError("Update host is not explicitly allowlisted.")
        if urlsplit(url).scheme != "https":
            raise UpdateError("Updates require HTTPS.")

    def _request(self, url: str, *, purpose: str, headers: dict | None = None) -> bytes:
        self._authorize(url)
        last_status = None
        for attempt in range(self.retries + 1):
            request = urllib.request.Request(url, headers={"User-Agent": "ATLAS-updater", **(headers or {})})
            try:
                with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
                    last_status = response.status
                    body = response.read(64 * 1024 * 1024 + 1)
                    if len(body) > 64 * 1024 * 1024:
                        raise UpdateError("Update response exceeds the 64 MiB limit.")
                    self.logger.log(url, status=last_status, purpose=purpose)
                    return body
            except urllib.error.HTTPError as exc:
                last_status = exc.code
                self.logger.log(url, status=last_status, purpose=purpose)
                if exc.code < 500 and exc.code != 429:
                    raise UpdateError(f"Update request failed with HTTP {exc.code}.") from None
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                self.logger.log(url, status=None, purpose=purpose)
                if attempt >= self.retries:
                    raise UpdateError(f"Update request failed: {type(exc).__name__}.") from None
            if attempt < self.retries:
                time.sleep(min(0.5 * (2**attempt), 4.0))
        raise UpdateError(f"Update request failed after retries (HTTP {last_status}).")

    def check_release(self) -> dict:
        endpoint = str(self.config.get("updates.release_endpoint", "")).strip()
        if not endpoint:
            raise UpdateError("No release endpoint is configured.")
        try:
            response = json.loads(self._request(endpoint, purpose="release-check", headers={"Accept": "application/vnd.github+json"}))
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise UpdateError("Release manifest is not valid JSON.") from None
        if not isinstance(response, dict):
            raise UpdateError("Release manifest must be a JSON object.")
        return response

    @staticmethod
    def verify_sha256(archive: bytes, expected: str) -> bool:
        expected = expected.strip().lower()
        if len(expected) != 64 or any(char not in "0123456789abcdef" for char in expected):
            raise UpdateError("A valid SHA-256 checksum is required.")
        return hashlib.sha256(archive).hexdigest() == expected

    def download_verified(self, url: str, expected_sha256: str, destination: Path) -> Path:
        archive = self._request(url, purpose="release-download")
        if not self.verify_sha256(archive, expected_sha256):
            raise UpdateError("Release archive checksum verification failed.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(archive)
        return destination

    def create_backup(self, timestamp: str | None = None) -> Path:
        stamp = timestamp or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = self.data / "backups" / stamp
        backup.mkdir(parents=True, exist_ok=False)
        for relative in (*self.PROTECTED, "ATLAS.exe", "_internal"):
            source = self.root / relative
            if not source.exists():
                continue
            destination = backup / relative
            if source.is_dir():
                shutil.copytree(source, destination)
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)
        return backup

    def rollback(self, backup: Path) -> None:
        backup = backup.resolve()
        backup_root = (self.data / "backups").resolve()
        if backup_root not in backup.parents:
            raise UpdateError("Rollback backup must be inside data/backups.")
        if not backup.is_dir():
            raise UpdateError("Rollback backup does not exist.")
        for relative in (*self.PROTECTED, "ATLAS.exe", "_internal"):
            saved = backup / relative
            target = self.root / relative
            if not saved.exists():
                continue
            if target.is_dir():
                shutil.rmtree(target)
            elif target.exists():
                target.unlink()
            target.parent.mkdir(parents=True, exist_ok=True)
            if saved.is_dir():
                shutil.copytree(saved, target)
            else:
                shutil.copy2(saved, target)

    def stage_archive(self, archive_path: Path) -> Path:
        stage = Path(tempfile.mkdtemp(prefix="atlas-update-", dir=self.data))
        with zipfile.ZipFile(archive_path) as bundle:
            for member in bundle.infolist():
                destination = (stage / PurePosixPath(member.filename)).resolve()
                if stage.resolve() not in destination.parents and destination != stage.resolve():
                    shutil.rmtree(stage, ignore_errors=True)
                    raise UpdateError("Unsafe path in update archive.")
            bundle.extractall(stage)
        return stage

    def apply_staged(self, stage: Path, health_check) -> Path:
        backup = self.create_backup()
        try:
            for source in stage.rglob("*"):
                if not source.is_file():
                    continue
                relative = source.relative_to(stage)
                if any(str(relative).replace("\\", "/") == item or str(relative).replace("\\", "/").startswith(item + "/") for item in self.PROTECTED):
                    continue
                target = self.root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
            if not health_check():
                raise UpdateError("Startup health check failed after applying update.")
        except Exception:
            self.rollback(backup)
            raise
        finally:
            shutil.rmtree(stage, ignore_errors=True)
        return backup


def rollback_latest(root: Path | None = None) -> Path:
    updater = Updater(root=root or application_dir())
    backups = sorted((updater.data / "backups").glob("*"), key=lambda path: path.name, reverse=True)
    if not backups:
        raise UpdateError("No update backup is available.")
    updater.rollback(backups[0])
    return backups[0]
