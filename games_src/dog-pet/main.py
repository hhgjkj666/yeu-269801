# -*- coding: utf-8 -*-
"""
勇者狗狗桌宠 · 网页版（卓洁 299820260026 原版重写）
====================================================

原版是 PySide6 桌面宠物：无边框透明窗口 + QMovie 播 GIF + winsound 音效，
还能从右键菜单进「飙车狗」和「2048」。浏览器里既没有 Qt 也没有桌面窗口，
所以这里把同一套玩法搬到画布上：

* 贴图：原工程的 13 个 GIF（duodong1~14）逐帧抽成精灵图，状态一个不少
* 行为：会追着鼠标走（run）、凑近就盯着你看（eyes）、点一下会招手（wave）、
        双击吓一跳（shock）、右键生气（angry）、按住能拖起来甩出去（drag + 重力弹跳）、
        长时间不理它会自己发呆
* 音效：原工程的 4 个 wav 转成 ogg，浏览器里拿不到音频就静音
* 小游戏：按 1 进「飙车狗」（躲落下的障碍，越跑越快）、按 2 进「2048」（原版贴图）

操作：鼠标移动/点/拖；1 / 2 进小游戏，Esc 回到宠物。
"""

import asyncio
import json
import math
import os
import random

import pygame

# ---------------------------------------------------------------- 基础设置
WIDTH, HEIGHT = 900, 620
GROUND = 560
FPS = 60
PET_SIZE = 160

pygame.display.init()
pygame.font.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("勇者狗狗桌宠 · 网页版")
clock = pygame.time.Clock()
try:
    pygame.mixer.init(44100, -16, 2, 512)
except Exception:
    pass

font = pygame.font.SysFont("simhei,microsoftyahei,arial", 22)
font_small = pygame.font.SysFont("simhei,microsoftyahei,arial", 16)
font_big = pygame.font.SysFont("simhei,microsoftyahei,arial", 40, bold=True)

BG_TOP = (246, 250, 255)
BG_BOTTOM = (222, 236, 248)


