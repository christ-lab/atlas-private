from __future__ import annotations

from pathlib import Path


def run_desktop() -> int:
    try:
        from PySide6.QtCore import Qt, QTimer
        from PySide6.QtWidgets import (
            QApplication, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
            QListWidget, QLineEdit, QMessageBox, QPushButton, QSplitter,
            QTextBrowser, QTextEdit, QVBoxLayout, QWidget,
        )
    except ImportError as exc:
        raise SystemExit("Desktop UI requires: pip install -e '.[desktop,llm]'") from exc

    from atlas.agents.factory import AgentSpec
    from atlas.agents.manager import AgentManager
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
    agent_manager = AgentManager(Path("data"), orchestrator)
    agent_manager.start()
    app.aboutToQuit.connect(agent_manager.stop)

    window = QWidget()
    window.setWindowTitle("ATLAS — desktop companion")
    window.resize(1150, 720)

    chat_panel = QWidget()
    chat_layout = QVBoxLayout(chat_panel)
    chat_layout.addWidget(QLabel("ATLAS command panel"))
    entry = QLineEdit()
    entry.setPlaceholderText("Try: take note # Shopping, research https://example.com, or help")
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

    agents_panel = QWidget()
    agents_layout = QVBoxLayout(agents_panel)
    agents_layout.addWidget(QLabel("Agent Manager — scheduled work always requires approval"))
    agent_list = QListWidget()
    approval_list = QListWidget()
    agent_form = QFormLayout()
    agent_id = QLineEdit()
    agent_name = QLineEdit()
    agent_task = QLineEdit()
    agent_task.setPlaceholderText("Supported command, e.g. take note daily reminder")
    agent_interval = QLineEdit("60")
    agent_form.addRow("ID", agent_id)
    agent_form.addRow("Name", agent_name)
    agent_form.addRow("Task", agent_task)
    agent_form.addRow("Interval (minutes)", agent_interval)
    add_agent = QPushButton("Create agent")
    dry_run = QPushButton("Dry run")
    toggle_agent = QPushButton("Pause / resume")
    delete_agent = QPushButton("Delete agent")
    queue_now = QPushButton("Queue approval now")
    approve_task = QPushButton("Approve selected task")
    reject_task = QPushButton("Reject selected task")
    kill_switch = QPushButton("GLOBAL KILL SWITCH")
    reset_kill = QPushButton("Reset kill switch")
    for widget in (agent_list, agent_form, add_agent, dry_run, toggle_agent, delete_agent, queue_now, approval_list, approve_task, reject_task, kill_switch, reset_kill):
        agents_layout.addWidget(widget)

    def refresh_agents() -> None:
        selected = agent_list.currentItem().data(Qt.UserRole) if agent_list.currentItem() else None
        agent_list.clear()
        for item in agent_manager.list_agents():
            status = "PAUSED" if item["paused"] else ("DISABLED" if not item["enabled"] else "ACTIVE")
            row = QListWidgetItem(f"{item['name']} [{status}] · {item['runs']}/{item['max_runs']} runs · {item['pending']} pending")
            row.setData(Qt.UserRole, item["id"])
            agent_list.addItem(row)
            if item["id"] == selected:
                agent_list.setCurrentItem(row)
        approval_list.clear()
        for request in agent_manager.list_approvals():
            row = QListWidgetItem(f"{request.agent_id} · {request.created_at} · {request.task}")
            row.setData(Qt.UserRole, request.id)
            approval_list.addItem(row)
        kill_switch.setText("KILL SWITCH ACTIVE" if orchestrator.kill_switch.active else "GLOBAL KILL SWITCH")
        kill_switch.setEnabled(not orchestrator.kill_switch.active)
        reset_kill.setEnabled(orchestrator.kill_switch.active)

    def selected_agent() -> str | None:
        return agent_list.currentItem().data(Qt.UserRole) if agent_list.currentItem() else None

    def selected_approval() -> str | None:
        return approval_list.currentItem().data(Qt.UserRole) if approval_list.currentItem() else None

    def report_error(function) -> None:
        try:
            function()
        except Exception as exc:
            QMessageBox.warning(window, "Agent Manager", str(exc))
        refresh_agents()

    def create_agent() -> None:
        spec = AgentSpec(agent_id.text().strip(), agent_name.text().strip(), agent_task.text().strip(), int(agent_interval.text().strip() or "60"))
        agent_manager.add(spec)
        agent_id.clear()
        agent_name.clear()
        agent_task.clear()

    def preview_agent() -> None:
        key = selected_agent()
        if key:
            QMessageBox.information(window, "Agent dry run", agent_manager.dry_run(key))

    def toggle_pause() -> None:
        key = selected_agent()
        if not key:
            return
        item = next(row for row in agent_manager.list_agents() if row["id"] == key)
        (agent_manager.resume if item["paused"] else agent_manager.pause)(key)

    def remove_agent() -> None:
        key = selected_agent()
        if key and QMessageBox.question(window, "Delete agent", f"Delete agent {key} and its pending approvals?", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            agent_manager.delete(key)

    def approve_selected() -> None:
        key = selected_approval()
        if key and QMessageBox.question(window, "Approve agent task", "Run this task now?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            output.append(agent_manager.approve(key))

    def reject_selected() -> None:
        key = selected_approval()
        if key:
            agent_manager.reject(key)

    def trigger_kill() -> None:
        if QMessageBox.warning(window, "Global kill switch", "Stop ATLAS actions and scheduled agents?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            orchestrator.kill_switch.trigger("desktop global kill switch")
            output.append("GLOBAL KILL SWITCH ACTIVE — all tool execution and agent approvals stopped.")
            refresh_agents()

    def reset_kill_switch() -> None:
        if QMessageBox.question(window, "Reset kill switch", "Re-enable ATLAS tool execution?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            orchestrator.kill_switch.reset()
            refresh_agents()

    add_agent.clicked.connect(lambda: report_error(create_agent))
    dry_run.clicked.connect(lambda: report_error(preview_agent))
    toggle_agent.clicked.connect(lambda: report_error(toggle_pause))
    delete_agent.clicked.connect(lambda: report_error(remove_agent))
    queue_now.clicked.connect(lambda: report_error(lambda: agent_manager.queue_approval(selected_agent(), manual=True) if selected_agent() else None))
    approve_task.clicked.connect(lambda: report_error(approve_selected))
    reject_task.clicked.connect(lambda: report_error(reject_selected))
    kill_switch.clicked.connect(trigger_kill)
    reset_kill.clicked.connect(reset_kill_switch)
    agent_list.currentItemChanged.connect(lambda *_: refresh_agents())
    timer = QTimer(window)
    timer.timeout.connect(refresh_agents)
    timer.start(1500)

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
        if name and QMessageBox.question(window, "Delete note", f"Delete {name}?", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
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
    splitter.addWidget(agents_panel)
    splitter.setSizes([420, 350, 380])
    root = QVBoxLayout(window)
    root.addWidget(splitter)
    refresh_notes()
    refresh_agents()
    window.show()
    return app.exec()
