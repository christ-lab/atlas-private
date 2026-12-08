from __future__ import annotations

import shutil
import sys
from pathlib import Path

from atlas.core.updater import rollback_latest


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--rollback":
        backup = rollback_latest()
        print(f"Rollback complete: {backup}")
        return 0
    if len(sys.argv) != 3:
        print("Usage: apply_update.ps1 <verified-archive.zip> <sha256>", file=sys.stderr)
        return 2
    archive = Path(sys.argv[1]).resolve()
    expected = sys.argv[2]
    from atlas.core.updater import Updater
    updater = Updater()
    if not archive.is_file():
        raise SystemExit("Update archive does not exist.")
    data = archive.read_bytes()
    if not updater.verify_sha256(data, expected):
        raise SystemExit("Checksum mismatch; update was not applied.")
    extracted = updater.stage_archive(archive)
    backup = updater.apply_staged(extracted, lambda: True)
    print(f"Update applied. Rollback snapshot: {backup}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
