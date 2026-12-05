# -*- coding: utf-8 -*-
"""
Super Pixel Bros —— 橘猫版（纯鼠标操控单文件版）
运行: python main.py
依赖: pygame >= 2.1.0
"""

import array
import json
import math
import os

import pygame

# ============================================================
#                     settings 常量
# ============================================================
TILE = 32
SCREEN_WIDTH = 960
SCREEN_HEIGHT = 640
FPS = 60
FIXED_DT = 1.0 / 60.0
CAMERA_LERP = 0.15

GRAVITY = 2400.0
MAX_FALL_SPEED = 1000.0

WALK_ACCEL = 1200.0
RUN_ACCEL = 1800.0
AIR_ACCEL = 900.0
MAX_WALK = 175.0
MAX_RUN = 300.0
FRICTION = 1600.0
AIR_FRICTION = 200.0

JUMP_VELOCITY = -760.0
JUMP_HOLD_GRAVITY = 0.55
JUMP_CUT = 0.45

# 👇 物理碰撞箱大小：小形态高30，大形态高64（吃蘑菇后物理判定变大）
PLAYER_SMALL_W, PLAYER_SMALL_H = 22, 30
PLAYER_BIG_W, PLAYER_BIG_H = 24, 64
INVULN_TIME = 2.0
STOMP_BOUNCE = -460.0

ENEMY_SPEED = 62.0
SHELL_SPEED = 380.0
FIREBALL_SPEED = 400.0
FIREBALL_BOUNCE = -430.0
FIREBALL_COOLDOWN = 0.35
MAX_FIREBALLS = 2

SCORE_COIN = 200
SCORE_STOMP = 100
SCORE_ITEM = 1000
SCORE_BRICK = 50

LEVEL_TIME = 300

MOUSE_DEADZONE = 60
MOUSE_RUN_THRESHOLD = 200

# ============================================================
#                       save 模块
# ============================================================
SAVE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'save.json')
_SAVE_DEFAULT = {'high_score': 0}


