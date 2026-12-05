"""迷径 —— 程序生成的迷宫寻路。

核心机制：每关用深度优先回溯随机挖出一座迷宫，玩家只有一圈视野，
走过的路会被记住但不再照亮；集齐 3 把钥匙才能推开出口的门。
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
pygame.display.set_caption("迷径")
clock = pygame.time.Clock()

BG = (8, 10, 18)
WALL = (44, 56, 88)
WALL_EDGE = (64, 80, 120)
FLOOR = (26, 32, 50)
FLOOR_EDGE = (36, 44, 68)
TEXT = (228, 236, 250)
MUTED = (128, 140, 170)
ACCENT = (120, 210, 255)
KEY_COLOR = (250, 204, 96)
DOOR = (110, 220, 160)

DIRS = {
    pygame.K_LEFT: (-1, 0),
    pygame.K_a: (-1, 0),
    pygame.K_RIGHT: (1, 0),
    pygame.K_d: (1, 0),
    pygame.K_UP: (0, -1),
    pygame.K_w: (0, -1),
    pygame.K_DOWN: (0, 1),
    pygame.K_s: (0, 1),
}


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
F_BIG = load_font(44)
F_MID = load_font(22)
F_SMALL = load_font(16)


class Maze:
    def __init__(self):
        self.level = 1
        self.best_time = self.read_best()
        self.reset()

    def read_best(self):
        try:
            with open("best.txt", "r", encoding="utf-8") as fh:
                return float(fh.read().strip() or 0)
        except Exception:
            return 0.0

    def save_best(self):
        try:
            with open("best.txt", "w", encoding="utf-8") as fh:
                fh.write(f"{self.best_time:.1f}")
        except Exception:
            pass

    def reset(self):
        size = 13 + (self.level - 1) * 2
        self.size = size
        self.grid = [[1] * size for _ in range(size)]
        self.carve(1, 1)
        self.cell = min(30, (HEIGHT - 190) // size, (WIDTH - 160) // size)
        self.origin_x = (WIDTH - self.size * self.cell) // 2
        self.origin_y = 148 + ((HEIGHT - 148 - 24) - self.size * self.cell) // 2
        self.player = (1, 1)
        self.start = (1, 1)
        self.exit = (size - 2, size - 2)
        self.light_radius = 3.6
        self.explored = {(1, 1)}
        self.move_timer = 0.0
        self.state = "ready"
        self.elapsed = 0.0
        self.steps = 0
        self.keys = []
        self.keys_held = 0
        floors = [
            (r, c)
            for r in range(1, size - 1)
            for c in range(1, size - 1)
            if self.grid[r][c] == 0
        ]
        random.shuffle(floors)
        for cell in floors[:3]:
            self.keys.append(cell)
        self.sparkle = 0.0
        self.trail = []

    def carve(self, r, c):
        stack = [(r, c)]
        self.grid[r][c] = 0
        while stack:
            cr, cc = stack[-1]
            options = []
            for dr, dc in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                nr, nc = cr + dr, cc + dc
                if 1 <= nr < self.size - 1 and 1 <= nc < self.size - 1 and self.grid[nr][nc] == 1:
                    options.append((nr, nc, dr, dc))
            if not options:
                stack.pop()
                continue
            nr, nc, dr, dc = random.choice(options)
            self.grid[cr + dr // 2][cc + dc // 2] = 0
            self.grid[nr][nc] = 0
            stack.append((nr, nc))

    def try_move(self, dx, dy):
        if self.state == "ready":
            self.state = "play"
        if self.state != "play":
            return
        px, py = self.player
        nx, ny = px + dx, py + dy
        if not (0 <= ny < self.size and 0 <= nx < self.size) or self.grid[ny][nx] == 1:
            return
        self.player = (nx, ny)
        self.steps += 1
        self.explored.add((nx, ny))
        if (nx, ny) in self.keys:
            self.keys.remove((nx, ny))
            self.keys_held += 1
            self.sparkle = 1.0
        if (nx, ny) == self.exit and self.keys_held >= 3:
            self.state = "clear"
            if self.best_time == 0 or self.elapsed < self.best_time:
                self.best_time = self.elapsed
                self.save_best()

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in DIRS:
                self.try_move(*DIRS[event.key])
                self.move_timer = 0.14
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.state in ("ready", "clear"):
                    if self.state == "clear":
                        self.level += 1
                    best = self.best_time
                    self.reset()
                    self.best_time = best
                    self.state = "play"
            elif event.key == pygame.K_r:
                best = self.best_time
                self.reset()
                self.best_time = best
                self.state = "play"

    def update(self, dt):
        self.sparkle = max(0.0, self.sparkle - dt * 1.6)
        if self.state != "play":
            return
        self.elapsed += dt
        self.move_timer = max(0.0, self.move_timer - dt)
        pressed = pygame.key.get_pressed()
        if self.move_timer <= 0:
            for key, (dx, dy) in (
                (pygame.K_LEFT, (-1, 0)),
                (pygame.K_RIGHT, (1, 0)),
                (pygame.K_UP, (0, -1)),
                (pygame.K_DOWN, (0, 1)),
            ):
                if pressed[key]:
                    self.try_move(dx, dy)
                    self.move_timer = 0.11
                    break

    def cell_rect(self, c, r):
        return pygame.Rect(
            self.origin_x + c * self.cell,
            self.origin_y + r * self.cell,
            self.cell,
            self.cell,
        )

    def brightness(self, r, c):
        if self.state == "ready":
            # 还没开始时把整座迷宫照亮，先让人看清要往哪走
            return 1.0
        dist = math.hypot(c - self.player[0], r - self.player[1])
        if dist <= self.light_radius:
            return 1.0
        falloff = max(0.0, 1.0 - (dist - self.light_radius) / 2.4)
        return falloff * 0.55

    def draw_cell(self, surf, r, c, bright):
        rect = self.cell_rect(c, r)
        if self.grid[r][c] == 1:
            base, edge = WALL, WALL_EDGE
        else:
            base, edge = FLOOR, FLOOR_EDGE
        color = tuple(int(ch * (0.35 + 0.65 * bright)) for ch in base)
        pygame.draw.rect(surf, color, rect)
        pygame.draw.rect(
            surf, tuple(int(ch * (0.35 + 0.65 * bright)) for ch in edge), rect, 1
        )

    def draw_key(self, surf, r, c, bright):
        rect = self.cell_rect(c, r)
        cx, cy = rect.center
        scale = self.cell * 0.32
        color = tuple(int(ch * (0.4 + 0.6 * bright)) for ch in KEY_COLOR)
        bob = math.sin(pygame.time.get_ticks() / 320 + c) * 2
        pygame.draw.circle(surf, color, (int(cx), int(cy - scale * 0.5 + bob)), int(scale * 0.5), max(2, int(scale * 0.22)))
        pygame.draw.line(
            surf, color, (cx, cy - scale * 0.1 + bob), (cx, cy + scale * 0.9 + bob), max(2, int(scale * 0.2))
        )
        pygame.draw.line(
            surf, color, (cx, cy + scale * 0.7 + bob), (cx + scale * 0.5, cy + scale * 0.7 + bob), 2
        )

    def draw(self, surf):
        surf.fill(BG)
        for i in range(0, HEIGHT, 40):
            pygame.draw.line(surf, (16, 20, 32), (0, i), (WIDTH, i))

        surf.blit(F_TITLE.render("迷径", True, ACCENT), (40, 28))
        surf.blit(F_SMALL.render("方向键移动 · 集齐三把钥匙去开门", True, MUTED), (40, 64))

        stats = [("关卡", str(self.level)), ("钥匙", f"{self.keys_held}/3"), ("步数", str(self.steps)), ("用时", f"{int(self.elapsed)}s")]
        x = WIDTH - 40
        for name, value in reversed(stats):
            val = F_MID.render(value, True, TEXT)
            x -= val.get_width()
            surf.blit(val, (x, 26))
            lab = F_SMALL.render(name, True, MUTED)
            x -= lab.get_width() + 6
            surf.blit(lab, (x, 32))
            x -= 24

        # 视野之外的格子不画内容，只留一片黑，营造"只有一圈光"的感觉
        for r in range(self.size):
            for c in range(self.size):
                bright = self.brightness(r, c)
                explored = (r, c) in self.explored
                if bright <= 0.02 and not explored:
                    continue
                self.draw_cell(surf, r, c, bright if bright > 0 else 0.34)
                if (r, c) in self.keys and bright > 0.05:
                    self.draw_key(surf, r, c, bright)

        # 出口门
        ex, ey = self.exit
        if self.brightness(ey, ex) > 0.05 or (ey, ex) in self.explored:
            rect = self.cell_rect(ex, ey)
            bright = max(0.25, self.brightness(ey, ex))
            color = tuple(int(ch * (0.4 + 0.6 * bright)) for ch in (DOOR if self.keys_held >= 3 else (150, 110, 90)))
            pygame.draw.rect(surf, color, rect.inflate(-6, -6), border_radius=5)
            pygame.draw.rect(surf, (16, 20, 32), rect.inflate(-6, -6), 2, border_radius=5)
            pygame.draw.circle(surf, (16, 20, 32), (rect.centerx + 4, rect.centery), 2)

        px, py = self.player
        rect = self.cell_rect(px, py)
        glow = pygame.Surface((self.cell * 4, self.cell * 4), pygame.SRCALPHA)
        for i in range(6, 0, -1):
            alpha = int(10 * i)
            pygame.draw.circle(glow, (120, 200, 255, alpha), (self.cell * 2, self.cell * 2), int(self.cell * (0.6 + i * 0.45)))
        surf.blit(glow, (rect.centerx - self.cell * 2, rect.centery - self.cell * 2))
        pygame.draw.circle(surf, (232, 246, 255), rect.center, int(self.cell * 0.28))
        pygame.draw.circle(surf, (120, 200, 255), rect.center, int(self.cell * 0.28), 2)

        if self.sparkle > 0:
            for i in range(8):
                angle = i * math.tau / 8
                radius = self.cell * (0.4 + 1.4 * (1 - self.sparkle))
                pos = (
                    rect.centerx + math.cos(angle) * radius,
                    rect.centery + math.sin(angle) * radius,
                )
                pygame.draw.circle(surf, KEY_COLOR, (int(pos[0]), int(pos[1])), 3)

        if self.state == "ready":
            self.overlay(surf, "迷径", "拿着三把钥匙走出迷宫", "按回车或方向键出发")
        elif self.state == "clear":
            self.overlay(surf, "走出来了", f"第 {self.level} 关 · {self.steps} 步 · {int(self.elapsed)} 秒", "按回车进下一关")

    def overlay(self, surf, title, subtitle, note):
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((8, 10, 24, 92))
        surf.blit(veil, (0, 0))
        card = pygame.Rect(WIDTH // 2 - 215, 210, 430, 164)
        pygame.draw.rect(surf, (20, 26, 44), card, border_radius=16)
        pygame.draw.rect(surf, (66, 82, 120), card, 1, border_radius=16)
        for text, font, color, y in (
            (title, F_BIG, TEXT, 244),
            (subtitle, F_MID, ACCENT, 302),
            (note, F_SMALL, MUTED, 340),
        ):
            img = font.render(text, True, color)
            surf.blit(img, img.get_rect(center=(card.centerx, y)))


game = Maze()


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
