import random
from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt, QTimer, QPointF
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QRadialGradient


class JarvisFace(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(300, 200)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)

        self._is_sleeping = False
        self._is_speaking = False
        self._blink_timer = 0
        self._blink_state = 0  # 0=open, 1=closing, 2=closed, 3=opening
        self._blink_counter = 0
        self._mouth_open = 0.0
        self._glow_intensity = 0.0
        self._glow_direction = 1

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
        self._timer.start(50)

        self._blink_auto = QTimer(self)
        self._blink_auto.timeout.connect(self._trigger_blink)
        self._blink_auto.start(random.randint(2000, 5000))

    def set_sleeping(self, sleeping):
        self._is_sleeping = sleeping
        if sleeping:
            self._blink_state = 2
        else:
            self._blink_state = 0

    def set_speaking(self, speaking):
        self._is_speaking = speaking

    def _trigger_blink(self):
        if self._blink_state == 0 and not self._is_sleeping:
            self._blink_state = 1
            self._blink_counter = 0
        self._blink_auto.setInterval(random.randint(2000, 5000))

    def _animate(self):
        if self._blink_state in (1, 2, 3):
            self._blink_counter += 1
            if self._blink_state == 1 and self._blink_counter >= 3:
                self._blink_state = 2
                self._blink_counter = 0
            elif self._blink_state == 2 and self._blink_counter >= 2:
                self._blink_state = 3
                self._blink_counter = 0
            elif self._blink_state == 3 and self._blink_counter >= 3:
                self._blink_state = 0
                self._blink_counter = 0

        if self._is_speaking:
            self._mouth_open = min(1.0, self._mouth_open + 0.15)
        else:
            self._mouth_open = max(0.0, self._mouth_open - 0.1)

        self._glow_intensity += 0.03 * self._glow_direction
        if self._glow_intensity >= 1.0:
            self._glow_direction = -1
        elif self._glow_intensity <= 0.0:
            self._glow_direction = 1

        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        cx, cy = w // 2, h // 2 - 10

        glow_alpha = int(30 + 20 * self._glow_intensity)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(0, 180, 255, glow_alpha)))
        painter.drawEllipse(QPointF(cx, cy), 120, 80)

        eye_y = cy - 15
        left_eye_x = cx - 45
        right_eye_x = cx + 45

        if self._is_sleeping:
            self._draw_closed_eye(painter, left_eye_x, eye_y)
            self._draw_closed_eye(painter, right_eye_x, eye_y)
            self._draw_mouth(painter, cx, cy + 30, sleeping=True)
        else:
            blink_h = self._get_blink_height()
            self._draw_eye(painter, left_eye_x, eye_y, blink_h)
            self._draw_eye(painter, right_eye_x, eye_y, blink_h)
            self._draw_mouth(painter, cx, cy + 30, sleeping=False)

        painter.end()

    def _get_blink_height(self):
        if self._blink_state == 0:
            return 1.0
        elif self._blink_state == 1:
            return max(0.1, 1.0 - self._blink_counter / 3.0)
        elif self._blink_state == 2:
            return 0.1
        else:
            return min(1.0, 0.1 + self._blink_counter / 3.0)

    def _draw_eye(self, painter, x, y, blink_h):
        eye_w, eye_h = 30, int(20 * blink_h)
        if eye_h < 4:
            eye_h = 4

        gradient = QRadialGradient(QPointF(x, y), eye_w)
        gradient.setColorAt(0, QColor(0, 220, 255))
        gradient.setColorAt(0.5, QColor(0, 150, 255))
        gradient.setColorAt(1.0, QColor(0, 80, 200, 0))

        painter.setPen(QPen(QColor(0, 200, 255), 2))
        painter.setBrush(QBrush(gradient))
        painter.drawEllipse(QPointF(x, y), eye_w, eye_h)

        pupil_r = int(8 * blink_h)
        if pupil_r >= 3:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(255, 255, 255)))
            painter.drawEllipse(QPointF(x, y), pupil_r, pupil_r)

            inner_r = max(2, pupil_r - 3)
            painter.setBrush(QBrush(QColor(0, 50, 100)))
            painter.drawEllipse(QPointF(x, y), inner_r, inner_r)

    def _draw_closed_eye(self, painter, x, y):
        pen = QPen(QColor(0, 200, 255), 2)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(x - 20, y, x + 20, y)

    def _draw_mouth(self, painter, x, y, sleeping=False):
        if sleeping:
            pen = QPen(QColor(0, 150, 255, 100), 2)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawArc(x - 25, y - 5, 50, 10, 0, 180 * 16)
            return

        pen = QPen(QColor(0, 200, 255), 2)
        painter.setPen(pen)

        if self._mouth_open > 0.3:
            mouth_h = int(10 * self._mouth_open)
            gradient = QRadialGradient(QPointF(x, y + mouth_h // 2), 20)
            gradient.setColorAt(0, QColor(0, 100, 200))
            gradient.setColorAt(1, QColor(0, 50, 150, 100))
            painter.setBrush(QBrush(gradient))
            painter.drawEllipse(QPointF(x, y), 25, mouth_h)
        else:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            path_w = 40
            painter.drawArc(x - path_w // 2, y - 8, path_w, 16, 200 * 16, 140 * 16)
