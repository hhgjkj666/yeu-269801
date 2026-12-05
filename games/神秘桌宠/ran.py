import sys
import math
import time
import random
import os
from PyQt5.QtWidgets import QApplication, QWidget
from PyQt5.QtGui import QPainter, QColor, QBrush, QPen, QFont, QPolygonF, QPainterPath
from PyQt5.QtCore import Qt, QTimer, QPointF, QRectF, QTimer
from PyQt5.QtMultimedia import QSound


# ==========================================
# 核心：重定向日志到文件
# ==========================================
if getattr(sys, 'frozen', False):
    # 如果是 exe 运行，日志放在 exe 同级目录
    application_path = os.path.dirname(sys.executable)
else:
    # 如果是代码运行，日志放在代码同级目录
    application_path = os.path.dirname(os.path.abspath(__file__))

log_path = os.path.join(application_path, "pet_runtime.log")

# 将标准输出 (print) 和标准错误 (报错信息) 重定向到日志文件
# buffering=1 表示按行缓冲（写一行就会立刻保存到硬盘，防止闪退时没写进去）
log_file = open(log_path, 'w', encoding='utf-8', buffering=1)
sys.stdout = log_file
sys.stderr = log_file

print("====================================")
print("🚀 桌宠启动，正在记录日志...")
print(f"当前时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")
print("====================================")


# ==========================================
# 1. 路径与全局设置 (完全适配你的文件结构)
# ==========================================
if getattr(sys, 'frozen', False):
    # 如果是打包后的 exe，获取 exe 所在的绝对路径
    application_path = os.path.dirname(sys.executable)
else:
    # 如果是普通 python 脚本运行，获取 py 文件所在的绝对路径
    application_path = os.path.dirname(os.path.abspath(__file__))

# 你的文本文件夹叫 text，音效在根目录
TEXT_DIR = os.path.join(application_path, "text")
AUDIO_PRESS = os.path.join(application_path, "Ya1.mp3")
AUDIO_RELEASE = os.path.join(application_path, "Ya2.mp3")

def load_lines(filepath):
    if not os.path.exists(filepath):
        print(f"❌ 找不到文件: {filepath}")
        return ["台词文件不见啦！"]
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            lines = [line.strip() for line in f.readlines() if line.strip()]
            return lines if lines else ["文件里是空的哦~"]
    except Exception as e:
        print(f"❌ 读取文件出错: {e}")
        return ["读取出错啦！"]

# 读取台词文本 (将错就错，直接读 idie)
CHAT_IDLE = load_lines(os.path.join(TEXT_DIR, "idie"))
CHAT_DRAG = load_lines(os.path.join(TEXT_DIR, "dragging"))
CHAT_LAND = load_lines(os.path.join(TEXT_DIR, "landing"))
CHAT_ROAM = load_lines(os.path.join(TEXT_DIR, "roaming"))
CHAT_CLICK = load_lines(os.path.join(TEXT_DIR, "clicked"))

def load_lines(filepath):
    if not os.path.exists(filepath):
        return ["台词文件不见啦！"]
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            lines = [line.strip() for line in f.readlines() if line.strip()]
            return lines if lines else ["文件里是空的哦~"]
    except:
        return ["读取出错啦！"]


CHAT_IDLE = load_lines(os.path.join(TEXT_DIR, "idle")) if os.path.exists(
    os.path.join(TEXT_DIR, "idle")) else load_lines(os.path.join(TEXT_DIR, "idie"))
CHAT_DRAG = load_lines(os.path.join(TEXT_DIR, "dragging"))
CHAT_LAND = load_lines(os.path.join(TEXT_DIR, "landing"))
CHAT_ROAM = load_lines(os.path.join(TEXT_DIR, "roaming"))
CHAT_CLICK = load_lines(os.path.join(TEXT_DIR, "clicked"))


