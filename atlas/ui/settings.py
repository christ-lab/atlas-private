from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QVBoxLayout, QWidget

from atlas.core.autostart import is_autostart_enabled, set_autostart


def create_settings_widget(parent=None):
    widget = QWidget(parent)
    layout = QVBoxLayout(widget)
    autostart = QCheckBox("Start ATLAS when I sign in")
    autostart.setChecked(is_autostart_enabled())

    def changed(enabled: bool) -> None:
        try:
            set_autostart(enabled)
        except OSError as exc:
            autostart.blockSignals(True)
            autostart.setChecked(not enabled)
            autostart.blockSignals(False)
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(widget, "Startup setting", str(exc))

    autostart.toggled.connect(changed)
    layout.addWidget(autostart)
    widget.autostart_checkbox = autostart
    return widget
