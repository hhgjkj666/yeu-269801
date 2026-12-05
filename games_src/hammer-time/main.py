"""锤子时间 —— 打地鼠。

核心机制：九宫格洞口随机冒头，灰地鼠打中加分、戴红盔的假地鼠打中扣分；
连续命中叠连击倍率，空锤会断连。30 秒内能打到多少分。
网页版：主循环为 async，每帧 await asyncio.sleep(0)。
"""

import asyncio
import math
import os
import random

import pygame

pygame.display.init()
pygame.font.init()

WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("锤子时间")
clock = pygame.time.Clock()

BG_TOP = (24, 42, 34)
BG_BOTTOM = (16, 30, 26)
HOLE_DARK = (10, 16, 14)
HOLE_RIM = (86, 122, 92)
HOLE_LIP = (36, 58, 44)
MOLE = (150, 112, 82)
MOLE_DARK = (120, 88, 64)
FAKE = (206, 84, 92)
TEXT = (236, 242, 236)
MUTED = (140, 160, 148)
ACCENT = (250, 206, 96)

GRID_X = 200
GRID_Y = 190
GAP_X = 200
GAP_Y = 150
HOLES = [(GRID_X + c * GAP_X, GRID_Y + r * GAP_Y) for r in range(3) for c in range(3)]
GAME_TIME = 30.0


def load_font(size):
    for path in ("font/game.ttf", os.path.join("font", "game.ttf")):
        if os.path.exists(path):
            try:
                return pygame.font.Font(path, size)
            except Exception:
                pass
    for path in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"):
        if os.path.exists(path):
            try:
                return pygame.font.Font(path, size)
            except Exception:
                pass
    return pygame.font.Font(None, size)


F_TITLE = load_font(28)
F_BIG = load_font(46)
F_MID = load_font(22)
F_SMALL = load_font(16)


class Mole:
    __slots__ = ("index", "kind", "age", "life", "hit", "hit_timer")

    def __init__(self, index, kind, life):
        self.index = index
        self.kind = kind
        self.age = 0.0
        self.life = life
        self.hit = False
        self.hit_timer = 0.0

    def rise(self):
        # 0 → 1 的露出比例：前 0.14 秒冒头，最后 0.18 秒缩回
        if self.age < 0.14:
            return self.age / 0.14
        if self.age > self.life - 0.18:
            return max(0.0, (self.life - self.age) / 0.18)
        return 1.0


