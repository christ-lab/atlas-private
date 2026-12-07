from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal, Slot
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPushButton, QTableWidget, QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget,
)

from avatar.window import AvatarWindow
from brain.client import BrainClient
from core.safety import Route, route_call
from hands.tools import execute_tool, parse_tool_request


class WorkerSignals(QObject):
    finished = Signal(object)
    failed = Signal(str)


class Worker(QRunnable):
    def __init__(self, function, *args):
        super().__init__()
        self.function = function
        self.args = args
        self.signals = WorkerSignals()

    def run(self):
        try:
            self.signals.finished.emit(self.function(*self.args))
        except Exception as error:
            self.signals.failed.emit(str(error))


class MainWindow(QMainWindow):
    def __init__(self, config: dict, models: dict, project_dir):
        super().__init__()
        self.config = config
        self.project_dir = project_dir
        self.brain = BrainClient(models, config, project_dir)
        self.pool = QThreadPool.globalInstance()
        self.history = [{"role": "system", "content": "You are ATLAS, a concise, calm desktop assistant."}]

        self.setWindowTitle("ATLAS")
        self.resize(760, 610)
        self.avatar = AvatarWindow(config)
        self.avatar.move(80, 120)
        self.avatar.show()

        self.status = QLabel("Ready")
        self.chat = QTextEdit()
        self.chat.setReadOnly(True)
        self.input = QLineEdit()
        self.input.setPlaceholderText("Try: open notepad, take note: Buy groceries, or read clipboard")
        self.send = QPushButton("Send")
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Item", "Decision", "Confidence", "Risk", "Reason", "Outcome"])
        self.table.horizontalHeader().setStretchLastSection(True)

        row = QHBoxLayout()
        row.addWidget(self.input)
        row.addWidget(self.send)
        layout = QVBoxLayout()
        layout.addWidget(self.status)
        layout.addWidget(self.chat, 3)
        layout.addLayout(row)
        layout.addWidget(QLabel("Safety decisions"))
        layout.addWidget(self.table, 2)
        central = QWidget()
        central.setLayout(layout)
        self.setCentralWidget(central)

        self.send.clicked.connect(self.submit)
        self.input.returnPressed.connect(self.submit)

    def set_state(self, state: str, status: str):
        self.avatar.set_state(state)
        self.status.setText(status)

    def append(self, speaker: str, text: str):
        self.chat.append(f"<b>{speaker}:</b> {text}")

    @Slot()
    def submit(self):
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self.append("You", text)

        call = parse_tool_request(text, self.config)
        if call:
            self.handle_tool(call)
            return

        self.history.append({"role": "user", "content": text})
        self.set_state("THINKING", "Thinking…")
        worker = Worker(self.brain.chat, self.history[-12:])
        worker.signals.finished.connect(self.chat_finished)
        worker.signals.failed.connect(self.operation_failed)
        self.pool.start(worker)

    def handle_tool(self, call):
        threshold = int(self.config["safety"]["auto_execute_confidence"])
        decision = route_call(call, threshold)
        row = self.table.rowCount()
        self.table.insertRow(row)
        values = [call.tool, decision.route.value, f"{call.confidence}%", call.risk.value, call.reason, "Pending"]
        for column, value in enumerate(values):
            self.table.setItem(row, column, QTableWidgetItem(value))

        if decision.route is Route.ASK_FIRST:
            answer = QMessageBox.question(self, "ATLAS confirmation", f"Allow {call.tool}?\n\n{call.reason}", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                self.table.setItem(row, 5, QTableWidgetItem("Denied"))
                self.append("ATLAS", "Cancelled; no action was performed.")
                return
        if decision.route is Route.HUMAN_ONLY:
            self.table.setItem(row, 5, QTableWidgetItem("Blocked: high risk"))
            self.append("ATLAS", "This high-risk action is unavailable in the MVP.")
            return

        try:
            self.set_state("ACTING", f"Running {call.tool}…")
            result = execute_tool(call, self.config, self.project_dir)
            self.table.setItem(row, 5, QTableWidgetItem("Completed"))
            self.append("ATLAS", result)
            self.set_state("IDLE", "Ready")
        except Exception as error:
            self.table.setItem(row, 5, QTableWidgetItem("Failed"))
            self.operation_failed(str(error))

    @Slot(object)
    def chat_finished(self, result):
        text, provider = result
        self.history.append({"role": "assistant", "content": text})
        self.append(f"ATLAS ({provider})", text)
        self.set_state("IDLE", f"Ready — {provider}")

    @Slot(str)
    def operation_failed(self, message):
        self.append("ATLAS", f"Sorry, that failed: {message}")
        self.set_state("ERROR", message)

    def closeEvent(self, event):
        self.avatar.close()
        event.accept()