def save_load():
    try:
        with open(SAVE_PATH, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return dict(_SAVE_DEFAULT)
        return {**_SAVE_DEFAULT, **data}
    except Exception:
        return dict(_SAVE_DEFAULT)


def save_write(data):
    try:
        with open(SAVE_PATH, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass


# ============================================================
#                       audio 模块
# ============================================================
SR = 44100


def _envelope(i, n, attack=200, release=600):
    a = min(1.0, i / attack) if attack else 1.0
    r = min(1.0, (n - i) / release) if release else 1.0
    return a * r


def _tone_buffer(segments, volume=0.30, wave='square'):
    buf = array.array('h')
    for freq, dur in segments:
        n = int(SR * dur)
        if freq <= 0:
            for _ in range(n):
                buf.append(0)
                buf.append(0)
            continue
        phase = 0.0
        inc = freq / SR
        for i in range(n):
            phase += inc
            if phase >= 1.0:
                phase -= 1.0
            if wave == 'square':
                v = 1.0 if phase < 0.5 else -1.0
            elif wave == 'triangle':
                v = 4.0 * abs(phase - 0.5) - 1.0
            else:
                v = math.sin(phase * 2 * math.pi)
            env = _envelope(i, n, 120, 500)
            s = int(v * env * volume * 32767)
            s = max(-32768, min(32767, s))
            buf.append(s)
            buf.append(s)
    return buf.tobytes()


def _sweep(f0, f1, dur, volume=0.30, wave='square'):
    n = int(SR * dur)
    buf = array.array('h')
    phase = 0.0
    for i in range(n):
        t = i / n
        freq = f0 + (f1 - f0) * t
        phase += freq / SR
        if phase >= 1.0:
            phase -= 1.0
        if wave == 'square':
            v = 1.0 if phase < 0.5 else -1.0
        else:
            v = math.sin(phase * 2 * math.pi)
        env = _envelope(i, n, 80, n * 0.6)
        s = int(v * env * volume * 32767)
        s = max(-32768, min(32767, s))
        buf.append(s)
        buf.append(s)
    return buf.tobytes()


class Audio:
    def __init__(self):
        self.ok = False
        self.enabled = True
        self.sounds = {}
        self.music_channel = None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(SR, -16, 2, 512)
            self.ok = True
        except pygame.error:
            return
        self._build_sounds()
        self._build_music()

    def _build_sounds(self):
        mk = pygame.mixer.Sound
        self.sounds['jump'] = mk(buffer=_sweep(420, 800, 0.13, 0.30))
        self.sounds['coin'] = mk(buffer=_tone_buffer(
            [(988, 0.06), (1319, 0.14)], volume=0.30))
        self.sounds['stomp'] = mk(buffer=_sweep(320, 90, 0.11, 0.35))
        self.sounds['bump'] = mk(buffer=_sweep(180, 110, 0.07, 0.28))
        self.sounds['brick'] = mk(buffer=_sweep(700, 120, 0.16, 0.32))
        self.sounds['powerup'] = mk(buffer=_tone_buffer(
            [(523, 0.05), (659, 0.05), (784, 0.05), (1047, 0.12)], volume=0.32))
        self.sounds['hurt'] = mk(buffer=_sweep(500, 120, 0.35, 0.35, 'triangle'))
        self.sounds['fire'] = mk(buffer=_sweep(900, 300, 0.10, 0.26))
        self.sounds['kick'] = mk(buffer=_sweep(240, 700, 0.10, 0.30))
        self.sounds['die'] = mk(buffer=_tone_buffer(
            [(523, 0.12), (392, 0.12), (330, 0.12), (196, 0.35)], volume=0.35))
        self.sounds['clear'] = mk(buffer=_tone_buffer(
            [(523, 0.12), (659, 0.12), (784, 0.12), (1047, 0.30)], volume=0.35))
        self.sounds['pause'] = mk(buffer=_tone_buffer(
            [(660, 0.06), (880, 0.06)], volume=0.24))
        self.sounds['click'] = mk(buffer=_sweep(700, 1000, 0.05, 0.24))

    def _build_music(self):
        N = {
            'C4': 261.63, 'D4': 293.66, 'E4': 329.63, 'F4': 349.23,
            'G4': 392.00, 'A4': 440.00, 'B4': 493.88,
            'C5': 523.25, 'D5': 587.33, 'E5': 659.25, 'G5': 783.99,
        }
        beat = 0.135
        melody = [
            ('E5', 1), ('E5', 1), (0, 1), ('E5', 1),
            (0, 1), ('C5', 1), ('E5', 1), ('G5', 2),
            (0, 2), ('G4', 2), (0, 2),
            ('C5', 2), (0, 1), ('G4', 1), (0, 1), ('E4', 1),
            (0, 1), ('A4', 1), ('B4', 1), ('A4', 1), ('G4', 1),
            ('E5', 1), ('G5', 1), ('E5', 1), ('C5', 1),
            ('D5', 1), ('B4', 1), (0, 2),
        ]
        segs = []
        for name, length in melody:
            freq = N.get(name, 0) if name else 0
            segs.append((freq, length * beat))
        try:
            buf = _tone_buffer(segs, volume=0.10, wave='triangle')
            self.sounds['music'] = pygame.mixer.Sound(buffer=buf)
        except Exception:
            pass

    def play(self, name):
        if not self.ok or not self.enabled:
            return
        s = self.sounds.get(name)
        if s:
            s.play()

    def play_music(self):
        if not self.ok or not self.enabled:
            return
        s = self.sounds.get('music')
        if s:
            if self.music_channel is None:
                self.music_channel = pygame.mixer.Channel(1)
            self.music_channel.play(s, loops=-1)

    def stop_music(self):
        if self.music_channel:
            self.music_channel.stop()

    def toggle(self):
        self.enabled = not self.enabled
        if not self.enabled:
            self.stop_music()
        else:
            self.play_music()


# ============================================================
#                       assets 模块 (猫咪图片加载)
# ============================================================
RED = (229, 37, 33)
WHITE = (255, 255, 255)
BLACK = (20, 20, 20)
YELLOW = (250, 214, 56)
ORANGE = (240, 140, 30)
GREEN = (60, 180, 70)
DARK_GREEN = (24, 110, 40)

_A_CACHE = {}
_CAT_IMG = None


def _load_cat_image():
    """加载玩家提供的猫咪图片，并去除白色背景"""
    global _CAT_IMG
    if _CAT_IMG is not None:
        return _CAT_IMG

    # 这里的名字必须和你的图片名字一模一样
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cat.png')

    if not os.path.exists(path):
        print("【警告】未找到图片，使用默认橘猫代替玩家！请确保图片存在于同一目录。")
        surf = pygame.Surface((40, 40), pygame.SRCALPHA)
        pygame.draw.rect(surf, (250, 140, 50), (0, 0, 40, 40))
        pygame.draw.rect(surf, (0, 0, 0), (0, 0, 40, 40), 2)
        _CAT_IMG = surf
        return _CAT_IMG

    try:
        img = pygame.image.load(path).convert_alpha()
        # 简易去白底 (由于原图自带白底，我们将其变为透明)
        w, h = img.get_size()
        for y in range(h):
            for x in range(w):
                c = img.get_at((x, y))
                if c.r > 240 and c.g > 240 and c.b > 240:
                    img.set_at((x, y), (0, 0, 0, 0))
        _CAT_IMG = img
    except Exception as e:
        print(f"【错误】加载图片失败: {e}")
        _CAT_IMG = pygame.Surface((40, 40), pygame.SRCALPHA)
        pygame.draw.rect(_CAT_IMG, (255, 0, 0), (0, 0, 40, 40))
    return _CAT_IMG


def get_player_sprite(power, facing, frame):
    """获取猫咪玩家贴图"""
    base_img = _load_cat_image()
    orig_w, orig_h = base_img.get_size()

    # 👇 视觉图片高度：小形态38，大形态95（吃蘑菇后视觉上明显变大）
    if power == 'small':
        target_h = 38  # 小形态高度
    else:
        target_h = 95  # 大/火焰形态高度

    # 保持宽高比缩放
    scale = target_h / orig_h
    target_w = int(orig_w * scale)
    img = pygame.transform.smoothscale(base_img, (target_w, target_h))

    # 如果是火焰形态，加上一层发红的滤镜
    if power == 'fire':
        tint = pygame.Surface(img.get_size(), pygame.SRCALPHA)
        # 叠加红色发光效果
        tint.fill((255, 100, 100, 120))
        img = img.copy()
        img.blit(tint, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

    # 根据朝向水平翻转
    if facing < 0:
        img = pygame.transform.flip(img, True, False)
    return img


def player_sprite_offset(power, rect):
    """计算猫咪图片相对于碰撞箱的偏移，让猫脚贴地并水平居中"""
    img = get_player_sprite(power, 1, 0)  # 获取不翻转的图来拿尺寸
    # 水平居中，底边对齐碰撞箱底边
    ox = rect.width // 2 - img.get_width() // 2
    oy = rect.height - img.get_height()
    return ox, oy


def _goomba(frame):
    key = ('goomba', frame)
    if key in _A_CACHE:
        return _A_CACHE[key]
    s = pygame.Surface((28, 28), pygame.SRCALPHA)
    pygame.draw.ellipse(s, (150, 90, 40), (1, 2, 26, 22))
    pygame.draw.ellipse(s, (110, 60, 24), (1, 2, 26, 22), 2)
    pygame.draw.rect(s, WHITE, (8, 9, 5, 7))
    pygame.draw.rect(s, WHITE, (15, 9, 5, 7))
    pygame.draw.rect(s, BLACK, (10, 11, 3, 5))
    pygame.draw.rect(s, BLACK, (15, 11, 3, 5))
    pygame.draw.rect(s, (60, 30, 10), (7, 7, 7, 3))
    pygame.draw.rect(s, (60, 30, 10), (14, 7, 7, 3))
    if frame == 0:
        pygame.draw.rect(s, (60, 30, 10), (0, 23, 11, 5))
        pygame.draw.rect(s, (60, 30, 10), (17, 23, 11, 5))
    else:
        pygame.draw.rect(s, (60, 30, 10), (4, 23, 11, 5))
        pygame.draw.rect(s, (60, 30, 10), (13, 23, 11, 5))
    _A_CACHE[key] = s
    return s


def _koopa(frame, state):
    key = ('koopa', frame, state)
    if key in _A_CACHE:
        return _A_CACHE[key]
    if state == 'shell':
        s = pygame.Surface((28, 24), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (30, 150, 60), (0, 0, 28, 24))
        pygame.draw.ellipse(s, (20, 100, 40), (0, 0, 28, 24), 3)
        pygame.draw.ellipse(s, (200, 240, 160), (6, 5, 16, 12), 2)
        _A_CACHE[key] = s
        return s
    s = pygame.Surface((28, 32), pygame.SRCALPHA)
    pygame.draw.ellipse(s, (30, 150, 60), (1, 8, 26, 20))
    pygame.draw.ellipse(s, (20, 100, 40), (1, 8, 26, 20), 2)
    pygame.draw.circle(s, (240, 220, 130), (22, 8), 7)
    pygame.draw.circle(s, (20, 100, 40), (22, 8), 7, 1)
    pygame.draw.rect(s, BLACK, (24, 5, 3, 4))
    if frame == 0:
        pygame.draw.rect(s, (240, 200, 60), (4, 27, 8, 5))
        pygame.draw.rect(s, (240, 200, 60), (16, 27, 8, 5))
    else:
        pygame.draw.rect(s, (240, 200, 60), (7, 27, 8, 5))
        pygame.draw.rect(s, (240, 200, 60), (13, 27, 8, 5))
    _A_CACHE[key] = s
    return s


def get_enemy_sprite(kind, frame, state='walk'):
    if kind == 'goomba':
        return _goomba(frame)
    return _koopa(frame, state)


def _mushroom_sprite():
    if 'mushroom' in _A_CACHE:
        return _A_CACHE['mushroom']
    s = pygame.Surface((28, 28), pygame.SRCALPHA)
    pygame.draw.ellipse(s, RED, (0, 0, 28, 20))
    pygame.draw.circle(s, WHITE, (8, 8), 4)
    pygame.draw.circle(s, WHITE, (20, 8), 4)
    pygame.draw.circle(s, WHITE, (14, 3), 3)
    pygame.draw.rect(s, (250, 230, 190), (6, 18, 16, 10))
    pygame.draw.rect(s, (180, 140, 90), (6, 18, 16, 10), 1)
    _A_CACHE['mushroom'] = s
    return s


def _flower_sprite(frame):
    key = ('flower', frame)
    if key in _A_CACHE:
        return _A_CACHE[key]
    s = pygame.Surface((28, 28), pygame.SRCALPHA)
    pygame.draw.rect(s, GREEN, (12, 16, 4, 12))
    pygame.draw.ellipse(s, (60, 200, 60), (2, 20, 10, 6))
    pygame.draw.ellipse(s, (60, 200, 60), (16, 20, 10, 6))
    if frame == 0:
        c1, c2 = ORANGE, YELLOW
    else:
        c1, c2 = YELLOW, ORANGE
    pygame.draw.circle(s, c1, (14, 10), 10)
    pygame.draw.circle(s, c2, (14, 10), 6)
    pygame.draw.circle(s, WHITE, (14, 10), 3)
    _A_CACHE[key] = s
    return s


def _fireball_sprite(frame):
    key = ('fire', frame)
    if key in _A_CACHE:
        return _A_CACHE[key]
    s = pygame.Surface((14, 14), pygame.SRCALPHA)
    pygame.draw.circle(s, ORANGE, (7, 7), 7)
    pygame.draw.circle(s, YELLOW, (7 + (1 if frame else -1), 7), 4)
    pygame.draw.circle(s, WHITE, (7, 7), 2)
    _A_CACHE[key] = s
    return s


def _coin_sprite(frame):
    key = ('coin', frame)
    if key in _A_CACHE:
        return _A_CACHE[key]
    s = pygame.Surface((24, 30), pygame.SRCALPHA)
    w = [10, 6, 2, 6][frame % 4]
    x = (24 - w) // 2
    pygame.draw.ellipse(s, YELLOW, (x, 0, max(w, 2), 30))
    pygame.draw.ellipse(s, (200, 150, 20), (x, 0, max(w, 2), 30), 1)
    _A_CACHE[key] = s
    return s


def get_item_sprite(kind, frame=0):
    if kind == 'mushroom':
        return _mushroom_sprite()
    if kind == 'flower':
        return _flower_sprite(frame)
    if kind == 'fireball':
        return _fireball_sprite(frame)
    return _coin_sprite(frame)


def get_coin_sprite(frame):
    return _coin_sprite(frame)


# ============================================================
#                       tile 模块
# ============================================================
EMPTY = '.'
GROUND = 'X'
BRICK = 'B'
QUESTION = '?'
SOLID = 'S'
PIPE = 'P'
COIN = 'C'
USED = 'U'
FLAG = 'F'

SOLID_TYPES = frozenset({GROUND, BRICK, QUESTION, SOLID, PIPE, USED})

TILE_SURF = {}


def _make_ground():
    s = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
    s.fill((196, 116, 60))
    pygame.draw.rect(s, (150, 80, 36), (0, 0, TILE, 3))
    pygame.draw.rect(s, (150, 80, 36), (0, TILE - 3, TILE, 3))
    for i in range(0, TILE, 10):
        pygame.draw.rect(s, (168, 96, 46), (i, 7, 5, 5))
        pygame.draw.rect(s, (168, 96, 46), (i + 5, 19, 5, 5))
    return s


def _make_brick():
    s = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
    s.fill((190, 90, 50))
    for y in range(0, TILE, 8):
        pygame.draw.rect(s, (120, 50, 26), (0, y, TILE, 2))
    off = 0
    for y in range(0, TILE, 8):
        for x in range(off, TILE, 16):
            pygame.draw.rect(s, (120, 50, 26), (x, y, 2, 8))
        off = 8 if off == 0 else 0
    return s


def _make_question():
    s = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
    s.fill((224, 152, 40))
    pygame.draw.rect(s, (255, 210, 110), (0, 0, TILE, TILE), 2)
    pygame.draw.rect(s, (140, 84, 16), (0, 0, TILE, TILE), 1)
    for x, y, w, h in [(10, 6, 12, 4), (18, 10, 4, 4),
                       (14, 14, 8, 4), (14, 18, 4, 4), (14, 24, 4, 4)]:
        pygame.draw.rect(s, (255, 255, 255), (x, y, w, h))
    return s


def _make_used():
    s = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
    s.fill((150, 100, 50))
    pygame.draw.rect(s, (110, 70, 30), (0, 0, TILE, TILE), 3)
    return s


def _make_solid():
    s = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
    s.fill((120, 120, 132))
    pygame.draw.rect(s, (170, 170, 182), (0, 0, TILE, 4))
    pygame.draw.rect(s, (80, 80, 92), (0, TILE - 4, TILE, 4))
    pygame.draw.rect(s, (80, 80, 92), (0, 0, 4, TILE))
    pygame.draw.rect(s, (170, 170, 182), (TILE - 4, 0, 4, TILE))
    return s


def _make_pipe(rim):
    s = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
    s.fill((46, 168, 70))
    pygame.draw.rect(s, (110, 230, 130), (3, 0, 6, TILE))
    pygame.draw.rect(s, (20, 100, 40), (TILE - 9, 0, 9, TILE))
    pygame.draw.rect(s, (20, 100, 40), (0, 0, TILE, 2))
    if rim:
        pygame.draw.rect(s, (46, 168, 70), (0, 0, TILE, 10))
        pygame.draw.rect(s, (110, 230, 130), (2, 1, 6, 8))
        pygame.draw.rect(s, (20, 100, 40), (0, 0, TILE, 10), 2)
        pygame.draw.rect(s, (20, 100, 40), (0, 0, 2, 10))
        pygame.draw.rect(s, (20, 100, 40), (TILE - 9, 0, 9, 10))
    return s


def build_tile_surfaces():
    if TILE_SURF:
        return
    TILE_SURF['ground'] = _make_ground()
    TILE_SURF['brick'] = _make_brick()
    TILE_SURF['question'] = _make_question()
    TILE_SURF['used'] = _make_used()
    TILE_SURF['solid'] = _make_solid()
    TILE_SURF['pipe_top'] = _make_pipe(True)
    TILE_SURF['pipe_body'] = _make_pipe(False)


def get_tile_surface(ch, grid=None, tx=0, ty=0):
    if ch == GROUND:
        return TILE_SURF['ground']
    if ch == BRICK:
        return TILE_SURF['brick']
    if ch == QUESTION:
        return TILE_SURF['question']
    if ch == USED:
        return TILE_SURF['used']
    if ch == SOLID:
        return TILE_SURF['solid']
    if ch == PIPE:
        above = grid[ty - 1][tx] if (grid and ty > 0) else EMPTY
        return TILE_SURF['pipe_body'] if above == PIPE else TILE_SURF['pipe_top']
    return None


def is_solid(ch):
    return ch in SOLID_TYPES


# ============================================================
#                       camera 模块
# ============================================================
class Camera:
    def __init__(self):
        self.x = 0.0
        self.y = 0.0

    def reset(self):
        self.x = 0.0

    def update(self, target_rect, level_pixel_width):
        desired = target_rect.centerx - SCREEN_WIDTH * 0.42
        self.x += (desired - self.x) * CAMERA_LERP
        max_x = max(0, level_pixel_width - SCREEN_WIDTH)
        self.x = max(0.0, min(self.x, max_x))


# ============================================================
#                       powerup 模块
# ============================================================
class _Mover:
    def __init__(self, x, y, w, h):
        self.rect = pygame.Rect(x, y, w, h)
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = False
        self.remove = False

    def physics(self, dt, level):
        self.vy = min(self.vy + GRAVITY * dt, MAX_FALL_SPEED)

        self.rect.x += round(self.vx * dt)
        for tx, ty in level.solid_tiles_overlapping(self.rect):
            tr = pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)
            if self.rect.colliderect(tr):
                if self.vx > 0:
                    self.rect.right = tr.left
                elif self.vx < 0:
                    self.rect.left = tr.right
                self.vx = -self.vx
                break

        self.on_ground = False
        self.rect.y += round(self.vy * dt)
        for tx, ty in level.solid_tiles_overlapping(self.rect):
            tr = pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)
            if self.rect.colliderect(tr):
                if self.vy > 0:
                    self.rect.bottom = tr.top
                    self.vy = 0
                    self.on_ground = True
                elif self.vy < 0:
                    self.rect.top = tr.bottom
                    self.vy = 0
                break


class Mushroom(_Mover):
    def __init__(self, x, y):
        super().__init__(x, y, 28, 28)
        self.vx = 90.0
        self.kind = 'mushroom'

    def update(self, dt, level):
        self.physics(dt, level)
        if self.rect.top > level.pixel_height + 200:
            self.remove = True

    def draw(self, surf, cam):
        surf.blit(get_item_sprite('mushroom'),
                  (self.rect.x - cam.x, self.rect.y - cam.y))


class FireFlower(_Mover):
    def __init__(self, x, y):
        super().__init__(x, y, 28, 28)
        self.anim = 0.0
        self.kind = 'flower'

    def update(self, dt, level):
        self.anim += dt
        self.physics(dt, level)

    def draw(self, surf, cam):
        img = get_item_sprite('flower', int(self.anim * 6) % 2)
        surf.blit(img, (self.rect.x - cam.x, self.rect.y - cam.y))


class CoinPop(_Mover):
    def __init__(self, x, y):
        super().__init__(x, y, 24, 30)
        self.vy = -520.0
        self.life = 0.65
        self.anim = 0.0

    def update(self, dt, level):
        self.life -= dt
        self.anim += dt
        self.vy += GRAVITY * dt * 0.7
        self.rect.y += round(self.vy * dt)
        if self.life <= 0:
            self.remove = True

    def draw(self, surf, cam):
        img = get_coin_sprite(int(self.anim * 16) % 4)
        surf.blit(img, (self.rect.x - cam.x, self.rect.y - cam.y))


class Fireball(_Mover):
    def __init__(self, x, y, direction):
        super().__init__(x, y, 14, 14)
        self.vx = FIREBALL_SPEED * direction
        self.vy = 120.0
        self.anim = 0.0
        self.life = 3.0

    def update(self, dt, level):
        self.life -= dt
        self.anim += dt
        self.vy = min(self.vy + GRAVITY * dt * 0.55, MAX_FALL_SPEED)

        self.rect.x += round(self.vx * dt)
        for tx, ty in level.solid_tiles_overlapping(self.rect):
            tr = pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)
            if self.rect.colliderect(tr):
                self.remove = True
                return

        self.rect.y += round(self.vy * dt)
        for tx, ty in level.solid_tiles_overlapping(self.rect):
            tr = pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)
            if self.rect.colliderect(tr):
                if self.vy > 0:
                    self.rect.bottom = tr.top
                    self.vy = FIREBALL_BOUNCE
                else:
                    self.rect.top = tr.bottom
                    self.vy = 0
                break

        if self.life <= 0 or self.rect.top > level.pixel_height + 100:
            self.remove = True

    def draw(self, surf, cam):
        img = get_item_sprite('fireball', int(self.anim * 20) % 2)
        surf.blit(img, (self.rect.x - 1 - cam.x, self.rect.y - 1 - cam.y))


