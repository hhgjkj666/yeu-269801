#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ABYSSAL FEAST / 大鱼吃小鱼
===========================
Python 3.14 + pygame(ce)
鼠标控制的小鱼会在指针旁游动；吃掉更小的鱼会成长，
碰到更大的鱼会损失生命。所有图形与音效均由程序生成，无需素材文件。

运行：
    python -m pip install pygame-ce
    python big_fish_game.py

操作：
    移动鼠标    控制鱼游动
    鼠标左键    开始 / 重开
    P / Esc     暂停
    F11         全屏切换
    R           游戏中重新开始
"""

from __future__ import annotations

import array
import math
import os
import random
import sys
from functools import lru_cache

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

try:
    import pygame
    from pygame.math import Vector2
except ImportError:
    raise SystemExit(
        "未找到 pygame。请先运行：\n"
        "    python -m pip install pygame-ce\n"
        "（Python 3.12 及更早版本也可以使用 pygame）"
    )


# ---------------------------------------------------------------------------
# 基础设置
# ---------------------------------------------------------------------------

WORLD_W, WORLD_H = 1280, 720
FPS = 60
TAU = math.pi * 2

DEEP = (3, 14, 24)
DEEP_2 = (7, 31, 43)
INK = (8, 25, 34)
MINT = (121, 255, 219)
MINT_2 = (61, 220, 184)
GOLD = (255, 199, 102)
CORAL = (255, 119, 105)
WHITE = (240, 252, 250)
MUTED = (139, 177, 185)
DANGER = (255, 92, 92)

PLAYER_PALETTE = ((75, 225, 207), (255, 196, 102), (23, 85, 92))
FISH_PALETTES = (
    ((255, 127, 103), (255, 205, 130), (102, 47, 43)),
    ((255, 193, 82), (255, 232, 172), (109, 73, 28)),
    ((116, 198, 255), (194, 241, 255), (36, 75, 105)),
    ((190, 148, 255), (233, 213, 255), (73, 50, 109)),
    ((115, 235, 171), (206, 255, 225), (33, 89, 66)),
    ((255, 139, 195), (255, 214, 235), (105, 49, 75)),
    ((194, 215, 222), (247, 253, 255), (76, 90, 97)),
)


def clamp(v, a, b):
    return max(a, min(b, v))


def lerp(a, b, t):
    return a + (b - a) * t


def angle_lerp(a, b, t):
    d = (b - a + math.pi) % TAU - math.pi
    return a + d * t


def dist(a, b):
    return math.hypot(a.x - b.x, a.y - b.y)


# ---------------------------------------------------------------------------
# 字体
# ---------------------------------------------------------------------------

class FontBook:
    def __init__(self):
        self.cache = {}

    def get(self, size, bold=False):
        key = (int(size), bool(bold))
        if key not in self.cache:
            self.cache[key] = pygame.font.SysFont(
                "Microsoft YaHei UI,Microsoft YaHei,Segoe UI,Arial", int(size), bold=bold
            )
        return self.cache[key]


def draw_text(surf, font, text, color, pos, anchor="topleft", shadow=True):
    if shadow:
        sh = font.render(text, True, (0, 0, 0))
        sh.set_alpha(120)
        r = sh.get_rect(**{anchor: (pos[0] + 2, pos[1] + 3)})
        surf.blit(sh, r)
    img = font.render(text, True, color)
    rect = img.get_rect(**{anchor: pos})
    surf.blit(img, rect)
    return rect


def draw_spaced(surf, font, text, color, pos, spacing=4, anchor="topleft"):
    widths = [font.size(ch)[0] for ch in text]
    total = sum(widths) + spacing * max(0, len(text) - 1)
    x = pos[0]
    if anchor == "midtop":
        x -= total // 2
    for ch, w in zip(text, widths):
        img = font.render(ch, True, color)
        surf.blit(img, (x, pos[1]))
        x += w + spacing
    return total


# ---------------------------------------------------------------------------
# 程序化音效
# ---------------------------------------------------------------------------

class SoundKit:
    def __init__(self):
        self.ok = False
        self.eat = None
        self.hurt = None
        self.level = None
        self.start = None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=1, buffer=512)
            self.eat = self._tone([660, 990], 0.075, 0.42, "sine")
            self.hurt = self._tone([150, 80], 0.24, 0.5, "noise")
            self.level = self._arp([523, 659, 784, 1047], 0.11, 0.36)
            self.start = self._arp([392, 523, 659], 0.09, 0.32)
            self.ok = True
        except Exception:
            self.ok = False

    def _samples(self, seconds):
        return array.array("h")

    def _tone(self, freqs, dur, vol, kind):
        sr = 44100
        n = int(sr * dur)
        samples = array.array("h")
        rng = random.Random(17)
        for i in range(n):
            t = i / sr
            p = i / max(1, n - 1)
            f = lerp(freqs[0], freqs[1], p)
            env = math.sin(math.pi * p) ** 0.7
            if kind == "noise":
                v = rng.uniform(-1, 1) * 0.55 + math.sin(TAU * f * t) * 0.45
            else:
                v = math.sin(TAU * f * t)
            samples.append(int(clamp(v * env * vol, -1, 1) * 32767))
        snd = pygame.mixer.Sound(buffer=samples.tobytes())
        snd.set_volume(0.55)
        return snd

    def _arp(self, notes, step, vol):
        sr = 44100
        samples = array.array("h")
        for note in notes:
            n = int(sr * step)
            for i in range(n):
                t = i / sr
                p = i / max(1, n - 1)
                env = math.sin(math.pi * p) ** 0.8
                v = math.sin(TAU * note * t) * 0.7 + math.sin(TAU * note * 2 * t) * 0.15
                samples.append(int(clamp(v * env * vol, -1, 1) * 32767))
        snd = pygame.mixer.Sound(buffer=samples.tobytes())
        snd.set_volume(0.5)
        return snd

    def play(self, name):
        if not self.ok:
            return
        snd = getattr(self, name, None)
        if snd:
            try:
                snd.play()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# 鱼的外观（全部程序化绘制并缓存）
# ---------------------------------------------------------------------------

@lru_cache(maxsize=512)
def fish_image(size_px, palette_idx, tail_frame, player=False):
    size = max(12, int(size_px))
    pal = PLAYER_PALETTE if player else FISH_PALETTES[palette_idx % len(FISH_PALETTES)]
    body_col, fin_col, outline = pal
    w = int(size * 2.25)
    h = int(size * 1.35)
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, cy = w * 0.59, h * 0.52
    body_w, body_h = size * 0.94, size * 0.56
    sway = math.sin(tail_frame / 6 * TAU) * size * 0.12

    # 分叉尾鳍
    tail_base = cx - body_w * 0.47
    tail_tip = tail_base - size * 0.42
    tail = [
        (tail_base, cy - body_h * 0.32),
        (tail_tip, cy - size * 0.30 + sway),
        (tail_tip + size * 0.13, cy + sway * 0.35),
        (tail_tip, cy + size * 0.30 + sway),
        (tail_base, cy + body_h * 0.32),
    ]
    pygame.draw.polygon(surf, outline, tail)
    inner_tail = [
        (tail_base, cy - body_h * 0.23),
        (tail_tip + size * 0.07, cy - size * 0.19 + sway),
        (tail_tip + size * 0.12, cy + sway * 0.3),
        (tail_tip + size * 0.07, cy + size * 0.19 + sway),
        (tail_base, cy + body_h * 0.23),
    ]
    pygame.draw.polygon(surf, fin_col, inner_tail)
    pygame.draw.line(surf, outline, (tail_base + 2, cy), (tail_tip + size * 0.11, cy + sway * 0.35), max(1, int(size * .035)))

    # 背鳍 / 腹鳍
    pygame.draw.polygon(surf, fin_col, [
        (cx - size * 0.18, cy - body_h * 0.42),
        (cx + size * 0.01, cy - body_h * 0.70),
        (cx + size * 0.22, cy - body_h * 0.36),
    ])
    pygame.draw.polygon(surf, fin_col, [
        (cx - size * 0.06, cy + body_h * 0.38),
        (cx + size * 0.10, cy + body_h * 0.58),
        (cx + size * 0.24, cy + body_h * 0.28),
    ])

    # 身体：由深到亮的椭圆叠出体积感
    body_rect = pygame.Rect(0, 0, body_w, body_h)
    body_rect.center = (cx, cy)
    pygame.draw.ellipse(surf, outline, body_rect.inflate(4, 4))
    for i in range(5, 0, -1):
        t = i / 5
        rr = body_rect.inflate(-int(3 + 5 * t), -int(2 + 3 * t))
        col = (
            int(lerp(outline[0], body_col[0], .65 + .35 * (1 - t))),
            int(lerp(outline[1], body_col[1], .65 + .35 * (1 - t))),
            int(lerp(outline[2], body_col[2], .65 + .35 * (1 - t))),
        )
        pygame.draw.ellipse(surf, col, rr)

    # 高光
    hl = pygame.Rect(0, 0, body_w * 0.40, body_h * 0.22)
    hl.center = (cx - body_w * 0.10, cy - body_h * 0.26)
    pygame.draw.ellipse(surf, (255, 255, 255, 72), hl)

    # 鳃线 / 嘴
    pygame.draw.arc(surf, (*outline, 150),
                    (cx + body_w * .08, cy - body_h * .26, body_w * .26, body_h * .52),
                    -1.1, 1.1, max(1, int(size * .03)))
    pygame.draw.line(surf, outline,
                     (cx + body_w * .44, cy + body_h * .02),
                     (cx + body_w * .49, cy + body_h * .10),
                     max(1, int(size * .035)))

    # 条纹
    stripe = pygame.Surface((w, h), pygame.SRCALPHA)
    for i in range(3):
        sx = cx - body_w * 0.10 + i * size * 0.20
        pygame.draw.arc(stripe, (*fin_col, 60),
                        (sx - size * .16, cy - body_h * .30, size * .32, body_h * .60),
                        -1.3, 1.3, max(1, int(size * .035)))
    surf.blit(stripe, (0, 0))

    # 眼睛
    eye_x, eye_y = cx + body_w * 0.33, cy - body_h * 0.13
    er = max(2, int(size * 0.062))
    pygame.draw.circle(surf, (250, 255, 253), (int(eye_x), int(eye_y)), er + 1)
    pygame.draw.circle(surf, (10, 28, 34), (int(eye_x + 1), int(eye_y)), max(1, er))
    pygame.draw.circle(surf, (255, 255, 255), (int(eye_x - er * .25), int(eye_y - er * .3)), max(1, int(er * .32)))

    # 胸鳍
    pygame.draw.polygon(surf, fin_col, [
        (cx + body_w * 0.10, cy + body_h * 0.12),
        (cx + body_w * 0.01, cy + body_h * 0.40),
        (cx + body_w * 0.22, cy + body_h * 0.24),
    ])

    if player:
        pygame.draw.ellipse(surf, (210, 255, 240, 95), body_rect.inflate(8, 8), 1)
    return surf


# ---------------------------------------------------------------------------
# 鱼
# ---------------------------------------------------------------------------

class Fish:
    def __init__(self, size, pos, palette_idx=None, player=False):
        self.size = float(size)
        self.pos = Vector2(pos)
        self.vel = Vector2(random.uniform(-1, 1), random.uniform(-.4, .4)).normalize() * random.uniform(30, 70)
        self.angle = math.atan2(self.vel.y, self.vel.x)
        self.phase = random.uniform(0, TAU)
        self.palette_idx = random.randrange(len(FISH_PALETTES)) if palette_idx is None else palette_idx
        self.player = player
        self.wander = random.uniform(0, TAU)
        self.wander_timer = random.uniform(0, 2)
        self.speed = clamp(118 - size * .55, 42, 125)
        self.eaten = False

    @property
    def radius(self):
        return self.size * (0.34 if self.player else 0.30)

    def update(self, dt, target_player=None, playing=True):
        self.phase += dt * (4.2 + self.vel.length() / 45)
        self.wander_timer -= dt
        if self.wander_timer <= 0:
            self.wander_timer = random.uniform(0.8, 2.4)
            self.wander += random.uniform(-1.5, 1.5)

        desired = Vector2(math.cos(self.wander), math.sin(self.wander)) * self.speed

        if playing and target_player is not None:
            d = dist(self.pos, target_player.pos)
            if d < 330:
                to_p = target_player.pos - self.pos
                if to_p.length_squared() > 1:
                    to_p = to_p.normalize()
                    if target_player.size > self.size * 1.14:
                        # 玩家能吃我：逃跑
                        desired = -to_p * self.speed * 1.25
                    elif self.size > target_player.size * 1.08:
                        # 我能吃玩家：追击
                        desired = to_p * self.speed * 0.78

        # 边缘回避
        margin = 90
        if self.pos.x < margin:
            desired.x += self.speed * (1 - self.pos.x / margin) * 1.2
        elif self.pos.x > WORLD_W - margin:
            desired.x -= self.speed * (1 - (WORLD_W - self.pos.x) / margin) * 1.2
        if self.pos.y < margin:
            desired.y += self.speed * (1 - self.pos.y / margin) * 1.2
        elif self.pos.y > WORLD_H - margin:
            desired.y -= self.speed * (1 - (WORLD_H - self.pos.y) / margin) * 1.2

        self.vel += (desired - self.vel) * min(1, dt * 2.2)
        self.pos += self.vel * dt
        self.pos.x = clamp(self.pos.x, self.size * .6, WORLD_W - self.size * .6)
        self.pos.y = clamp(self.pos.y, self.size * .55, WORLD_H - self.size * .55)
        if self.vel.length_squared() > 4:
            self.angle = angle_lerp(self.angle, math.atan2(self.vel.y, self.vel.x), min(1, dt * 8))

    def draw(self, surf):
        frame = int(self.phase * 6) % 6
        img = fish_image(int(clamp(self.size, 14, 150)), self.palette_idx, frame, self.player)
        rot = pygame.transform.rotate(img, -math.degrees(self.angle))
        rect = rot.get_rect(center=(int(self.pos.x), int(self.pos.y)))
        if self.player:
            glow = pygame.Surface((int(self.size * 2.6), int(self.size * 2.6)), pygame.SRCALPHA)
            pygame.draw.circle(glow, (86, 255, 215, 20), (glow.get_width() // 2, glow.get_height() // 2), int(self.size * .9))
            surf.blit(glow, (int(self.pos.x - glow.get_width() / 2), int(self.pos.y - glow.get_height() / 2)))
        surf.blit(rot, rect)


class PlayerFish(Fish):
    def __init__(self, pos):
        super().__init__(48, pos, palette_idx=0, player=True)
        self.speed = 420
        self.base_size = 48.0
        self.grow_to = 48.0
        self.invuln = 1.4
        self.idle = 0.0
        self.orbit = random.uniform(0, TAU)
        self.last_mouse = Vector2(pos)
        self.hit_flash = 0.0
        self.angle = 0

    def update(self, dt, mouse, playing):
        delta = mouse - self.last_mouse
        if delta.length() < 1.2:
            self.idle += dt
        else:
            self.idle = 0
        self.last_mouse = mouse.copy()

        target = mouse.copy()
        if self.idle > 0.28:
            self.orbit += dt * 1.9
            target += Vector2(math.cos(self.orbit) * 24, math.sin(self.orbit * 1.25) * 13)

        to_target = target - self.pos
        desired = to_target * 5.0
        if desired.length() > self.speed:
            desired.scale_to_length(self.speed)
        self.vel += (desired - self.vel) * min(1, dt * 8.0)
        self.pos += self.vel * dt
        self.pos.x = clamp(self.pos.x, self.size * .65, WORLD_W - self.size * .65)
        self.pos.y = clamp(self.pos.y, self.size * .6, WORLD_H - self.size * .6)
        self.angle = angle_lerp(self.angle, math.atan2(self.vel.y, self.vel.x), min(1, dt * 12))
        self.phase += dt * (3.0 + self.vel.length() / 55)

        self.grow_to = max(self.base_size, self.grow_to)
        self.size += (self.grow_to - self.size) * min(1, dt * 2.6)
        self.invuln = max(0, self.invuln - dt)
        self.hit_flash = max(0, self.hit_flash - dt * 3)

    def grow(self, amount):
        self.grow_to = clamp(self.grow_to + amount, 30, 165)

    def hit(self):
        self.invuln = 2.0
        self.hit_flash = 1.0
        self.grow_to = max(36, self.grow_to * 0.90)
        self.vel *= -0.7


# ---------------------------------------------------------------------------
# 背景
# ---------------------------------------------------------------------------

class Ocean:
    def __init__(self):
        self.bg = self._make_bg()
        self.bubbles = [
            [random.uniform(0, WORLD_W), random.uniform(0, WORLD_H),
             random.uniform(1.5, 4.2), random.uniform(14, 40), random.uniform(0, TAU)]
            for _ in range(48)
        ]
        self.plankton = [
            [random.uniform(0, WORLD_W), random.uniform(0, WORLD_H),
             random.uniform(0.4, 1.3), random.uniform(5, 24), random.uniform(0, TAU)]
            for _ in range(70)
        ]
        self.t = 0

    def _make_bg(self):
        surf = pygame.Surface((WORLD_W, WORLD_H)).convert()
        for y in range(WORLD_H):
            t = y / (WORLD_H - 1)
            if t < .55:
                c = (
                    int(lerp(5, 8, t / .55)),
                    int(lerp(23, 38, t / .55)),
                    int(lerp(36, 49, t / .55)),
                )
            else:
                c = (
                    int(lerp(8, 3, (t - .55) / .45)),
                    int(lerp(38, 13, (t - .55) / .45)),
                    int(lerp(49, 21, (t - .55) / .45)),
                )
            pygame.draw.line(surf, c, (0, y), (WORLD_W, y))

        # 深水光斑
        glow = pygame.Surface((WORLD_W, WORLD_H), pygame.SRCALPHA)
        for cx, cy, r, a in [
            (WORLD_W * .2, WORLD_H * .2, 260, 24),
            (WORLD_W * .78, WORLD_H * .28, 320, 18),
            (WORLD_W * .55, WORLD_H * .7, 380, 12),
        ]:
            pygame.draw.circle(glow, (80, 210, 220, a), (int(cx), int(cy)), r)
        surf.blit(glow, (0, 0))

        # 海底轮廓
        pygame.draw.polygon(surf, (4, 18, 24), [
            (0, WORLD_H), (0, WORLD_H - 100), (120, WORLD_H - 118),
            (260, WORLD_H - 92), (420, WORLD_H - 128), (600, WORLD_H - 96),
            (780, WORLD_H - 132), (980, WORLD_H - 92), (1140, WORLD_H - 116),
            (WORLD_W, WORLD_H - 86), (WORLD_W, WORLD_H),
        ])
        # 海草/珊瑚
        rng = random.Random(41)
        for i in range(22):
            x = 20 + i * 59 + rng.randint(-15, 15)
            h = rng.randint(36, 130)
            bend = rng.randint(-25, 25)
            col = (17, 64, 60) if i % 3 else (42, 80, 64)
            pygame.draw.polygon(surf, col, [
                (x - 5, WORLD_H), (x + 5, WORLD_H),
                (x + bend, WORLD_H - h), (x + 2, WORLD_H - h * .55),
            ])
        return surf

    def update(self, dt):
        self.t += dt
        for b in self.bubbles:
            b[1] -= b[3] * dt
            b[0] += math.sin(self.t * .7 + b[4]) * 4 * dt
            if b[1] < -10:
                b[1] = WORLD_H + 12
                b[0] = random.uniform(0, WORLD_W)
        for p in self.plankton:
            p[0] += math.cos(self.t * .25 + p[4]) * p[2] * dt
            p[1] += math.sin(self.t * .3 + p[4]) * p[2] * dt * .5
            if p[0] < -5: p[0] = WORLD_W + 5
            if p[0] > WORLD_W + 5: p[0] = -5
            if p[1] < -5: p[1] = WORLD_H + 5
            if p[1] > WORLD_H + 5: p[1] = -5

    def draw(self, surf):
        surf.blit(self.bg, (0, 0))
        # 光柱
        rays = pygame.Surface((WORLD_W, WORLD_H), pygame.SRCALPHA)
        for i in range(4):
            x = WORLD_W * (.18 + i * .2) + math.sin(self.t * .22 + i) * 50
            pygame.draw.polygon(rays, (120, 240, 230, 6), [
                (x - 80, 0), (x + 80, 0), (x + 220, WORLD_H), (x - 160, WORLD_H)
            ])
        surf.blit(rays, (0, 0))

        # 浮游生物与气泡（带透明度的独立层）
        life = pygame.Surface((WORLD_W, WORLD_H), pygame.SRCALPHA)
        for x, y, r, s, ph in self.plankton:
            a = 35 + int(30 * (0.5 + 0.5 * math.sin(self.t * 2 + ph)))
            pygame.draw.circle(life, (170, 240, 230, a), (int(x), int(y)), int(r))
        for x, y, r, s, ph in self.bubbles:
            pygame.draw.circle(life, (170, 240, 245, 24), (int(x), int(y)), int(r))
            pygame.draw.circle(life, (210, 255, 255, 55), (int(x - r * .3), int(y - r * .3)), max(1, int(r * .25)))
        surf.blit(life, (0, 0))
        # 暗角
        v = pygame.Surface((WORLD_W, WORLD_H), pygame.SRCALPHA)
        pygame.draw.rect(v, (0, 0, 0, 0), v.get_rect())
        for i in range(10):
            a = int(4 + i * 2.5)
            pygame.draw.rect(v, (0, 0, 0, a), v.get_rect().inflate(-i * 34, -i * 22), 10)
        surf.blit(v, (0, 0))


# ---------------------------------------------------------------------------
# 主游戏
# ---------------------------------------------------------------------------

class Game:
    def __init__(self):
        pygame.mixer.pre_init(44100, -16, 1, 512)
        pygame.init()
        pygame.display.set_caption("ABYSSAL FEAST · 大鱼吃小鱼")
        self.screen = pygame.display.set_mode((WORLD_W, WORLD_H), pygame.RESIZABLE)
        self.canvas = pygame.Surface((WORLD_W, WORLD_H)).convert()
        self.clock = pygame.time.Clock()
        self.fonts = FontBook()
        self.sounds = SoundKit()
        self.ocean = Ocean()
        self.fullscreen = False
        self.running = True
        self.state = "title"
        self.mouse = Vector2(WORLD_W / 2, WORLD_H / 2)
        self.mouse_screen = pygame.mouse.get_pos()
        self.player = PlayerFish(self.mouse)
        self.fishes: list[Fish] = []
        self.particles: list[dict] = []
        self.score = 0
        self.best = 0
        self.combo = 0
        self.combo_timer = 0
        self.lives = 3
        self.level = 1
        self.time = 0
        self.shake = 0
        self.flash = 0
        self.spawn_timer = 0
        self.start_timer = 0
        self.banner = ""
        self.banner_timer = 0
        self.spawn_initial()
        pygame.mouse.set_visible(False)

    # ------------------------------------------------------------------
    def spawn_initial(self):
        self.fishes.clear()
        for _ in range(7):
            self.spawn_fish(initial=True, small=True)
        for _ in range(7):
            self.spawn_fish(initial=True, small=False)
        for _ in range(3):
            self.spawn_fish(initial=True, big=True)

    def spawn_fish(self, initial=False, small=None, big=False):
        psize = self.player.grow_to if hasattr(self.player, "grow_to") else 48
        if initial:
            if big:
                size = random.uniform(max(58, psize * 1.25), max(72, psize * 1.8))
            elif small:
                size = random.uniform(14, max(20, psize * .72))
            else:
                size = random.uniform(22, max(28, psize * 1.0))
        else:
            r = random.random()
            if big or r > .80:
                size = random.uniform(psize * 1.25, min(150, psize * 1.8))
            elif r > .56:
                size = random.uniform(psize * .86, psize * 1.12)
            else:
                size = random.uniform(14, max(20, psize * .76))
        size = clamp(size, 14, 150)

        # 尽量不在玩家附近生成
        for _ in range(24):
            if random.random() < .45:
                side = random.choice([0, 1, 2, 3])
                if side == 0: pos = Vector2(-50, random.uniform(0, WORLD_H))
                elif side == 1: pos = Vector2(WORLD_W + 50, random.uniform(0, WORLD_H))
                elif side == 2: pos = Vector2(random.uniform(0, WORLD_W), -50)
                else: pos = Vector2(random.uniform(0, WORLD_W), WORLD_H + 50)
            else:
                pos = Vector2(random.uniform(70, WORLD_W - 70), random.uniform(70, WORLD_H - 70))
            if dist(pos, self.player.pos) > 180:
                break
        fish = Fish(size, pos)
        self.fishes.append(fish)
        return fish

    # ------------------------------------------------------------------
    def reset(self):
        self.player = PlayerFish(Vector2(WORLD_W / 2, WORLD_H / 2))
        self.player.pos = self.mouse.copy()
        self.score = 0
        self.combo = 0
        self.combo_timer = 0
        self.lives = 3
        self.level = 1
        self.time = 0
        self.shake = 0
        self.flash = 0
        self.banner = "DIVE IN"
        self.banner_timer = 1.6
        self.start_timer = 1.2
        self.fishes.clear()
        self.particles.clear()
        self.spawn_initial()

    def start(self):
        if self.state == "title":
            self.reset()
            self.state = "playing"
            self.sounds.play("start")
        elif self.state == "gameover":
            self.reset()
            self.state = "playing"
            self.sounds.play("start")

    def toggle_pause(self):
        if self.state == "playing":
            self.state = "paused"
        elif self.state == "paused":
            self.state = "playing"

    # ------------------------------------------------------------------
    def to_world(self, pos):
        sw, sh = self.screen.get_size()
        scale = min(sw / WORLD_W, sh / WORLD_H)
        ox = (sw - WORLD_W * scale) / 2
        oy = (sh - WORLD_H * scale) / 2
        return Vector2((pos[0] - ox) / scale, (pos[1] - oy) / scale)

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.VIDEORESIZE:
            self.screen = pygame.display.set_mode((max(800, event.w), max(450, event.h)), pygame.RESIZABLE)
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_F11:
                self.fullscreen = not self.fullscreen
                if self.fullscreen:
                    self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
                else:
                    self.screen = pygame.display.set_mode((WORLD_W, WORLD_H), pygame.RESIZABLE)
                pygame.mouse.set_visible(False)
            elif event.key in (pygame.K_SPACE, pygame.K_RETURN) and self.state in ("title", "gameover"):
                self.start()
            elif event.key in (pygame.K_p, pygame.K_ESCAPE):
                self.toggle_pause()
            elif event.key == pygame.K_r and self.state in ("playing", "paused", "gameover"):
                self.reset()
                self.state = "playing"
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.state in ("title", "gameover"):
                self.start()
            elif self.state == "paused":
                self.state = "playing"
            elif self.state == "playing":
                # 点击不射击，只更新鼠标位置
                self.mouse = self.to_world(event.pos)
        elif event.type == pygame.MOUSEMOTION:
            self.mouse = self.to_world(event.pos)
            self.mouse_screen = event.pos

    # ------------------------------------------------------------------
    def update(self, dt):
        self.time += dt
        self.ocean.update(dt)
        self.shake = max(0, self.shake - dt * 20)
        self.flash = max(0, self.flash - dt * 2.8)
        self.banner_timer = max(0, self.banner_timer - dt)
        self.combo_timer = max(0, self.combo_timer - dt)
        if self.combo_timer == 0:
            self.combo = 0
        self.start_timer = max(0, self.start_timer - dt)

        if self.state == "playing":
            self.player.update(dt, self.mouse, True)
            for f in self.fishes:
                f.update(dt, self.player, True)
            self.check_collisions()
            self.spawn_timer -= dt
            if len(self.fishes) < 23 and self.spawn_timer <= 0:
                self.spawn_fish()
                self.spawn_timer = random.uniform(.25, .65)
        elif self.state == "title":
            self.player.update(dt, self.mouse, False)
            for f in self.fishes:
                f.update(dt, self.player, False)
        elif self.state == "paused":
            pass
        elif self.state == "gameover":
            for f in self.fishes:
                f.update(dt, self.player, False)
            self.player.update(dt, self.mouse, False)
        self.update_particles(dt)

    def check_collisions(self):
        p = self.player
        for f in list(self.fishes):
            if f.eaten:
                continue
            d = dist(p.pos, f.pos)
            if d > p.radius + f.radius + 8:
                continue
            if p.grow_to > f.size * 1.12:
                self.eat(f)
            elif f.size > p.grow_to * 1.10 and p.invuln <= 0:
                self.hurt(f)

    def eat(self, f):
        f.eaten = True
        self.fishes.remove(f)
        gain = f.size * 0.075
        self.player.grow(gain)
        self.combo = min(9, self.combo + 1) if self.combo_timer > 0 else 1
        self.combo_timer = 2.6
        self.score += int(f.size * 8 * (1 + self.combo * .18))
        self.sounds.play("eat")
        self.burst(f.pos, f.size, (255, 220, 150), 12)

        old_level = self.level
        self.level = max(1, min(8, 1 + int((self.player.grow_to - 44) / 18)))
        if self.level > old_level:
            self.sounds.play("level")
            self.banner = f"EVOLUTION  {self.level}"
            self.banner_timer = 1.7
            self.burst(self.player.pos, 80, MINT, 26)
            self.flash = .5

    def hurt(self, f):
        self.lives -= 1
        self.player.hit()
        self.combo = 0
        self.combo_timer = 0
        self.shake = 14
        self.flash = .8
        self.sounds.play("hurt")
        self.burst(self.player.pos, 55, CORAL, 20)
        if self.lives <= 0:
            self.state = "gameover"
            self.best = max(self.best, self.score)
            self.banner = ""

    def burst(self, pos, size, color, count):
        for _ in range(count):
            a = random.uniform(0, TAU)
            sp = random.uniform(30, 150) * (size / 50)
            self.particles.append({
                "pos": Vector2(pos), "vel": Vector2(math.cos(a), math.sin(a)) * sp,
                "life": random.uniform(.35, .9), "max": 1.0,
                "r": random.uniform(1.5, min(5, size * .07)), "color": color
            })

    def update_particles(self, dt):
        for p in self.particles:
            p["life"] -= dt
            p["pos"] += p["vel"] * dt
            p["vel"] *= .96
        self.particles = [p for p in self.particles if p["life"] > 0]

    # ------------------------------------------------------------------
    def draw(self):
        c = self.canvas
        self.ocean.draw(c)

        # 鱼按体型排序，大鱼在上层
        for f in sorted(self.fishes, key=lambda x: x.size):
            f.draw(c)
        self.player.draw(c)

        for p in self.particles:
            a = clamp(p["life"] / p["max"], 0, 1)
            col = (*p["color"], int(255 * a))
            s = pygame.Surface((8, 8), pygame.SRCALPHA)
            pygame.draw.circle(s, col, (4, 4), max(1, int(p["r"])))
            c.blit(s, (int(p["pos"].x) - 4, int(p["pos"].y) - 4))

        self.draw_hud(c)
        self.draw_cursor(c)
        if self.banner_timer > 0 and self.state == "playing":
            self.draw_banner(c)

        if self.state == "title":
            self.draw_title(c)
        elif self.state == "paused":
            self.draw_pause(c)
        elif self.state == "gameover":
            self.draw_gameover(c)

        # 受击红闪
        if self.flash > 0:
            f = pygame.Surface((WORLD_W, WORLD_H), pygame.SRCALPHA)
            f.fill((255, 70, 60, int(70 * self.flash)))
            c.blit(f, (0, 0))

        # 屏幕震动 + 缩放到窗口
        sw, sh = self.screen.get_size()
        scale = min(sw / WORLD_W, sh / WORLD_H)
        w, h = int(WORLD_W * scale), int(WORLD_H * scale)
        ox, oy = (sw - w) // 2, (sh - h) // 2
        self.screen.fill((1, 6, 10))
        out = pygame.transform.smoothscale(c, (w, h))
        if self.shake > 0:
            ox += random.randint(-int(self.shake), int(self.shake))
            oy += random.randint(-int(self.shake), int(self.shake))
        self.screen.blit(out, (ox, oy))

    # ------------------------------------------------------------------
    def draw_hud(self, c):
        f_small = self.fonts.get(10, True)
        f_mid = self.fonts.get(14, True)
        f_big = self.fonts.get(28, True)

        # 左上品牌
        panel = pygame.Surface((250, 78), pygame.SRCALPHA)
        pygame.draw.rect(panel, (2, 15, 21, 150), panel.get_rect(), border_radius=12)
        pygame.draw.rect(panel, (80, 230, 200, 45), panel.get_rect(), 1, border_radius=12)
        c.blit(panel, (22, 20))
        draw_text(c, f_small, "ABYSSAL FEAST", MINT, (38, 32), shadow=False)
        draw_text(c, f_mid, "大 鱼 吃 小 鱼", WHITE, (38, 49), shadow=False)
        draw_text(c, self.fonts.get(9), "MOUSE TO SWIM", (100, 155, 155), (39, 74), shadow=False)

        # 分数
        sc = pygame.Surface((250, 78), pygame.SRCALPHA)
        pygame.draw.rect(sc, (2, 15, 21, 150), sc.get_rect(), border_radius=12)
        pygame.draw.rect(sc, (80, 230, 200, 45), sc.get_rect(), 1, border_radius=12)
        c.blit(sc, (WORLD_W // 2 - 125, 20))
        draw_text(c, f_small, "SCORE", (100, 177, 180), (WORLD_W // 2, 31), anchor="midtop", shadow=False)
        draw_text(c, f_big, f"{self.score:06d}", WHITE, (WORLD_W // 2, 44), anchor="midtop")
        if self.combo > 1:
            draw_text(c, f_small, f"x{self.combo}  COMBO", GOLD, (WORLD_W // 2, 78), anchor="midtop", shadow=False)

        # 生命
        for i in range(3):
            x = WORLD_W - 150 + i * 38
            col = CORAL if i < self.lives else (52, 71, 76)
            pygame.draw.circle(c, (4, 20, 26), (x + 2, 46), 13)
            pygame.draw.circle(c, col, (x, 44), 10)
            pygame.draw.polygon(c, col, [(x - 10, 44), (x - 21, 35), (x - 19, 53)])
            pygame.draw.circle(c, (4, 18, 24), (x + 4, 42), 2)

        # 体型条
        bx, by, bw, bh = 24, WORLD_H - 62, 320, 8
        pygame.draw.rect(c, (4, 20, 27), (bx - 2, by - 2, bw + 4, bh + 4), border_radius=5)
        pygame.draw.rect(c, (25, 56, 63), (bx, by, bw, bh), border_radius=4)
        prog = clamp((self.player.grow_to - 36) / (150 - 36), 0, 1)
        pygame.draw.rect(c, MINT_2, (bx, by, int(bw * prog), bh), border_radius=4)
        draw_text(c, f_small, f"SIZE  {self.player.grow_to:05.1f}", (205, 238, 236), (bx, by - 22), shadow=False)
        draw_text(c, self.fonts.get(9), "LV." + str(self.level), MINT, (bx + bw, by - 21), anchor="topright", shadow=False)

        # 连击/提示
        if self.combo_timer > 0 and self.combo > 1:
            draw_text(c, self.fonts.get(11, True), "FEEDING FRENZY", GOLD, (WORLD_W - 26, WORLD_H - 46), anchor="bottomright", shadow=False)
        draw_text(c, self.fonts.get(9), "P / ESC  PAUSE     R  RESTART", (86, 126, 134), (WORLD_W - 26, WORLD_H - 24), anchor="bottomright", shadow=False)

    def draw_banner(self, c):
        a = clamp(self.banner_timer / .4, 0, 1)
        f = self.fonts.get(32, True)
        img = f.render(self.banner, True, MINT)
        img.set_alpha(int(255 * a))
        c.blit(img, img.get_rect(center=(WORLD_W // 2, 160)))

    def draw_cursor(self, c):
        x, y = self.mouse
        pulse = 1 + math.sin(self.time * 4) * .06
        r = 15 * pulse
        pygame.draw.circle(c, (160, 255, 225), (int(x), int(y)), int(r), 1)
        pygame.draw.circle(c, (230, 255, 245), (int(x), int(y)), 2)
        pygame.draw.line(c, (120, 230, 210), (int(x - r - 5), int(y)), (int(x - r + 2), int(y)), 1)
        pygame.draw.line(c, (120, 230, 210), (int(x + r - 2), int(y)), (int(x + r + 5), int(y)), 1)

    def draw_title(self, c):
        veil = pygame.Surface((WORLD_W, WORLD_H), pygame.SRCALPHA)
        veil.fill((1, 10, 14, 135))
        c.blit(veil, (0, 0))

        draw_spaced(c, self.fonts.get(13, True), "A  DEEP  SEA  SURVIVAL", MINT, (WORLD_W // 2, 175), 6, "midtop")
        draw_text(c, self.fonts.get(78, True), "大 鱼 吃 小 鱼", WHITE, (WORLD_W // 2, 205), anchor="midtop")
        draw_text(c, self.fonts.get(19, True), "ABYSSAL  FEAST", (129, 190, 185), (WORLD_W // 2, 300), anchor="midtop", shadow=False)
        draw_text(c, self.fonts.get(13), "鼠标移动 · 吃掉更小的鱼 · 躲开更大的鱼", (185, 220, 218), (WORLD_W // 2, 344), anchor="midtop", shadow=False)

        # 三个小提示
        tips = [("MOVE", "鼠标控制游动"), ("EAT", "体型大于对方"), ("SURVIVE", "别被大鱼追上")]
        for i, (a, b) in enumerate(tips):
            x = WORLD_W // 2 + (i - 1) * 230
            pygame.draw.circle(c, (5, 28, 34), (x, 405), 26)
            pygame.draw.circle(c, (78, 210, 191), (x, 405), 26, 1)
            draw_text(c, self.fonts.get(10, True), a, MINT, (x, 398), anchor="midtop", shadow=False)
            draw_text(c, self.fonts.get(9), b, (130, 176, 180), (x, 432), anchor="midtop", shadow=False)

        btn = pygame.Rect(0, 0, 210, 50)
        btn.center = (WORLD_W // 2, 500)
        hover = btn.collidepoint(self.mouse)
        pygame.draw.rect(c, MINT if hover else (22, 67, 68), btn, border_radius=13)
        pygame.draw.rect(c, (160, 255, 225), btn, 1, border_radius=13)
        draw_text(c, self.fonts.get(14, True), "点击开始", (3, 22, 27) if hover else WHITE, btn.center, anchor="center", shadow=False)
        draw_text(c, self.fonts.get(9), "CLICK  /  SPACE", (100, 150, 154), (WORLD_W // 2, 532), anchor="midtop", shadow=False)

    def draw_pause(self, c):
        veil = pygame.Surface((WORLD_W, WORLD_H), pygame.SRCALPHA)
        veil.fill((1, 10, 14, 160))
        c.blit(veil, (0, 0))
        draw_text(c, self.fonts.get(48, True), "PAUSED", MINT, (WORLD_W // 2, 250), anchor="midtop")
        draw_text(c, self.fonts.get(13), "按 P / Esc 继续   按 R 重开", (170, 208, 208), (WORLD_W // 2, 320), anchor="midtop", shadow=False)

    def draw_gameover(self, c):
        veil = pygame.Surface((WORLD_W, WORLD_H), pygame.SRCALPHA)
        veil.fill((1, 9, 13, 190))
        c.blit(veil, (0, 0))
        draw_text(c, self.fonts.get(54, True), "被 吃 掉 了", CORAL, (WORLD_W // 2, 200), anchor="midtop")
        draw_text(c, self.fonts.get(14), "GAME OVER", (160, 196, 198), (WORLD_W // 2, 272), anchor="midtop", shadow=False)
        draw_text(c, self.fonts.get(36, True), f"{self.score:06d}", WHITE, (WORLD_W // 2, 310), anchor="midtop")
        draw_text(c, self.fonts.get(10), "SCORE", (104, 148, 152), (WORLD_W // 2, 356), anchor="midtop", shadow=False)
        draw_text(c, self.fonts.get(11), f"BEST  {max(self.best, self.score):06d}", GOLD, (WORLD_W // 2, 390), anchor="midtop", shadow=False)

        btn = pygame.Rect(0, 0, 210, 48)
        btn.center = (WORLD_W // 2, 470)
        hover = btn.collidepoint(self.mouse)
        pygame.draw.rect(c, MINT if hover else (22, 67, 68), btn, border_radius=12)
        draw_text(c, self.fonts.get(13, True), "再来一局", (3, 22, 27) if hover else WHITE, btn.center, anchor="center", shadow=False)

    # ------------------------------------------------------------------
    def run(self):
        while self.running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.033)
            for event in pygame.event.get():
                self.handle_event(event)
            self.update(dt)
            self.draw()
            pygame.display.flip()
        pygame.mouse.set_visible(True)
        pygame.quit()


def main():
    Game().run()


if __name__ == "__main__":
    main()
