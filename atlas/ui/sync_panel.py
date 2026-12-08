from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QLabel, QVBoxLayout, QWidget, QPushButton

from atlas.core.config import load_config
from atlas.core.settings_store import ConfigWriter


def create_sync_panel(parent=None):
    widget = QWidget(parent)
    layout = QVBoxLayout(widget)
    config = load_config()
    master = QCheckBox("Enable encrypted cross-device sync")
    master.setChecked(bool(config.get("sync.enabled", False)))
    privacy = QLabel("Outbound sync is blocked unless privacy.outbound_requests_enabled is enabled and the relay host is allowlisted.")
    sync_now = QPushButton("Sync Now")
    pause = QPushButton("Pause Sync")

    def toggle(enabled: bool):
        ConfigWriter().save_preference("sync", "enabled", enabled)

    master.toggled.connect(toggle)
    layout.addWidget(master)
    layout.addWidget(privacy)
    layout.addWidget(sync_now)
    layout.addWidget(pause)
    widget.master_toggle = master
    return widget
