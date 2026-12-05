# -*- coding: utf-8 -*-
"""
Python 版 BongoCat 桌面宠物 v5.1

v5.1 改动：
  - 键盘按键放大：13x13 -> 17x16，间距 2 -> 3，窗口加宽到 540

功能一览：
  - 完整键盘 5 行 44 键（含 Shift/Ctrl/Alt/Win/Tab/Caps/Enter/Backspace）
  - 按住不放 = 爪子一直按住（状态驱动）
  - 贝塞尔曲线手臂，右手常握鼠标
  - 虚拟鼠标等比跟随真实鼠标，鼠标垫 = 屏幕比例（限高 130）
  - 鼠标左/右/中键 + 滚轮独立高亮
  - 左键拖拽移动，右键退出

运行：
  pip install PyQt5 pynput
  python bongo_cat.py
"""

import sys

from PyQt5.QtCore import QPoint, QPointF, QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QCursor, QFont, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QAction, QApplication, QMenu, QWidget

from pynput import keyboard, mouse


class BongoCat(QWidget):
    W, H = 540, 410

    # ---- 键盘参数（v5.1 放大）----
    KB_X0, KB_Y0 = 20, 255
    KEY_W, KEY_H, KEY_GAP = 17, 16, 3

    KEY_ROWS = [
        [("1","1",1),("2","2",1),("3","3",1),("4","4",1),("5","5",1),
         ("6","6",1),("7","7",1),("8","8",1),("9","9",1),("0","0",1),
         ("<-","backspace",1.6)],
        [("Tab","tab",1.5),("Q","q",1),("W","w",1),("E","e",1),("R","r",1),
         ("T","t",1),("Y","y",1),("U","u",1),("I","i",1),("O","o",1),("P","p",1)],
        [("Caps","caps",1.8),("A","a",1),("S","s",1),("D","d",1),("F","f",1),
         ("G","g",1),("H","h",1),("J","j",1),("K","k",1),("L","l",1),
         ("Enter","enter",1.9)],
        [("Shift","shift",2.2),("Z","z",1),("X","x",1),("C","c",1),("V","v",1),
         ("B","b",1),("N","n",1),("M","m",1)],
        [("Ctrl","ctrl",1.4),("Win","win",1.2),("Alt","alt",1.2),
         ("" ," ",4.5),("Alt","alt",1.2),("Ctrl","ctrl",1.4)],
    ]

    # ---- 鼠标垫参数 ----
    PAD_X, PAD_Y = 330, 255
    PAD_W = 185
    PAD_H_MAX = 130

    MS_RX, MS_RY = 20, 14
    SCROLL_FRAMES = 6

    SHOULDER_L = (-58, 196)
    SHOULDER_R = (58, 196)

    def __init__(self):
        super().__init__()

        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(self.W, self.H)

        screen = QApplication.primaryScreen().geometry()
        self.screen_w = screen.width()
        self.screen_h = screen.height()
        self.pad_h = min(int(self.PAD_W * self.screen_h / self.screen_w), self.PAD_H_MAX)

        self.look_x = 0.0
        self.look_y = 0.0
        self.key_down_token = None
        self.ms_left_down = False
        self.ms_right_down = False
        self.ms_middle_down = False
        self.ms_scroll_frames = 0
        self.mouse_px = self.PAD_X + self.PAD_W / 2
        self.mouse_py = self.PAD_Y + self.pad_h / 2
        self._drag_pos = None

        self.key_map = self._build_key_map()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(30)

        self._start_listeners()

    def _build_key_map(self):
        km = {}
        y = self.KB_Y0
        for row in self.KEY_ROWS:
            x = self.KB_X0
            for label, token, mult in row:
                w = self.KEY_W * mult + self.KEY_GAP * (mult - 1)
                rect = QRectF(x, y, w, self.KEY_H)
                if token not in km:
                    km[token] = (rect, label)
                x += w + self.KEY_GAP
            y += self.KEY_H + self.KEY_GAP
        return km

    @staticmethod
    def _key_token(key):
        if isinstance(key, keyboard.KeyCode):
            return key.char.lower() if key.char else " "
        name = getattr(key, "name", "")
        return {
            "backspace": "backspace", "tab": "tab", "caps_lock": "caps",
            "enter": "enter", "space": " ",
            "shift": "shift", "shift_l": "shift", "shift_r": "shift",
            "ctrl": "ctrl", "ctrl_l": "ctrl", "ctrl_r": "ctrl",
            "alt": "alt", "alt_l": "alt", "alt_r": "alt",
            "alt_gr": "alt",
            "cmd": "win", "cmd_l": "win", "cmd_r": "win",
        }.get(name, " ")

    def _start_listeners(self):
        def on_key_press(key):
            self.key_down_token = self._key_token(key)

        def on_key_release(key):
            if self._key_token(key) == self.key_down_token:
                self.key_down_token = None

        def on_mouse_click(_x, _y, button, pressed):
            if button == mouse.Button.left:
                self.ms_left_down = pressed
            elif button == mouse.Button.right:
                self.ms_right_down = pressed
            elif button == mouse.Button.middle:
                self.ms_middle_down = pressed

        def on_mouse_scroll(_x, _y, _dx, _dy):
            self.ms_scroll_frames = self.SCROLL_FRAMES

        self._kb = keyboard.Listener(on_press=on_key_press, on_release=on_key_release)
        self._kb.daemon = True
        self._kb.start()

        self._ms = mouse.Listener(on_click=on_mouse_click, on_scroll=on_mouse_scroll)
        self._ms.daemon = True
        self._ms.start()

    def _tick(self):
        cursor = QCursor.pos()
        center = self.mapToGlobal(self.rect().center())
        self.look_x = max(-1.0, min(1.0, (cursor.x() - center.x()) / 220))
        self.look_y = max(-1.0, min(1.0, (cursor.y() - center.y()) / 220))

        nx = min(1.0, max(0.0, cursor.x() / self.screen_w))
        ny = min(1.0, max(0.0, cursor.y() / self.screen_h))
        self.mouse_px = self.PAD_X + nx * self.PAD_W
        self.mouse_py = self.PAD_Y + ny * self.pad_h

        if self.ms_scroll_frames > 0:
            self.ms_scroll_frames -= 1

        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        self._draw_cat(p)
        self._draw_desk(p)
        self._draw_mousepad(p)
        self._draw_keyboard(p)
        self._draw_arms(p)
        self._draw_mouse(p, self.mouse_px, self.mouse_py)
        self._draw_paws(p)

    def _draw_cat(self, p):
        body = QColor(245, 245, 245)
        line = QColor(60, 60, 60)
        pen = QPen(line, 3)

        cx = self.width() / 2
        head_cy = 122

        p.setPen(pen)
        p.setBrush(body)
        p.drawEllipse(QPointF(cx, head_cy + 82), 100, 62)
        p.drawEllipse(QPointF(cx, head_cy), 92, 74)

        for sign in (-1, 1):
            ear = QPainterPath()
            ear.moveTo(cx + sign * 78, head_cy - 42)
            ear.lineTo(cx + sign * 46, head_cy - 102)
            ear.lineTo(cx + sign * 14, head_cy - 56)
            ear.closeSubpath()
            p.setBrush(body)
            p.drawPath(ear)

            inner = QPainterPath()
            inner.moveTo(cx + sign * 62, head_cy - 50)
            inner.lineTo(cx + sign * 46, head_cy - 84)
            inner.lineTo(cx + sign * 28, head_cy - 54)
            inner.closeSubpath()
            p.setBrush(QColor(250, 200, 200))
            p.drawPath(inner)

        edx, edy = self.look_x * 9, self.look_y * 6
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(40, 40, 40))
        p.drawEllipse(QPointF(cx - 32 + edx, head_cy - 12 + edy), 9, 11)
        p.drawEllipse(QPointF(cx + 32 + edx, head_cy - 12 + edy), 9, 11)
        p.setBrush(Qt.white)
        p.drawEllipse(QPointF(cx - 29 + edx, head_cy - 16 + edy), 3, 3.5)
        p.drawEllipse(QPointF(cx + 35 + edx, head_cy - 16 + edy), 3, 3.5)

        p.setBrush(QColor(230, 150, 150))
        p.drawEllipse(QPointF(cx, head_cy + 14), 5.5, 3.5)
        p.setPen(QPen(line, 2))
        p.setBrush(Qt.NoBrush)
        p.drawArc(int(cx - 12), int(head_cy + 14), 12, 12, 200 * 16, 140 * 16)
        p.drawArc(int(cx), int(head_cy + 14), 12, 12, 200 * 16, 140 * 16)

        p.setPen(QPen(QColor(150, 150, 150), 1.5))
        for sign in (-1, 1):
            for i, dy in enumerate((-4, 2, 8)):
                x1 = cx + sign * 55
                y1 = head_cy + 10 + dy
                x2 = cx + sign * 88
                y2 = head_cy + 6 + dy + (i - 1) * 3
                p.drawLine(int(x1), int(y1), int(x2), int(y2))

    def _draw_desk(self, p):
        desk_y = 240
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(200, 160, 120))
        p.drawRect(0, desk_y, self.width(), 14)
        p.setBrush(QColor(170, 130, 95))
        p.drawRect(0, desk_y + 14, self.width(), self.height() - desk_y - 14)

    def _draw_mousepad(self, p):
        pad_rect = QRectF(self.PAD_X, self.PAD_Y, self.PAD_W, self.pad_h)
        p.setPen(QPen(QColor(50, 70, 110), 2))
        p.setBrush(QColor(80, 110, 160))
        p.drawRoundedRect(pad_rect, 8, 8)
        p.setPen(QPen(QColor(120, 150, 200), 1, Qt.DashLine))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(
            QRectF(self.PAD_X + 5, self.PAD_Y + 5, self.PAD_W - 10, self.pad_h - 10),
            5, 5,
        )

    def _draw_keyboard(self, p):
        line = QColor(60, 60, 60)
        active = self.key_map.get(self.key_down_token)
        active_rect = active[0] if active else None

        p.setFont(QFont("Arial", 6))
        for token, (rect, label) in self.key_map.items():
            hit = (active_rect is not None) and (rect is active_rect)
            y_off = 2 if hit else 0
            color = QColor(255, 200, 120) if hit else QColor(250, 250, 250)
            p.setPen(QPen(line, 1.5))
            p.setBrush(color)
            p.drawRoundedRect(
                QRectF(rect.x(), rect.y() + y_off, rect.width(), rect.height()),
                3, 3,
            )
            if label:
                p.setPen(QColor(90, 90, 90))
                p.drawText(
                    QRectF(rect.x(), rect.y() + y_off, rect.width(), rect.height()),
                    Qt.AlignCenter,
                    label,
                )

    def _draw_one_arm(self, p, start: QPointF, end: QPointF):
        body = QColor(245, 245, 245)
        line = QColor(60, 60, 60)

        path = QPainterPath()
        path.moveTo(start)
        mid_x = (start.x() + end.x()) / 2
        mid_y = (start.y() + end.y()) / 2 - 14
        path.quadTo(QPointF(mid_x, mid_y), end)

        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(line, 17, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)
        p.setPen(QPen(body, 13, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)

    def _draw_arms(self, p):
        cx = self.width() / 2
        shoulder_l = QPointF(cx + self.SHOULDER_L[0], self.SHOULDER_L[1])
        shoulder_r = QPointF(cx + self.SHOULDER_R[0], self.SHOULDER_R[1])

        active = self.key_map.get(self.key_down_token)
        if active is not None:
            r = active[0]
            left_hand = QPointF(r.x() + r.width() / 2, r.y() - 2)
        else:
            left_hand = QPointF(cx - 100, 248)

        right_hand = QPointF(self.mouse_px, self.mouse_py - 4)

        self._draw_one_arm(p, shoulder_l, left_hand)
        self._draw_one_arm(p, shoulder_r, right_hand)

        self._left_hand = left_hand
        self._right_hand = right_hand

    def _draw_mouse(self, p, mx, my):
        line = QColor(60, 60, 60)
        rx, ry = self.MS_RX, self.MS_RY

        p.setPen(QPen(line, 2))
        p.setBrush(QColor(250, 250, 250))
        p.drawEllipse(QPointF(mx, my), rx, ry)

        if self.ms_left_down:
            p.save()
            p.setClipRect(QRectF(mx - rx, my - ry, rx, ry * 2))
            p.setBrush(QColor(255, 200, 120))
            p.drawEllipse(QPointF(mx, my + 1.5), rx, ry)
            p.restore()

        if self.ms_right_down:
            p.save()
            p.setClipRect(QRectF(mx, my - ry, rx, ry * 2))
            p.setBrush(QColor(255, 200, 120))
            p.drawEllipse(QPointF(mx, my + 1.5), rx, ry)
            p.restore()

        p.setPen(QPen(line, 1.5))
        p.drawLine(int(mx), int(my - ry), int(mx), int(my - 2))

        wheel_on = self.ms_scroll_frames > 0 or self.ms_middle_down
        wheel_color = QColor(255, 170, 60) if wheel_on else QColor(150, 150, 150)
        p.setPen(QPen(line, 1.5))
        p.setBrush(wheel_color)
        p.drawRoundedRect(QRectF(mx - 2.5, my - ry + 2.5, 5, 8), 2.5, 2.5)

    def _draw_paws(self, p):
        body = QColor(245, 245, 245)
        line = QColor(60, 60, 60)

        p.setPen(QPen(line, 3))
        p.setBrush(body)
        p.drawEllipse(self._left_hand, 17, 13)
        p.drawEllipse(self._right_hand, 17, 13)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPos() - self.frameGeometry().topLeft()
        elif e.button() == Qt.RightButton:
            menu = QMenu(self)
            quit_action = QAction("退出", self)
            quit_action.triggered.connect(QApplication.quit)
            menu.addAction(quit_action)
            menu.exec_(e.globalPos())

    def mouseMoveEvent(self, e):
        if self._drag_pos is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, _e):
        self._drag_pos = None


if __name__ == "__main__":
    app = QApplication(sys.argv)
    cat = BongoCat()
    cat.show()
    sys.exit(app.exec_())