class Debris:
    def __init__(self, x, y, vx, vy):
        self.x = float(x)
        self.y = float(y)
        self.vx = vx
        self.vy = vy
        self.life = 0.8
        self.remove = False

    def update(self, dt):
        self.life -= dt
        self.vy += GRAVITY * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.life <= 0:
            self.remove = True

    def draw(self, surf, cam):
        size = 8 if self.life > 0.4 else 6
        pygame.draw.rect(surf, (190, 90, 50),
                         (int(self.x - cam.x), int(self.y - cam.y), size, size))


# ============================================================
#                       enemy 模块
# ============================================================
class Enemy:
    KIND = 'goomba'

    def __init__(self, x, y):
        self.rect = pygame.Rect(x, y, 28, 28)
        self.vx = -ENEMY_SPEED
        self.vy = 0.0
        self.on_ground = False
        self.alive = True
        self.state = 'walk'
        self.timer = 0.0
        self.anim = 0.0
        self.kind = self.KIND
        self.remove = False

    def update(self, dt, level):
        if self.state == 'squashed':
            self.timer -= dt
            if self.timer <= 0:
                self.remove = True
            return

        self.anim += dt
        if self.state in ('walk', 'shell_moving'):
            self.rect.x += round(self.vx * dt)
            self._collide_x(level)

        self.vy = min(self.vy + GRAVITY * dt, MAX_FALL_SPEED)
        self.rect.y += round(self.vy * dt)
        self._collide_y(level)

        if self.on_ground and self.state == 'walk':
            probe_x = self.rect.right + 2 if self.vx > 0 else self.rect.left - 2
            tx = probe_x // TILE
            ty = (self.rect.bottom + 2) // TILE
            if not level.is_solid(tx, ty):
                self.vx = -self.vx

        if self.rect.top > level.pixel_height + 200:
            self.remove = True

    def _collide_x(self, level):
        for tx, ty in level.solid_tiles_overlapping(self.rect):
            tr = pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)
            if not self.rect.colliderect(tr):
                continue
            if self.vx > 0:
                self.rect.right = tr.left
            elif self.vx < 0:
                self.rect.left = tr.right
            self.vx = -self.vx
            return

    def _collide_y(self, level):
        self.on_ground = False
        for tx, ty in level.solid_tiles_overlapping(self.rect):
            tr = pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)
            if not self.rect.colliderect(tr):
                continue
            if self.vy > 0:
                self.rect.bottom = tr.top
                self.vy = 0
                self.on_ground = True
            elif self.vy < 0:
                self.rect.top = tr.bottom
                self.vy = 0

    def stomp(self, game):
        if self.kind == 'goomba':
            self.state = 'squashed'
            self.timer = 0.45
            self.vx = 0
            game.add_score(SCORE_STOMP)
            game.audio.play('stomp')
        else:
            if self.state == 'walk':
                bottom = self.rect.bottom
                self.rect.height = 24
                self.rect.bottom = bottom
                self.state = 'shell'
                self.vx = 0
                game.add_score(SCORE_STOMP)
                game.audio.play('stomp')
            elif self.state == 'shell':
                self.kick(1 if game.player.rect.centerx < self.rect.centerx else -1, game)
            elif self.state == 'shell_moving':
                self.vx = 0
                self.state = 'shell'
                game.add_score(SCORE_STOMP)
                game.audio.play('stomp')

    def kick(self, direction, game):
        self.state = 'shell_moving'
        self.vx = SHELL_SPEED * (1 if direction >= 0 else -1)
        game.audio.play('kick')

    def hit_by_fireball(self, game):
        self.remove = True
        game.add_score(200)
        game.audio.play('stomp')

    def on_screen(self, cam_x):
        return self.rect.right > cam_x - 120 and self.rect.left < cam_x + SCREEN_WIDTH + 120

    def draw(self, surf, cam):
        if self.state == 'squashed':
            img = get_enemy_sprite(self.kind, 0)
            img = pygame.transform.scale(img, (28, 10))
            surf.blit(img, (self.rect.x - cam.x, self.rect.bottom - 10 - cam.y))
            return
        frame = int(self.anim * 8) % 2
        state = 'shell' if self.state in ('shell', 'shell_moving') else 'walk'
        img = get_enemy_sprite(self.kind, frame, state)
        if self.vx > 0:
            img = pygame.transform.flip(img, True, False)
        surf.blit(img, (self.rect.x - 1 - cam.x, self.rect.bottom - img.get_height() - cam.y))


