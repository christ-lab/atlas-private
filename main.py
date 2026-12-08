from __future__ import annotations

import os
import sys
from pathlib import Path


def main() -> int:
    if "--rollback" in sys.argv:
        from atlas.core.updater import rollback_latest
        backup = rollback_latest()
        print(f"Restored ATLAS from backup: {backup.name}")
        return 0

    guard = None
    try:
        from atlas.core.single_instance import SingleInstanceLock
        guard = SingleInstanceLock()
        if not guard.acquire():
            return 0
    except Exception:
        # Mutex availability must not prevent a portable/dev launch.
        guard = None

    try:
        if "--headless" in sys.argv:
            from atlas.__main__ import main as cli_main
            return cli_main()
        from atlas.ui.app import run_desktop
        return run_desktop()
    finally:
        if guard:
            guard.release()


if __name__ == "__main__":
    raise SystemExit(main())
