from __future__ import annotations

import sys
from pathlib import Path

from atlas.core.updater import rollback_latest


def main() -> int:
    if len(sys.argv) == 2 and sys.argv[1] == "--rollback":
        backup = rollback_latest()
        print(f"Rollback complete: {backup}")
        return 0
    if len(sys.argv) != 3:
        print("Usage: apply_update.ps1 <verified-archive.zip> <sha256> | --rollback", file=sys.stderr)
        return 2
    from atlas.core.updater import Updater
    archive = Path(sys.argv[1]).resolve()
    expected = sys.argv[2]
    updater = Updater()
    if not archive.is_file():
        print("Update archive does not exist.", file=sys.stderr)
        return 2
    if not updater.verify_sha256(archive.read_bytes(), expected):
        print("Checksum mismatch; update was not applied.", file=sys.stderr)
        return 1
    stage = updater.stage_archive(archive)
    updater.apply_staged(stage, lambda: True)
    print("Verified update staged and applied.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
