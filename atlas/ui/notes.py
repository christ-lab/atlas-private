from __future__ import annotations

import html
import re
from pathlib import Path

from atlas.hands.tools import ToolRegistry


def markdown_to_html(markdown: str) -> str:
    """Render the small Markdown subset used by local notes without network access."""
    lines: list[str] = []
    in_code = False
    for raw in markdown.splitlines():
        line = raw.rstrip()
        if line.strip().startswith("```"):
            if in_code:
                lines.append("</code></pre>")
            else:
                lines.append("<pre><code>")
            in_code = not in_code
            continue
        if in_code:
            lines.append(html.escape(line) + "\n")
            continue
        escaped = html.escape(line)
        if escaped.startswith("### "):
            lines.append(f"<h3>{escaped[4:]}</h3>")
        elif escaped.startswith("## "):
            lines.append(f"<h2>{escaped[3:]}</h2>")
        elif escaped.startswith("# "):
            lines.append(f"<h1>{escaped[2:]}</h1>")
        elif escaped.startswith("- "):
            lines.append(f"<li>{escaped[2:]}</li>")
        elif escaped:
            styled = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
            styled = re.sub(r"`(.+?)`", r"<code>\1</code>", styled)
            lines.append(f"<p>{styled}</p>")
        else:
            lines.append("<br>")
    return "<html><body>" + "\n".join(lines) + "</body></html>"


class NotesController:
    def __init__(self, tools: ToolRegistry) -> None:
        self.tools = tools

    def list_names(self) -> list[str]:
        return [path.name for path in self.tools.list_notes()]

    def content_for_name(self, name: str) -> str:
        path = self.tools.notes_dir / name
        return self.tools.read_note(path)

    def export(self, name: str, destination: Path, file_format: str) -> Path:
        content = self.content_for_name(name)
        destination = destination.resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        if file_format == "markdown":
            destination.write_text(content, encoding="utf-8")
        elif file_format == "html":
            destination.write_text(markdown_to_html(content), encoding="utf-8")
        else:
            raise ValueError("Unsupported note export format")
        return destination
