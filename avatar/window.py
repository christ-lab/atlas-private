import math
import time

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget


class AvatarWindow(QWidget):
    STATES = {"IDLE", "LISTENING", "THINKING", "SPEAKING", "ACTING", "ALERT", "ERROR", "SLEEP"}

    def __init__(self, config: dict):
        super().__init__()
        self.config = config
        self.state = "IDLE"
        self.started = time.monotonic()
        self.drag_origin = None
        size = int(config.get("avatar", {}).get("size_px", 210))
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if config.get("avatar", {}).get("always_on_top", True):
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(size, size)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(33)

    def set_state(self, state: str):
        if state in self.STATES:
            self.state = state
            self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_origin = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self.drag_origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_origin)

    def mouseReleaseEvent(self, event):
        self.drag_origin = None

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(12, 12, -12, -12)
        center = rect.center()
        elapsed = time.monotonic() - self.started

        accent = QColor(self.config["avatar"].get("accent", "#48DDF4"))
        body = QColor(self.config["avatar"].get("body", "#E8F7FA"))
        pulse = 1 + (0.075 if self.state in {"LISTENING", "ALERT", "ERROR"} else 0.035) * math.sin(elapsed * (8 if self.state in {"LISTENING", "ALERT", "ERROR"} else 2.3))

        painter.save()
        painter.translate(center)
        painter.scale(pulse, pulse)
        painter.translate(-center)

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(accent, 4 if self.state != "SLEEP" else 2))
        painter.drawEllipse(rect.adjusted(3, 3, -3, -3))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(body)
        painter.drawEllipse(rect.adjusted(17, 17, -17, -17))

        eye_y = center.y() - 13
        eye_dx = 27
        painter.setBrush(QColor("#163443"))
        painter.drawEllipse(QPoint(int(center.x() - eye_dx), int(eye_y)), 8 if self.state != "SLEEP" else 3, 8 if self.state != "SLEEP" else 3)
        painter.drawEllipse(QPoint(int(center.x() + eye_dx), int(eye_y)), 8 if self.state != "SLEEP" else 3, 8 if self.state != "SLEEP" else 3)

        painter.setBrush(accent)
        if self.state != "SLEEP":
            painter.drawEllipse(QPoint(int(center.x() - eye_dx), int(eye_y)), 3, 3)
            painter.drawEllipse(QPoint(int(center.x() + eye_dx), int(eye_y)), 3, 3)

        painter.setPen(QPen(QColor("#163443"), 3))
        if self.state == "SPEAKING":
            height = 4 + 8 * abs(math.sin(elapsed * 15))
            painter.drawEllipse(QRectF(center.x() - 8, center.y() + 15, 16, height))
        elif self.state == "ERROR":
            painter.drawLine(int(center.x() - 13), int(center.y() + 20), int(center.x() + 13), int(center.y() + 20))
        else:
            painter.drawArc(QRectF(center.x() - 13, center.y() + 16, 26, 8), 200 * 16, 140 * 16)

        painter.restore()
        painter.setPen(QColor("#D9F9FF"))
        painter.drawText(self.rect().adjusted(0, 0, 0, -4), Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter, self.state)
