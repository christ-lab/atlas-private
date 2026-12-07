from __future__ import annotations

import os
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from atlas.core.killswitch import KillSwitch
from atlas.core.models import Risk, ToolCall, ToolResult
from atlas.hands.research import ResearchFetcher
from atlas.hands.weather import WeatherClient


class ToolRegistry:
    def __init__(self, kill_switch: KillSwitch, data_dir: Path) -> None:
        self.kill_switch = kill_switch
        self.data_dir = data_dir
        self.notes_dir = data_dir / "notes"
        self.notes_dir.mkdir(parents=True, exist_ok=True)
        self.clipboard_reader: Callable[[], str] = lambda: "Clipboard adapter not configured."
        self.researcher = ResearchFetcher()
        self.weather = WeatherClient()
        self._tools = {
            "open_app": self._open_app,
            "take_note": self._take_note,
            "read_clipboard": self._read_clipboard,
            "research": self._research,
            "weather": self._weather,
        }

    def execute(self, call: ToolCall) -> ToolResult:
        self.kill_switch.check()
        handler = self._tools.get(call.tool)
        if handler is None:
            return ToolResult(False, f"Unknown tool: {call.tool}")
        try:
            return handler(call.args)
        except Exception as exc:  # boundary: tools must never crash the orchestrator
            return ToolResult(False, f"Tool failed: {exc}")

    def _open_app(self, args: dict) -> ToolResult:
        app = str(args.get("app", "")).lower()
        allowed = {"notepad", "calculator", "browser"}
        if app not in allowed:
            return ToolResult(False, f"App is not allowlisted: {app}")
        if platform.system() != "Windows":
            return ToolResult(True, f"Would open {app} (Windows-only execution skipped in this environment).", {"dry_run": True})
        commands = {"notepad": ["notepad.exe"], "calculator": ["calc.exe"], "browser": ["cmd", "/c", "start", "https://www.google.com"]}
        subprocess.Popen(commands[app], shell=False)
        return ToolResult(True, f"Opened {app}.")

    def _take_note(self, args: dict) -> ToolResult:
        text = str(args.get("text", "")).strip()
        if not text:
            return ToolResult(False, "Note text cannot be empty.")
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        path = self.notes_dir / f"note-{stamp}.txt"
        path.write_text(text + "\n", encoding="utf-8")
        return ToolResult(True, f"Saved note to {path.name}.", {"path": str(path)})

    def _read_clipboard(self, args: dict) -> ToolResult:
        return ToolResult(True, self.clipboard_reader())

    def _research(self, args: dict) -> ToolResult:
        return self.researcher.fetch(str(args.get("url", "")).strip())

    def _weather(self, args: dict) -> ToolResult:
        result = self.weather.forecast(str(args.get("city", "")).strip())
        return ToolResult(True, WeatherClient.summarize(result), result)

    def list_notes(self) -> list[Path]:
        return sorted(self.notes_dir.glob("*.txt"), reverse=True)

    def read_note(self, path: Path) -> str:
        if path.parent.resolve() != self.notes_dir.resolve():
            raise ValueError("Note is outside the ATLAS notes directory")
        return path.read_text(encoding="utf-8")

    def delete_note(self, path: Path) -> None:
        if path.parent.resolve() != self.notes_dir.resolve():
            raise ValueError("Note is outside the ATLAS notes directory")
        path.unlink()
