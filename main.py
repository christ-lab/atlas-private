from __future__ import annotations

import sys


if __name__ == "__main__":
    if "--headless" in sys.argv:
        from atlas.__main__ import main
        raise SystemExit(main())
    from atlas.ui.app import run_desktop
    raise SystemExit(run_desktop())
