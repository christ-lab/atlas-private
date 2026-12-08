from __future__ import annotations

from PySide6.QtWidgets import QLabel, QPushButton, QTextEdit, QVBoxLayout, QWidget


def create_workflows_panel(store, runner=None, parent=None):
    widget = QWidget(parent)
    layout = QVBoxLayout(widget)
    layout.addWidget(QLabel("Permissioned Workflows"))
    list_box = QTextEdit()
    list_box.setReadOnly(True)
    refresh = QPushButton("Refresh")

    def refresh_list():
        list_box.setPlainText("\n".join(f"{item['id']}: {item['name']}" for item in store.list_workflows()) or "No workflows configured.")

    refresh.clicked.connect(refresh_list)
    layout.addWidget(list_box)
    layout.addWidget(refresh)
    refresh_list()
    widget.list_box = list_box
    return widget
