# -*- coding: utf-8 -*-
"""
霓虹打砖块 · 特效 & 技能版（Neon Breakout）
==========================================

纯鼠标操作：移动挡板、点击发球、三个技能各有冷却。

技能
----
* 右键 —— 时缓（时间流速 35%，2.5 秒）
* 中键 —— 分裂（每个球一分为三）
* 左键 —— 发球；球在飞行中则释放「冲击波」，沿挡板向上扫过、击碎沿途砖块

特效
----
冲击波环、砖块碎片、命中火花、飘字、屏幕闪光、连击定格、
时缓蓝调暗角、球体拖尾辉光、升级礼花、挡板脉冲。

运行
----
    python main.py
    python main.py --screenshot x.png    无窗口渲染一帧（测试）
"""


import json
import math
import random
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

import asyncio

import pygame

WIDTH, HEIGHT = 960, 640
FPS = 60

BG = (8, 10, 18)
GRID = (18, 22, 34)
WHITE = (240, 244, 255)
DIM = (110, 122, 148)
CYAN = (0, 240, 255)
PINK = (255, 60, 160)
LIME = (150, 255, 80)
GOLD = (255, 205, 60)
PURPLE = (170, 120, 255)
ORANGE = (255, 140, 60)

BRICK_COLORS = [PINK, PURPLE, CYAN, LIME, GOLD, ORANGE]
COLS, ROWS = 12, 6
BRICK_W, BRICK_H = 68, 24
BRICK_GAP = 6
BRICK_TOP = 96
BOARD_LEFT = (WIDTH - (COLS * (BRICK_W + BRICK_GAP) - BRICK_GAP)) // 2
PADDLE_H = 14

SKILLS = {
    "chrono": {"name": "时缓", "cd": 12.0, "color": CYAN, "hint": "右键"},
    "split": {"name": "分裂", "cd": 18.0, "color": LIME, "hint": "中键"},
    "wave": {"name": "冲击波", "cd": 20.0, "color": GOLD, "hint": "左键"},
}


@dataclass
class Brick:
    rect: pygame.Rect
    color: tuple
    hp: int = 1
    max_hp: int = 1
    shake: float = 0.0
    flash: float = 0.0


@dataclass
class Ball:
    pos: pygame.Vector2
    vel: pygame.Vector2
    radius: float = 8.0
    stuck: bool = True
    trail: list = field(default_factory=list)
    hue: float = 0.0
    still_time: float = 0.0
    last_pos: tuple = (0.0, 0.0)


@dataclass
class Particle:
    pos: pygame.Vector2
    vel: pygame.Vector2
    life: float
    max_life: float
    color: tuple
    size: float


@dataclass
class Shard:
    pos: pygame.Vector2
    vel: pygame.Vector2
    angle: float
    spin: float
    life: float
    max_life: float
    color: tuple
    size: float


@dataclass
class Wave:
    pos: pygame.Vector2
    radius: float
    speed: float
    color: tuple
    width: int
    hit: set = field(default_factory=set)
    damage: int = 0
    vertical: bool = True
    sweep: bool = False
    max_r: float = 1400.0


@dataclass
class FloatText:
    pos: pygame.Vector2
    text: str
    color: tuple
    life: float = 0.8
    max_life: float = 0.8
    size: int = 20
    vy: float = -46.0


@dataclass
class Drop:
    pos: pygame.Vector2
    kind: str
    vy: float = 130.0
    phase: float = 0.0


def make_sound(freq: float, ms: int, vol: float = 0.22, wave: str = "square"):
    try:
        sr = 22050
        n = max(1, int(sr * ms / 1000))
        amp = int(32767 * vol)
        buf = bytearray()
        for i in range(n):
            t = i / sr
            s = math.sin(2 * math.pi * freq * t)
            v = amp if s >= 0 else -amp
            if wave == "sine":
                v = int(amp * s)
            env = min(1.0, (n - i) / (n * 0.6))
            v = int(v * env)
            buf += struct.pack("<hh", v, v)
        return pygame.mixer.Sound(buffer=bytes(buf))
    except Exception:
        return None


