from __future__ import annotations

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QVBoxLayout, QWidget, QCheckBox, QLabel

from atlas.core.autostart import is_autostart_enabled, set_autostart


def create_accessibility_widget(parent=None):
    widget = QWidget(parent)
    layout = QVBoxLayout(widget)
    high_contrast = QCheckBox("High contrast")
    reduced_motion = QCheckBox("Reduced motion")
    captions = QCheckBox("Show TTS captions")
    layout.addWidget(QLabel("Accessibility"))
    layout.addWidget(high_contrast)
    layout.addWidget(reduced_motion)
    layout.addWidget(captions)
    widget.high_contrast = high_contrast
    widget.reduced_motion = reduced_motion
    widget.captions = captions
    return widget