def load_meta():
    try:
        with open("anim/meta.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


META = load_meta()


def load_anim(name):
    """把一个精灵图切成帧；缺文件就退回 idle。"""
    try:
        m = META[name]
        sheet = pygame.image.load("anim/%s.png" % name)
        try:
            sheet = sheet.convert_alpha()
        except Exception:
            pass
        fw, fh = int(m["w"]), int(m["h"])
        frames = [sheet.subsurface(pygame.Rect(i * fw, 0, fw, fh))
                  for i in range(int(m["frames"]))]
        return frames, float(m.get("fps", 10))
    except Exception:
        if name != "idle":
            return load_anim("idle")
        surf = pygame.Surface((PET_SIZE, PET_SIZE), pygame.SRCALPHA)
        pygame.draw.ellipse(surf, (230, 200, 150), (10, 30, 140, 120))
        return [surf], 8.0


ANIMS = {}


def anim(name):
    if name not in ANIMS:
        ANIMS[name] = load_anim(name)
    return ANIMS[name]


def load_sound(fn):
    try:
        return pygame.mixer.Sound("snd/%s.ogg" % fn)
    except Exception:
        return None


SND = {k: load_sound(k) for k in ("snd_dog_click", "snd_dog_fall",
                                  "snd_dog_intro", "snd_dog_pop")}


def play(key):
    s = SND.get(key)
    if s is not None:
        try:
            s.play()
        except Exception:
            pass


# ---------------------------------------------------------------- 背景
def build_bg():
    bg = pygame.Surface((WIDTH, HEIGHT))
    for y in range(HEIGHT):
        k = y / HEIGHT
        bg.fill((int(BG_TOP[0] + (BG_BOTTOM[0] - BG_TOP[0]) * k),
                 int(BG_TOP[1] + (BG_BOTTOM[1] - BG_TOP[1]) * k),
                 int(BG_TOP[2] + (BG_BOTTOM[2] - BG_TOP[2]) * k)),
                (0, y, WIDTH, 1))
    # 地板
    pygame.draw.rect(bg, (226, 214, 196), (0, GROUND, WIDTH, HEIGHT - GROUND))
    pygame.draw.line(bg, (198, 184, 165), (0, GROUND), (WIDTH, GROUND), 3)
    for x in range(0, WIDTH, 90):
        pygame.draw.line(bg, (214, 201, 182), (x, GROUND + 6), (x, HEIGHT), 1)
    # 小装饰：地毯
    pygame.draw.ellipse(bg, (238, 226, 210), (WIDTH // 2 - 220, GROUND - 14, 440, 46))
    return bg


BG = build_bg()


# ---------------------------------------------------------------- 2048
class Game2048:
    CELL = 72
    GAP = 8

    def __init__(self):
        self.reset()

    @property
    def board_px(self):
        return 4 * self.CELL + 5 * self.GAP

    @property
    def origin(self):
        return ((WIDTH - self.board_px) // 2, (HEIGHT - self.board_px) // 2 - 20)

    def reset(self):
        self.grid = [[0] * 4 for _ in range(4)]
        self.score = 0
        self.over = False
        self.win = False
        self.spawn()
        self.spawn()

    def spawn(self):
        empty = [(r, c) for r in range(4) for c in range(4) if self.grid[r][c] == 0]
        if not empty:
            return
        r, c = random.choice(empty)
        self.grid[r][c] = 4 if random.random() < 0.1 else 2

    def slide(self, line):
        vals = [v for v in line if v]
        out, gained, i = [], 0, 0
        while i < len(vals):
            if i + 1 < len(vals) and vals[i] == vals[i + 1]:
                out.append(vals[i] * 2)
                gained += vals[i] * 2
                i += 2
            else:
                out.append(vals[i])
                i += 1
        out += [0] * (4 - len(out))
        return out, gained

    def move(self, direction):
        if self.over:
            return
        moved = False
        grid = [row[:] for row in self.grid]
        if direction in ("left", "right"):
            for r in range(4):
                line = grid[r] if direction == "left" else grid[r][::-1]
                new, gained = self.slide(line)
                if direction == "right":
                    new = new[::-1]
                if new != grid[r]:
                    moved = True
                self.grid[r] = new
                self.score += gained
        else:
            for c in range(4):
                col = [grid[r][c] for r in range(4)]
                line = col if direction == "up" else col[::-1]
                new, gained = self.slide(line)
                if direction == "down":
                    new = new[::-1]
                if new != col:
                    moved = True
                for r in range(4):
                    self.grid[r][c] = new[r]
                self.score += gained
        if moved:
            self.spawn()
            if any(2048 in row for row in self.grid):
                self.win = True
            if not self.can_move():
                self.over = True

    def can_move(self):
        for r in range(4):
            for c in range(4):
                if self.grid[r][c] == 0:
                    return True
                if c + 1 < 4 and self.grid[r][c] == self.grid[r][c + 1]:
                    return True
                if r + 1 < 4 and self.grid[r][c] == self.grid[r + 1][c]:
                    return True
        return False

    def draw(self, surf):
        ox, oy = self.origin
        panel = pygame.Surface((self.board_px + 16, self.board_px + 70), pygame.SRCALPHA)
        panel.fill((255, 255, 255, 235))
        surf.blit(panel, (ox - 8, oy - 56))
        t = font.render("2048 · 得分 %d" % self.score, True, (70, 80, 100))
        surf.blit(t, (ox, oy - 44))
        hint = font_small.render("方向键移动 · Esc 回到狗狗", True, (140, 150, 170))
        surf.blit(hint, (ox + 220, oy - 38))

        bg_rect = pygame.Rect(ox, oy, self.board_px, self.board_px)
        pygame.draw.rect(surf, (205, 193, 180), bg_rect, border_radius=8)
        for r in range(4):
            for c in range(4):
                x = ox + self.GAP + c * (self.CELL + self.GAP)
                y = oy + self.GAP + r * (self.CELL + self.GAP)
                pygame.draw.rect(surf, (238, 228, 218), (x, y, self.CELL, self.CELL),
                                 border_radius=6)
                v = self.grid[r][c]
                if v:
                    self.draw_tile(surf, v, x, y)

        if self.over or self.win:
            msg = "达成 2048！" if self.win and not self.over else "没有可移动的了"
            t = font.render(msg, True, (200, 70, 70))
            surf.blit(t, t.get_rect(center=(WIDTH // 2, oy + self.board_px + 26)))

    _tiles = {}

    def draw_tile(self, surf, value, x, y):
        img = self._tiles.get(value)
        if img is None:
            try:
                raw = pygame.image.load("tiles/%d.png" % value)
                img = pygame.transform.smoothscale(raw, (self.CELL - 4, self.CELL - 4))
            except Exception:
                img = None
            self._tiles[value] = img
        if img is not None:
            surf.blit(img, (x + 2, y + 2))
        else:
            pygame.draw.rect(surf, (240, 200, 120), (x, y, self.CELL, self.CELL),
                             border_radius=6)
            t = font.render(str(value), True, (90, 70, 40))
            surf.blit(t, t.get_rect(center=(x + self.CELL // 2, y + self.CELL // 2)))


# ---------------------------------------------------------------- 飙车狗
class Runner:
    """原版「飙车狗」：狗狗在底部跟着鼠标左右跑，躲开天上掉下来的障碍。"""

    PET_W = 90

    def __init__(self):
        self.reset()

    def reset(self):
        self.x = WIDTH / 2
        self.score = 0
        self.speed = 4.0
        self.obstacles = []
        self.dead = False
        self.t = 0.0

    def update(self, dt, mouse_x):
        if self.dead:
            return
        self.t += dt
        self.speed += 0.35 * dt
        self.score += 1
        if random.random() < 0.045:
            self.obstacles.append([random.randint(20, WIDTH - 50), -30, 30, 26])
        target = max(self.PET_W // 2, min(WIDTH - self.PET_W // 2, mouse_x))
        self.x += (target - self.x) * 0.22
        pet_rect = pygame.Rect(int(self.x - self.PET_W // 2 + 8), GROUND - 62,
                               self.PET_W - 16, 62)
        for ob in list(self.obstacles):
            ob[1] += self.speed
            if pet_rect.colliderect(pygame.Rect(ob[0], int(ob[1]), ob[2], ob[3])):
                self.dead = True
                play("snd_dog_fall")
                return
            if ob[1] > HEIGHT:
                self.obstacles.remove(ob)
                self.score += 10

    def draw(self, surf, frames, fps, t):
        for ob in self.obstacles:
            pygame.draw.rect(surf, (120, 130, 150), (ob[0], int(ob[1]), ob[2], ob[3]),
                             border_radius=4)
            pygame.draw.rect(surf, (80, 90, 110), (ob[0], int(ob[1]), ob[2], 6),
                             border_radius=3)
        idx = int(t * fps) % len(frames)
        img = frames[idx]
        surf.blit(img, (int(self.x - img.get_width() / 2), GROUND - img.get_height() + 10))
        t1 = font.render("飙车狗 · 得分 %d" % self.score, True, (60, 70, 90))
        surf.blit(t1, (30, 24))
        hint = font_small.render("移动鼠标左右躲 · Esc 回到狗狗", True, (120, 130, 150))
        surf.blit(hint, (30, 56))
        if self.dead:
            msg = font_big.render("撞到啦！", True, (200, 70, 70))
            surf.blit(msg, msg.get_rect(center=(WIDTH // 2, 200)))
            s = font.render("得分 %d · 点一下重新开始" % self.score, True, (90, 100, 120))
            surf.blit(s, s.get_rect(center=(WIDTH // 2, 250)))


# ---------------------------------------------------------------- 宠物
class Pet:
    def __init__(self):
        self.x = WIDTH / 2
        self.y = GROUND
        self.vx = self.vy = 0.0
        self.falling = False
        self.dragging = False
        self.flip = False
        self.state = "intro_dog"
        self.t = 0.0
        self.state_time = 0.0
        self.override = None
        self.idle_time = 0.0
        self.mouse_prev = pygame.mouse.get_pos()
        self.drag_hist = []
        play("snd_dog_intro")
        self.intro_stage = 0

    def set_state(self, name, force=False):
        if self.state == name and not force:
            return
        self.state = name
        self.state_time = 0.0

    def pet_rect(self):
        return pygame.Rect(int(self.x - PET_SIZE / 2), int(self.y - PET_SIZE), PET_SIZE, PET_SIZE)

    def update(self, dt):
        mx, my = pygame.mouse.get_pos()
        moved = (mx, my) != self.mouse_prev
        if moved:
            self.mouse_prev = (mx, my)
            self.idle_time = 0.0
            if self.override:
                self.override = None
        else:
            self.idle_time += dt
        self.t += dt
        self.state_time += dt

        # 开场：先跑进来，再蹦一下
        if self.state in ("intro_dog", "intro_pop"):
            if self.state == "intro_dog" and self.state_time > 1.2:
                self.set_state("intro_pop", force=True)
                play("snd_dog_pop")
            elif self.state == "intro_pop" and self.state_time > 1.6:
                self.set_state("idle", force=True)
            return

        # 拖拽中
        if self.dragging:
            self.set_state("drag")
            return

        # 被甩出去：重力 + 落地弹跳
        if self.falling:
            self.vy += 1600 * dt
            self.x += self.vx * dt
            self.y += self.vy * dt
            if self.y >= GROUND:
                self.y = GROUND
                self.vy = -self.vy * 0.32
                self.vx *= 0.8
                if abs(self.vy) < 60:
                    self.vy = 0
                    self.vx = 0
                    self.falling = False
                    self.set_state("cute", force=True)
            self.x = max(PET_SIZE / 2, min(WIDTH - PET_SIZE / 2, self.x))
            return

        # 一次性动作播完回 idle
        if self.state in ("wave", "cute", "shock", "angry", "sweat", "shout"):
            dur = {"wave": 1.2, "cute": 1.4, "shock": 0.9, "angry": 1.0,
                   "sweat": 1.0, "shout": 1.1}[self.state]
            if self.state_time > dur:
                self.set_state("idle", force=True)
            return

        # 长时间没人理 → 发呆 / 偶尔招手
        if self.idle_time > 8 and self.state != "idle":
            self.set_state("idle")

        dx = self.x - mx
        dy = (self.y - PET_SIZE / 2) - my
        dist = math.hypot(dx, dy)
        if dx > 4:
            self.flip = False
        elif dx < -4:
            self.flip = True

        if dist > 170:
            # 追鼠标
            self.set_state("run")
            speed = 150.0
            self.x += (-dx / dist) * speed * dt
            self.x = max(PET_SIZE / 2, min(WIDTH - PET_SIZE / 2, self.x))
        else:
            self.set_state("eyes")

    def draw(self, surf):
        frames, fps = anim(self.state)
        idx = int(self.t * fps) % len(frames)
        img = frames[idx]
        if self.flip:
            img = pygame.transform.flip(img, True, False)
        surf.blit(img, (int(self.x - img.get_width() / 2), int(self.y - img.get_height())))


# ---------------------------------------------------------------- 主程序
class App:
    def __init__(self):
        self.pet = Pet()
        self.g2048 = None
        self.runner = None
        self.mode = "pet"        # pet / 2048 / runner
        self.menu_open = False
        self.btn_start = pygame.Rect(0, 0, 0, 0)

    # -------- 输入
    def handle(self):
        pet = self.pet
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return False
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    if self.mode != "pet":
                        self.mode = "pet"
                    else:
                        return False
                elif e.key == pygame.K_1:
                    self.runner = Runner()
                    self.mode = "runner"
                elif e.key == pygame.K_2:
                    self.g2048 = Game2048()
                    self.mode = "2048"
                elif self.mode == "2048" and self.g2048:
                    if e.key == pygame.K_LEFT:
                        self.g2048.move("left")
                    elif e.key == pygame.K_RIGHT:
                        self.g2048.move("right")
                    elif e.key == pygame.K_UP:
                        self.g2048.move("up")
                    elif e.key == pygame.K_DOWN:
                        self.g2048.move("down")
                    elif e.key == pygame.K_r:
                        self.g2048.reset()
                continue

            if self.mode == "runner":
                if e.type == pygame.MOUSEBUTTONDOWN and self.runner and self.runner.dead:
                    self.runner.reset()
                continue

            if self.mode == "2048":
                continue

            # 宠物模式的鼠标
            if e.type == pygame.MOUSEBUTTONDOWN:
                if e.button == 1 and pet.pet_rect().collidepoint(e.pos):
                    pet.dragging = True
                    pet.drag_hist = [(e.pos[0], e.pos[1], pygame.time.get_ticks())]
                    pet.set_state("drag", force=True)
                    play("snd_dog_click")
                elif e.button == 3:
                    pet.set_state("angry", force=True)
            elif e.type == pygame.MOUSEMOTION:
                if pet.dragging:
                    pet.x = max(PET_SIZE / 2, min(WIDTH - PET_SIZE / 2, e.pos[0]))
                    pet.y = max(PET_SIZE + 20, min(GROUND, e.pos[1]))
                    pet.drag_hist.append((e.pos[0], e.pos[1], pygame.time.get_ticks()))
                    pet.drag_hist = pet.drag_hist[-8:]
            elif e.type == pygame.MOUSEBUTTONUP and e.button == 1 and pet.dragging:
                pet.dragging = False
                # 用最后几帧的位移算甩出去的初速度
                vx = vy = 0.0
                if len(pet.drag_hist) >= 2:
                    (x0, y0, t0), (x1, y1, t1) = pet.drag_hist[0], pet.drag_hist[-1]
                    dt = max(0.01, (t1 - t0) / 1000.0)
                    vx = max(-1200, min(1200, (x1 - x0) / dt * 0.6))
                    vy = max(-900, min(900, (y1 - y0) / dt * 0.6))
                pet.vx, pet.vy = vx, vy
                pet.falling = True
                if pet.y < GROUND:
                    play("snd_dog_fall")
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and not pet.dragging:
                # 点身子 → 招手；连点两次 → 吓一跳
                if pet.pet_rect().collidepoint(e.pos):
                    if pet.state in ("wave", "cute"):
                        pet.set_state("shock", force=True)
                        play("snd_dog_pop")
                    else:
                        pet.set_state("wave", force=True)
                        play("snd_dog_click")
        return True

    def update(self, dt):
        if self.mode == "pet":
            self.pet.update(dt)
        elif self.mode == "runner":
            self.runner.update(dt, pygame.mouse.get_pos()[0])

    def draw(self):
        screen.blit(BG, (0, 0))
        if self.mode == "pet":
            self.pet.draw(screen)
            t = font.render("鼠标靠近它会盯着你，走远它会追 · 按住可以拖起来", True, (90, 100, 120))
            screen.blit(t, (24, 20))
            k = font_small.render("1 飙车狗    2 2048    Esc 退出", True, (130, 140, 160))
            screen.blit(k, (24, 52))
            name = font_small.render("勇者狗狗 · 卓洁 299820260026", True, (160, 168, 184))
            screen.blit(name, (WIDTH - name.get_width() - 20, HEIGHT - 26))
        elif self.mode == "runner":
            frames, fps = anim("game")
            self.runner.draw(screen, frames, fps, self.pet.t)
        else:
            self.g2048.draw(screen)
        pygame.display.flip()

    async def run(self):
        running = True
        while running:
            dt = min(0.05, clock.tick(FPS) / 1000.0)
            running = self.handle()
            self.update(dt)
            self.draw()
            await asyncio.sleep(0)


app = App()

# 网页版：asyncio.run 必须在模块级，pygbag 才能接管
asyncio.run(app.run())
