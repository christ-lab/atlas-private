from __future__ import annotations

import argparse
from pathlib import Path

from atlas.core.orchestrator import Orchestrator
from atlas.core.state_machine import AvatarStateMachine


def main() -> int:
    parser = argparse.ArgumentParser(description="ATLAS offline vertical slice")
    parser.add_argument("--headless", action="store_true", help="run without a desktop UI")
    parser.add_argument("command", nargs="?", default="help")
    args = parser.parse_args()

    orchestrator = Orchestrator(Path("data"))
    state = AvatarStateMachine(orchestrator.bus)
    result = orchestrator.handle(args.command)
    print(result.message)
    print(f"avatar={state.state.value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