class Whack:
    def __init__(self):
        self.best = self.read_best()
        self.reset()

    def read_best(self):
        try:
            with open("best.txt", "r", encoding="utf-8") as fh:
                return int(fh.read().strip() or 0)
        except Exception:
            return 0

    def save_best(self):
        try:
            with open("best.txt", "w", encoding="utf-8") as fh:
                fh.write(str(self.best))
        except Exception:
            pass

    def reset(self):
        self.moles = []
        self.score = 0
        self.combo = 0
        self.best_combo = 0
        self.hits = 0
        self.misses = 0
        self.time_left = GAME_TIME
        self.state = "ready"
        self.spawn_timer = 0.4
        self.hammer_t = 0.0
        self.pointer = (WIDTH // 2, HEIGHT // 2)
        self.floats = []
        self.rings = []
        self.shake = 0.0

    def spawn(self):
        busy = {m.index for m in self.moles}
        free = [i for i in range(9) if i not in busy]
        if not free:
            return
        index = random.choice(free)
        elapsed = GAME_TIME - self.time_left
        fake_chance = min(0.32, 0.08 + elapsed * 0.008)
        kind = "fake" if random.random() < fake_chance else "real"
        life = max(0.55, 1.05 - elapsed * 0.012) + random.uniform(0, 0.2)
        self.moles.append(Mole(index, kind, life))

    def whack(self, pos):
        self.hammer_t = 1.0
        hit_any = False
        for mole in self.moles:
            if mole.hit:
                continue
            x, y = HOLES[mole.index]
            ry = mole.rise()
            if not (0.35 < ry):
                continue
            body = pygame.Rect(x - 56, y - 112 * ry, 112, 112 * ry + 26)
            if body.collidepoint(pos):
                mole.hit = True
                mole.hit_timer = 0.28
                hit_any = True
                if mole.kind == "real":
                    self.combo += 1
                    self.best_combo = max(self.best_combo, self.combo)
                    gain = 10 + (self.combo - 1) * 5
                    self.score += gain
                    self.hits += 1
                    self.floats.append([x, y - 60, f"+{gain}", 0.9, ACCENT])
                    self.rings.append([x, y - 40, 0.0, 0.45])
                else:
                    self.combo = 0
                    self.score = max(0, self.score - 15)
                    self.misses += 1
                    self.floats.append([x, y - 60, "-15 假货", 0.9, (240, 110, 110)])
                    self.shake = 0.18
                break
        if not hit_any:
            self.combo = 0
            self.misses += 1
            self.floats.append([pos[0], pos[1] - 20, "空", 0.6, (170, 180, 190)])

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_r):
                if self.state in ("ready", "over"):
                    best = self.best
                    self.reset()
                    self.best = best
                    self.state = "play"
            return
        if event.type == pygame.MOUSEMOTION:
            self.pointer = event.pos
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.pointer = event.pos
            if self.state == "ready":
                self.state = "play"
                self.time_left = GAME_TIME
            elif self.state == "play":
                self.whack(event.pos)
            elif self.state == "over":
                best = self.best
                self.reset()
                self.best = best
                self.state = "play"

    def update(self, dt):
        self.hammer_t = max(0.0, self.hammer_t - dt * 4.0)
        self.shake = max(0.0, self.shake - dt)
        for mole in self.moles[:]:
            mole.age += dt
            mole.hit_timer = max(0.0, mole.hit_timer - dt)
            if mole.age >= mole.life + 0.2:
                self.moles.remove(mole)
                continue
            if not mole.hit and mole.age >= mole.life:
                if mole.kind == "real":
                    self.combo = 0
        for f in self.floats[:]:
            f[1] -= 34 * dt
            f[3] -= dt
            if f[3] <= 0:
                self.floats.remove(f)
        for r in self.rings[:]:
            r[2] += dt
            if r[2] > r[3]:
                self.rings.remove(r)
        if self.state != "play":
            return
        self.time_left -= dt
        if self.time_left <= 0:
            self.time_left = 0
            self.state = "over"
            self.best = max(self.best, self.score)
            self.save_best()
            return
        self.spawn_timer -= dt
        if self.spawn_timer <= 0:
            self.spawn()
            elapsed = GAME_TIME - self.time_left
            self.spawn_timer = max(0.22, 0.62 - elapsed * 0.012) + random.uniform(0, 0.22)

    def draw_hole(self, surf, x, y):
        pygame.draw.ellipse(surf, HOLE_LIP, (x - 78, y - 30, 156, 62))
        pygame.draw.ellipse(surf, HOLE_DARK, (x - 74, y - 26, 148, 54))
        pygame.draw.ellipse(surf, HOLE_RIM, (x - 74, y - 26, 148, 54), 3)
        pygame.draw.ellipse(surf, (26, 40, 32), (x - 74, y - 26, 148, 18))

    def draw_mole(self, surf, mole, x, y):
        ry = mole.rise()
        if ry <= 0.02:
            return
        height = 112 * ry
        top = y - height
        body = pygame.Rect(x - 46, top, 92, height + 22)
        color = MOLE if mole.kind == "real" else FAKE
        if mole.hit:
            color = tuple(min(255, c + 40) for c in color)
        pygame.draw.ellipse(surf, color, (body.x, top, body.width, 104))
        # 耳朵
        pygame.draw.circle(surf, MOLE_DARK, (int(x - 34), int(top + 18)), 13)
        pygame.draw.circle(surf, MOLE_DARK, (int(x + 34), int(top + 18)), 13)
        if mole.kind == "fake":
            pygame.draw.ellipse(surf, (150, 46, 52), (x - 46, top - 6, 92, 30))
            pygame.draw.ellipse(surf, (226, 120, 120), (x - 46, top - 6, 92, 10))
        if ry > 0.55:
            eye_y = top + 38
            if mole.hit:
                pygame.draw.line(surf, (30, 20, 20), (x - 24, eye_y - 6), (x - 8, eye_y + 6), 3)
                pygame.draw.line(surf, (30, 20, 20), (x - 8, eye_y - 6), (x - 24, eye_y + 6), 3)
                pygame.draw.line(surf, (30, 20, 20), (x + 8, eye_y - 6), (x + 24, eye_y + 6), 3)
                pygame.draw.line(surf, (30, 20, 20), (x + 24, eye_y - 6), (x + 8, eye_y + 6), 3)
            else:
                pygame.draw.circle(surf, (28, 22, 22), (int(x - 17), int(eye_y)), 7)
                pygame.draw.circle(surf, (28, 22, 22), (int(x + 17), int(eye_y)), 7)
                pygame.draw.circle(surf, (250, 250, 250), (int(x - 14), int(eye_y - 3)), 2)
                pygame.draw.circle(surf, (250, 250, 250), (int(x + 20), int(eye_y - 3)), 2)
            pygame.draw.ellipse(surf, (60, 40, 40), (x - 12, top + 58, 24, 16))
            pygame.draw.circle(surf, (250, 170, 180), (int(x), int(top + 58)), 7)
        # 洞沿盖住地鼠下半身
        pygame.draw.ellipse(surf, HOLE_DARK, (x - 74, y - 20, 148, 42))
        pygame.draw.ellipse(surf, HOLE_RIM, (x - 74, y - 20, 148, 42), 3)

    def draw_hammer(self, surf):
        px, py = self.pointer
        swing = self.hammer_t
        angle = -0.5 + swing * 1.1
        length = 62
        hx = px + math.sin(angle) * length * 0.6
        hy = py - math.cos(angle) * length
        pygame.draw.line(surf, (168, 128, 86), (px, py), (hx, hy), 9)
        head = pygame.Rect(0, 0, 46, 26)
        head.center = (int(hx), int(hy))
        pygame.draw.rect(surf, (176, 184, 196), head, border_radius=7)
        pygame.draw.rect(surf, (214, 222, 232), head, 2, border_radius=7)
        if swing > 0:
            ring = pygame.Surface((120, 120), pygame.SRCALPHA)
            radius = int(30 + 40 * (1 - swing))
            pygame.draw.circle(ring, (250, 220, 140, int(160 * swing)), (60, 60), radius, 3)
            surf.blit(ring, (px - 60, py - 60))

    def draw(self, surf):
        offset = (random.uniform(-4, 4), random.uniform(-4, 4)) if self.shake else (0, 0)
        surf.fill(BG_TOP)
        for i in range(0, HEIGHT, 3):
            ratio = i / HEIGHT
            color = (
                int(BG_TOP[0] * (1 - ratio) + BG_BOTTOM[0] * ratio),
                int(BG_TOP[1] * (1 - ratio) + BG_BOTTOM[1] * ratio),
                int(BG_TOP[2] * (1 - ratio) + BG_BOTTOM[2] * ratio),
            )
            pygame.draw.line(surf, color, (0, i), (WIDTH, i), 3)

        surf.blit(F_TITLE.render("锤子时间", True, ACCENT), (40, 30))
        surf.blit(F_SMALL.render("点一下开始 · 灰地鼠加分，红盔地鼠别打", True, MUTED), (40, 66))

        stats = [("分数", str(self.score)), ("连击", f"x{max(1, self.combo)}"), ("剩时", f"{int(self.time_left)}s"), ("最高", str(self.best))]
        x = WIDTH - 40
        for label, value in reversed(stats):
            img = F_SMALL.render(label, True, MUTED)
            x -= img.get_width()
            surf.blit(img, (x, 34))
            val = F_MID.render(value, True, TEXT)
            x -= val.get_width() + 4
            surf.blit(val, (x, 28))
            x -= 26

        for r in range(3):
            for c in range(3):
                x, y = HOLES[r * 3 + c]
                self.draw_hole(surf, x + offset[0], y + offset[1])
        if self.state == "ready":
            for index in (1, 4, 7):
                deco = Mole(index, "real" if index != 4 else "fake", 2.0)
                deco.age = 0.55
                x, y = HOLES[index]
                self.draw_mole(surf, deco, x + offset[0], y + offset[1])
        for mole in self.moles:
            x, y = HOLES[mole.index]
            self.draw_mole(surf, mole, x + offset[0], y + offset[1])

        for ring in self.rings:
            ratio = ring[2] / ring[3]
            pygame.draw.circle(
                surf, (250, 220, 140), (int(ring[0]), int(ring[1])), int(20 + 50 * ratio), max(1, int(4 * (1 - ratio)))
            )
        for f in self.floats:
            img = F_MID.render(f[2], True, f[4])
            img.set_alpha(int(255 * min(1.0, f[3] / 0.4)))
            surf.blit(img, img.get_rect(center=(f[0], f[1])))

        self.draw_hammer(surf)

        if self.state == "ready":
            self.overlay(surf, "锤子时间", "30 秒，看你能敲中几只", "点一下开始")
        elif self.state == "over":
            self.overlay(
                surf,
                "时间到",
                f"{self.score} 分 · 命中 {self.hits} · 最长连击 x{self.best_combo}",
                "点一下再来一次",
            )

    def overlay(self, surf, title, subtitle, note):
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((8, 12, 10, 92))
        surf.blit(veil, (0, 0))
        card = pygame.Rect(WIDTH // 2 - 230, 212, 460, 166)
        pygame.draw.rect(surf, (24, 36, 30), card, border_radius=16)
        pygame.draw.rect(surf, (72, 100, 82), card, 1, border_radius=16)
        for text, font, color, y in (
            (title, F_BIG, TEXT, 246),
            (subtitle, F_MID, ACCENT, 304),
            (note, F_SMALL, MUTED, 342),
        ):
            img = font.render(text, True, color)
            surf.blit(img, img.get_rect(center=(card.centerx, y)))


game = Whack()


async def main():
    running = True
    while running:
        dt = min(clock.tick(60) / 1000.0, 0.05)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            else:
                game.handle(event)
        game.update(dt)
        game.draw(screen)
        pygame.display.flip()
        await asyncio.sleep(0)


asyncio.run(main())
