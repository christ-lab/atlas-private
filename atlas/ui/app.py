from __future__ import annotations

from pathlib import Path


def run_desktop() -> int:
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import (
            QApplication,
            QFileDialog,
            QLabel,
            QListWidget,
            QLineEdit,
            QMessageBox,
            QPushButton,
            QSplitter,
            QTextBrowser,
            QTextEdit,
            QVBoxLayout,
            QWidget,
        )
    except ImportError as exc:
        raise SystemExit("Desktop UI requires: pip install -e '.[desktop,llm]'") from exc

    from atlas.core.orchestrator import Orchestrator
    from atlas.core.state_machine import AvatarStateMachine
    from atlas.avatar.window import create_avatar_widget
    from atlas.ui.notes import NotesController, markdown_to_html

    app = QApplication([])
    orchestrator = Orchestrator(Path("data"))
    state_machine = AvatarStateMachine(orchestrator.bus)
    avatar = create_avatar_widget()
    avatar.move(80, 120)
    avatar.show()
    orchestrator.bus.subscribe("*", lambda _event: avatar.set_state(state_machine.state.value))
    app.aboutToQuit.connect(avatar.close)
    notes = NotesController(orchestrator.tools)
    window = QWidget()
    window.setWindowTitle("ATLAS — desktop companion")
    window.resize(980, 600)

    chat_panel = QWidget()
    chat_layout = QVBoxLayout(chat_panel)
    chat_layout.addWidget(QLabel("ATLAS command panel"))
    entry = QLineEdit()
    entry.setPlaceholderText("Try: take note # Shopping\n- milk, research https://example.com, or help")
    run_button = QPushButton("Run command")
    weather_input = QLineEdit()
    weather_input.setPlaceholderText("City for weather, e.g. Nairobi")
    weather_button = QPushButton("Get weather")
    output = QTextEdit()
    output.setReadOnly(True)
    chat_layout.addWidget(entry)
    chat_layout.addWidget(run_button)
    chat_layout.addWidget(weather_input)
    chat_layout.addWidget(weather_button)
    chat_layout.addWidget(output)

    notes_panel = QWidget()
    notes_layout = QVBoxLayout(notes_panel)
    notes_layout.addWidget(QLabel("Notes — Markdown preview"))
    notes_list = QListWidget()
    note_content = QTextBrowser()
    note_content.setOpenExternalLinks(False)
    refresh_button = QPushButton("Refresh")
    export_md_button = QPushButton("Export Markdown")
    export_html_button = QPushButton("Export HTML")
    delete_button = QPushButton("Delete selected")
    notes_layout.addWidget(notes_list)
    notes_layout.addWidget(note_content)
    notes_layout.addWidget(refresh_button)
    notes_layout.addWidget(export_md_button)
    notes_layout.addWidget(export_html_button)
    notes_layout.addWidget(delete_button)

    def refresh_notes() -> None:
        selected = notes_list.currentItem().text() if notes_list.currentItem() else None
        notes_list.clear()
        notes_list.addItems(notes.list_names())
        if selected:
            matches = notes_list.findItems(selected, Qt.MatchExactly)
            if matches:
                notes_list.setCurrentItem(matches[0])

    def selected_name() -> str | None:
        item = notes_list.currentItem()
        return item.text() if item else None

    def show_note() -> None:
        name = selected_name()
        note_content.setHtml(markdown_to_html(notes.content_for_name(name)) if name else "")

    def export_note(file_format: str) -> None:
        name = selected_name()
        if not name:
            return
        suffix = ".md" if file_format == "markdown" else ".html"
        destination, _ = QFileDialog.getSaveFileName(window, "Export note", name.rsplit(".", 1)[0] + suffix)
        if destination:
            notes.export(name, Path(destination), file_format)
            output.append(f"Exported {name} to {destination}")

    def delete_note() -> None:
        name = selected_name()
        if not name:
            return
        answer = QMessageBox.question(window, "Delete note", f"Delete {name}?", QMessageBox.Yes | QMessageBox.No)
        if answer == QMessageBox.Yes:
            orchestrator.tools.delete_note(orchestrator.tools.notes_dir / name)
            note_content.clear()
            refresh_notes()

    def submit() -> None:
        command = entry.text().strip()
        if not command:
            return
        try:
            result = orchestrator.handle(command)
            output.append(f"> {command}\n{result.message}\n")
        except RuntimeError as exc:
            output.append(f"> {command}\nATLAS stopped: {exc}\n")
        entry.clear()
        refresh_notes()

    def show_weather() -> None:
        city = weather_input.text().strip()
        if city:
            entry.setText(f"weather {city}")
            submit()
            weather_input.clear()

    run_button.clicked.connect(submit)
    entry.returnPressed.connect(submit)
    weather_button.clicked.connect(show_weather)
    weather_input.returnPressed.connect(show_weather)
    notes_list.currentItemChanged.connect(lambda *_: show_note())
    refresh_button.clicked.connect(refresh_notes)
    export_md_button.clicked.connect(lambda: export_note("markdown"))
    export_html_button.clicked.connect(lambda: export_note("html"))
    delete_button.clicked.connect(delete_note)

    splitter = QSplitter(Qt.Horizontal)
    splitter.addWidget(chat_panel)
    splitter.addWidget(notes_panel)
    splitter.setSizes([580, 400])
    root = QVBoxLayout(window)
    root.addWidget(splitter)
    refresh_notes()
    window.show()
    return app.exec()