class Goomba(Enemy):
    KIND = 'goomba'


class Koopa(Enemy):
    KIND = 'koopa'

    def __init__(self, x, y):
        super().__init__(x, y - 4)
        self.rect = pygame.Rect(x, y - 4, 28, 32)


# ============================================================
#                       player 模块 (橘猫替换)
# ============================================================
class Player:
    def __init__(self, x, y):
        self.power = 'small'
        self.rect = pygame.Rect(int(x), int(y), PLAYER_SMALL_W, PLAYER_SMALL_H)
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = False
        self.facing = 1
        self.invuln = 0.0
        self.jump_held = False
        self.anim = 0.0
        self.dead = False
        self.dead_timer = 0.0
        self.platform = None
        self.fire_cooldown = 0.0
        self.control_locked = False

    def update(self, dt, level, game, inp):
        if self.dead:
            self.dead_timer += dt
            if self.dead_timer > 0.5:
                self.vy += GRAVITY * dt
                self.rect.y += round(self.vy * dt)
            return

        if self.invuln > 0:
            self.invuln = max(0.0, self.invuln - dt)
        if self.fire_cooldown > 0:
            self.fire_cooldown -= dt

        if self.control_locked:
            inp = {'left': False, 'right': False, 'run': False,
                   'jump': False, 'jump_pressed': False,
                   'fire_pressed': False, 'fire_direction': self.facing}

        accel = AIR_ACCEL if not self.on_ground else (RUN_ACCEL if inp['run'] else WALK_ACCEL)
        if inp['left'] and not inp['right']:
            self.vx -= accel * dt
            self.facing = -1
        elif inp['right'] and not inp['left']:
            self.vx += accel * dt
            self.facing = 1
        else:
            f = FRICTION if self.on_ground else AIR_FRICTION
            if self.vx > 0:
                self.vx = max(0.0, self.vx - f * dt)
            elif self.vx < 0:
                self.vx = min(0.0, self.vx + f * dt)

        max_speed = MAX_RUN if inp['run'] else MAX_WALK
        if self.vx > max_speed:
            self.vx = max(max_speed, self.vx - FRICTION * dt)
        elif self.vx < -max_speed:
            self.vx = min(-max_speed, self.vx + FRICTION * dt)

        if inp['jump_pressed'] and self.on_ground:
            self.vy = JUMP_VELOCITY
            self.on_ground = False
            self.jump_held = True
            self.platform = None
            game.audio.play('jump')

        if self.jump_held and not inp['jump']:
            if self.vy < 0:
                self.vy *= JUMP_CUT
            self.jump_held = False

        g = GRAVITY
        if self.vy < 0 and inp['jump']:
            g *= JUMP_HOLD_GRAVITY
        self.vy = min(self.vy + g * dt, MAX_FALL_SPEED)

        if inp['fire_pressed'] and self.power == 'fire' and self.fire_cooldown <= 0:
            count = sum(1 for f in game.fireballs if not f.remove)
            if count < MAX_FIREBALLS:
                direction = inp.get('fire_direction', self.facing)
                fx = self.rect.centerx + direction * 12
                fy = self.rect.centery - 4
                game.fireballs.append(Fireball(fx, fy, direction))
                self.fire_cooldown = FIREBALL_COOLDOWN
                game.audio.play('fire')

        self.rect.x += round(self.vx * dt)
        self._collide_x(level)

        self.rect.y += round(self.vy * dt)
        self._collide_y(level, game)

        self._platform_collide(level)

        if abs(self.vx) > 20:
            self.anim += dt * (6 + abs(self.vx) / 40)
        else:
            self.anim = 0.0

        if self.rect.top > level.pixel_height + 100:
            game.kill_player()

    def _collide_x(self, level):
        for tx, ty in level.solid_tiles_overlapping(self.rect):
            tr = pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)
            if not self.rect.colliderect(tr):
                continue
            if self.vx > 0:
                self.rect.right = tr.left
            elif self.vx < 0:
                self.rect.left = tr.right
            self.vx = 0.0

    def _collide_y(self, level, game):
        self.on_ground = False
        for tx, ty in level.solid_tiles_overlapping(self.rect):
            tr = pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)
            if not self.rect.colliderect(tr):
                continue
            if self.vy > 0:
                self.rect.bottom = tr.top
                self.vy = 0
                self.on_ground = True
            elif self.vy < 0:
                self.rect.top = tr.bottom
                self.vy = 0
                game.hit_block(tx, ty)

    def _platform_collide(self, level):
        self.platform = None
        if self.vy < 0:
            return
        for p in level.platforms:
            if self.rect.colliderect(p.rect):
                if self.rect.bottom - p.rect.top < 20:
                    self.rect.bottom = p.rect.top
                    self.vy = 0
                    self.on_ground = True
                    self.platform = p
                    break

    def carry(self, dx):
        if dx:
            self.rect.x += dx

    def grow(self, game, to_fire=False):
        if to_fire:
            if self.power == 'small':
                self._resize(big=True)
            self.power = 'fire'
            game.audio.play('powerup')
        else:
            if self.power == 'small':
                self._resize(big=True)
                self.power = 'big'
                game.audio.play('powerup')
            else:
                game.add_score(1000)

    def _resize(self, big):
        bottom = self.rect.bottom
        cx = self.rect.centerx
        if big:
            self.rect.width = PLAYER_BIG_W
            self.rect.height = PLAYER_BIG_H
        else:
            self.rect.width = PLAYER_SMALL_W
            self.rect.height = PLAYER_SMALL_H
        self.rect.centerx = cx
        self.rect.bottom = bottom

    def take_damage(self, game):
        if self.invuln > 0 or self.dead:
            return
        if self.power in ('big', 'fire'):
            self.power = 'small'
            self._resize(big=False)
            self.invuln = INVULN_TIME
            game.audio.play('hurt')
        else:
            game.kill_player()

    def die(self):
        if self.dead:
            return
        self.dead = True
        self.dead_timer = 0.0
        self.vy = -620.0
        self.vx = 0.0

    def draw(self, surf, cam):
        if self.dead:
            img = get_player_sprite('small', 1, 0)
            ox, oy = player_sprite_offset('small', self.rect)
            surf.blit(img, (self.rect.x + ox - cam.x, self.rect.y + oy - cam.y))
            return
        if self.invuln > 0 and int(self.invuln * 20) % 2 == 0:
            return

        frame = int(self.anim) % 2 if abs(self.vx) > 20 else 0
        img = get_player_sprite(self.power, self.facing, frame)

        # 动态计算偏移量，保证猫脚贴地
        ox, oy = player_sprite_offset(self.power, self.rect)

        # 走路时轻微颠簸效果
        bounce_y = 0
        if abs(self.vx) > 20 and self.on_ground and frame == 1:
            bounce_y = -2

        surf.blit(img, (self.rect.x + ox - cam.x, self.rect.y + oy + bounce_y - cam.y))


