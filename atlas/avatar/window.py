from __future__ import annotations

import math
import time


def create_avatar_widget(size: int = 210):
    """Friendly animated avatar, with expressive eyes, antenna and state gestures."""
    try:
        from PySide6.QtCore import QPoint, QRectF, Qt, QTimer
        from PySide6.QtGui import QColor, QPainter, QPen
        from PySide6.QtWidgets import QWidget
    except ImportError as exc:
        raise RuntimeError("Avatar UI requires PySide6") from exc

    class AvatarWindow(QWidget):
        STATES = {"IDLE", "LISTENING", "THINKING", "SPEAKING", "ACTING", "ALERT", "ERROR", "SLEEP"}
        COLORS = {
            "IDLE": "#48DDF4", "LISTENING": "#35E4C1", "THINKING": "#8B9BFF",
            "SPEAKING": "#48DDF4", "ACTING": "#60E895", "ALERT": "#FFB52E",
            "ERROR": "#FF6474", "SLEEP": "#71849A",
        }

        def __init__(self):
            super().__init__()
            self.state = "IDLE"
            self.started = time.monotonic()
            self.drag_origin = None
            self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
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

        def mouseReleaseEvent(self, _event):
            self.drag_origin = None

        def paintEvent(self, _event):
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            r = QRectF(self.rect()).adjusted(13, 16, -13, -17)
            c = r.center()
            t = time.monotonic() - self.started
            accent = QColor(self.COLORS[self.state])
            body = QColor("#DCEAF3")
            dark = QColor("#13263C")
            pulse = 1 + (0.025 if self.state == "IDLE" else 0.055) * math.sin(t * (2 if self.state == "IDLE" else 5))
            painter.save()
            painter.translate(c)
            painter.scale(pulse, pulse)
            painter.translate(-c)

            # Ground shadow and antenna bob.
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(40, 190, 220, 45))
            painter.drawEllipse(QRectF(c.x() - 38, r.bottom() + 5, 76, 11))
            antenna_y = r.top() - 8 + int(2 * math.sin(t * 4))
            painter.setPen(QPen(QColor("#A9C6D9"), 4, Qt.PenStyle.RoundCap))
            painter.drawLine(int(c.x()), int(r.top() + 5), int(c.x()), antenna_y)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 65))
            painter.drawEllipse(QPoint(int(c.x()), antenna_y), 13, 13)
            painter.setBrush(accent)
            painter.drawEllipse(QPoint(int(c.x()), antenna_y), 6, 6)

            if self.state in {"LISTENING", "ALERT"}:
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 95), 2))
                radius = 4 + int((t * 18) % 25)
                painter.drawEllipse(c, radius + 49, radius + 49)

            painter.setPen(QPen(QColor("#A8C2D3"), 2))
            painter.setBrush(body)
            painter.drawRoundedRect(r.adjusted(0, 0, 0, -2), 42, 42)
            # Ear pads and little body/feet.
            painter.setPen(QPen(QColor("#819FB4"), 2))
            painter.setBrush(accent)
            painter.drawRoundedRect(QRectF(r.left() - 8, c.y() - 14, 12, 29), 6, 6)
            painter.drawRoundedRect(QRectF(r.right() - 4, c.y() - 14, 12, 29), 6, 6)
            painter.setBrush(body)
            painter.drawRoundedRect(QRectF(c.x() - 25, r.bottom() - 15, 50, 25), 12, 12)
            painter.drawEllipse(QPoint(int(c.x() - 22), int(r.bottom() - 3)), 8, 11)
            painter.drawEllipse(QPoint(int(c.x() + 22), int(r.bottom() - 3)), 8, 11)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(accent)
            painter.drawEllipse(QPoint(int(c.x()), int(r.bottom() - 4)), 4, 4)

            face = QRectF(r.left() + 14, r.top() + 19, r.width() - 28, r.height() * .52)
            painter.setPen(QPen(QColor("#71879B"), 2))
            painter.setBrush(dark)
            painter.drawRoundedRect(face, 28, 28)
            eye_y = face.center().y()
            eye_dx = 23
            blink = self.state != "SLEEP" and int(t * 2.2) % 19 == 0
            eye_h = 3 if self.state == "SLEEP" or blink else (15 if self.state == "THINKING" else 12)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(accent)
            for x in (c.x() - eye_dx, c.x() + eye_dx):
                painter.drawEllipse(QRectF(x - 7, eye_y - eye_h / 2, 14, eye_h))
                if eye_h > 5:
                    painter.setBrush(QColor("#FFFFFF"))
                    painter.drawEllipse(QPoint(int(x - 2), int(eye_y - 3)), 2, 2)
                    painter.setBrush(accent)

            painter.setPen(QPen(accent, 2, Qt.PenStyle.RoundCap))
            if self.state == "SPEAKING":
                mouth_h = 4 + 8 * abs(math.sin(t * 13))
                painter.setBrush(accent)
                painter.drawEllipse(QRectF(c.x() - 7, face.bottom() - 5, 14, mouth_h))
            elif self.state == "ERROR":
                painter.drawLine(int(c.x() - 10), int(face.bottom() + 7), int(c.x() - 2), int(face.bottom() + 15))
                painter.drawLine(int(c.x() - 2), int(face.bottom() + 15), int(c.x() + 5), int(face.bottom() + 7))
                painter.drawLine(int(c.x() + 5), int(face.bottom() + 7), int(c.x() + 11), int(face.bottom() + 14))
            elif self.state == "THINKING":
                painter.drawLine(int(c.x() - 7), int(face.bottom() + 10), int(c.x() + 7), int(face.bottom() + 10))
            else:
                painter.drawArc(QRectF(c.x() - 11, face.bottom() + 4, 22, 12), 200 * 16, 140 * 16)

            if self.state == "ALERT":
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(accent)
                painter.drawEllipse(QPoint(int(r.right() - 9), int(r.top() + 7)), 10, 10)
                painter.setPen(QPen(QColor("#18283B"), 2))
                painter.drawText(QRectF(r.right() - 15, r.top(), 12, 15), Qt.AlignmentFlag.AlignCenter, "!")
            if self.state == "ACTING":
                painter.setPen(QPen(accent, 2))
                for i in range(3):
                    x = c.x() - 23 + i * 18
                    painter.drawLine(int(x), int(face.top() + 12), int(x), int(face.top() + 12 + 5 * abs(math.sin(t * 8 + i))))
            painter.restore()
            painter.setPen(QColor("#D9F9FF"))
            painter.drawText(self.rect().adjusted(0, 0, 0, -2), Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter, self.state)

    return AvatarWindow()