class Game:
    def __init__(self, headless: bool = False) -> None:
        # 网页版（pygbag）：先起视频驱动，全量 pygame.init() 会顺带初始化音频把 display 抢掉
        pygame.display.init()
        pygame.font.init()
        self.headless = headless
        if headless:
            self.screen = pygame.Surface((WIDTH, HEIGHT))
        else:
            self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
            pygame.display.set_caption("霓虹打砖块 · 特效技能版")
        try:
            pygame.mixer.init(22050, -16, 1, 512)
        except Exception:
            pass          # 浏览器里拿不到音频设备是正常的，音效会自动降级为静音
        self.clock = pygame.time.Clock()
        f = "microsoftyaheiui,simhei,arial"
        self.font_big = pygame.font.SysFont(f, 54, bold=True)
        self.font_mid = pygame.font.SysFont(f, 26, bold=True)
        self.font_small = pygame.font.SysFont(f, 18)
        self.font_tiny = pygame.font.SysFont(f, 14, bold=True)
        self.font_title = pygame.font.SysFont(f, 62, bold=True)
        self.menu_bricks = [
            (random.uniform(0, WIDTH), random.uniform(0, HEIGHT), random.choice([46, 62, 80]),
             random.choice(BRICK_COLORS), random.uniform(12, 34))
            for _ in range(14)
        ]

        self.sounds = {}
        for key, (fr, ms, wv) in {
            "hit": (620, 45, "square"), "break": (880, 60, "square"),
            "paddle": (320, 50, "sine"), "drop": (1040, 90, "sine"),
            "lose": (150, 260, "sine"), "level": (1320, 220, "sine"),
            "skill": (520, 180, "sine"), "wave": (240, 140, "square"),
        }.items():
            s = make_sound(fr, ms, wave=wv)
            if s:
                self.sounds[key] = s

        self.stars = [(random.randrange(WIDTH), random.randrange(HEIGHT),
                       random.uniform(0.3, 1.5), random.uniform(0.4, 1.2))
                      for _ in range(110)]
        self.state = "menu"
        self.time = 0.0
        self.menu_t = 0.0
        self.btn_hover = False
        self.btn_press = 0.0
        self.btn_rect = pygame.Rect(0, 0, 0, 0)
        self.best = self.load_best()
        self.reset(full=True)

    # ---------------------------------------------------------------- 存档
    @property
    def save_path(self) -> Path:
        return Path("最高分.json")   # 网页版：MEMFS 内的相对路径（刷新不持久，只当会话内最高分）

    def load_best(self) -> int:
        try:
            return int(json.loads(self.save_path.read_text(encoding="utf-8"))["best"])
        except Exception:
            return 0

    def save_best(self) -> None:
        try:
            if self.score > self.best:
                self.best = self.score
                self.save_path.write_text(json.dumps({"best": self.best}), encoding="utf-8")
        except Exception:
            pass

    # ---------------------------------------------------------------- 初始化
    def reset(self, full: bool = False) -> None:
        self.paddle_w = 120.0
        self.paddle_x = WIDTH / 2
        self.paddle_y = HEIGHT - 100
        self.target_w = 120.0
        self.balls: list[Ball] = [self.new_ball()]
        self.drops: list[Drop] = []
        self.particles: list[Particle] = []
        self.shards: list[Shard] = []
        self.waves: list[Wave] = []
        self.texts: list[FloatText] = []
        self.flash = 0.0
        self.shake = 0.0
        self.hitstop = 0.0
        self.combo = 0
        self.combo_timer = 0.0
        self.slow = 0.0
        self.paddle_pulse = 0.0
        self.cd = {k: 0.0 for k in SKILLS}
        if full:
            self.score = 0
            self.lives = 3
            self.level = 1
        self.build_level()
        self.state = "menu" if full else "playing"

    def build_level(self) -> None:
        self.bricks: list[Brick] = []
        rows = min(ROWS, 4 + self.level)
        for r in range(rows):
            for c in range(COLS):
                x = BOARD_LEFT + c * (BRICK_W + BRICK_GAP)
                y = BRICK_TOP + r * (BRICK_H + BRICK_GAP)
                hp = 2 if (r == 0 and self.level >= 2) else 1
                self.bricks.append(Brick(pygame.Rect(x, y, BRICK_W, BRICK_H),
                                         BRICK_COLORS[r % len(BRICK_COLORS)], hp, hp))

    def new_ball(self) -> Ball:
        return Ball(pygame.Vector2(self.paddle_x, self.paddle_y - 18),
                    pygame.Vector2(0, -1), hue=random.uniform(0, math.tau))

    # ---------------------------------------------------------------- 输入
    def handle(self) -> bool:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return False
            if e.type == pygame.MOUSEMOTION:
                self.paddle_x = e.pos[0]
                self.btn_hover = self.btn_rect.collidepoint(e.pos)
            elif e.type == pygame.MOUSEBUTTONDOWN:
                if e.button == 1:
                    self.btn_press = 1.0
                    if self.state in ("menu", "over", "win") and \
                            not self.btn_rect.collidepoint(e.pos):
                        pass  # 只认按钮，避免误触
                    else:
                        self.on_left()
                elif e.button == 3:
                    self.cast("chrono")
                elif e.button == 2:
                    self.cast("split")
        return True

    def on_left(self) -> None:
        if self.state == "menu":
            self.state = "playing"
            self.launch()
        elif self.state in ("over", "win"):
            self.save_best()
            self.reset(full=True)
            self.state = "playing"
            self.launch()
        elif any(b.stuck for b in self.balls):
            self.launch()
        else:
            self.cast("wave")

    def launch(self) -> None:
        for b in self.balls:
            if b.stuck:
                b.stuck = False
                b.vel = pygame.Vector2(random.choice([-1, 1]) * random.uniform(170, 250),
                                       -random.uniform(320, 390) - self.level * 8)
        self.paddle_pulse = 1.0
        self.ring(self.paddle_x, self.paddle_y, CYAN, 20, 520, width=3, vertical=False, max_r=150)

    def cast(self, key: str) -> None:
        if self.state != "playing" or self.cd[key] > 0:
            return
        info = SKILLS[key]
        self.cd[key] = info["cd"]
        self.flash = max(self.flash, 0.35)
        self.play("skill")
        if key == "chrono":
            self.slow = 2.5
            self.popup(self.paddle_x, self.paddle_y - 44, "时缓", info["color"], 24)
            self.ring(self.paddle_x, self.paddle_y, info["color"], 40, 760, width=4, vertical=False, max_r=300)
        elif key == "split":
            for b in list(self.balls):
                for _ in range(2):
                    ang = random.uniform(-0.8, 0.8)
                    nb = Ball(b.pos.copy(),
                              pygame.Vector2(math.sin(ang), -math.cos(ang)).normalize() * 340)
                    self.balls.append(nb)
                    self.ring(nb.pos.x, nb.pos.y, info["color"], 20, 520, width=2, vertical=False, max_r=90)
            self.popup(self.paddle_x, self.paddle_y - 44, "分裂", info["color"], 24)
        elif key == "wave":
            self.waves.append(Wave(pygame.Vector2(self.paddle_x, self.paddle_y),
                                   0, 1150, info["color"], 150, damage=1, sweep=True))
            self.play("wave")
            self.popup(self.paddle_x, self.paddle_y - 44, "冲击波", info["color"], 24)

    # ---------------------------------------------------------------- 特效工具
    def ring(self, x, y, color, radius, speed, width=3, vertical=True, damage=0,
             max_r=900.0) -> None:
        self.waves.append(Wave(pygame.Vector2(x, y), radius, speed, color, width,
                               damage=damage, vertical=vertical, max_r=max_r))

    def burst(self, x, y, color, n=10, power=1.0) -> None:
        for _ in range(n):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(50, 240) * power
            life = random.uniform(0.22, 0.6)
            self.particles.append(Particle(
                pygame.Vector2(x, y),
                pygame.Vector2(math.cos(ang) * spd, math.sin(ang) * spd),
                life, life, color, random.uniform(1.4, 3.6)))

    def shatter(self, rect: pygame.Rect, color: tuple, n=6) -> None:
        for _ in range(n):
            ang = random.uniform(-math.pi, 0)
            spd = random.uniform(60, 300)
            life = random.uniform(0.35, 0.8)
            self.shards.append(Shard(
                pygame.Vector2(rect.center),
                pygame.Vector2(math.cos(ang) * spd, math.sin(ang) * spd),
                random.uniform(0, math.tau), random.uniform(-8, 8), life, life, color,
                random.uniform(3, 7)))

    def popup(self, x, y, text, color, size=18) -> None:
        self.texts.append(FloatText(pygame.Vector2(x, y), text, color, 0.75, 0.75, size))

    # ---------------------------------------------------------------- 更新
    def update(self, dt: float) -> None:
        real_dt = dt
        self.time += dt
        self.menu_t += dt
        self.btn_press = max(0.0, self.btn_press - dt * 4.0)
        self.shake = max(0.0, self.shake - dt * 3.4)
        self.flash = max(0.0, self.flash - dt * 3.2)
        self.paddle_pulse = max(0.0, self.paddle_pulse - dt * 3.0)
        for k in self.cd:
            self.cd[k] = max(0.0, self.cd[k] - dt)

        if self.hitstop > 0:
            self.hitstop -= real_dt
            dt = 0.0

        self.slow = max(0.0, self.slow - real_dt)
        self.combo_timer = max(0.0, self.combo_timer - real_dt)
        if self.combo_timer <= 0:
            self.combo = 0

        self.update_effects(dt if dt else real_dt * 0.2)
        if self.state != "playing" or dt == 0:
            return

        scale = 0.35 if self.slow > 0 else 1.0
        self.paddle_x = max(self.paddle_w / 2 + 6, min(WIDTH - self.paddle_w / 2 - 6, self.paddle_x))
        self.paddle_w += (self.target_w - self.paddle_w) * min(1.0, dt * 10)

        for b in list(self.balls):
            if b.stuck:
                b.pos.update(self.paddle_x, self.paddle_y - 20)
                continue
            b.trail.append((b.pos.x, b.pos.y, b.hue))
            if len(b.trail) > 16:
                b.trail.pop(0)
            b.hue += dt * 2
            step = b.vel * scale * dt
            steps = max(1, int(max(abs(step.x), abs(step.y)) / 5) + 1)
            for _ in range(steps):
                self.move_ball(b, step / steps)

            # 防卡死：位移过小就计时，超过 0.7 秒给一脚随机方向
            moved = (b.pos - pygame.Vector2(b.last_pos)).length()
            b.last_pos = (b.pos.x, b.pos.y)
            if moved < 1.5:
                b.still_time += dt
            else:
                b.still_time = 0.0
            if b.still_time > 0.7:
                b.still_time = 0.0
                ang = random.uniform(math.radians(20), math.radians(160))
                spd = max(380.0, b.vel.length())
                b.vel = pygame.Vector2(math.cos(ang), -math.sin(ang)) * spd
                b.pos.y = max(b.radius + 2, b.pos.y + 4)
                self.ring(b.pos.x, b.pos.y, GOLD, 8, 420, width=2, vertical=False, max_r=80)

            if b.pos.y > HEIGHT + 30:
                self.balls.remove(b)

        if not self.balls and self.state == "playing":
            self.lives -= 1
            self.shake = 1.2
            self.flash = max(self.flash, 0.5)
            self.play("lose")
            self.combo = 0
            self.target_w = 120
            if self.lives <= 0:
                self.state = "over"
            else:
                self.balls = [self.new_ball()]

        for d in list(self.drops):
            d.pos.y += d.vy * scale * dt
            d.phase += dt * 6
            if d.pos.y > HEIGHT + 20:
                self.drops.remove(d)
            elif abs(d.pos.x - self.paddle_x) < self.paddle_w / 2 + 14 and \
                    abs(d.pos.y - self.paddle_y) < 18:
                self.apply_drop(d.kind)
                self.drops.remove(d)
                self.play("drop")

        if not self.bricks:
            self.level += 1
            self.state = "win"
            self.flash = max(self.flash, 0.8)
            self.shake = 1.0
            self.play("level")
            for _ in range(70):
                self.burst(random.uniform(60, WIDTH - 60), random.uniform(90, 380),
                           random.choice(BRICK_COLORS), 1, 1.6)

    def update_effects(self, dt: float) -> None:
        for p in self.particles:
            p.life -= dt
        self.particles = [p for p in self.particles if p.life > 0]
        for p in self.particles:
            p.pos += p.vel * dt
            p.vel *= 0.97

        for s in self.shards:
            s.life -= dt
            s.vel.y += 620 * dt
            s.pos += s.vel * dt
            s.angle += s.spin * dt
        self.shards = [s for s in self.shards if s.life > 0]

        for t in self.texts:
            t.life -= dt
            t.pos.y += t.vy * dt
            t.vy *= 0.96
        self.texts = [t for t in self.texts if t.life > 0]

        for w in list(self.waves):
            if w.sweep:
                w.pos.y -= w.speed * dt
                band = pygame.Rect(w.pos.x - w.width / 2, w.pos.y - 14, w.width, 28)
                for brick in list(self.bricks):
                    if id(brick) not in w.hit and brick.rect.colliderect(band):
                        w.hit.add(id(brick))
                        self.damage_brick(brick, w.damage,
                                          hit_pos=pygame.Vector2(brick.rect.centerx,
                                                                 brick.rect.centery))
                if w.pos.y < -60:
                    self.waves.remove(w)
                continue
            w.radius += w.speed * dt
            if w.radius > w.max_r:
                self.waves.remove(w)
                continue
            if w.damage:
                for brick in list(self.bricks):
                    if id(brick) in w.hit:
                        continue
                    if abs(brick.rect.centerx - w.pos.x) < w.radius and \
                            abs(brick.rect.centery - w.pos.y) < w.radius:
                        w.hit.add(id(brick))
                        self.damage_brick(brick, w.damage, hit_pos=w.pos)

    def move_ball(self, b: Ball, step: pygame.Vector2) -> None:
        b.pos += step
        hit_x = hit_y = False

        if b.pos.x - b.radius < 0:
            b.pos.x = b.radius + 0.5
            b.vel.x = abs(b.vel.x)
            hit_x = True
        elif b.pos.x + b.radius > WIDTH:
            b.pos.x = WIDTH - b.radius - 0.5
            b.vel.x = -abs(b.vel.x)
            hit_x = True

        if b.pos.y - b.radius < 0:
            b.pos.y = b.radius + 0.5
            b.vel.y = abs(b.vel.y)
            hit_y = True

        if hit_x or hit_y:
            self.play("paddle")
            self.burst(b.pos.x, b.pos.y, CYAN, 4, 0.6)
            if hit_x and hit_y:
                # 顶角：额外往场内推一把，避免贴着角落来回弹
                b.pos.x += 6 if b.vel.x > 0 else -6
                b.pos.y += 6
            self.fix_angle(b)

        paddle = pygame.Rect(int(self.paddle_x - self.paddle_w / 2), int(self.paddle_y),
                             int(self.paddle_w), PADDLE_H)
        if b.vel.y > 0 and paddle.collidepoint(b.pos.x, b.pos.y + b.radius):
            offset = max(-1.0, min(1.0, (b.pos.x - self.paddle_x) / (self.paddle_w / 2)))
            speed = b.vel.length()
            angle = offset * math.radians(60)
            b.vel = pygame.Vector2(math.sin(angle), -math.cos(angle)) * speed
            b.pos.y = self.paddle_y - b.radius - 1
            self.combo = 0
            self.paddle_pulse = 1.0
            self.play("paddle")
            self.ring(b.pos.x, self.paddle_y, CYAN, 6, 420, width=2, vertical=False, max_r=90)

        for brick in self.bricks:
            if brick.rect.collidepoint(b.pos.x, b.pos.y):
                self.hit_brick(brick, b)
                break

    def fix_angle(self, b: Ball) -> None:
        """把球速度限制在“不过于贴边”的角度，避免沿墙滑行卡在角落。"""
        v = b.vel
        speed = v.length()
        if speed < 1:
            return
        min_c = speed * 0.30
        if abs(v.y) < min_c:
            v.y = math.copysign(min_c, v.y if v.y else -1.0)
        if abs(v.x) < min_c:
            v.x = math.copysign(min_c, v.x if v.x else 1.0)
        v.scale_to_length(speed)

    def hit_brick(self, brick: Brick, b: Ball) -> None:
        dx = min(abs(b.pos.x - brick.rect.left), abs(b.pos.x - brick.rect.right))
        dy = min(abs(b.pos.y - brick.rect.top), abs(b.pos.y - brick.rect.bottom))
        if dx < dy:
            b.vel.x *= -1
        else:
            b.vel.y *= -1
        self.damage_brick(brick, 1, hit_pos=b.pos.copy())

    def damage_brick(self, brick: Brick, dmg: int, hit_pos=None) -> None:
        if brick not in self.bricks:
            return
        brick.hp -= dmg
        brick.shake = 1.0
        brick.flash = 1.0
        self.combo += 1
        self.combo_timer = 1.4
        gain = 10 * max(1, self.combo // 3)
        self.score += gain
        px, py = (hit_pos.x, hit_pos.y) if hit_pos else brick.rect.center
        self.burst(px, py, brick.color, 8 if brick.hp <= 0 else 3)
        if brick.hp <= 0:
            self.bricks.remove(brick)
            self.shatter(brick.rect, brick.color, 7)
            self.play("break")
            if self.combo >= 6 and self.combo % 6 == 0:
                self.hitstop = 0.045
                self.flash = max(self.flash, 0.18)
                self.popup(brick.rect.centerx, brick.rect.centery - 10,
                           f"×{max(1, self.combo // 3)}", GOLD, 22)
            if random.random() < 0.10:
                kind = random.choice(["W", "M", "S"])
                self.drops.append(Drop(pygame.Vector2(brick.rect.centerx, brick.rect.centery), kind))
        else:
            self.play("hit")
            self.popup(brick.rect.centerx, brick.rect.centery - 6, "-1", (200, 210, 230), 14)

    def apply_drop(self, kind: str) -> None:
        if kind == "W":
            self.target_w = min(210, self.target_w + 45)
            self.popup(self.paddle_x, self.paddle_y - 30, "挡板加宽", LIME, 16)
        elif kind == "M":
            if len(self.balls) < 5:
                src = self.balls[0]
                for _ in range(2):
                    ang = random.uniform(-0.9, 0.9)
                    nb = Ball(src.pos.copy(),
                              pygame.Vector2(math.sin(ang), -math.cos(ang)).normalize() * 360)
                    self.balls.append(nb)
            self.popup(self.paddle_x, self.paddle_y - 30, "多球", CYAN, 16)
        elif kind == "S":
            self.slow = max(self.slow, 5.0)
            self.popup(self.paddle_x, self.paddle_y - 30, "慢速", PURPLE, 16)
        self.score += 25
        self.ring(self.paddle_x, self.paddle_y, WHITE, 10, 360, width=2, vertical=False, max_r=80)

    def play(self, key: str) -> None:
        s = self.sounds.get(key)
        if s:
            s.play()

    # ---------------------------------------------------------------- 绘制
    def draw(self) -> None:
        if self.state == "menu":
            self.draw_menu()
            return
        surf = self.screen
        surf.fill(BG)
        self.draw_background(surf)

        off = (0, 0)
        if self.shake > 0:
            amp = 8 * self.shake
            off = (random.uniform(-amp, amp), random.uniform(-amp, amp))

        layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.draw_bricks(layer)
        self.draw_drops(layer)
        self.draw_paddle(layer)
        self.draw_balls(layer)
        self.draw_shards(layer)
        self.draw_waves(layer)
        self.draw_particles(layer)
        surf.blit(layer, off)

        self.draw_texts(surf)
        self.draw_hud(surf)
        if self.slow > 0:
            self.draw_chrono_overlay(surf)
        if self.flash > 0:
            veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            veil.fill((255, 255, 255, int(70 * min(1.0, self.flash))))
            surf.blit(veil, (0, 0))

        if self.state == "over":
            self.draw_result(surf, "游戏结束", f"得分 {self.score}　最高 {self.best}",
                             PINK, "再来一局")
        elif self.state == "win":
            self.draw_result(surf, f"第 {self.level - 1} 关通过！", "下一关球速更快",
                             LIME, "继续")

    # ---------------------------------------------------------------- 开始界面
    def draw_menu(self) -> None:
        surf = self.screen
        surf.fill(BG)
        self.draw_menu_background(surf)

        t = self.menu_t
        # 装饰：缓缓上升的霓虹砖块
        for i, (x, y, w, col, spd) in enumerate(getattr(self, "menu_bricks", [])):
            yy = (y - t * spd) % (HEIGHT + 120) - 60
            alpha = 30 + int(20 * math.sin(t * 1.4 + i))
            rect = pygame.Rect(int(x), int(yy), w, 18)
            block = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
            pygame.draw.rect(block, (*col, alpha), block.get_rect(), border_radius=6)
            surf.blit(block, rect.topleft)

        # 标题（轻微上下浮动 + 辉光）
        float_y = math.sin(t * 1.6) * 5
        title = self.font_title.render("霓虹打砖块", True, WHITE)
        glow = self.font_title.render("霓虹打砖块", True, CYAN)
        glow.set_alpha(70)
        for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3)):
            surf.blit(glow, glow.get_rect(center=(WIDTH // 2 + dx, 150 + float_y + dy)))
        surf.blit(title, title.get_rect(center=(WIDTH // 2, 150 + float_y)))

        sub = self.font_small.render("NEON BREAKOUT · 只用鼠标的弹球游戏", True, DIM)
        surf.blit(sub, sub.get_rect(center=(WIDTH // 2, 236 + float_y)))

        # 技能说明卡
        cards = [
            ("时缓", "右键", "时间流速 35%", CYAN),
            ("分裂", "中键", "每个球变三个", LIME),
            ("冲击波", "左键", "向上扫一条光带", GOLD),
        ]
        total_w = len(cards) * 210 + (len(cards) - 1) * 16
        x0 = (WIDTH - total_w) // 2
        for i, (name, key, desc, col) in enumerate(cards):
            rect = pygame.Rect(x0 + i * 226, 268, 210, 96)
            panel = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
            pygame.draw.rect(panel, (12, 16, 26, 215), panel.get_rect(), border_radius=12)
            pygame.draw.rect(panel, (*col, 110), panel.get_rect(), width=1, border_radius=12)
            surf.blit(panel, rect.topleft)
            chip = pygame.Rect(rect.x + 14, rect.y + 14, 46, 22)
            pygame.draw.rect(surf, (*col, 255), chip, border_radius=6)
            kt = self.font_tiny.render(key, True, (10, 12, 20))
            surf.blit(kt, kt.get_rect(center=chip.center))
            nt = self.font_mid.render(name, True, col)
            surf.blit(nt, (rect.x + 70, rect.y + 12))
            dt_ = self.font_tiny.render(desc, True, DIM)
            surf.blit(dt_, (rect.x + 14, rect.y + 62))

        # 开始按钮
        btn = pygame.Rect(WIDTH // 2 - 130, 410, 260, 66)
        self.btn_rect = btn
        self.draw_button(surf, btn, "开始游戏", CYAN, self.btn_hover, self.btn_press)

        if self.best:
            b = self.font_small.render(f"最高分  {self.best:06d}", True, GOLD)
            surf.blit(b, b.get_rect(center=(WIDTH // 2, 508)))

        foot = self.font_tiny.render("移动鼠标控制挡板 · 点击按钮开始游戏", True, DIM)
        surf.blit(foot, foot.get_rect(center=(WIDTH // 2, HEIGHT - 46)))
        tip = self.font_tiny.render("3 条命 · 清空砖块过关 · 接住道具别漏", True, (70, 80, 96))
        surf.blit(tip, tip.get_rect(center=(WIDTH // 2, HEIGHT - 26)))

    def draw_menu_background(self, surf: pygame.Surface) -> None:
        for x in range(0, WIDTH, 48):
            pygame.draw.line(surf, GRID, (x, 0), (x, HEIGHT))
        for y in range(0, HEIGHT, 48):
            pygame.draw.line(surf, GRID, (0, y), (WIDTH, y))
        # 顶部与底部霓虹光带
        top = pygame.Surface((WIDTH, 160), pygame.SRCALPHA)
        for i in range(160):
            a = max(0, 40 - i // 4)
            pygame.draw.line(top, (*CYAN, a), (0, i), (WIDTH, i))
        surf.blit(top, (0, 0))
        for x, y, s, b in self.stars:
            a = int(50 + 90 * b * (0.5 + 0.5 * math.sin(self.menu_t * s + x * 0.05)))
            pygame.draw.circle(surf, (a, a, min(255, a + 30)), (x, y), 1)

    def draw_button(self, surf: pygame.Surface, rect: pygame.Rect, label: str,
                    color: tuple, hover: bool, press: float) -> None:
        grow = 4 if hover else 0
        r = rect.inflate(grow * 2, grow * 2)
        glow = pygame.Surface((r.w + 60, r.h + 60), pygame.SRCALPHA)
        pygame.draw.rect(glow, (*color, 22 + int(36 * hover)), glow.get_rect(),
                         border_radius=30)
        surf.blit(glow, (r.x - 30, r.y - 30))
        body = tuple(min(255, int(c * (1.0 + 0.15 * hover))) for c in (18, 26, 38))
        pygame.draw.rect(surf, body, r, border_radius=14)
        pygame.draw.rect(surf, color, r, width=2 if not hover else 3, border_radius=14)
        text = self.font_mid.render(label, True, color if not hover else WHITE)
        surf.blit(text, text.get_rect(center=r.center))
        tri = [(r.x + 46, r.centery - 10), (r.x + 46, r.centery + 10), (r.x + 66, r.centery)]
        pygame.draw.polygon(surf, color, tri)

    def draw_result(self, surf: pygame.Surface, title: str, sub: str,
                    color: tuple, btn_label: str) -> None:
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((4, 6, 12, 200))
        surf.blit(veil, (0, 0))
        t = self.font_big.render(title, True, color)
        surf.blit(t, t.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 90)))
        s = self.font_small.render(sub, True, WHITE)
        surf.blit(s, s.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 34)))
        btn = pygame.Rect(WIDTH // 2 - 120, HEIGHT // 2 + 10, 240, 62)
        self.btn_rect = btn
        self.draw_button(surf, btn, btn_label, color, self.btn_hover, self.btn_press)
        tip = self.font_tiny.render("右键 时缓 · 中键 分裂 · 左键 发球/冲击波", True, DIM)
        surf.blit(tip, tip.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 108)))

    def draw_background(self, surf: pygame.Surface) -> None:
        for x in range(0, WIDTH, 48):
            pygame.draw.line(surf, GRID, (x, 0), (x, HEIGHT))
        for y in range(0, HEIGHT, 48):
            pygame.draw.line(surf, GRID, (0, y), (WIDTH, y))
        for x, y, s, b in self.stars:
            a = int(40 + 80 * b * (0.5 + 0.5 * math.sin(self.time * s + x * 0.05)))
            pygame.draw.circle(surf, (a, a, min(255, a + 30)), (x, y), 1)

    def draw_bricks(self, surf: pygame.Surface) -> None:
        for b in self.bricks:
            r = b.rect.copy()
            if b.shake > 0:
                r.x += random.uniform(-2.5, 2.5)
                r.y += random.uniform(-1.5, 1.5)
                b.shake -= 0.12
            glow = pygame.Surface((r.w + 14, r.h + 14), pygame.SRCALPHA)
            pygame.draw.rect(glow, (*b.color, 46), glow.get_rect(), border_radius=10)
            surf.blit(glow, (r.x - 7, r.y - 7))
            body = b.color if b.hp >= b.max_hp else tuple(int(c * 0.55) for c in b.color)
            if b.flash > 0:
                body = tuple(min(255, int(c + 120 * b.flash)) for c in body)
                b.flash = max(0.0, b.flash - 0.12)
            pygame.draw.rect(surf, body, r, border_radius=6)
            pygame.draw.rect(surf, (255, 255, 255, 80), r, width=1, border_radius=6)
            if b.max_hp > 1:
                pygame.draw.rect(surf, (*WHITE, 80), r.inflate(-10, -10), width=1, border_radius=4)

    def draw_paddle(self, surf: pygame.Surface) -> None:
        w = int(self.paddle_w)
        rect = pygame.Rect(int(self.paddle_x - w / 2), int(self.paddle_y), w, PADDLE_H)
        glow = pygame.Surface((w + 44, PADDLE_H + 44), pygame.SRCALPHA)
        alpha = 40 + int(60 * self.paddle_pulse)
        pygame.draw.rect(glow, (*CYAN, alpha), glow.get_rect(), border_radius=20)
        surf.blit(glow, (rect.x - 22, rect.y - 22))
        pygame.draw.rect(surf, CYAN, rect, border_radius=7)
        pygame.draw.rect(surf, (255, 255, 255, 160), rect.inflate(-8, -6), width=1, border_radius=5)

    def draw_balls(self, surf: pygame.Surface) -> None:
        for b in self.balls:
            for i, (tx, ty, hue) in enumerate(b.trail):
                k = i / max(1, len(b.trail))
                col = (min(255, int(120 + 100 * math.sin(hue + k * 3))),
                       min(255, int(200 * k + 40)),
                       min(255, int(220 * k + 60)))
                pygame.draw.circle(surf, (*col, int(120 * k)), (int(tx), int(ty)),
                                   max(1, int(b.radius * (0.25 + 0.7 * k))))
            g = pygame.Surface((int(b.radius * 6), int(b.radius * 6)), pygame.SRCALPHA)
            pygame.draw.circle(g, (*CYAN, 50), (g.get_width() // 2, g.get_height() // 2),
                               int(b.radius * 2.4))
            surf.blit(g, (b.pos.x - b.radius * 3, b.pos.y - b.radius * 3))
            pygame.draw.circle(surf, (255, 255, 255), (int(b.pos.x), int(b.pos.y)), int(b.radius))
            pygame.draw.circle(surf, (*CYAN, 140), (int(b.pos.x), int(b.pos.y)),
                               int(b.radius + 4), width=2)

    def draw_shards(self, surf: pygame.Surface) -> None:
        for s in self.shards:
            k = s.life / s.max_life
            pts = [(s.pos.x + math.cos(s.angle + i * 2.1) * s.size * k,
                    s.pos.y + math.sin(s.angle + i * 2.1) * s.size * k) for i in range(3)]
            pygame.draw.polygon(surf, (*s.color, int(220 * k)), pts)

    def draw_waves(self, surf: pygame.Surface) -> None:
        for w in self.waves:
            if w.sweep:
                band = pygame.Surface((int(w.width), 30), pygame.SRCALPHA)
                pygame.draw.rect(band, (*w.color, 110), band.get_rect(), border_radius=15)
                pygame.draw.rect(band, (*w.color, 220), band.get_rect(), width=2,
                                 border_radius=15)
                surf.blit(band, (w.pos.x - w.width / 2, w.pos.y - 15))
                continue
            k = 1.0 - min(1.0, w.radius / (max(WIDTH, HEIGHT) * 1.1))
            a = int(180 * k)
            if w.vertical:
                pygame.draw.circle(surf, (*w.color, a), (int(w.pos.x), int(w.pos.y)),
                                   int(w.radius), width=w.width)
            else:
                rect = pygame.Rect(w.pos.x - w.radius, w.pos.y - w.radius * 0.25,
                                   w.radius * 2, w.radius * 0.5)
                pygame.draw.ellipse(surf, (*w.color, a), rect, width=max(1, w.width - 1))

    def draw_particles(self, surf: pygame.Surface) -> None:
        for p in self.particles:
            a = max(0, int(255 * p.life / p.max_life))
            r = max(1, int(p.size * p.life / p.max_life * 1.8))
            pygame.draw.circle(surf, (*p.color, a), (int(p.pos.x), int(p.pos.y)), r)

    def draw_texts(self, surf: pygame.Surface) -> None:
        for t in self.texts:
            k = min(1.0, t.life / t.max_life * 1.6)
            f = pygame.font.SysFont("microsoftyaheiui,simhei,arial", t.size, bold=True)
            img = f.render(t.text, True, t.color)
            img.set_alpha(int(255 * k))
            surf.blit(img, img.get_rect(center=(int(t.pos.x), int(t.pos.y))))

    def draw_drops(self, surf: pygame.Surface) -> None:
        colors = {"W": LIME, "M": CYAN, "S": PURPLE}
        for d in self.drops:
            c = colors[d.kind]
            cy = math.sin(d.phase) * 3
            rect = pygame.Rect(int(d.pos.x - 13), int(d.pos.y - 13 + cy), 26, 26)
            glow = pygame.Surface((52, 52), pygame.SRCALPHA)
            pygame.draw.rect(glow, (*c, 70), glow.get_rect(), border_radius=15)
            surf.blit(glow, (rect.x - 13, rect.y - 13))
            pygame.draw.rect(surf, c, rect, border_radius=8)
            pygame.draw.rect(surf, (10, 12, 20), rect, width=2, border_radius=8)
            label = self.font_small.render(d.kind, True, (10, 12, 20))
            surf.blit(label, label.get_rect(center=rect.center))

    def draw_hud(self, surf: pygame.Surface) -> None:
        score = self.font_mid.render(f"{self.score:06d}", True, WHITE)
        surf.blit(score, (28, 24))
        if self.combo >= 3:
            c = self.font_small.render(f"COMBO ×{max(1, self.combo // 3)}", True, GOLD)
            surf.blit(c, (30, 58))

        lvl = self.font_small.render(f"LEVEL {self.level}", True, DIM)
        surf.blit(lvl, lvl.get_rect(midtop=(WIDTH // 2, 26)))

        for i in range(self.lives):
            x = WIDTH - 40 - i * 34
            pygame.draw.circle(surf, PINK, (x, 38), 9)
            pygame.draw.circle(surf, (255, 255, 255), (x - 3, 35), 2)

        self.draw_skills(surf)

    def draw_skills(self, surf: pygame.Surface) -> None:
        x0, y0 = 24, HEIGHT - 76
        for i, (key, info) in enumerate(SKILLS.items()):
            rect = pygame.Rect(x0 + i * 122, y0, 110, 52)
            ready = self.cd[key] <= 0
            bg = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
            pygame.draw.rect(bg, (12, 16, 26, 220), bg.get_rect(), border_radius=10)
            pygame.draw.rect(bg, (*info["color"], 90 if ready else 40), bg.get_rect(),
                             width=1, border_radius=10)
            surf.blit(bg, rect.topleft)
            name = self.font_tiny.render(info["name"], True, info["color"] if ready else DIM)
            surf.blit(name, (rect.x + 10, rect.y + 8))
            hint = self.font_tiny.render(info["hint"], True, DIM)
            surf.blit(hint, (rect.x + 10, rect.y + 30))
            if not ready:
                ratio = 1 - self.cd[key] / info["cd"]
                bar = pygame.Surface((max(1, int((rect.w - 12) * ratio)), 3), pygame.SRCALPHA)
                bar.fill((*info["color"], 90))
                surf.blit(bar, (rect.x + 6, rect.y + 46))
                t = self.font_tiny.render(f"{self.cd[key]:.1f}", True, WHITE)
                surf.blit(t, t.get_rect(topright=(rect.right - 8, rect.y + 8)))

    def draw_chrono_overlay(self, surf: pygame.Surface) -> None:
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((20, 80, 120, 26))
        surf.blit(veil, (0, 0))
        edge = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        for i in range(26):
            pygame.draw.rect(edge, (0, 20, 40, 3 + i),
                             pygame.Rect(i * 8, i * 8, WIDTH - i * 16, HEIGHT - i * 16),
                             width=8)
        surf.blit(edge, (0, 0))
        t = self.font_tiny.render("CHRONO", True, CYAN)
        surf.blit(t, t.get_rect(topright=(WIDTH - 24, 62)))

    def draw_overlay(self, surf: pygame.Surface, title: str, sub: str, color: tuple) -> None:
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((4, 6, 12, 195))
        surf.blit(veil, (0, 0))
        t = self.font_big.render(title, True, color)
        surf.blit(t, t.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 40)))
        s = self.font_small.render(sub, True, WHITE)
        surf.blit(s, s.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 30)))
        tip = self.font_small.render("右键 时缓 · 中键 分裂 · 左键 发球/冲击波", True, DIM)
        surf.blit(tip, tip.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 74)))

    # ---------------------------------------------------------------- 主循环
    async def run(self) -> None:
        running = True
        while running:
            dt = min(0.033, self.clock.tick(FPS) / 1000)
            await asyncio.sleep(0)   # 把线程还给浏览器，否则页面卡死
            running = self.handle()
            self.update(dt)
            self.draw()
            pygame.display.flip()
        pygame.quit()

    def shoot(self, path: str, frames: int = 220, mouse_x: int = WIDTH // 2,
              use_skills: bool = True) -> None:
        self.state = "playing"
        self.paddle_x = mouse_x
        self.target_w = 150
        self.launch()
        for i in range(frames):
            if use_skills and i == 30:
                self.cast("split")
            if use_skills and i == 80:
                self.cast("wave")
            if use_skills and i == 120:
                self.cast("chrono")
            self.update(1 / 60)
            self.draw()
        pygame.image.save(self.screen, path)


async def main() -> int:
    if "--screenshot" in sys.argv:
        idx = sys.argv.index("--screenshot")
        path = sys.argv[idx + 1] if len(sys.argv) > idx + 1 else "shot.png"
        g = Game(headless=True)
        g.shoot(path)
        print("saved", path)
        return 0
    await Game().run()
    return 0


# 网页版：asyncio.run 必须在模块级，pygbag 才能接管
asyncio.run(main())
