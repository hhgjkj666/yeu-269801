import sys
import math
import random
import os
import struct
import wave
import winsound
from PySide6.QtWidgets import QApplication, QWidget, QMenu
from PySide6.QtCore import Qt, QTimer, QPoint, QPointF, QSize, QTime, QRectF
from PySide6.QtGui import QPainter, QAction, QMovie, QTransform, QCursor, QColor, QFont, QPen, QPixmap, QKeyEvent, QPainterPath

# ==================== 配置区域 ====================
GIF_IDLE  = "duodong5.gif"  
GIF_EYES  = "duodong3.gif"  
GIF_WAVE  = "duodong2.gif"  
GIF_SWEAT = "duodong1.gif"  
GIF_RUN   = "duodong4.gif"  
GIF_SHOCK = "duodong6.gif"  
GIF_ANGRY = "duodong7.gif"  
GIF_DRAG  = "duodong9.gif"  
GIF_SHOUT = "duodong8.gif"  
GIF_INTRO_DOG = "duodong10.gif" 
GIF_INTRO_POP = "duodong11.gif" 
GIF_CUTE = "duodong12.gif" 
GIF_GAME = "duodong14.gif"   # 飙车狗

SND_INTRO_DOG = "snd_dog_intro.wav"  
SND_INTRO_POP = "snd_dog_pop.wav"    
SND_CLICK     = "snd_dog_click.wav"  
SND_DRAG      = "snd_dog_click.wav"  
SND_FALL      = "snd_dog_fall.wav"   
SND_HAPPY     = "snd_dog_pop.wav"    
SND_STUCK     = "snd_dog_click.wav"  
SND_SHOCK     = "snd_dog_intro.wav"  

PET_SIZE = 150
GAME_WIDTH = 400
GAME_HEIGHT = 300
GAME_PET_SIZE = 70 
GAME_2048_SIZE = 340 # 窗口尺寸

FOLLOW_SPEED = 0.2
STOP_DISTANCE = 60
BORED_TRIGGER_MS = 5000
SHOCK_DURATION_MS = 1900
HOVER_IDLE_MS = 5000
INTRO_DOG_TIME = 4000
INTRO_POP_TIME = 2500
INTRO_TOTAL_MS = INTRO_DOG_TIME + INTRO_POP_TIME 

# ==================== 音频合成函数 ====================
def generate_wav(filepath, samples, framerate=22050):
    with wave.open(filepath, 'w') as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(framerate)
        for sample in samples:
            val = int(max(-1.0, min(1.0, sample)) * 32767)
            wav_file.writeframes(struct.pack('h', val))

def create_cute_sounds():
    print("正在生成小狗音效...")
    samples_intro = [math.sin(2 * math.pi * (400 + 400 * math.sin(2 * math.pi * 6 * (float(i) / 22050))) * (float(i) / 22050)) * 0.3 * math.sin(math.pi * (float(i) / 22050)) for i in range(22050)]
    generate_wav(SND_INTRO_DOG, samples_intro)
    samples_pop = [(math.sin(2 * math.pi * (800 * math.exp(-8 * (float(i) / 11025)) + 100) * (float(i) / 11025)) + random.uniform(-0.5, 0.5) * math.exp(-15 * (float(i) / 11025))) * 0.3 for i in range(11025)]
    generate_wav(SND_INTRO_POP, samples_pop)
    samples_click = [math.sin(2 * math.pi * (1200 - 500 * (float(i) / 22050)) * (float(i) / 22050)) * 0.3 * math.exp(-20 * (float(i) / 22050)) for i in range(2205)]
    generate_wav(SND_CLICK, samples_click)
    samples_fall = [math.sin(2 * math.pi * (600 * math.exp(-4 * (float(i) / 11025)) + 50) * (float(i) / 11025)) * 0.3 for i in range(11025)]
    generate_wav(SND_FALL, samples_fall)

if not os.path.exists(SND_INTRO_DOG):
    create_cute_sounds()

