from __future__ import annotations

from pathlib import Path

import pytest

from atlas.core.orchestrator import Orchestrator
from atlas.ui.notes import NotesController, markdown_to_html


def test_markdown_rendering_escapes_html_and_formats_basic_markdown():
    rendered = markdown_to_html("# Title\n\n**bold** and `code`\n\n<script>alert(1)</script>")
    assert "<h1>Title</h1>" in rendered
    assert "<strong>bold</strong>" in rendered
    assert "<code>code</code>" in rendered
    assert "&lt;script&gt;" in rendered
    assert "<script>" not in rendered


def test_export_markdown_and_html(tmp_path: Path):
    app = Orchestrator(tmp_path / "data")
    app.handle("take note # Groceries\n- milk")
    controller = NotesController(app.tools)
    name = controller.list_names()[0]
    markdown_path = tmp_path / "exports" / "note.md"
    html_path = tmp_path / "exports" / "note.html"
    controller.export(name, markdown_path, "markdown")
    controller.export(name, html_path, "html")
    assert markdown_path.read_text(encoding="utf-8").startswith("# Groceries")
    assert "<h1>Groceries</h1>" in html_path.read_text(encoding="utf-8")


def test_storage_rejects_outside_paths_and_missing_notes(tmp_path: Path):
    app = Orchestrator(tmp_path / "data")
    outside = tmp_path / "outside.txt"
    outside.write_text("do not touch", encoding="utf-8")
    with pytest.raises(ValueError):
        app.tools.read_note(outside)
    with pytest.raises(ValueError):
        app.tools.delete_note(outside)
    with pytest.raises(FileNotFoundError):
        app.tools.delete_note(app.tools.notes_dir / "missing.txt")


def test_optional_qt_notes_components_interact():
    qt = pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication, QListWidget, QTextBrowser

    application = QApplication.instance() or QApplication([])
    notes = QListWidget()
    preview = QTextBrowser()
    notes.addItems(["note-a.txt", "note-b.txt"])
    notes.setCurrentRow(0)
    preview.setHtml(markdown_to_html("# Selected"))
    assert notes.currentItem().text() == "note-a.txt"
    assert "Selected" in preview.toHtml()
    notes.takeItem(0)
    assert notes.count() == 1
    application.processEvents()
