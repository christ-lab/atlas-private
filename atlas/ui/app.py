from __future__ import annotations

import threading
from pathlib import Path


def run_desktop() -> int:
    try:
        from PySide6.QtCore import Qt, QObject, QTimer, Signal
        from PySide6.QtWidgets import (
            QApplication, QFileDialog, QFormLayout, QLabel, QListWidget, QListWidgetItem,
            QLineEdit, QMenu, QMessageBox, QPushButton, QSplitter, QSystemTrayIcon,
            QTextBrowser, QTextEdit, QVBoxLayout, QWidget,
        )
    except ImportError as exc:
        raise SystemExit("Desktop UI requires: pip install -e '.[desktop,llm]'") from exc

    from atlas.agents.factory import AgentSpec
    from atlas.agents.manager import AgentManager
    from atlas.avatar.window import create_avatar_widget
    from atlas.core.orchestrator import Orchestrator
    from atlas.core.state_machine import AvatarStateMachine
    from atlas.ui.notes import NotesController, markdown_to_html
    from atlas.voice.assistant import VoiceAssistant, speak

    class Bridge(QObject):
        command = Signal(str)
        status = Signal(str)
        spoken = Signal(str)

    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    data_dir = Path("data")
    orchestrator = Orchestrator(data_dir)
    state_machine = AvatarStateMachine(orchestrator.bus)
    avatar = create_avatar_widget()
    avatar.move(80, 120)
    avatar.show()
    orchestrator.bus.subscribe("*", lambda _event: avatar.set_state(state_machine.state.value))
    notes = NotesController(orchestrator.tools)
    agent_manager = AgentManager(data_dir, orchestrator)
    agent_manager.start()

    window = QWidget()
    window.setWindowTitle("ATLAS — your friendly AI companion")
    window.resize(1150, 720)
    chat_panel = QWidget()
    chat_layout = QVBoxLayout(chat_panel)
    chat_layout.addWidget(QLabel("ATLAS · your friendly companion"))
    entry = QLineEdit()
    entry.setPlaceholderText("Say Hello Atlas, or type: take note # Shopping")
    run_button = QPushButton("Send")
    voice_button = QPushButton("🎙 Start voice — “Hello Atlas” / “Hi Friend”")
    voice_status = QLabel("Voice is off. Voice recognition runs locally.")
    output = QTextEdit()
    output.setReadOnly(True)
    for widget in (entry, run_button, voice_button, voice_status, output):
        chat_layout.addWidget(widget)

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
    for widget in (notes_list, note_content, refresh_button, export_md_button, export_html_button, delete_button):
        notes_layout.addWidget(widget)

    agents_panel = QWidget()
    agents_layout = QVBoxLayout(agents_panel)
    agents_layout.addWidget(QLabel("Agent Manager · scheduled work waits for approval"))
    agent_list, approval_list = QListWidget(), QListWidget()
    agent_form = QFormLayout()
    agent_id, agent_name, agent_task, agent_interval = QLineEdit(), QLineEdit(), QLineEdit(), QLineEdit("60")
    agent_task.setPlaceholderText("Safe ATLAS command, e.g. take note stretch")
    for label, field in (("ID", agent_id), ("Name", agent_name), ("Task", agent_task), ("Interval (min)", agent_interval)):
        agent_form.addRow(label, field)
    add_agent, dry_run = QPushButton("Create agent"), QPushButton("Dry run")
    toggle_agent, delete_agent = QPushButton("Pause / resume"), QPushButton("Delete agent")
    queue_now, approve_task, reject_task = QPushButton("Queue approval now"), QPushButton("Approve task"), QPushButton("Reject task")
    kill_switch, reset_kill = QPushButton("GLOBAL KILL SWITCH"), QPushButton("Reset kill switch")
    for widget in (agent_list, agent_form, add_agent, dry_run, toggle_agent, delete_agent, queue_now, approval_list, approve_task, reject_task, kill_switch, reset_kill):
        agents_layout.addWidget(widget)

    bridge = Bridge()
    voice = VoiceAssistant(bridge.command.emit, bridge.status.emit)
    voice_active = False
    last_approvals: set[str] = set()

    def submit_text(text: str | None = None):
        command = (text if text is not None else entry.text()).strip()
        if not command:
            return
        if text is None:
            entry.clear()
        output.append(f"<b>You:</b> {command}")
        try:
            result = orchestrator.handle(command)
            output.append(f"<b>ATLAS:</b> {result.message}")
            bridge.spoken.emit(result.message)
        except Exception as exc:
            output.append(f"<b>ATLAS:</b> Sorry, that didn’t work: {exc}")
        refresh_notes()

    def toggle_voice():
        nonlocal voice_active
        if voice_active:
            voice.stop()
            voice_active = False
            voice_button.setText("🎙 Start voice — “Hello Atlas” / “Hi Friend”")
            voice_status.setText("Voice is off.")
        else:
            voice_active = True
            voice_button.setText("⏹ Stop voice")
            voice_status.setText("Starting local voice listener…")
            voice.start()

    def refresh_notes():
        selected = notes_list.currentItem().text() if notes_list.currentItem() else None
        notes_list.clear()
        notes_list.addItems(notes.list_names())
        if selected:
            matches = notes_list.findItems(selected, Qt.MatchFlag.MatchExactly)
            if matches:
                notes_list.setCurrentItem(matches[0])

    def selected_agent():
        item = agent_list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def selected_approval():
        item = approval_list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def refresh_agents():
        nonlocal last_approvals
        selected = selected_agent()
        agent_list.clear()
        for item in agent_manager.list_agents():
            status = "PAUSED" if item["paused"] else ("DISABLED" if not item["enabled"] else "ACTIVE")
            row = QListWidgetItem(f"{item['name']} [{status}] · {item['runs']}/{item['max_runs']} runs · {item['pending']} pending")
            row.setData(Qt.ItemDataRole.UserRole, item["id"])
            agent_list.addItem(row)
            if item["id"] == selected:
                agent_list.setCurrentItem(row)
        approval_list.clear()
        pending = agent_manager.list_approvals()
        current = {item.id for item in pending}
        for item in pending:
            row = QListWidgetItem(f"{item.agent_id} · {item.created_at} · {item.task}")
            row.setData(Qt.ItemDataRole.UserRole, item.id)
            approval_list.addItem(row)
        new_requests = current - last_approvals
        if new_requests and tray.isVisible():
            tray.showMessage("ATLAS needs your approval", f"{len(new_requests)} scheduled task(s) are waiting.", QSystemTrayIcon.MessageIcon.Information, 5000)
        last_approvals = current
        active = orchestrator.kill_switch.active
        kill_switch.setText("KILL SWITCH ACTIVE" if active else "GLOBAL KILL SWITCH")
        kill_switch.setEnabled(not active)
        reset_kill.setEnabled(active)

    def report_error(function):
        try:
            function()
        except Exception as exc:
            QMessageBox.warning(window, "ATLAS", str(exc))
        refresh_agents()

    def create_agent():
        agent_manager.add(AgentSpec(agent_id.text().strip(), agent_name.text().strip(), agent_task.text().strip(), int(agent_interval.text() or "60")))
        agent_id.clear(); agent_name.clear(); agent_task.clear()

    def dry_agent():
        if selected_agent():
            QMessageBox.information(window, "Dry run", agent_manager.dry_run(selected_agent()))

    def toggle_agent_state():
        key = selected_agent()
        if key:
            item = next(x for x in agent_manager.list_agents() if x["id"] == key)
            (agent_manager.resume if item["paused"] else agent_manager.pause)(key)

    def remove_agent():
        key = selected_agent()
        if key and QMessageBox.question(window, "Delete agent", f"Delete {key} and pending tasks?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            agent_manager.delete(key)

    def approve():
        key = selected_approval()
        if key and QMessageBox.question(window, "Run scheduled task", "Approve and run this task?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            output.append(agent_manager.approve(key))

    def reject():
        if selected_approval():
            agent_manager.reject(selected_approval())

    def trigger_kill():
        if QMessageBox.warning(window, "Global kill switch", "Stop all ATLAS actions and agents?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            orchestrator.kill_switch.trigger("desktop global kill switch")
            output.append("GLOBAL KILL SWITCH ACTIVE")
            refresh_agents()

    def reset_kill():
        if QMessageBox.question(window, "Reset kill switch", "Re-enable actions?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            orchestrator.kill_switch.reset()
            refresh_agents()

    def show_note():
        name = notes_list.currentItem().text() if notes_list.currentItem() else None
        note_content.setHtml(markdown_to_html(notes.content_for_name(name)) if name else "")

    def export_note(fmt):
        name = notes_list.currentItem().text() if notes_list.currentItem() else None
        if name:
            suffix = ".md" if fmt == "markdown" else ".html"
            destination, _ = QFileDialog.getSaveFileName(window, "Export note", name.rsplit(".", 1)[0] + suffix)
            if destination:
                notes.export(name, Path(destination), fmt)

    def delete_note():
        name = notes_list.currentItem().text() if notes_list.currentItem() else None
        if name and QMessageBox.question(window, "Delete note", f"Delete {name}?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            orchestrator.tools.delete_note(orchestrator.tools.notes_dir / name)
            refresh_notes()

    run_button.clicked.connect(submit_text)
    entry.returnPressed.connect(submit_text)
    voice_button.clicked.connect(toggle_voice)
    bridge.command.connect(submit_text)
    bridge.status.connect(voice_status.setText)
    bridge.spoken.connect(lambda text: threading.Thread(target=speak, args=(text,), daemon=True).start())
    add_agent.clicked.connect(lambda: report_error(create_agent))
    dry_run.clicked.connect(lambda: report_error(dry_agent))
    toggle_agent.clicked.connect(lambda: report_error(toggle_agent_state))
    delete_agent.clicked.connect(lambda: report_error(remove_agent))
    queue_now.clicked.connect(lambda: report_error(lambda: agent_manager.queue_approval(selected_agent(), manual=True) if selected_agent() else None))
    approve_task.clicked.connect(lambda: report_error(approve))
    reject_task.clicked.connect(lambda: report_error(reject))
    kill_switch.clicked.connect(trigger_kill)
    reset_kill.clicked.connect(reset_kill)
    agent_list.currentItemChanged.connect(lambda *_: refresh_agents())
    notes_list.currentItemChanged.connect(lambda *_: show_note())
    refresh_button.clicked.connect(refresh_notes)
    export_md_button.clicked.connect(lambda: export_note("markdown"))
    export_html_button.clicked.connect(lambda: export_note("html"))
    delete_button.clicked.connect(delete_note)

    tray = QSystemTrayIcon(app.style().standardIcon(app.style().StandardPixmap.SP_ComputerIcon), app)
    tray.setToolTip("ATLAS — Hello Atlas / Hi Friend")
    tray_menu = QMenu()
    show_action = tray_menu.addAction("Open ATLAS")
    voice_action = tray_menu.addAction("Toggle voice listener")
    tray_menu.addSeparator()
    quit_action = tray_menu.addAction("Quit ATLAS")
    show_action.triggered.connect(lambda: (window.showNormal(), window.raise_(), window.activateWindow()))
    voice_action.triggered.connect(toggle_voice)
    quit_action.triggered.connect(app.quit)
    tray.setContextMenu(tray_menu)
    tray.activated.connect(lambda reason: window.showNormal() if reason == QSystemTrayIcon.ActivationReason.DoubleClick else None)
    tray.show()
    window.closeEvent = lambda event: (event.ignore(), window.hide(), tray.showMessage("ATLAS is still here", "Running quietly in the system tray.", QSystemTrayIcon.MessageIcon.Information, 2500))

    timer = QTimer(window)
    timer.timeout.connect(refresh_agents)
    timer.start(1500)
    app.aboutToQuit.connect(voice.stop)
    app.aboutToQuit.connect(agent_manager.stop)
    app.aboutToQuit.connect(avatar.close)
    app.aboutToQuit.connect(tray.hide)

    splitter = QSplitter(Qt.Orientation.Horizontal)
    for panel in (chat_panel, notes_panel, agents_panel):
        splitter.addWidget(panel)
    splitter.setSizes([420, 350, 380])
    layout = QVBoxLayout(window)
    layout.addWidget(splitter)
    refresh_notes()
    refresh_agents()
    window.show()
    return app.exec()