# ==================== 桌宠主类 ====================
class DesktopPet(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(PET_SIZE, PET_SIZE)

        self.is_dragging = False
        self.drag_pos = QPoint()
        self.vx = 0.0
        self.vy = 0.0
        self.gravity = 0.8
        self.bounce_factor = 0.15
        self.is_falling = False
        self.is_landing_lock = False
        self.landing_timer = 0
        self.has_played_fall_sound = False 

        self.need_flip = False
        self.action_timer = 0
        self.action_state = 'idle'

        self.manual_override = None
        self.is_shocking = False
        self.is_bored = False
        self.is_intro = True

        self.is_stuck = False
        self.stuck_edge = None

        self.follow_mode = 'body'
        self.is_eyes_mode_lock = False
        self.is_hovering_mode = False
        self.hover_time_elapsed = 0

        self.last_mouse_global_pos = self.cursor().pos()
        self.last_mouse_move_time = QTime.currentTime()
        self.shock_timer = 0

        # 飙车游戏状态
        self.game_active = False
        self.game_score = 0
        self.game_speed = 4.0
        self.game_obstacles = []  
        self.game_timer = QTimer(self)
        self.game_timer.timeout.connect(self.update_game_logic)
        self.game_pet_x = (GAME_WIDTH - GAME_PET_SIZE) // 2 

        # 2048 游戏状态
        self.game2048_active = False
        self.grid_2048 = [[0]*4 for _ in range(4)]
        self.score_2048 = 0
        self.drag_start_pos = None 
        self.is_sliding = False 
        self.tile_images = {} 
        self.load_2048_images() 
        
        self.movies = {
            'idle': self.load_movie(GIF_IDLE), 'eyes': self.load_movie(GIF_EYES),
            'wave': self.load_movie(GIF_WAVE), 'sweat': self.load_movie(GIF_SWEAT),
            'run': self.load_movie(GIF_RUN), 'shock': self.load_movie(GIF_SHOCK),
            'drag': self.load_movie(GIF_DRAG), 'shout': self.load_movie(GIF_SHOUT),
            'intro_dog': self.load_movie(GIF_INTRO_DOG), 'intro_pop': self.load_movie(GIF_INTRO_POP),
            'game': self.load_movie(GIF_GAME),
            'cute': self.load_movie(GIF_CUTE),
            'angry': self.load_movie(GIF_ANGRY)
        }

        for key in self.movies:
            if not self.movies[key].isValid():
                self.movies[key] = self.movies['idle']

        self.switch_action('intro_dog')
        self.play_sound(SND_INTRO_DOG) 

        cursor_pos = QCursor.pos()
        self.move(cursor_pos.x() - PET_SIZE // 2, cursor_pos.y() - PET_SIZE // 2)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_logic)
        self.timer.start(16)

        QTimer.singleShot(INTRO_DOG_TIME, self.switch_to_intro_pop)
        QTimer.singleShot(INTRO_TOTAL_MS, self.end_intro)

    def load_2048_images(self):
        cell_size = 64 
        for val in [2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048]:
            path = None
            for ext in ['.png', '.jpg', '.jpeg']:
                expected_name = f"2048_{val}{ext}"
                if os.path.exists(expected_name):
                    path = expected_name
                    break
            
            if path:
                pix = QPixmap(path)
                if not pix.isNull():
                    min_dim = min(pix.width(), pix.height())
                    x_offset = (pix.width() - min_dim) // 2
                    y_offset = (pix.height() - min_dim) // 2
                    cropped = pix.copy(x_offset, y_offset, min_dim, min_dim)
                    self.tile_images[val] = cropped.scaled(cell_size, cell_size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)

    def play_sound(self, sound_path):
        try:
            winsound.PlaySound(sound_path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        except Exception:
            pass

    def switch_to_intro_pop(self):
        if self.is_intro:
            self.switch_action('intro_pop', force_reset=True)
            self.play_sound(SND_INTRO_POP)

    def end_intro(self):
        if self.is_intro:
            self.is_intro = False
            self.switch_action('idle', force_reset=True)
            self.last_mouse_move_time = QTime.currentTime()

    def load_movie(self, path):
        movie = QMovie(path)
        if not movie.isValid(): return movie
        
        if path == GIF_GAME:
            movie.setScaledSize(QSize(GAME_PET_SIZE, GAME_PET_SIZE))
        else:
            movie.setScaledSize(QSize(PET_SIZE, PET_SIZE))
            
        if path == GIF_INTRO_DOG: movie.setSpeed(80)
        elif path == GIF_INTRO_POP: movie.setSpeed(100)
        return movie

    def switch_action(self, action_name, force_reset=False):
        if self.action_state == action_name and not force_reset: return
        self.action_state = action_name
        if action_name not in self.movies: return
        self.current_movie = self.movies[action_name]
        if self.current_movie.isValid():
            if force_reset: self.current_movie.stop()
            self.current_movie.start()
        self.action_timer = 0

    def start_game(self):
        self.game_active = True
        self.is_intro = False
        self.is_dragging = False
        self.is_bored = False
        self.is_stuck = False
        self.is_falling = False
        
        self.old_pos = self.pos()
        screen_rect = QApplication.primaryScreen().availableGeometry()
        
        self.setFixedSize(GAME_WIDTH, GAME_HEIGHT)
        new_x = max(0, (screen_rect.width() - GAME_WIDTH) // 2)
        new_y = max(0, (screen_rect.height() - GAME_HEIGHT) // 2)
        self.move(new_x, new_y)
        
        self.game_score = 0
        self.game_speed = 4.0
        self.game_obstacles.clear()
        self.game_pet_x = (GAME_WIDTH - GAME_PET_SIZE) // 2
        
        self.switch_action('game')
        self.game_timer.start(16)
        self.play_sound(SND_HAPPY)
        self.update()

    def update_game_logic(self):
        if not self.game_active: return
        
        if self.action_state != 'game':
            self.action_state = 'game'
            self.current_movie = self.movies['game']
            self.current_movie.start()

        self.game_speed += 0.001
        self.game_score += 1

        if random.random() < 0.04: 
            start_x = random.randint(20, GAME_WIDTH - 40)
            self.game_obstacles.append({'x': start_x, 'y': -30, 'w': 30, 'h': 25})

        pet_rect = QRectF(self.game_pet_x + 5, GAME_HEIGHT - 50, GAME_PET_SIZE - 10, 50) 
        
        for obs in self.game_obstacles[:]:
            obs['y'] += self.game_speed
            obs_rect = QRectF(obs['x'], obs['y'], obs['w'], obs['h'])
            if pet_rect.intersects(obs_rect):
                self.play_sound(SND_FALL)
                self.end_game()
                return
            if obs['y'] > GAME_HEIGHT:
                self.game_obstacles.remove(obs)
                self.game_score += 10 
        
        mouse_pos = self.cursor().pos()
        local_mouse_x = mouse_pos.x() - self.x()
        target_x = local_mouse_x - GAME_PET_SIZE // 2
        self.game_pet_x += (target_x - self.game_pet_x) * 0.3
        self.game_pet_x = max(0, min(self.game_pet_x, GAME_WIDTH - GAME_PET_SIZE))
        self.update()

    def end_game(self):
        self.game_active = False
        self.game_timer.stop() 
        try: winsound.PlaySound(None, winsound.SND_PURGE) 
        except Exception: pass
        self.switch_action('wave') 
        self.setFixedSize(PET_SIZE, PET_SIZE)
        self.move(self.old_pos)
        QTimer.singleShot(2000, lambda: self.switch_action('idle'))

    def start_2048(self):
        self.game2048_active = True
        self.is_intro = False
        self.is_dragging = False
        self.is_bored = False
        self.is_stuck = False
        self.is_falling = False
        self.is_sliding = False
        
        self.old_pos_2048 = self.pos()
        screen_rect = QApplication.primaryScreen().availableGeometry()
        
        self.setFixedSize(GAME_2048_SIZE, GAME_2048_SIZE)
        new_x = max(0, (screen_rect.width() - GAME_2048_SIZE) // 2)
        new_y = max(0, (screen_rect.height() - GAME_2048_SIZE) // 2)
        self.move(new_x, new_y)
        
        self.grid_2048 = [[0]*4 for _ in range(4)]
        self.score_2048 = 0
        self.add_new_tile()
        self.add_new_tile()
        
        self.switch_action('game2048')
        self.play_sound(SND_HAPPY)
        self.update()

    def add_new_tile(self):
        empty_cells = [(r, c) for r in range(4) for c in range(4) if self.grid_2048[r][c] == 0]
        if empty_cells:
            r, c = random.choice(empty_cells)
            self.grid_2048[r][c] = 2 if random.random() < 0.9 else 4

    def move_2048(self, direction):
        moved = False
        if direction in [1, 2]:
            for c in range(4):
                col = [self.grid_2048[r][c] for r in range(4) if self.grid_2048[r][c] != 0]
                if direction == 2: col.reverse()
                for i in range(len(col) - 1):
                    if col[i] == col[i+1]:
                        col[i] *= 2
                        self.score_2048 += col[i]
                        col[i+1] = 0
                col = [x for x in col if x != 0]
                if direction == 2: col.reverse()
                col += [0] * (4 - len(col))
                for r in range(4):
                    if self.grid_2048[r][c] != col[r]:
                        self.grid_2048[r][c] = col[r]
                        moved = True
        else:
            for r in range(4):
                row = [self.grid_2048[r][c] for c in range(4) if self.grid_2048[r][c] != 0]
                if direction == 4: row.reverse()
                for i in range(len(row) - 1):
                    if row[i] == row[i+1]:
                        row[i] *= 2
                        self.score_2048 += row[i]
                        row[i+1] = 0
                row = [x for x in row if x != 0]
                if direction == 4: row.reverse()
                row += [0] * (4 - len(row))
                for c in range(4):
                    if self.grid_2048[r][c] != row[c]:
                        self.grid_2048[r][c] = row[c]
                        moved = True

        if moved:
            self.add_new_tile()
            self.play_sound(SND_CLICK)
            self.update()
            self.check_game_over()

    def check_game_over(self):
        if any(0 in row for row in self.grid_2048):
            return False
        for r in range(4):
            for c in range(4):
                if r < 3 and self.grid_2048[r][c] == self.grid_2048[r+1][c]: return False
                if c < 3 and self.grid_2048[r][c] == self.grid_2048[r][c+1]: return False
        
        self.switch_action('wave')
        self.play_sound(SND_FALL)
        return True

    def end_2048(self):
        self.game2048_active = False
        self.is_sliding = False
        self.switch_action('idle')
        self.setFixedSize(PET_SIZE, PET_SIZE)
        self.move(self.old_pos_2048)

    def update_logic(self):
        if self.game_active or self.game2048_active:
            self.update()
            return
            
        self.action_timer += 1
        if self.is_landing_lock:
            self.landing_timer -= 1
            if self.landing_timer <= 0: self.is_landing_lock = False

        current_mouse_global = self.cursor().pos()
        current_time = QTime.currentTime()

        mouse_moved = (current_mouse_global != self.last_mouse_global_pos)
        if mouse_moved:
            self.last_mouse_global_pos = current_mouse_global
            self.last_mouse_move_time = current_time
            if self.manual_override is not None: self.manual_override = None
            if not self.is_stuck: self.is_hovering_mode = False

        ms_since_last_move = self.last_mouse_move_time.msecsTo(current_time)

        if self.is_intro:
            self.update()
            return

        if self.is_shocking:
            self.shock_timer += 16
            if self.shock_timer >= SHOCK_DURATION_MS:
                self.is_shocking = False
                self.shock_timer = 0
                self.manual_override = None
                self.switch_action('idle')
            self.update()
            return

        if self.manual_override is not None:
            if self.action_state != self.manual_override:
                self.switch_action(self.manual_override, force_reset=True)
            self.update()
            return

        if self.is_dragging:
            self.switch_action('drag')
            self.update()
            return

        if self.is_stuck:
            screen_geo = QApplication.primaryScreen().geometry()
            if self.stuck_edge == 'left': 
                self.move(screen_geo.left(), self.y())
            elif self.stuck_edge == 'right':
                self.move(screen_geo.right() - self.width() + 1, self.y())
            self.switch_action('shout')
            self.update()
            return

        if self.is_hovering_mode:
            self.switch_action('run')
            self.hover_time_elapsed += 16
            if self.hover_time_elapsed >= HOVER_IDLE_MS:
                self.is_hovering_mode = False
                self.is_falling = True
                self.vy = 0
                self.vx = 0
            self.update()
            return

        if ms_since_last_move > BORED_TRIGGER_MS and not self.is_bored:
            self.is_bored = True
            self.is_falling = False
            self.is_eyes_mode_lock = False
            self.switch_action('idle')
            self.update()
            return
        if self.is_bored:
            self.update()
            return

        if mouse_moved and self.is_bored:
            self.is_bored = False
            self.switch_action('idle')

        screen_rect = QApplication.primaryScreen().availableGeometry()
        pet_center = self.frameGeometry().center()
        dx = pet_center.x() - current_mouse_global.x()
        dy = pet_center.y() - current_mouse_global.y()
        distance_to_mouse = math.hypot(dx, dy)

        if dx > 3: self.need_flip = False
        elif dx < -3: self.need_flip = True

        if self.follow_mode == 'eyes':
            self.is_eyes_mode_lock = True
            self.is_falling = False
            self.vx = 0
            self.vy = 0
            self.switch_action('eyes')
            self.update()
            return

        self.is_eyes_mode_lock = False
        if self.follow_mode == 'body' and not self.is_dragging:
            if distance_to_mouse > STOP_DISTANCE and not self.is_falling:
                self.switch_action('run')
                dir_x = -dx / distance_to_mouse if distance_to_mouse > 1 else 0
                dir_y = -dy / distance_to_mouse if distance_to_mouse > 1 else 0
                move_x = max(-25, min(dir_x * FOLLOW_SPEED * 20, 25))
                move_y = max(-25, min(dir_y * FOLLOW_SPEED * 20, 25))
                new_x = max(0, min(self.x() + int(move_x), screen_rect.width() - self.width()))
                new_y = max(0, min(self.y() + int(move_y), screen_rect.height() - self.height()))
                self.move(new_x, new_y)
            elif distance_to_mouse <= STOP_DISTANCE and not self.is_falling:
                self.is_hovering_mode = True
                self.hover_time_elapsed = 0
                self.switch_action('run')
                self.update()
                return
            else:
                self.handle_fall_physics(screen_rect)
                if not self.is_landing_lock and not self.is_falling:
                    self.handle_idle_behavior()
        self.update()

    def handle_idle_behavior(self):
        if self.action_state == 'run':
            self.switch_action('idle')
            return
        if self.action_state == 'wave' and self.action_timer > 60:
            self.switch_action('idle')
            return
        if self.action_state not in ['idle', 'wave', 'run']:
            self.switch_action('idle')
            return
        mouse_idle_time = self.last_mouse_move_time.msecsTo(QTime.currentTime())
        if mouse_idle_time > 1500 and not self.is_bored:
            if self.action_state == 'idle' and self.action_timer > 180:
                if random.random() < 0.3:
                    self.switch_action('wave')
                    self.play_sound(SND_HAPPY)

    def handle_fall_physics(self, screen_rect):
        if self.is_eyes_mode_lock: return
        if self.is_falling or self.y() < screen_rect.height() - self.height():
            self.is_falling = True
            if not self.has_played_fall_sound and self.vy > 0:
                self.play_sound(SND_FALL)
                self.has_played_fall_sound = True

            self.vy += self.gravity
            self.vx *= 0.99
            self.vy *= 0.99
            new_x = self.x() + int(self.vx)
            new_y = self.y() + int(self.vy)

            if new_y > screen_rect.height() - self.height():
                new_y = screen_rect.height() - self.height()
                self.vy = -self.vy * self.bounce_factor
                self.vx *= 0.8
                if abs(self.vy) < 1.0:
                    self.vy = 0
                    self.is_falling = False
                    self.has_played_fall_sound = False 
                    self.is_landing_lock = True
                    self.landing_timer = 20
                    self.switch_action('idle')
            if new_x < 0:
                new_x = 0
                self.vx = -self.vx * self.bounce_factor
            elif new_x > screen_rect.width() - self.width():
                new_x = screen_rect.width() - self.width()
                self.vx = -self.vx * self.bounce_factor
            self.move(new_x, new_y)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        if self.game_active:
            painter.setBrush(QColor(25, 30, 40, 220))
            painter.setPen(QPen(QColor(255, 255, 255, 80), 2))
            painter.drawRoundedRect(0, 0, GAME_WIDTH - 2, GAME_HEIGHT - 2, 15, 15)

            painter.setPen(QPen(QColor(255, 255, 255, 100), 4, Qt.PenStyle.DashLine))
            offset = int(self.action_timer * self.game_speed / 2) % 60
            painter.drawLine(15, 0, 15, GAME_HEIGHT)
            painter.drawLine(GAME_WIDTH - 15, 0, GAME_WIDTH - 15, GAME_HEIGHT)
            for y in range(-60, GAME_HEIGHT, 60):
                painter.drawLine(GAME_WIDTH // 2, y + offset, GAME_WIDTH // 2, y + 30 + offset)

        elif self.game2048_active:
            painter.setBrush(QColor(250, 248, 239, 245)) 
            painter.setPen(QPen(QColor(187, 173, 160), 4))
            painter.drawRoundedRect(0, 0, GAME_2048_SIZE - 2, GAME_2048_SIZE - 2, 10, 10)
            
            painter.setPen(QColor(119, 110, 101))
            painter.setFont(QFont("Microsoft YaHei", 18, QFont.Weight.Bold))
            painter.drawText(15, 35, "2048")
            
            painter.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Bold))
            painter.drawText(GAME_2048_SIZE - 170, 32, f"得分: {self.score_2048}")
            
            exit_rect = QRectF(GAME_2048_SIZE - 45, 15, 30, 24)
            painter.setBrush(QColor(246, 124, 95))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(exit_rect, 6, 6)
            painter.setPen(QColor(255, 255, 255))
            painter.setFont(QFont("Microsoft YaHei", 10, QFont.Weight.Bold))
            painter.drawText(exit_rect, Qt.AlignmentFlag.AlignCenter, "✕")

            padding = 12          
            header_height = 55    
            spacing = 6           
            
            available_width = GAME_2048_SIZE - (padding * 2) - (spacing * 3)
            available_height = GAME_2048_SIZE - header_height - padding - (spacing * 3)
            
            cell_size = min(available_width // 4, available_height // 4)
            
            start_x = (GAME_2048_SIZE - (cell_size * 4 + spacing * 3)) // 2
            start_y = header_height + (available_height - (cell_size * 4 + spacing * 3)) // 2

            for r in range(4):
                for c in range(4):
                    val = self.grid_2048[r][c]
                    x = start_x + c * (cell_size + spacing)
                    y = start_y + r * (cell_size + spacing)
                    
                    painter.setBrush(QColor(205, 193, 180) if val == 0 else QColor(238, 228, 218))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.drawRoundedRect(x, y, cell_size, cell_size, 6, 6)
                    
                    if val > 0:
                        if val in self.tile_images:
                            painter.save()
                            path = QPainterPath()
                            path.addRoundedRect(QRectF(x, y, cell_size, cell_size), 6, 6)
                            painter.setClipPath(path)
                            scaled_img = self.tile_images[val].scaled(cell_size, cell_size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
                            painter.drawPixmap(int(x), int(y), scaled_img)
                            painter.restore()
                        else:
                            painter.setPen(QColor(119, 110, 101))
                            font_size = int(cell_size * 0.35) if val < 100 else (int(cell_size * 0.28) if val < 1000 else int(cell_size * 0.22))
                            painter.setFont(QFont("Microsoft YaHei", font_size, QFont.Weight.Bold))
                            painter.drawText(QRectF(x, y, cell_size, cell_size), Qt.AlignmentFlag.AlignCenter, str(val))

        movie_to_draw = self.movies['game'] if self.game_active else self.current_movie
        
        if movie_to_draw.isValid() and not self.game2048_active:
            current_frame = movie_to_draw.currentPixmap()
            if not current_frame.isNull():
                painter.save()
                
                if self.game_active:
                    x = int(self.game_pet_x)
                    y = GAME_HEIGHT - GAME_PET_SIZE 
                else:
                    paint_flip = self.need_flip
                    
                    if self.action_state in ['cute', 'shock', 'angry', 'idle']:
                        paint_flip = False
                    elif self.action_state == 'eyes': 
                        paint_flip = not paint_flip

                    if paint_flip:
                        painter.translate(self.width(), 0)
                        painter.scale(-1, 1)
                        
                    x = (self.width() - current_frame.width()) // 2
                    y = (self.height() - current_frame.height()) // 2
                    if self.action_state in ['idle', 'eyes', 'intro_dog', 'intro_pop']:
                        y = self.height() - current_frame.height()
                
                painter.drawPixmap(x, y, current_frame)
                painter.restore()

        if self.game_active:
            for obs in self.game_obstacles:
                painter.setBrush(QColor(255, 80, 0)) 
                painter.setPen(QPen(QColor(255, 255, 255), 2))
                painter.drawRoundedRect(QRectF(obs['x'], obs['y'], obs['w'], obs['h']), 8, 8)
                painter.setPen(QPen(QColor(255, 255, 255, 100), 2))
                painter.drawLine(int(obs['x'] + 5), int(obs['y'] + 12), int(obs['x'] + obs['w'] - 5), int(obs['y'] + 12))

            painter.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
            painter.setPen(QColor(0, 0, 0))
            painter.drawText(21, 41, f"得分: {self.game_score}")
            painter.drawText(21, 71, f"速度: {self.game_speed:.1f}")
            painter.setPen(QColor(255, 255, 255))
            painter.drawText(20, 40, f"得分: {self.game_score}")
            painter.drawText(20, 70, f"速度: {self.game_speed:.1f}")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self.game_active:
                return 
            
            if self.game2048_active:
                click_x = event.position().x() 
                click_y = event.position().y()
                if (GAME_2048_SIZE - 45 <= click_x <= GAME_2048_SIZE - 15) and (15 <= click_y <= 39):
                    self.end_2048()
                    return
                
                self.drag_start_pos = event.globalPosition().toPoint()
                self.is_sliding = True
                return

            if self.is_intro: self.is_intro = False
            self.is_dragging = True
            self.is_hovering_mode = False
            self.is_falling = False
            self.is_landing_lock = False
            self.is_eyes_mode_lock = False
            self.play_sound(SND_SHOCK if self.is_bored else SND_DRAG)
            self.drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.vx = random.uniform(-3, 3)
            self.vy = random.uniform(-5, -2)
            if self.movies['drag'].isValid(): self.movies['drag'].start()
            if self.is_stuck:
                self.is_stuck = False
                self.stuck_edge = None
                self.manual_override = None
                self.switch_action('sweat', force_reset=True)
                event.accept()
                return
            if self.is_shocking:
                event.accept()
                return
            self.manual_override = None
            if self.is_bored:
                self.is_bored = False
                self.switch_action('shock', force_reset=True)
                self.is_shocking = True
                self.shock_timer = 0
                self.manual_override = 'shock'
            else:
                self.switch_action('sweat', force_reset=True)
            event.accept()

    def mouseMoveEvent(self, event):
        if self.game_active:
            return
        if self.game2048_active:
            return
        if self.is_dragging and event.buttons() == Qt.MouseButton.LeftButton:
            new_pos = event.globalPosition().toPoint() - self.drag_pos
            self.move(new_pos)
            self.vx = event.globalPosition().toPoint().x() - self.x()
            self.vy = event.globalPosition().toPoint().y() - self.y()
            event.accept()

    def mouseReleaseEvent(self, event):
        if self.game2048_active:
            if event.button() == Qt.MouseButton.LeftButton and self.is_sliding:
                end_pos = event.position().toPoint()
                start_pos = self.mapFromGlobal(self.drag_start_pos)
                
                dx = end_pos.x() - start_pos.x()
                dy = end_pos.y() - start_pos.y()
                
                if max(abs(dx), abs(dy)) > 30:
                    if abs(dx) > abs(dy):
                        if dx > 0: self.move_2048(4) 
                        else: self.move_2048(3) 
                    else:
                        if dy > 0: self.move_2048(2) 
                        else: self.move_2048(1) 
                self.is_sliding = False
                self.drag_start_pos = None
            return

        if self.game_active:
            return
            
        if event.button() == Qt.MouseButton.LeftButton:
            self.is_dragging = False
            if self.follow_mode != 'eyes':
                self.is_falling = True
                self.has_played_fall_sound = False
                
            screen_geo = QApplication.primaryScreen().geometry()
            margin = 10
            
            if self.x() <= screen_geo.left() + margin:
                self.is_stuck = True
                self.stuck_edge = 'left'
                self.move(screen_geo.left(), self.y())
                self.need_flip = True
            elif self.x() + self.width() >= screen_geo.right() - margin:
                self.is_stuck = True
                self.stuck_edge = 'right'
                self.move(screen_geo.right() - self.width() + 1, self.y())
                self.need_flip = False
            else:
                self.is_stuck = False
                self.stuck_edge = None
                
            if self.is_stuck:
                self.vy = 0
                self.vx = 0
                self.is_falling = False
                self.is_bored = False
                self.is_landing_lock = False
                self.is_eyes_mode_lock = False
                self.manual_override = None
                self.switch_action('shout')
                self.play_sound(SND_STUCK)
            event.accept()

    def contextMenuEvent(self, event):
        if self.game_active: return 
        
        if self.game2048_active:
            menu = QMenu(self)
            menu.setStyleSheet("""
                QMenu { background-color: rgba(40, 40, 230, 230); color: white; border: 1px solid #555; border-radius: 8px; padding: 6px; font-family: 'Microsoft YaHei', sans-serif; font-size: 13px; }
                QMenu::item { padding: 6px 24px 6px 24px; border-radius: 4px; }
                QMenu::item:selected { background-color: #0078D7; }
            """)
            action_exit_game = QAction("退出 2048", self)
            action_exit_game.triggered.connect(self.end_2048)
            menu.addAction(action_exit_game)
            menu.exec(event.globalPos())
            return
            
        if self.is_intro:
            self.is_intro = False
            self.switch_action('idle')
            
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background-color: rgba(40, 40, 230, 230); color: white; border: 1px solid #555; border-radius: 8px; padding: 6px; font-family: 'Microsoft YaHei', sans-serif; font-size: 13px; }
            QMenu::item { padding: 6px 24px 6px 24px; border-radius: 4px; }
            QMenu::item:selected { background-color: #0078D7; }
            QMenu::separator { height: 1px; background: #555; margin: 4px 10px; }
        """)

        action_2048 = QAction("🧩 启动 2048", self)
        action_2048.triggered.connect(self.start_2048)
        menu.addAction(action_2048)

        action_game = QAction("🏎️ 启动飙车", self)
        action_game.triggered.connect(self.start_game)
        menu.addAction(action_game)
        menu.addSeparator()

        action_eyes = QAction("仅视线跟随", self, checkable=True)
        action_eyes.setChecked(self.follow_mode == 'eyes')
        action_eyes.triggered.connect(lambda: self.set_follow_mode('eyes'))
        action_body = QAction("身体跟随鼠标", self, checkable=True)
        action_body.setChecked(self.follow_mode == 'body')
        action_body.triggered.connect(lambda: self.set_follow_mode('body'))
        menu.addAction(action_eyes)
        menu.addAction(action_body)
        menu.addSeparator()
        
        action_preview = QAction("动作预览", self)
        sub_menu = QMenu("动作预览", self)
        sub_menu.setStyleSheet(menu.styleSheet())
        
        actions_map = [
            ("开心", 'wave'), 
            ("流汗", 'sweat'), 
            ("生气", 'angry'),  
            ("卖萌", 'cute')
        ]
        
        for text, state in actions_map:
            act = QAction(text, self)
            if self.manual_override == state:
                act.setCheckable(True)
                act.setChecked(True)
            act.triggered.connect(lambda checked, s=state: self.preview_action(s))
            sub_menu.addAction(act)
            
        action_preview.setMenu(sub_menu)
        menu.addAction(action_preview)
        menu.addSeparator()
        
        action_close = QAction("退出", self)
        action_close.triggered.connect(QApplication.instance().quit)
        menu.addAction(action_close)
        menu.exec(event.globalPos())

    def set_follow_mode(self, mode):
        if self.is_intro: self.is_intro = False
        self.follow_mode = mode
        if mode == 'eyes':
            self.is_eyes_mode_lock = True
            self.is_falling = False
            self.vx = 0
            self.vy = 0
            self.switch_action('eyes')
        else:
            self.is_eyes_mode_lock = False
            self.switch_action('idle')

    def preview_action(self, state):
        if self.is_intro: self.is_intro = False
        self.is_shocking = False
        self.is_bored = False
        self.is_stuck = False
        self.is_landing_lock = False
        self.is_falling = False
        self.is_eyes_mode_lock = False
        if state == 'shock':
            self.manual_override = None
            self.switch_action('shock', force_reset=True)
            self.is_shocking = True
            self.shock_timer = 0
        else:
            self.manual_override = state
            self.switch_action(state, force_reset=True)

    def keyPressEvent(self, event: QKeyEvent):
        if self.game2048_active:
            if event.key() == Qt.Key.Key_Left:
                self.move_2048(3)
            elif event.key() == Qt.Key.Key_Right:
                self.move_2048(4)
            elif event.key() == Qt.Key.Key_Up:
                self.move_2048(1)
            elif event.key() == Qt.Key.Key_Down:
                self.move_2048(2)
            elif event.key() == Qt.Key.Key_Escape:
                self.end_2048()
                
            event.accept()
        else:
            super().keyPressEvent(event)

if __name__ == '__main__':
    app = QApplication(sys.argv)
    pet = DesktopPet()
    pet.show()
    sys.exit(app.exec())