# ============================================================
#                       level 模块
# ============================================================
def _blank(w, h):
    return [[EMPTY for _ in range(w)] for _ in range(h)]


class MovingPlatform:
    def __init__(self, x, y, axis, dist, speed, w=3 * TILE, h=TILE // 2):
        self.origin = pygame.Vector2(x, y)
        self.rect = pygame.Rect(int(x), int(y), w, h)
        self.axis = axis
        self.dist = dist
        self.speed = speed
        self.t = 0.0
        self.dir = 1
        self.prev_x = self.rect.x
        self.dx = 0

    def update(self, dt):
        self.prev_x = self.rect.x
        self.t += self.speed * dt * self.dir
        if self.t > self.dist:
            self.t = self.dist
            self.dir = -1
        elif self.t < 0:
            self.t = 0
            self.dir = 1
        if self.axis == 'x':
            self.rect.x = int(self.origin.x + self.t)
        else:
            self.rect.y = int(self.origin.y - self.t)
        self.dx = self.rect.x - self.prev_x

    def draw(self, surf, cam):
        r = self.rect
        pygame.draw.rect(surf, (170, 130, 60), (r.x - cam.x, r.y - cam.y, r.w, r.h))
        pygame.draw.rect(surf, (110, 80, 30), (r.x - cam.x, r.y - cam.y, r.w, r.h), 2)
        for i in range(r.x + 6, r.right, 16):
            pygame.draw.rect(surf, (110, 80, 30), (i - cam.x, r.y - cam.y + 3, 4, r.h - 6))


class Level:
    def __init__(self, name, grid, spawn, flag_x, castle_x,
                 bg_color=(104, 152, 240), time_limit=300):
        build_tile_surfaces()
        self.name = name
        self.grid = grid
        self.height = len(grid)
        self.width = len(grid[0])
        self.spawn = spawn
        self.flag_x = flag_x
        self.castle_x = castle_x
        self.bg_color = bg_color
        self.time_limit = time_limit
        self.enemies = []
        self.items = []
        self.platforms = []

    @property
    def pixel_width(self):
        return self.width * TILE

    @property
    def pixel_height(self):
        return self.height * TILE

    def tile_at(self, tx, ty):
        if 0 <= tx < self.width and 0 <= ty < self.height:
            return self.grid[ty][tx]
        return EMPTY

    def is_solid(self, tx, ty):
        return is_solid(self.tile_at(tx, ty))

    def solid_tiles_overlapping(self, rect):
        x0 = max(0, rect.left // TILE)
        x1 = min(self.width - 1, (rect.right - 1) // TILE)
        y0 = max(0, rect.top // TILE)
        y1 = min(self.height - 1, (rect.bottom - 1) // TILE)
        out = []
        for ty in range(y0, y1 + 1):
            row = self.grid[ty]
            for tx in range(x0, x1 + 1):
                if is_solid(row[tx]):
                    out.append((tx, ty))
        return out

    def update(self, dt):
        for p in self.platforms:
            p.update(dt)
        for e in self.enemies:
            e.update(dt, self)
        self.enemies = [e for e in self.enemies if not e.remove]
        for it in self.items:
            it.update(dt, self)
        self.items = [it for it in self.items if not it.remove]

    def draw_background(self, surf, cam):
        surf.fill(self.bg_color)
        off = int(cam.x * 0.35)
        for i in range(-1, 8):
            x = i * 320 - off % 320
            pygame.draw.circle(surf, (76, 168, 96), (x, 560), 130)
            pygame.draw.circle(surf, (100, 200, 120), (x + 200, 590), 100)
        off2 = int(cam.x * 0.25)
        for i in range(-1, 8):
            x = i * 360 - off2 % 360 + 60
            y = 90 + (i % 3) * 45
            self._cloud(surf, x, y)

    @staticmethod
    def _cloud(surf, x, y):
        c = (250, 250, 255)
        pygame.draw.circle(surf, c, (x, y), 24)
        pygame.draw.circle(surf, c, (x + 26, y - 8), 30)
        pygame.draw.circle(surf, c, (x + 56, y), 22)
        pygame.draw.rect(surf, c, (x, y, 56, 22))

    def draw_tiles(self, surf, cam):
        cam_x = int(cam.x)
        tx0 = max(0, cam_x // TILE - 1)
        tx1 = min(self.width - 1, (cam_x + surf.get_width()) // TILE + 1)
        for ty in range(self.height):
            row = self.grid[ty]
            for tx in range(tx0, tx1 + 1):
                ch = row[tx]
                if ch in (EMPTY, COIN):
                    continue
                img = get_tile_surface(ch, self.grid, tx, ty)
                if img:
                    surf.blit(img, (tx * TILE - cam_x, ty * TILE - cam.y))

        anim_frame = (pygame.time.get_ticks() // 120) % 4
        coin_img = get_coin_sprite(anim_frame)
        for ty in range(self.height):
            row = self.grid[ty]
            for tx in range(tx0, tx1 + 1):
                if row[tx] == COIN:
                    surf.blit(coin_img, (tx * TILE + 4 - cam_x, ty * TILE + 1 - cam.y))

        self._draw_flag(surf, cam)
        self._draw_castle(surf, cam)

    def _draw_flag(self, surf, cam):
        fx = self.flag_x - cam.x
        if -100 < fx < surf.get_width() + 100:
            base_y = 17 * TILE - cam.y
            pygame.draw.rect(surf, (200, 200, 210), (fx, base_y - 12 * TILE, 6, 12 * TILE))
            pygame.draw.circle(surf, (250, 220, 60), (fx + 3, base_y - 12 * TILE - 6), 9)
            pygame.draw.polygon(surf, (60, 200, 90),
                                [(fx + 6, base_y - 12 * TILE + 8),
                                 (fx + 46, base_y - 12 * TILE + 22),
                                 (fx + 6, base_y - 12 * TILE + 36)])
            pygame.draw.rect(surf, (150, 150, 160), (fx - 8, base_y - 10, 22, 10))

    def _draw_castle(self, surf, cam):
        cx = self.castle_x - cam.x
        if -300 < cx < surf.get_width() + 300:
            base_y = 17 * TILE - cam.y
            w, h = 7 * TILE, 5 * TILE
            pygame.draw.rect(surf, (170, 90, 60), (cx, base_y - h, w, h))
            pygame.draw.rect(surf, (130, 60, 40), (cx, base_y - h, w, h), 4)
            for i in range(0, w, 2 * TILE):
                pygame.draw.rect(surf, (170, 90, 60), (cx + i, base_y - h - 24, TILE, 24))
                pygame.draw.rect(surf, (130, 60, 40), (cx + i, base_y - h - 24, TILE, 24), 3)
            pygame.draw.rect(surf, (40, 20, 20),
                             (cx + w // 2 - 26, base_y - 70, 52, 70))
            pygame.draw.ellipse(surf, (40, 20, 20),
                                (cx + w // 2 - 26, base_y - 100, 52, 60))
            for wx in (cx + 26, cx + w - 60):
                pygame.draw.rect(surf, (40, 20, 20), (wx, base_y - h + 30, 22, 26))

    def draw_entities(self, surf, cam):
        for p in self.platforms:
            p.draw(surf, cam)
        for it in self.items:
            it.draw(surf, cam)
        for e in self.enemies:
            if e.on_screen(cam.x):
                e.draw(surf, cam)


def _make_grid(W, H):
    g = _blank(W, H)

    def fill(x0, y0, x1, y1, ch):
        for y in range(max(0, y0), min(H, y1)):
            for x in range(max(0, x0), min(W, x1)):
                g[y][x] = ch

    def ground(x0, x1):
        fill(x0, 17, x1, 20, GROUND)

    def pipe(x, h):
        fill(x, 17 - h, x + 2, 17, PIPE)

    def stairs(x, n, direction=1):
        for i in range(n):
            col = x + i * direction
            for y in range(17 - (i + 1), 17):
                g[y][col] = SOLID

    return g, fill, ground, pipe, stairs


def build_level1():
    W, H = 212, 20
    g, fill, ground, pipe, stairs = _make_grid(W, H)

    ground(0, 69)
    ground(72, 86)
    ground(89, 153)
    ground(156, 212)

    pipe(28, 2)
    pipe(38, 3)
    pipe(46, 4)

    g[13][16] = QUESTION
    for i, ch in enumerate('B?B?B'):
        g[13][20 + i] = ch

    for x in range(20, 25):
        g[11][x] = COIN

    for x in range(52, 58):
        g[13][x] = BRICK
    g[13][54] = QUESTION
    for x in range(53, 57):
        g[10][x] = COIN

    stairs(160, 4)

    for x in range(95, 101):
        g[13][x] = BRICK
    g[13][97] = QUESTION
    for x in range(96, 100):
        g[11][x] = COIN

    for x in range(110, 116):
        g[13][x] = BRICK
    g[13][112] = QUESTION

    for x in range(72, 76):
        g[12][x] = BRICK

    for x in range(170, 180):
        g[14][x] = COIN

    flag_x = 190 * TILE
    castle_x = 196 * TILE

    lv = Level('1-1', g, (3 * TILE, 17 * TILE - 30), flag_x, castle_x,
               bg_color=(104, 152, 240), time_limit=300)

    for tx in (22, 40, 51, 62, 80, 98, 112, 130, 145, 163, 175):
        lv.enemies.append(Goomba(tx * TILE, 17 * TILE - 28))
    for tx in (44, 90, 120, 168):
        lv.enemies.append(Koopa(tx * TILE, 17 * TILE - 32))

    return lv


def build_level2():
    W, H = 200, 20
    g, fill, ground, pipe, stairs = _make_grid(W, H)

    ground(0, 30)
    ground(34, 62)
    ground(66, 96)
    ground(100, 132)
    ground(136, 200)

    pipe(18, 3)
    pipe(48, 2)
    pipe(78, 4)
    pipe(118, 3)

    for x in range(10, 14):
        g[12][x] = BRICK
    g[12][11] = QUESTION
    for x in range(11, 13):
        g[10][x] = COIN

    for x in range(40, 46):
        g[12][x] = BRICK
    g[12][42] = QUESTION
    for x in range(41, 45):
        g[9][x] = COIN

    for x in range(70, 76):
        g[11][x] = BRICK
    g[11][72] = QUESTION

    for x in range(104, 110):
        g[12][x] = BRICK
    g[12][106] = QUESTION
    for x in range(105, 109):
        g[10][x] = COIN

    stairs(148, 5)
    stairs(162, 5, direction=-1)

    for x in range(148, 165):
        g[15][x] = COIN

    flag_x = 182 * TILE
    castle_x = 188 * TILE

    lv = Level('1-2', g, (3 * TILE, 17 * TILE - 30), flag_x, castle_x,
               bg_color=(70, 110, 200), time_limit=300)

    lv.platforms.append(MovingPlatform(30 * TILE, 13 * TILE, 'x', 96, 70))
    lv.platforms.append(MovingPlatform(96 * TILE, 14 * TILE, 'y', 96, 55))
    lv.platforms.append(MovingPlatform(132 * TILE, 12 * TILE, 'x', 96, 80))

    for tx in (8, 24, 40, 55, 70, 88, 105, 125, 145, 170):
        lv.enemies.append(Goomba(tx * TILE, 17 * TILE - 28))
    for tx in (44, 82, 112, 155):
        lv.enemies.append(Koopa(tx * TILE, 17 * TILE - 32))

    return lv


LEVEL_BUILDERS = [build_level1, build_level2]


def create_level(index):
    index = index % len(LEVEL_BUILDERS)
    return LEVEL_BUILDERS[index]()


# ============================================================
#                       ui 模块
# ============================================================
class UI:
    def __init__(self):
        self.f_hud = pygame.font.Font(None, 28)
        self.f_hud_s = pygame.font.Font(None, 22)
        self.f_big = pygame.font.Font(None, 84)
        self.f_mid = pygame.font.Font(None, 48)
        self.f_small = pygame.font.Font(None, 30)

    def _text(self, surf, text, font, color, pos, shadow=True, center=False):
        img = font.render(text, True, color)
        r = img.get_rect()
        if center:
            r.center = pos
        else:
            r.topleft = pos
        if shadow:
            sh = font.render(text, True, (0, 0, 0))
            surf.blit(sh, (r.x + 2, r.y + 2))
        surf.blit(img, r)
        return r

    def draw_button(self, surf, rect, text, hover, font):
        bg = (255, 215, 90) if hover else (60, 120, 200)
        fg = (30, 30, 40) if hover else (255, 255, 255)
        pygame.draw.rect(surf, bg, rect, border_radius=10)
        pygame.draw.rect(surf, (20, 20, 40), rect, 3, border_radius=10)
        img = font.render(text, True, fg)
        r = img.get_rect(center=rect.center)
        surf.blit(img, r)

    def draw_hud(self, surf, game):
        pad = 18
        y = 14
        self._text(surf, 'MARIO(CAT)', self.f_hud_s, WHITE, (pad, y))
        self._text(surf, f'{game.score:06d}', self.f_hud_s, WHITE, (pad, y + 20))

        self._text(surf, 'COINS', self.f_hud_s, WHITE, (pad + 200, y))
        self._text(surf, f'x{game.coins:02d}', self.f_hud_s, WHITE, (pad + 200, y + 20))

        self._text(surf, 'WORLD', self.f_hud_s, WHITE, (pad + 380, y))
        self._text(surf, game.level.name, self.f_hud_s, WHITE, (pad + 385, y + 20))

        self._text(surf, 'TIME', self.f_hud_s, WHITE, (pad + 540, y))
        t = max(0, int(game.time_left))
        self._text(surf, f'{t:03d}', self.f_hud_s, WHITE, (pad + 545, y + 20))

        self._text(surf, f'LIVES x{game.lives}', self.f_hud_s, WHITE,
                   (SCREEN_WIDTH - 240, y))
        self._text(surf, f'HI {max(game.high_score, game.score):06d}',
                   self.f_hud_s, YELLOW, (SCREEN_WIDTH - 240, y + 20))

    def draw_title(self, surf, game, blink):
        surf.fill((30, 60, 140))
        for i in range(0, SCREEN_WIDTH, 64):
            pygame.draw.rect(surf, (40, 80, 170), (i, 0, 32, SCREEN_HEIGHT))
        self._text(surf, 'SUPER PIXEL CAT', self.f_big, YELLOW,
                   (SCREEN_WIDTH // 2, 160), center=True)
        self._text(surf, '橘猫大冒险 · 纯鼠标操控', self.f_small, WHITE,
                   (SCREEN_WIDTH // 2, 230), center=True)

        lines = [
            '鼠标左右移动  →  控制方向',
            '鼠标离角色越远  →  自动加速跑',
            '鼠标左键  →  跳跃（长按跳更高）',
            '鼠标右键  →  发射火球（火焰形态）',
            '点击屏幕按钮  →  开始 / 暂停 / 继续 / 重开',
        ]
        for i, line in enumerate(lines):
            self._text(surf, line, self.f_small, (220, 220, 240),
                       (SCREEN_WIDTH // 2, 420 + i * 32), center=True)

        self._text(surf, f'HIGH SCORE  {game.high_score:06d}', self.f_small, YELLOW,
                   (SCREEN_WIDTH // 2, SCREEN_HEIGHT - 40), center=True)

    def draw_pause(self, surf):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        surf.blit(overlay, (0, 0))
        self._text(surf, '暂  停', self.f_big, WHITE,
                   (SCREEN_WIDTH // 2, 210), center=True)

    def draw_game_over(self, surf, game, blink):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        surf.blit(overlay, (0, 0))
        self._text(surf, 'GAME OVER', self.f_big, (230, 60, 60),
                   (SCREEN_WIDTH // 2, 200), center=True)
        self._text(surf, f'SCORE  {game.score:06d}', self.f_mid, WHITE,
                   (SCREEN_WIDTH // 2, 310), center=True)
        self._text(surf, f'HIGH   {game.high_score:06d}', self.f_mid, YELLOW,
                   (SCREEN_WIDTH // 2, 380), center=True)

    def draw_level_clear(self, surf, game, progress):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 140))
        surf.blit(overlay, (0, 0))
        self._text(surf, 'LEVEL CLEAR!', self.f_big, YELLOW,
                   (SCREEN_WIDTH // 2, 220), center=True)
        self._text(surf, f'本关得分 {game.score:06d}', self.f_mid, WHITE,
                   (SCREEN_WIDTH // 2, 340), center=True)
        if progress > 1.2:
            self._text(surf, '前往下一关...', self.f_small, WHITE,
                       (SCREEN_WIDTH // 2, 440), center=True)

    def draw_victory(self, surf, game, blink):
        surf.fill((20, 40, 100))
        self._text(surf, '恭喜通关！', self.f_big, YELLOW,
                   (SCREEN_WIDTH // 2, 200), center=True)
        self._text(surf, '你带领橘猫征服了所有关卡', self.f_mid, WHITE,
                   (SCREEN_WIDTH // 2, 310), center=True)
        self._text(surf, f'最终得分  {game.score:06d}', self.f_mid, WHITE,
                   (SCREEN_WIDTH // 2, 390), center=True)


# ============================================================
#                       game 模块
# ============================================================
class Game:
    TITLE = 'title'
    PLAYING = 'playing'
    PAUSED = 'paused'
    DYING = 'dying'
    CLEAR = 'clear'
    GAMEOVER = 'gameover'
    VICTORY = 'victory'

    def __init__(self):
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption('Super Pixel Cat')
        self.clock = pygame.time.Clock()

        self.ui = UI()
        self.audio = Audio()

        self.running = True
        self.accum = 0.0
        self.state = self.TITLE

        save_data = save_load()
        self.high_score = save_data.get('high_score', 0)

        self.score = 0
        self.coins = 0
        self.lives = 3
        self.level_index = 0
        self.time_left = 0.0

        self.level = None
        self.player = None
        self.camera = Camera()
        self.fireballs = []
        self.effects = []

        self._jump_pressed = False
        self._fire_pressed = False
        self._jump_held = False

        self.blink = 0.0
        self.clear_timer = 0.0
        self.dying_timer = 0.0

        self.audio.play_music()

    def new_game(self):
        self.score = 0
        self.coins = 0
        self.lives = 3
        self.level_index = 0
        self._load_level()
        self.state = self.PLAYING

    def _load_level(self):
        self.level = create_level(self.level_index)
        self.player = Player(*self.level.spawn)
        self.camera.reset()
        self.fireballs = []
        self.effects = []
        self.time_left = float(self.level.time_limit)
        self.clear_timer = 0.0
        self.dying_timer = 0.0
        self._jump_pressed = False
        self._fire_pressed = False
        self._jump_held = False

    def _get_buttons(self):
        W, H = SCREEN_WIDTH, SCREEN_HEIGHT
        if self.state == self.TITLE:
            return [
                (pygame.Rect(W // 2 - 170, 300, 340, 64), '开始游戏', 'start', 'big'),
            ]
        if self.state == self.PLAYING:
            return [
                (pygame.Rect(W - 100, 12, 84, 30), '暂停', 'pause', 'small'),
            ]
        if self.state == self.PAUSED:
            return [
                (pygame.Rect(W // 2 - 170, 320, 340, 64), '继续游戏', 'resume', 'big'),
                (pygame.Rect(W // 2 - 170, 410, 340, 64), '重新开始本关', 'restart', 'big'),
                (pygame.Rect(W // 2 - 170, 500, 340, 64), '返回标题', 'title', 'big'),
            ]
        if self.state in (self.GAMEOVER, self.VICTORY):
            return [
                (pygame.Rect(W // 2 - 170, 520, 340, 64), '返回标题', 'title', 'big'),
            ]
        return []

    def _do_action(self, action):
        if action == 'start':
            self.new_game()
        elif action == 'pause':
            if self.state == self.PLAYING:
                self.state = self.PAUSED
                self.audio.play('pause')
        elif action == 'resume':
            if self.state == self.PAUSED:
                self.state = self.PLAYING
        elif action == 'restart':
            if self.state == self.PAUSED:
                self._lose_life_and_restart()
        elif action == 'title':
            self.state = self.TITLE
            self.audio.play_music()

    def _handle_button_click(self, mx, my):
        for rect, label, action, size in self._get_buttons():
            if rect.collidepoint(mx, my):
                self.audio.play('click')
                self._do_action(action)
                return True
        return False

    def handle_events(self):
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                self.running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    self.running = False
                elif e.key == pygame.K_m:
                    self.audio.toggle()
            elif e.type == pygame.MOUSEBUTTONDOWN:
                mx, my = e.pos
                if self._handle_button_click(mx, my):
                    continue
                if self.state == self.PLAYING:
                    if e.button == 1:
                        self._jump_pressed = True
                    elif e.button == 3:
                        self._fire_pressed = True

    def update(self, dt):
        self.blink += dt
        if self.state == self.PLAYING:
            self._jump_held = pygame.mouse.get_pressed()[0]
            self._update_playing(dt)
        elif self.state == self.DYING:
            self._update_dying(dt)
        elif self.state == self.CLEAR:
            self._update_clear(dt)
        self._jump_pressed = False
        self._fire_pressed = False

    def _read_input(self):
        mx, my = pygame.mouse.get_pos()
        player_screen_x = self.player.rect.centerx - self.camera.x
        offset = mx - player_screen_x

        left = right = run = False
        if offset > MOUSE_DEADZONE:
            right = True
            run = offset > MOUSE_RUN_THRESHOLD
        elif offset < -MOUSE_DEADZONE:
            left = True
            run = (-offset) > MOUSE_RUN_THRESHOLD

        fire_direction = 1 if offset >= 0 else -1

        return {
            'left': left,
            'right': right,
            'run': run,
            'jump': self._jump_held,
            'jump_pressed': self._jump_pressed,
            'fire_pressed': self._fire_pressed,
            'fire_direction': fire_direction,
        }

    def _update_playing(self, dt):
        self.time_left -= dt
        if self.time_left <= 0:
            self.time_left = 0
            self.kill_player()
            return

        inp = self._read_input()
        self.player.update(dt, self.level, self, inp)

        if self.player.platform and self.player.platform.dx:
            self.player.carry(self.player.platform.dx)

        self.level.update(dt)
        self.camera.update(self.player.rect, self.level.pixel_width)

        self._collect_coins()

        for fb in self.fireballs:
            fb.update(dt, self.level)
        self.fireballs = [f for f in self.fireballs if not f.remove]

        for e in self.effects:
            e.update(dt)
        self.effects = [x for x in self.effects if not x.remove]

        self._player_vs_items()
        self._player_vs_enemies()
        self._fireballs_vs_enemies()

        if self.player.rect.right >= self.level.flag_x:
            self._complete_level()

        if self.player.dead:
            self.state = self.DYING
            self.dying_timer = 0.0
            self.audio.stop_music()
            self.audio.play('die')

    def _update_dying(self, dt):
        self.dying_timer += dt
        self.player.update(dt, self.level, self, self._read_input())
        self.level.update(dt)
        if self.dying_timer > 2.2:
            self.lives -= 1
            if self.lives <= 0:
                self._game_over()
            else:
                self._load_level()
                self.state = self.PLAYING
                self.audio.play_music()

    def _update_clear(self, dt):
        self.clear_timer += dt
        if self.time_left > 0:
            step = min(self.time_left, dt * 120)
            self.time_left -= step
            self.score += int(step * 10)
        if self.clear_timer > 2.4:
            self.level_index += 1
            if self.level_index >= len(LEVEL_BUILDERS):
                self._victory()
            else:
                self._load_level()
                self.state = self.PLAYING

    def _collect_coins(self):
        p = self.player.rect
        x0 = max(0, p.left // TILE)
        x1 = min(self.level.width - 1, (p.right - 1) // TILE)
        y0 = max(0, p.top // TILE)
        y1 = min(self.level.height - 1, (p.bottom - 1) // TILE)
        for ty in range(y0, y1 + 1):
            row = self.level.grid[ty]
            for tx in range(x0, x1 + 1):
                if row[tx] != COIN:
                    continue
                cr = pygame.Rect(tx * TILE + 4, ty * TILE + 1, 24, 30)
                if p.colliderect(cr):
                    row[tx] = EMPTY
                    self.add_coin()

    def _player_vs_items(self):
        p = self.player
        for it in self.level.items:
            if it.remove:
                continue
            if not p.rect.colliderect(it.rect):
                continue
            if it.kind == 'mushroom':
                p.grow(self, to_fire=(p.power == 'fire'))
                self.add_score(SCORE_ITEM)
                it.remove = True
            elif it.kind == 'flower':
                p.grow(self, to_fire=True)
                self.add_score(SCORE_ITEM)
                it.remove = True

    def _player_vs_enemies(self):
        p = self.player
        if p.dead:
            return
        for e in self.level.enemies:
            if e.remove or e.state == 'squashed':
                continue
            if not p.rect.colliderect(e.rect):
                continue
            stomping = p.vy > 0 and (p.rect.bottom - e.rect.top) < 22
            if stomping:
                e.stomp(self)
                p.vy = STOMP_BOUNCE
                p.on_ground = False
            elif e.kind == 'koopa' and e.state == 'shell':
                direction = 1 if p.rect.centerx < e.rect.centerx else -1
                e.kick(direction, self)
                p.vx = 0
            else:
                p.take_damage(self)

    def _fireballs_vs_enemies(self):
        for fb in self.fireballs:
            if fb.remove:
                continue
            for e in self.level.enemies:
                if e.remove or e.state == 'squashed':
                    continue
                if fb.rect.colliderect(e.rect):
                    e.hit_by_fireball(self)
                    fb.remove = True
                    break

    def hit_block(self, tx, ty):
        lv = self.level
        if not (0 <= tx < lv.width and 0 <= ty < lv.height):
            return
        ch = lv.grid[ty][tx]

        if ch == QUESTION:
            lv.grid[ty][tx] = USED
            self._spawn_block_content(tx, ty)
            self.audio.play('bump')
        elif ch == BRICK:
            if self.player.power in ('big', 'fire'):
                lv.grid[ty][tx] = EMPTY
                self.add_score(SCORE_BRICK)
                self.audio.play('brick')
                cx = tx * TILE + TILE // 2
                cy = ty * TILE + TILE // 2
                for vx, vy in ((-140, -420), (140, -420), (-90, -260), (90, -260)):
                    self.effects.append(Debris(cx, cy, vx, vy))
            else:
                self.audio.play('bump')

    def _spawn_block_content(self, tx, ty):
        lv = self.level
        px = tx * TILE
        py = ty * TILE

        flower_spots = {(21, 13), (54, 13), (97, 13), (112, 13),
                        (11, 12), (42, 12), (72, 11), (106, 12)}
        mushroom_spots = {(16, 13)}

        if (tx, ty) in flower_spots:
            if self.player.power == 'small':
                lv.items.append(Mushroom(px + 2, py - 30))
            else:
                lv.items.append(FireFlower(px + 2, py - 30))
        elif (tx, ty) in mushroom_spots:
            lv.items.append(Mushroom(px + 2, py - 30))
        else:
            lv.items.append(CoinPop(px + 4, py - 30))
            self.add_coin()
            self.add_score(SCORE_COIN)

    def add_score(self, n):
        self.score += n
        if self.score > self.high_score:
            self.high_score = self.score

    def add_coin(self):
        self.coins += 1
        self.add_score(SCORE_COIN)
        self.audio.play('coin')
        if self.coins >= 100:
            self.coins -= 100
            self.lives += 1
            self.audio.play('powerup')

    def kill_player(self):
        if self.player.dead:
            return
        self.player.die()
        self.state = self.DYING
        self.dying_timer = 0.0
        self.audio.stop_music()
        self.audio.play('die')

    def _lose_life_and_restart(self):
        self.lives -= 1
        if self.lives <= 0:
            self._game_over()
        else:
            self._load_level()
            self.state = self.PLAYING
            self.audio.play_music()

    def _complete_level(self):
        if self.state == self.CLEAR:
            return
        self.state = self.CLEAR
        self.clear_timer = 0.0
        self.player.control_locked = True
        self.player.vx = 0
        self.add_score(2000)
        self.audio.stop_music()
        self.audio.play('clear')

    def _game_over(self):
        self.state = self.GAMEOVER
        self.audio.stop_music()
        if self.score > self.high_score:
            self.high_score = self.score
        save_write({'high_score': self.high_score})

    def _victory(self):
        self.state = self.VICTORY
        self.audio.stop_music()
        self.audio.play('clear')
        if self.score > self.high_score:
            self.high_score = self.score
        save_write({'high_score': self.high_score})

    def _draw_buttons(self, surf):
        mx, my = pygame.mouse.get_pos()
        for rect, label, action, size in self._get_buttons():
            hover = rect.collidepoint(mx, my)
            font = self.ui.f_mid if size == 'big' else self.ui.f_hud
            self.ui.draw_button(surf, rect, label, hover, font)

    def draw(self):
        surf = self.screen

        if self.state == self.TITLE:
            self.ui.draw_title(surf, self, int(self.blink * 2) % 2 == 0)
            self._draw_buttons(surf)
            pygame.display.flip()
            return

        if self.state == self.VICTORY:
            self.ui.draw_victory(surf, self, int(self.blink * 2) % 2 == 0)
            self._draw_buttons(surf)
            pygame.display.flip()
            return

        if self.state == self.GAMEOVER:
            if self.level:
                self.level.draw_background(surf, self.camera)
                self.level.draw_tiles(surf, self.camera)
                self.level.draw_entities(surf, self.camera)
                self.player.draw(surf, self.camera)
            self.ui.draw_hud(surf, self)
            self.ui.draw_game_over(surf, self, int(self.blink * 2) % 2 == 0)
            self._draw_buttons(surf)
            pygame.display.flip()
            return

        self.level.draw_background(surf, self.camera)
        self.level.draw_tiles(surf, self.camera)
        self.level.draw_entities(surf, self.camera)

        for fb in self.fireballs:
            fb.draw(surf, self.camera)
        for e in self.effects:
            e.draw(surf, self.camera)

        self.player.draw(surf, self.camera)
        self.ui.draw_hud(surf, self)

        if self.state == self.PLAYING:
            self._draw_buttons(surf)
        elif self.state == self.PAUSED:
            self.ui.draw_pause(surf)
            self._draw_buttons(surf)
        elif self.state == self.CLEAR:
            self.ui.draw_level_clear(surf, self, self.clear_timer)

        pygame.display.flip()

    def run(self):
        while self.running:
            ms = self.clock.tick(FPS)
            self.handle_events()

            self.accum += min(ms / 1000.0, 0.25)
            steps = 0
            while self.accum >= FIXED_DT and steps < 5:
                self.update(FIXED_DT)
                self.accum -= FIXED_DT
                steps += 1
            if steps >= 5:
                self.accum = 0.0

            self.draw()


# ============================================================
#                       main
# ============================================================
def main():
    pygame.mixer.pre_init(44100, -16, 2, 512)
    pygame.init()
    pygame.display.set_caption('Super Pixel Cat')

    game = Game()
    try:
        game.run()
    finally:
        pygame.quit()


if __name__ == '__main__':
    main()