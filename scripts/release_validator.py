from __future__ import annotations

import hashlib
import shutil
import sys
import zipfile
from pathlib import Path


class ReleaseValidator:
    def __init__(self, root: Path):
        self.root = root.resolve()

    def verify_executable(self, exe: Path) -> bool:
        return exe.is_file() and exe.stat().st_size > 100_000

    def verify_checksum(self, archive: Path, checksum: Path) -> bool:
        if not archive.is_file() or not checksum.is_file():
            return False
        tokens = checksum.read_text(encoding="ascii").strip().split()
        if not tokens:
            return False
        return hashlib.sha256(archive.read_bytes()).hexdigest() == tokens[0].lower()

    def validate_zip(self, archive: Path) -> bool:
        if not zipfile.is_zipfile(archive):
            return False
        root = archive.parent.resolve()
        with zipfile.ZipFile(archive) as bundle:
            for item in bundle.infolist():
                name = item.filename.replace("\\", "/")
                if name.startswith("/") or any(part == ".." for part in name.split("/")):
                    return False
                target = (root / name).resolve()
                if root not in target.parents and target != root:
                    return False
        return True


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scripts/release_validator.py <distribution-directory>", file=sys.stderr)
        return 2
    dist = Path(sys.argv[1]).resolve()
    exe = dist / "ATLAS.exe"
    if not exe.is_file():
        # PyInstaller one-file mode may produce dist/ATLAS.exe directly.
        exe = dist if dist.is_file() else exe
    validator = ReleaseValidator(dist.parent)
    if not validator.verify_executable(exe):
        print("ATLAS executable is missing or unexpectedly small.", file=sys.stderr)
        return 1
    for forbidden in (".env", "secrets"):
        if (dist / forbidden).exists():
            print(f"Forbidden bundled secret path: {forbidden}", file=sys.stderr)
            return 1
    print(f"Release package passed structural checks: {exe}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
