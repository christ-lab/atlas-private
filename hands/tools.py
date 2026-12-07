import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

import pyperclip

from core.safety import Risk, ToolCall


def parse_tool_request(text: str, config: dict) -> ToolCall | None:
    text = text.strip()
    note = re.match(r"^(?:take a note|note)\s*:\s*(.+)$", text, re.I | re.S)
    if note:
        return ToolCall("take_note", {"text": note.group(1).strip()}, Risk.LOW, 98, "Explicit local note command.")

    if re.fullmatch(r"(?:read|show|get) clipboard", text, re.I):
        return ToolCall("read_clipboard", {}, Risk.MEDIUM, 97, "Clipboard may contain private information.")

    app = re.fullmatch(r"open\s+([a-zA-Z0-9 _.-]+)", text, re.I)
    if app:
        name = app.group(1).strip().lower()
        if name in config.get("safety", {}).get("apps", {}):
            return ToolCall("open_app", {"app": name}, Risk.LOW, 96, "Application is allowlisted.")
    return None


def execute_tool(call: ToolCall, config: dict, project_dir: Path) -> str:
    if call.tool == "open_app":
        command = config["safety"]["apps"][call.args["app"]]
        subprocess.Popen(command, shell=False, close_fds=True)
        return f"Opened {call.args['app']}."

    data_dir = Path(config["app"].get("data_dir", "./data"))
    if not data_dir.is_absolute():
        data_dir = project_dir / data_dir

    if call.tool == "take_note":
        notes = data_dir / "notes"
        notes.mkdir(parents=True, exist_ok=True)
        path = notes / f"note-{datetime.now():%Y%m%d-%H%M%S}.txt"
        path.write_text(call.args["text"] + "\n", encoding="utf-8")
        journal = data_dir / "undo.jsonl"
        journal.parent.mkdir(parents=True, exist_ok=True)
        with journal.open("a", encoding="utf-8") as file:
            file.write(json.dumps({"operation": "created_note", "path": str(path), "time": datetime.now().isoformat()}) + "\n")
        return f"Saved note: {path}"

    if call.tool == "read_clipboard":
        return pyperclip.paste() or "(Clipboard is empty.)"

    raise ValueError(f"Unsupported tool: {call.tool}")
