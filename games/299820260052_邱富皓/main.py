"""水管工 —— 接水管。

核心机制：每格是一段可以 90° 旋转的管道，点一下就转一格；从左上角水源开始
做连通性 BFS，只要水能一路流到右下角出口就算接通。限时 90 秒，接通越快分越高。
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
pygame.display.set_caption("水管工")
clock = pygame.time.Clock()

N = 7
CELL = 62
BOARD = N * CELL
ORIGIN_X = (WIDTH - BOARD) // 2
ORIGIN_Y = 148

BG = (12, 15, 26)
TILE = (34, 40, 60)
TILE_EDGE = (52, 60, 86)
PIPE = (128, 140, 168)
PIPE_DARK = (86, 96, 122)
WATER = (86, 196, 250)
WATER_LIGHT = (160, 226, 255)
TEXT = (232, 238, 250)
MUTED = (132, 144, 170)
ACCENT = (250, 206, 96)
GOOD = (118, 226, 152)

NORTH, EAST, SOUTH, WEST = 0, 1, 2, 3
VEC = {NORTH: (0, -1), EAST: (1, 0), SOUTH: (0, 1), WEST: (-1, 0)}
OPPOSITE = {NORTH: SOUTH, SOUTH: NORTH, EAST: WEST, WEST: EAST}

# 每种管道的基准接口（旋转 rot 表示顺时针 90° * rot）
BASE = {
    "straight": {NORTH, SOUTH},
    "curve": {NORTH, EAST},
    "tee": {NORTH, EAST, SOUTH},
}


def interfaces(kind, rot):
    return {(d + rot) % 4 for d in BASE[kind]}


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


class Pipe:
    __slots__ = ("kind", "rot", "draw_rot")

    def __init__(self, kind, rot):
        self.kind = kind
        self.rot = rot
        self.draw_rot = float(rot)

    def turn(self):
        self.rot = (self.rot + 1) % 4


class Plumber:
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
        self.grid = [[None] * N for _ in range(N)]
        self.build()
        self.state = "ready"
        self.time_left = 90.0
        self.moves = 0
        self.score = 0
        self.filled = set()
        self.fill_front = []
        self.sparkle = 0.0

    def build(self):
        # 先修一条从水源到出口的主干，保证有解，再把所有管子的朝向打乱
        path = [(0, 0)]
        r = c = 0
        while r < N - 1 or c < N - 1:
            if r == N - 1:
                c += 1
            elif c == N - 1:
                r += 1
            else:
                if random.random() < 0.5:
                    c += 1
                else:
                    r += 1
            path.append((r, c))

        solved = {}
        for i, (r, c) in enumerate(path):
            incoming = None
            if i > 0:
                pr, pc = path[i - 1]
                d = EAST if pc < c else SOUTH
                incoming = OPPOSITE[d]
            outgoing = None
            if i < len(path) - 1:
                nr, nc = path[i + 1]
                outgoing = EAST if nc > c else SOUTH
            need = {d for d in (incoming, outgoing) if d is not None}
            if len(need) == 1:
                need = {next(iter(need)), OPPOSITE[next(iter(need))]}
            solved[(r, c)] = need

        for r in range(N):
            for c in range(N):
                need = solved.get((r, c))
                if need:
                    kind = "straight" if len(need) == 2 and NORTH in need and SOUTH in need or len(need) == 2 and EAST in need and WEST in need else "curve"
                    rot = next(
                        (k for k in range(4) if interfaces(kind, k) == need),
                        0,
                    )
                    self.grid[r][c] = Pipe(kind, (rot + random.randrange(4)) % 4)
                else:
                    kind = random.choice(["straight", "curve", "curve", "tee"])
                    self.grid[r][c] = Pipe(kind, random.randrange(4))

    def flow(self):
        self.filled = set()
        start = (0, 0)
        stack = [start]
        self.filled.add(start)
        while stack:
            r, c = stack.pop()
            mine = interfaces(self.grid[r][c].kind, self.grid[r][c].rot)
            for d in mine:
                dr, dc = VEC[d]
                nr, nc = r + dr, c + dc
                if not (0 <= nr < N and 0 <= nc < N):
                    continue
                other = interfaces(self.grid[nr][nc].kind, self.grid[nr][nc].rot)
                if OPPOSITE[d] in other and (nr, nc) not in self.filled:
                    self.filled.add((nr, nc))
                    stack.append((nr, nc))

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.state in ("ready", "over", "win"):
                    best = self.best
                    self.reset()
                    self.best = best
                    self.state = "play"
            elif event.key == pygame.K_r:
                best = self.best
                self.reset()
                self.best = best
                self.state = "play"
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
            pos = event.pos
            if self.state == "ready":
                self.state = "play"
            if self.state != "play":
                return
            c = (pos[0] - ORIGIN_X) // CELL
            r = (pos[1] - ORIGIN_Y) // CELL
            if 0 <= r < N and 0 <= c < N:
                if event.button == 3:
                    self.grid[r][c].turn()
                    self.grid[r][c].turn()
                    self.grid[r][c].turn()
                else:
                    self.grid[r][c].turn()
                self.moves += 1
                self.flow()
                if (N - 1, N - 1) in self.filled:
                    self.state = "win"
                    self.score = int(max(0, self.time_left) * 8 + max(0, 200 - self.moves * 2))
                    self.sparkle = 1.0
                    self.best = max(self.best, self.score)
                    self.save_best()

    def update(self, dt):
        self.sparkle = max(0.0, self.sparkle - dt * 1.2)
        for row in self.grid:
            for pipe in row:
                target = float(pipe.rot)
                diff = (target - pipe.draw_rot) % 4
                if diff > 2:
                    diff -= 4
                pipe.draw_rot += diff * min(1.0, dt * 14.0)
        self.flow()
        if self.state == "play":
            self.time_left -= dt
            if self.time_left <= 0:
                self.time_left = 0
                self.state = "over"

    def draw_pipe(self, surf, pipe, rect):
        cx, cy = rect.center
        rot = pipe.draw_rot
        half = CELL // 2
        dirs = {(d + rot) % 4 for d in BASE[pipe.kind]}
        dark = PIPE_DARK
        for d in dirs:
            dx, dy = VEC[d]
            end = (cx + dx * half, cy + dy * half)
            pygame.draw.line(surf, dark, (cx, cy), end, 16)
            pygame.draw.line(surf, PIPE, (cx, cy), end, 10)
        pygame.draw.circle(surf, PIPE, (cx, cy), 9)
        pygame.draw.circle(surf, dark, (cx, cy), 9, 2)
        for d in dirs:
            dx, dy = VEC[d]
            end = (cx + dx * half, cy + dy * half)
            pygame.draw.circle(surf, dark, end, 8, 2)

    def draw_water(self, surf, pipe, rect):
        cx, cy = rect.center
        half = CELL // 2
        rot = pipe.rot
        dirs = {(d + rot) % 4 for d in BASE[pipe.kind]}
        for d in dirs:
            dx, dy = VEC[d]
            end = (cx + dx * half, cy + dy * half)
            pygame.draw.line(surf, WATER, (cx, cy), end, 6)
            pygame.draw.line(surf, WATER_LIGHT, (cx, cy), end, 2)
        pygame.draw.circle(surf, WATER, (cx, cy), 5)

    def draw(self, surf):
        surf.fill(BG)
        for i in range(0, HEIGHT, 40):
            pygame.draw.line(surf, (20, 24, 38), (0, i), (WIDTH, i))

        surf.blit(F_TITLE.render("水管工", True, ACCENT), (ORIGIN_X, 30))
        surf.blit(F_SMALL.render("点一下转 90° · 右键反向转 · 让水通到右下角", True, MUTED), (ORIGIN_X, 68))

        stats = [("剩余", f"{int(self.time_left)}s"), ("步数", str(self.moves)), ("接通", f"{len(self.filled)}/{N * N}"), ("最高", str(self.best))]
        x = ORIGIN_X + BOARD
        for name, value in reversed(stats):
            val = F_MID.render(value, True, TEXT)
            x -= val.get_width()
            surf.blit(val, (x, 30))
            lab = F_SMALL.render(name, True, MUTED)
            x -= lab.get_width() + 6
            surf.blit(lab, (x, 36))
            x -= 22

        # 管道会画到格子外面去，先画在棋盘自己的 surface 上裁一刀，别糊到标题和边界
        board = pygame.Surface((BOARD, BOARD), pygame.SRCALPHA)
        for r in range(N):
            for c in range(N):
                rect = pygame.Rect(c * CELL, r * CELL, CELL, CELL)
                pygame.draw.rect(board, TILE, rect.inflate(-6, -6), border_radius=8)
                pygame.draw.rect(board, TILE_EDGE, rect.inflate(-6, -6), 1, border_radius=8)
                self.draw_pipe(board, self.grid[r][c], rect)
                if (r, c) in self.filled:
                    self.draw_water(board, self.grid[r][c], rect)
        surf.blit(board, (ORIGIN_X, ORIGIN_Y))

        # 水源与出口标记
        src = pygame.Rect(ORIGIN_X, ORIGIN_Y, CELL, CELL).inflate(-6, -6)
        pygame.draw.rect(surf, (60, 150, 220), src, 2, border_radius=8)
        label = F_SMALL.render("水源", True, (120, 200, 250))
        surf.blit(label, label.get_rect(center=(src.centerx, src.y - 12)))
        dst = pygame.Rect(ORIGIN_X + (N - 1) * CELL, ORIGIN_Y + (N - 1) * CELL, CELL, CELL).inflate(-6, -6)
        color = GOOD if (N - 1, N - 1) in self.filled else (200, 130, 96)
        pygame.draw.rect(surf, color, dst, 2, border_radius=8)
        label = F_SMALL.render("出口", True, color)
        surf.blit(label, label.get_rect(center=(dst.centerx, dst.bottom + 14)))

        if self.sparkle > 0:
            for i in range(10):
                angle = i * math.tau / 10
                radius = 40 + (1 - self.sparkle) * 160
                pygame.draw.circle(
                    surf,
                    GOOD,
                    (int(dst.centerx + math.cos(angle) * radius), int(dst.centery + math.sin(angle) * radius)),
                    4,
                )

        if self.state == "ready":
            self.overlay(surf, "水管工", "旋转管道，把水接到出口", "点一下开始")
        elif self.state == "win":
            self.overlay(surf, "接通了", f"{self.moves} 步 · {self.score} 分", "按回车再来一局")
        elif self.state == "over":
            self.overlay(surf, "水没通到", f"接通 {len(self.filled)} 格 · 再来一次", "按回车重开")

    def overlay(self, surf, title, subtitle, note):
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((8, 10, 22, 92))
        surf.blit(veil, (0, 0))
        card = pygame.Rect(WIDTH // 2 - 210, 210, 420, 164)
        pygame.draw.rect(surf, (20, 24, 42), card, border_radius=16)
        pygame.draw.rect(surf, (66, 80, 116), card, 1, border_radius=16)
        for text, font, color, y in (
            (title, F_BIG, TEXT, 244),
            (subtitle, F_MID, ACCENT, 302),
            (note, F_SMALL, MUTED, 340),
        ):
            img = font.render(text, True, color)
            surf.blit(img, img.get_rect(center=(card.centerx, y)))


game = Plumber()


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