# ==========================================
# 2. 桌宠主类
# ==========================================
class DesktopPet(QWidget):
    def __init__(self):
        super().__init__()

        # 窗口设置：无边框、置顶、透明背景、不显示在任务栏
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.SubWindow)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        # 窗口大小设定为屏幕大小 (或者直接让全屏，但为了性能，我们可以设大一点)
        self.showFullScreen()

        # 基础参数
        self.base_radius = 200
        self.home_pos = QPointF(self.width() // 2, self.height() // 2)
        self.current_pos = QPointF(self.home_pos)
        self.visual_pos = QPointF(self.home_pos)

        self.scale = 1.0
        self.target_scale = 1.0
        self.squash_x = 1.0
        self.squash_y = 1.0
        self.target_squash_x = 1.0
        self.target_squash_y = 1.0

        self.eye_offset = QPointF(0, 0)
        self.target_eye_offset = QPointF(0, 0)

        # 物理参数
        self.is_dragging = False
        self.drag_offset = QPointF(0, 0)
        self.drop_velocity_y = 0.0
        self.gravity = 2500.0
        self.lift_height = 60

        # 状态与计时器
        self.last_action_time = time.time()
        self.last_mouse_pos = QPointF(-1, -1)
        self.is_roaming = False
        self.auto_roam_delay = 3.0

        self.current_dialogue = ""
        self.dialogue_timer = 0.0

        # 音效
        self.sound_press = QSound(AUDIO_PRESS) if os.path.exists(AUDIO_PRESS) else None
        self.sound_release = QSound(AUDIO_RELEASE) if os.path.exists(AUDIO_RELEASE) else None

        # 核心：定时器驱动 (大约 60 FPS)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_logic)
        self.timer.start(16)  # 16毫秒 = 约 60 帧

        # 跟踪鼠标 (因为窗口全屏了，需要全局捕捉)
        self.setMouseTracking(True)
        self.mouse_pos = QPointF(0, 0)

    def say(self, text):
        self.current_dialogue = text
        self.dialogue_timer = 2.5

    # --- 鼠标与键盘事件 ---
    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Space:
            self.current_pos = QPointF(self.home_pos)
            self.visual_pos = QPointF(self.home_pos)
            self.drop_velocity_y = 0.0
        elif event.key() == Qt.Key_Q:
            if event.modifiers() & Qt.ShiftModifier:
                QApplication.quit()

    def mouseMoveEvent(self, event):
        self.mouse_pos = event.pos()

    def mousePressEvent(self, event):
        self.last_action_time = time.time()
        self.is_roaming = False

        if event.button() == Qt.LeftButton:
            # 计算鼠标到表情中心的距离
            dist = math.hypot(self.mouse_pos.x() - self.visual_pos.x(), self.mouse_pos.y() - self.visual_pos.y())
            if dist <= self.base_radius * self.scale:
                self.is_dragging = True
                self.drag_offset = self.visual_pos - self.mouse_pos
                self.drop_velocity_y = 0.0
                self.target_squash_x = 1.2
                self.target_squash_y = 0.8
                if self.sound_press: self.sound_press.play()
                if CHAT_DRAG: self.say(random.choice(CHAT_DRAG))
            else:
                if CHAT_CLICK and random.random() < 0.3: self.say(random.choice(CHAT_CLICK))

    def mouseReleaseEvent(self, event):
        self.last_action_time = time.time()
        if event.button() == Qt.LeftButton and self.is_dragging:
            self.is_dragging = False
            # 落地位置定在鼠标当前位置
            self.current_pos = QPointF(self.visual_pos.x(), self.mouse_pos.y() + self.drag_offset.y())
            self.drop_velocity_y = 0.0
            self.target_squash_x = 0.9
            self.target_squash_y = 1.1
            if self.sound_release: self.sound_release.play()

    # --- 核心逻辑更新 ---
    def update_logic(self):
        current_time = time.time()
        dt = 1.0 / 60.0  # 固定步长，简化物理计算

        # 判断鼠标是否移动
        if self.mouse_pos != self.last_mouse_pos:
            self.last_action_time = current_time
            self.is_roaming = False
            self.last_mouse_pos = QPointF(self.mouse_pos)

        if current_time - self.last_action_time > self.auto_roam_delay:
            self.is_roaming = True

        # 物理与拖拽
        if self.is_dragging:
            self.current_pos = QPointF(self.mouse_pos)
            self.visual_pos = QPointF(self.current_pos.x(), self.current_pos.y() - self.lift_height)
            self.target_scale = 1.1
            self.target_eye_offset = QPointF(0, 0)
        else:
            # 重力
            self.drop_velocity_y += self.gravity * dt
            self.visual_pos.setY(self.visual_pos.y() + self.drop_velocity_y * dt)

            # 落地检测
            if self.visual_pos.y() >= self.current_pos.y():
                self.visual_pos.setY(self.current_pos.y())
                if self.drop_velocity_y > 500:
                    self.drop_velocity_y = -self.drop_velocity_y * 0.4
                    self.target_squash_x = 1.3
                    self.target_squash_y = 0.7
                    if random.random() < 0.5 and CHAT_LAND: self.say(random.choice(CHAT_LAND))
                else:
                    self.drop_velocity_y = 0.0
                    self.target_squash_x = 1.0
                    self.target_squash_y = 1.0
            else:
                self.target_squash_x = 0.9
                self.target_squash_y = 1.1

            # 视线跟随
            dx = self.mouse_pos.x() - self.visual_pos.x()
            dy = self.mouse_pos.y() - self.visual_pos.y()
            dist = math.hypot(dx, dy)
            max_move = 20
            if dist > max_move:
                self.target_eye_offset = QPointF(dx / dist * max_move, dy / dist * max_move)
            else:
                self.target_eye_offset = QPointF(dx, dy)

            self.target_scale = 1.0

            if self.is_roaming:
                self.target_eye_offset = QPointF(0, 0)
                self.target_scale = 1.0 + math.sin(current_time * 3) * 0.03

        # 碎碎念触发
        if self.dialogue_timer > 0:
            self.dialogue_timer -= dt
            if self.dialogue_timer <= 0:
                self.current_dialogue = ""

        if not self.current_dialogue and not self.is_dragging:
            if self.is_roaming and random.random() < 0.01 and CHAT_ROAM:
                self.say(random.choice(CHAT_ROAM))
            elif not self.is_roaming and random.random() < 0.005 and CHAT_IDLE:
                self.say(random.choice(CHAT_IDLE))

        # 平滑插值 (快速逼近)
        lerp_factor = 10 * dt
        self.scale += (self.target_scale - self.scale) * lerp_factor
        self.squash_x += (self.target_squash_x - self.squash_x) * lerp_factor
        self.squash_y += (self.target_squash_y - self.squash_y) * lerp_factor

        self.eye_offset.setX(self.eye_offset.x() + (self.target_eye_offset.x() - self.eye_offset.x()) * lerp_factor)
        self.eye_offset.setY(self.eye_offset.y() + (self.target_eye_offset.y() - self.eye_offset.y()) * lerp_factor)

        self.update()  # 触发重绘

    # --- 绘制 (核心) ---
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)  # 抗锯齿

        # 应用缩放和变形
        draw_w = self.base_radius * self.scale * self.squash_x
        draw_h = self.base_radius * self.scale * self.squash_y

        # 1. 画阴影 (在接地位置)
        height_above = max(0, self.current_pos.y() - self.visual_pos.y())
        shadow_alpha = max(50, 200 - height_above)
        shadow_scale = max(0.5, 1.0 - height_above / 500)

        painter.setBrush(QBrush(QColor(0, 0, 0, int(shadow_alpha))))
        painter.setPen(Qt.NoPen)
        shadow_rect = QRectF(
            self.current_pos.x() - draw_w * shadow_scale,
            self.current_pos.y() - 20 * shadow_scale,  # 阴影扁平化
            draw_w * 2 * shadow_scale,
            40 * shadow_scale
        )
        painter.drawEllipse(shadow_rect)

        # 2. 画脸
        painter.setBrush(QBrush(QColor(255, 215, 0)))
        painter.setPen(QPen(QColor(200, 160, 0), 5 * self.scale))
        face_rect = QRectF(
            self.visual_pos.x() - draw_w,
            self.visual_pos.y() - draw_h,
            draw_w * 2,
            draw_h * 2
        )
        painter.drawEllipse(face_rect)

        # 3. 画眼睛
        eye_w = 110 * self.scale
        eye_h = 80 * self.scale
        eye_y = self.visual_pos.y() - draw_h * 0.15
        eye_x = 80 * self.scale * self.squash_x

        left_eye_rect = QRectF(self.visual_pos.x() - eye_x - eye_w // 2, eye_y - eye_h // 2, eye_w, eye_h)
        right_eye_rect = QRectF(self.visual_pos.x() + eye_x - eye_w // 2, eye_y - eye_h // 2, eye_w, eye_h)

        painter.setBrush(QBrush(Qt.white))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(left_eye_rect)
        painter.drawEllipse(right_eye_rect)

        # 4. 画瞳孔
        pupil_r = 25 * self.scale
        painter.setBrush(QBrush(Qt.black))
        painter.drawEllipse(
            QPointF(left_eye_rect.center().x() + self.eye_offset.x(), left_eye_rect.center().y() + self.eye_offset.y()),
            pupil_r, pupil_r)
        painter.drawEllipse(QPointF(right_eye_rect.center().x() + self.eye_offset.x(),
                                    right_eye_rect.center().y() + self.eye_offset.y()), pupil_r, pupil_r)

        # 5. 画嘴巴 (弧线)
        mouth_w = 120 * self.scale * self.squash_x
        mouth_h = 80 * self.scale * self.squash_y
        mouth_rect = QRectF(
            self.visual_pos.x() - mouth_w / 2,
            self.visual_pos.y() + draw_h * 0.4 - mouth_h / 2,
            mouth_w,
            mouth_h
        )
        # Qt的角度是以 3点钟方向为0，逆时针。微笑需要从 180度 画到 360度 (即下半圆)
        painter.setPen(QPen(Qt.black, 8 * self.scale, Qt.SolidLine, Qt.RoundCap))
        painter.setBrush(Qt.NoBrush)
        painter.drawArc(mouth_rect, 180 * 16, 180 * 16)  # Qt的角度单位是 1/16 度

        # 6. 画碎碎念气泡
        if self.current_dialogue:
            font = QFont("SimHei", 14)
            painter.setFont(font)
            metrics = painter.fontMetrics()
            text_rect = metrics.boundingRect(self.current_dialogue)

            padding = 15
            bubble_w = text_rect.width() + padding * 2
            bubble_h = text_rect.height() + padding * 2

            bubble_x = self.visual_pos.x() + draw_w * 0.8
            bubble_y = self.visual_pos.y() - draw_h - bubble_h - 10

            if bubble_x + bubble_w > self.width():
                bubble_x = self.visual_pos.x() - draw_w * 0.8 - bubble_w

            bubble_rect = QRectF(bubble_x, bubble_y, bubble_w, bubble_h)

            # 画气泡背景
            painter.setPen(QPen(Qt.black, 2))
            painter.setBrush(QBrush(Qt.white))
            painter.drawRoundedRect(bubble_rect, 15, 15)

            # 画尾巴 (小三角)
            tail = QPolygonF([
                QPointF(bubble_rect.left() + 20, bubble_rect.bottom()),
                QPointF(bubble_rect.left() + 40, bubble_rect.bottom()),
                QPointF(bubble_rect.left() + 30, bubble_rect.bottom() + 15)
            ])
            painter.drawPolygon(tail)

            # 画文字
            painter.setPen(QPen(Qt.black))
            painter.drawText(bubble_rect, Qt.AlignCenter, self.current_dialogue)


if __name__ == '__main__':
    app = QApplication(sys.argv)
    pet = DesktopPet()
    pet.show()
    sys.exit(app.exec_())