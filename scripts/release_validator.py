from __future__ import annotations

import os
import sys
import zipfile
from pathlib import Path


class ReleaseValidator:
    def __init__(self, root: Path):
        self.root = root

    def verify_executable(self, exe: Path) -> bool:
        return exe.is_file() and exe.stat().st_size > 100_000

    def verify_checksum(self, archive: Path, checksum: Path) -> bool:
        if not archive.is_file() or not checksum.is_file():
            return False
        expected = checksum.read_text(encoding="ascii").strip().split()[0].lower()
        import hashlib
        return hashlib.sha256(archive.read_bytes()).hexdigest() == expected

    def validate_zip(self, archive: Path) -> bool:
        if not zipfile.is_zipfile(archive):
            return False
        with zipfile.ZipFile(archive) as bundle:
            target_root = archive.parent.resolve()
            for item in bundle.infolist():
                target = (target_root / item.filename).resolve()
                if target_root not in target.parents:
                    return False
        return True
