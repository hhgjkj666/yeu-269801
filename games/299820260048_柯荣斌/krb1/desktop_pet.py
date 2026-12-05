import sys
import os
import math
import time
import random
import ctypes
from PyQt5.QtWidgets import QApplication, QWidget, QLabel, QMenu, QAction, QSystemTrayIcon
from PyQt5.QtCore import Qt, QTimer, QPoint, QUrl, QRect
from PyQt5.QtGui import QPixmap, QIcon, QCursor, QTransform, QFont, QPainter, QColor, QPen
from PyQt5.QtMultimedia import QSoundEffect


class DesktopPet(QWidget):
    def __init__(self):
        super().__init__()
        # --- 窗口核心设置 ---
        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.SubWindow
        )
        self.setAutoFillBackground(False)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.repaint()

        # --- 状态机变量 ---
        self.current_state = "IDLE"
        self.last_state = "IDLE"
        self.is_follow_mouse = False
        self.mouse_drag_pos = self.pos()

        self.last_mouse_move_time = time.time()
        self.last_mouse_pos = QCursor.pos()

        self.walk_step = 0
        self.anim_counter = 0
        self.facing_right = True
        self.zzz_timer_count = 0

        self.game_over_active = False
        self.normal_size = 256
        self.pet_size = self.normal_size
        self.normal_geometry = QRect(500, 500, self.normal_size, self.normal_size)

        # --- 加载图片素材 ---
        self.idle_img = self.load_image("img/idle.png", self.normal_size)
        self.walk_imgs = [
            self.load_image("img/walk1.png", self.normal_size),
            self.load_image("img/walk2.png", self.normal_size)
        ]
        self.sleep_img = self.load_image("img/sleep.png", self.normal_size)
        self.study_img = self.load_image("img/study.png", self.normal_size)

        if not self.walk_imgs[0]: self.walk_imgs = [self.idle_img, self.idle_img]
        if not self.sleep_img: self.sleep_img = self.idle_img
        if not self.study_img: self.study_img = self.idle_img

        # --- 初始化音频 ---
        self.init_audio()

        # --- UI 元素 ---
        self.image_label = QLabel(self)
        self.image_label.setPixmap(self.idle_img)
        self.image_label.resize(self.normal_size, self.normal_size)
        self.image_label.setStyleSheet("background: transparent;")

        self.study_text = QLabel("好好学习天天向上", self)
        self.study_text.setFont(QFont("微软雅黑", 16, QFont.Bold))
        self.study_text.setStyleSheet("color: #FFD700; background: transparent;")
        self.study_text.setAlignment(Qt.AlignCenter)
        self.study_text.setGeometry(0, 0, self.normal_size, 40)
        self.study_text.hide()

        self.zzz_label = QLabel("Z z z", self)
        self.zzz_label.setFont(QFont("Arial", 20, QFont.Bold))
        self.zzz_label.setStyleSheet("color: #87CEEB; background: transparent;")
        self.zzz_label.setAlignment(Qt.AlignCenter)
        self.zzz_label.setGeometry(150, 10, 100, 40)
        self.zzz_label.hide()

        # 游戏变量
        self.score = 0
        self.hp = 3
        self.apples = []
        self.knives = []
        self.spawn_counter = 0

        self.setGeometry(self.normal_geometry)
        self.show()

        # --- 系统托盘 ---
        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(QIcon(self.idle_img))
        self.tray_icon.setToolTip("小黄熊桌宠")

        tray_menu = QMenu()
        self.mode_action = QAction('开启陪伴模式 (快捷键 C)', self, triggered=self.toggle_mode)
        tray_menu.addAction(self.mode_action)
        self.game_action = QAction('开启游戏模式 (快捷键 G)', self, triggered=self.toggle_game)
        tray_menu.addAction(self.game_action)
        quit_action = QAction('退出程序', self, triggered=self.quit)
        tray_menu.addSeparator()
        tray_menu.addAction(quit_action)
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.show()

        # --- 主循环定时器 (60 FPS) ---
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_logic)
        self.timer.start(16)

    def paintEvent(self, event):
        super().paintEvent(event)

        if self.current_state == "GAME":
            painter = QPainter(self)
            painter.setRenderHint(QPainter.Antialiasing)

            painter.setBrush(QColor(255, 255, 255, 220))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(20, 20, 220, 50, 10, 10)

            painter.setPen(QColor(255, 69, 0))
            painter.setFont(QFont("微软雅黑", 18, QFont.Bold))
            painter.drawText(QRect(20, 20, 220, 50), Qt.AlignCenter, f"得分: {self.score}")

            painter.setFont(QFont("Arial", 24))
            hearts = "❤️" * max(0, self.hp) + "🖤" * max(0, 3 - self.hp)
            painter.drawText(QRect(20, 80, 200, 50), Qt.AlignLeft | Qt.AlignVCenter, hearts)

            if self.game_over_active:
                panel_w, panel_h = 500, 300
                panel_rect = QRect((self.width() - panel_w) // 2, (self.height() - panel_h) // 2, panel_w, panel_h)

                painter.setBrush(QColor(40, 40, 40, 250))
                painter.setPen(QPen(QColor(255, 255, 255), 3))
                painter.drawRoundedRect(panel_rect, 20, 20)

                painter.setPen(QColor(255, 255, 255))
                painter.setFont(QFont("微软雅黑", 24, QFont.Bold))
                text = f"游戏结束！\n\n嘟嘟变成了刺猬 😭\n\n最终得分：{self.score}\n\n点击任意位置重新开始"
                painter.drawText(panel_rect, Qt.AlignCenter, text)

    def init_audio(self):
        self.sound_pb = QSoundEffect(self)
        self.sound_qyy = QSoundEffect(self)
        self.sound_dhl = QSoundEffect(self)
        # 🌟 新增游戏背景音效
        self.sound_xy = QSoundEffect(self)

        self.sound_pb.setSource(QUrl.fromLocalFile("img/pb.wav"))
        self.sound_qyy.setSource(QUrl.fromLocalFile("img/qyy.wav"))
        self.sound_dhl.setSource(QUrl.fromLocalFile("img/dhl.wav"))
        self.sound_xy.setSource(QUrl.fromLocalFile("img/xy.wav"))  # 游戏模式音效

        self.sound_pb.setLoopCount(QSoundEffect.Infinite)
        self.sound_qyy.setLoopCount(QSoundEffect.Infinite)
        self.sound_dhl.setLoopCount(QSoundEffect.Infinite)
        self.sound_xy.setLoopCount(QSoundEffect.Infinite)

        self.sound_pb.setVolume(0.5)
        self.sound_qyy.setVolume(0.5)
        self.sound_dhl.setVolume(0.5)
        self.sound_xy.setVolume(0.5)

    def stop_all_music(self):
        self.sound_pb.stop()
        self.sound_qyy.stop()
        self.sound_dhl.stop()
        self.sound_xy.stop()  # 🌟 停止时也包含游戏音效

    def load_image(self, path, size):
        if os.path.exists(path):
            pixmap = QPixmap(path)
            if not pixmap.isNull():
                return pixmap.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        placeholder = QPixmap(size, size)
        placeholder.fill(Qt.transparent)
        return placeholder

    def set_click_through(self, enable):
        hwnd = int(self.winId())
        GWL_EXSTYLE = -20
        WS_EX_LAYERED = 0x80000
        WS_EX_TRANSPARENT = 0x20
        styles = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if enable:
            styles = styles | WS_EX_LAYERED | WS_EX_TRANSPARENT
        else:
            styles = styles & ~WS_EX_TRANSPARENT
        ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, styles)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        if self.current_state == "GAME":
            self.reset_game_state()

    def update_logic(self):
        if self.game_over_active:
            return

        if self.current_state == "GAME":
            self.update_game()
            return

        if self.is_follow_mouse:
            return

        current_mouse_pos = QCursor.pos()

        if current_mouse_pos != self.last_mouse_pos:
            self.last_mouse_pos = current_mouse_pos
            self.last_mouse_move_time = time.time()
            if self.current_state == "SLEEP" or self.current_state == "IDLE":
                if self.current_state != "COMPANION":
                    self.current_state = "CHASE"

        idle_time = time.time() - self.last_mouse_move_time

        if idle_time > 3.0 and self.current_state != "COMPANION":
            self.current_state = "SLEEP"

        if self.current_state != self.last_state:
            self.stop_all_music()
            self.study_text.hide()
            self.zzz_label.hide()

            if self.current_state == "CHASE":
                self.sound_pb.play()
            elif self.current_state == "SLEEP":
                self.sound_dhl.play()
                self.zzz_label.show()
                self.zzz_timer_count = 0
            elif self.current_state == "COMPANION":
                self.sound_qyy.play()
                self.study_text.show()
            elif self.current_state == "IDLE":
                self.image_label.setPixmap(self.idle_img)

            self.last_state = self.current_state

        if self.current_state == "CHASE":
            self.chase_mouse(current_mouse_pos)
        elif self.current_state == "SLEEP":
            self.image_label.setPixmap(self.sleep_img)
            self.anim_counter = 0
            self.update_zzz_animation()
        elif self.current_state == "COMPANION":
            self.image_label.setPixmap(self.study_img)
            self.anim_counter = 0
        elif self.current_state == "IDLE":
            self.image_label.setPixmap(self.idle_img)
            self.anim_counter = 0

    def update_zzz_animation(self):
        self.zzz_timer_count += 0.1
        offset_y = math.sin(self.zzz_timer_count) * 15
        self.zzz_label.move(150, int(10 + offset_y))

    def chase_mouse(self, target_pos):
        pet_center = self.pos() + QPoint(self.width() // 2, self.height() // 2)
        dx = target_pos.x() - pet_center.x()
        dy = target_pos.y() - pet_center.y()
        distance = math.hypot(dx, dy)

        if distance < 150:
            self.current_state = "IDLE"
            self.image_label.setPixmap(self.idle_img)
            return

        speed = min(distance * 0.04, 6.0)
        self.move(self.x() + int((dx / distance) * speed), self.y() + int((dy / distance) * speed))

        self.anim_counter += 1
        if self.anim_counter >= 6:
            self.walk_step = (self.walk_step + 1) % 2
            self.anim_counter = 0

        current_img = self.walk_imgs[self.walk_step]

        if dx < 0:
            self.facing_right = False
        else:
            self.facing_right = True

        if not self.facing_right:
            transform = QTransform()
            transform.scale(-1, 1)
            current_img = current_img.transformed(transform)

        self.image_label.setPixmap(current_img)

    def update_game(self):
        global_mouse_x = QCursor.pos().x()
        local_mouse_x = global_mouse_x - self.x() - (self.normal_size // 2)

        target_x = max(0, min(local_mouse_x, self.width() - self.normal_size))
        self.image_label.move(target_x, self.height() - self.normal_size)

        self.anim_counter += 1
        if self.anim_counter >= 4:
            self.walk_step = (self.walk_step + 1) % 2
            self.anim_counter = 0
        self.image_label.setPixmap(self.walk_imgs[self.walk_step])

        self.spawn_counter += 1
        if self.spawn_counter > 30:
            self.spawn_counter = 0
            is_knife = random.random() < 0.3

            item_label = QLabel(self)
            item_label.setText("🔪" if is_knife else "🍎")
            item_label.setFont(QFont("Segoe UI Emoji", 30))
            item_label.setStyleSheet("background: transparent;")
            item_label.setAlignment(Qt.AlignCenter)

            start_x = random.randint(20, self.width() - 80)
            item_label.setGeometry(start_x, -60, 60, 60)
            item_label.show()

            if is_knife:
                self.knives.append(item_label)
            else:
                self.apples.append(item_label)

        player_rect = QRect(self.image_label.x() + 30, self.image_label.y() + 50, self.normal_size - 60, 100)

        for apple in self.apples[:]:
            geo = apple.geometry()
            apple.setGeometry(geo.x(), geo.y() + 8, geo.width(), geo.height())
            if apple.geometry().intersects(player_rect):
                self.score += 1  # 🌟 修改：每次加1分
                self.update()
                self.apples.remove(apple)
                apple.deleteLater()
            elif apple.y() > self.height():
                self.apples.remove(apple)
                apple.deleteLater()

        for knife in self.knives[:]:
            geo = knife.geometry()
            knife.setGeometry(geo.x(), geo.y() + 10, geo.width(), geo.height())
            if knife.geometry().intersects(player_rect):
                self.hp -= 1
                self.update()
                self.knives.remove(knife)
                knife.deleteLater()
                self.flash_red()

                if self.hp <= 0:
                    self.show_game_over()
                    return
            elif knife.y() > self.height():
                self.knives.remove(knife)
                knife.deleteLater()

    def flash_red(self):
        self.setStyleSheet("background-color: rgba(255, 0, 0, 60);")
        QTimer.singleShot(100, lambda: self.setStyleSheet("background-color: transparent;"))

    def show_game_over(self):
        for a in self.apples: a.hide()
        for k in self.knives: k.hide()
        self.game_over_active = True
        self.update()
        self.set_click_through(False)
        self.activateWindow()
        self.setFocus()

    def reset_game_state(self):
        self.hide()

        self.current_state = "IDLE"
        self.game_over_active = False

        self.study_text.hide()
        self.zzz_label.hide()

        self.stop_all_music()

        for a in self.apples: a.deleteLater()
        for k in self.knives: k.deleteLater()
        self.apples.clear()
        self.knives.clear()

        self.setGeometry(self.normal_geometry)
        self.image_label.setGeometry(0, 0, self.normal_size, self.normal_size)
        self.image_label.setPixmap(self.idle_img)

        self.set_click_through(False)

        self.game_action.setText("开启游戏模式 (快捷键 G)")
        self.mode_action.setText("开启陪伴模式 (快捷键 C)")

        self.show()
        self.update()

    def toggle_game(self):
        if self.current_state == "GAME":
            self.reset_game_state()
        else:
            self.hide()

            self.stop_all_music()
            self.study_text.hide()
            self.zzz_label.hide()
            self.current_state = "GAME"
            self.game_over_active = False
            self.game_action.setText("退出游戏模式 (快捷键 G)")
            self.mode_action.setText("开启陪伴模式 (快捷键 C)")

            # 🌟 开启游戏背景音乐
            self.sound_xy.play()

            self.set_click_through(True)

            screen_geo = QApplication.desktop().screenGeometry()
            game_w = min(1000, screen_geo.width() - 100)
            game_h = min(800, screen_geo.height() - 150)

            self.setGeometry(self.x(), self.y(), game_w, game_h)

            self.score = 0
            self.hp = 3

            self.image_label.resize(self.normal_size, self.normal_size)
            self.image_label.move(game_w // 2 - self.normal_size // 2, game_h - self.normal_size)

            self.show()
            self.update()

    def toggle_mode(self):
        if self.current_state == "GAME":
            self.reset_game_state()

        if self.current_state == "COMPANION":
            self.current_state = "IDLE"
            self.mode_action.setText("开启陪伴模式 (快捷键 C)")
        else:
            self.current_state = "COMPANION"
            self.mode_action.setText("关闭陪伴模式 (快捷键 C)")

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.quit()
        elif event.key() == Qt.Key_C:
            self.toggle_mode()
        elif event.key() == Qt.Key_G:
            self.toggle_game()

    def mousePressEvent(self, event):
        if getattr(self, 'game_over_active', False):
            self.reset_game_state()
            self.toggle_game()
            self.set_click_through(True)
            return

        if self.current_state == "GAME":
            return

        if event.button() == Qt.LeftButton:
            self.is_follow_mouse = True
            self.mouse_drag_pos = event.globalPos() - self.pos()
            self.activateWindow()
            self.setFocus()
            event.accept()
            self.setCursor(QCursor(Qt.OpenHandCursor))

    def mouseMoveEvent(self, event):
        if Qt.LeftButton and self.is_follow_mouse and self.current_state != "GAME":
            self.move(event.globalPos() - self.mouse_drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self.is_follow_mouse = False
        self.setCursor(QCursor(Qt.ArrowCursor))
        self.last_mouse_move_time = time.time()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.addAction(self.mode_action)
        menu.addAction(self.game_action)
        quit_action = QAction('退出', self, triggered=self.quit)
        menu.addSeparator()
        menu.addAction(quit_action)
        menu.exec_(event.globalPos())

    def quit(self):
        self.stop_all_music()
        self.tray_icon.hide()
        QApplication.quit()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    pet = DesktopPet()
    sys.exit(app.exec_())