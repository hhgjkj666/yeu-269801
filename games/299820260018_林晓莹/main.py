"""雷区排雷 —— 扫雷。

核心机制：首次点击之后才布雷，且保证首点及其八邻无雷；空白格用递归展开；
右键插旗；三个难度共用一套棋盘渲染，全部非雷格翻开即胜利。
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
pygame.display.set_caption("雷区排雷")
clock = pygame.time.Clock()

BG = (16, 18, 30)
PANEL = (26, 30, 48)
HIDDEN = (62, 74, 104)
HIDDEN_LIGHT = (92, 108, 146)
HIDDEN_DARK = (44, 54, 78)
OPENED = (34, 38, 58)
OPENED_EDGE = (44, 50, 74)
TEXT = (232, 238, 250)
MUTED = (132, 142, 168)
ACCENT = (110, 214, 255)
DANGER = (232, 84, 92)
FLAG = (250, 196, 92)

LEVELS = {
    "easy": ("初级", 9, 9, 10),
    "normal": ("中级", 12, 12, 22),
    "hard": ("高级", 14, 14, 38),
}

NUM_COLORS = {
    1: (120, 190, 255),
    2: (126, 224, 160),
    3: (250, 130, 130),
    4: (188, 150, 250),
    5: (250, 200, 110),
    6: (110, 226, 226),
    7: (238, 238, 238),
    8: (170, 178, 200),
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


class Minesweeper:
    def __init__(self):
        self.level = "easy"
        self.reset()

    def reset(self, keep_level=True):
        name, cols, rows, mines = LEVELS[self.level]
        self.cols, self.rows, self.mines = cols, rows, mines
        self.cell = 44 if cols <= 9 else (36 if cols <= 12 else 30)
        self.grid_w = self.cols * self.cell
        self.grid_h = self.rows * self.cell
        self.origin_x = (WIDTH - self.grid_w) // 2
        self.origin_y = 152
        self.covered = [[True] * cols for _ in range(rows)]
        self.flags = [[False] * cols for _ in range(rows)]
        self.mine_map = [[False] * cols for _ in range(rows)]
        self.numbers = [[0] * cols for _ in range(rows)]
        self.placed = False
        self.dead = False
        self.won = False
        self.state = "play"
        self.flags_used = 0
        self.elapsed = 0.0
        self.blast = None
        self.shake = 0.0
        self.first_click = True

    def cell_rect(self, r, c):
        return pygame.Rect(
            self.origin_x + c * self.cell,
            self.origin_y + r * self.cell,
            self.cell,
            self.cell,
        )

    def neighbors(self, r, c):
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r + dr, c + dc
                if 0 <= nr < self.rows and 0 <= nc < self.cols:
                    yield nr, nc

    def place_mines(self, safe_r, safe_c):
        banned = {(safe_r, safe_c)} | set(self.neighbors(safe_r, safe_c))
        pool = [
            (r, c)
            for r in range(self.rows)
            for c in range(self.cols)
            if (r, c) not in banned
        ]
        for r, c in random.sample(pool, min(self.mines, len(pool))):
            self.mine_map[r][c] = True
        for r in range(self.rows):
            for c in range(self.cols):
                self.numbers[r][c] = sum(1 for nr, nc in self.neighbors(r, c) if self.mine_map[nr][nc])
        self.placed = True
        self.first_click = False

    def open_cell(self, r, c):
        if not (0 <= r < self.rows and 0 <= c < self.cols):
            return
        if not self.covered[r][c] or self.flags[r][c]:
            return
        if self.mine_map[r][c]:
            self.dead = True
            self.state = "over"
            self.blast = (r, c)
            self.shake = 0.4
            for rr in range(self.rows):
                for cc in range(self.cols):
                    if self.mine_map[rr][cc]:
                        self.covered[rr][cc] = False
            return
        stack = [(r, c)]
        while stack:
            cr, cc = stack.pop()
            if not self.covered[cr][cc] or self.flags[cr][cc]:
                continue
            self.covered[cr][cc] = False
            if self.numbers[cr][cc] == 0:
                for nr, nc in self.neighbors(cr, cc):
                    if self.covered[nr][nc] and not self.mine_map[nr][nc]:
                        stack.append((nr, nc))
        self.check_win()

    def check_win(self):
        for r in range(self.rows):
            for c in range(self.cols):
                if self.covered[r][c] and not self.mine_map[r][c]:
                    return
        self.won = True
        self.state = "won"
        for r in range(self.rows):
            for c in range(self.cols):
                if self.mine_map[r][c]:
                    self.flags[r][c] = True
        self.flags_used = self.mines

    def chord(self, r, c):
        if self.covered[r][c] or self.numbers[r][c] == 0:
            return
        around = list(self.neighbors(r, c))
        if sum(1 for nr, nc in around if self.flags[nr][nc]) != self.numbers[r][c]:
            return
        for nr, nc in around:
            if self.covered[nr][nc] and not self.flags[nr][nc]:
                self.open_cell(nr, nc)
                if self.state == "over":
                    return

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                self.reset()
            elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                self.level = {pygame.K_1: "easy", pygame.K_2: "normal", pygame.K_3: "hard"}[event.key]
                self.reset()
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE) and self.state in ("over", "won"):
                self.reset()
            return
        if event.type != pygame.MOUSEBUTTONDOWN or self.state != "play":
            return
        pos = event.pos
        for r in range(self.rows):
            for c in range(self.cols):
                if not self.cell_rect(r, c).collidepoint(pos):
                    continue
                if event.button == 1:
                    if not self.placed:
                        self.place_mines(r, c)
                    if self.covered[r][c] and not self.flags[r][c]:
                        self.open_cell(r, c)
                    else:
                        self.chord(r, c)
                elif event.button == 3:
                    if self.covered[r][c] and not self.dead:
                        self.flags[r][c] = not self.flags[r][c]
                        self.flags_used += 1 if self.flags[r][c] else -1
                return

    def update(self, dt):
        self.shake = max(0.0, self.shake - dt)
        if self.state == "play" and self.placed:
            self.elapsed += dt

    def draw_cell(self, surf, r, c):
        # 这里是画在棋盘 Surface 上的，得用局部坐标，不能带 origin 偏移
        rect = pygame.Rect(c * self.cell, r * self.cell, self.cell, self.cell)
        if self.covered[r][c]:
            color = HIDDEN
            if (r + c) % 2:
                color = (56, 68, 96)
            pygame.draw.rect(surf, color, rect)
            pygame.draw.line(surf, HIDDEN_LIGHT, rect.topleft, rect.topright, 2)
            pygame.draw.line(surf, HIDDEN_LIGHT, rect.topleft, rect.bottomleft, 2)
            pygame.draw.line(surf, HIDDEN_DARK, rect.bottomleft, rect.bottomright, 2)
            pygame.draw.line(surf, HIDDEN_DARK, rect.topright, rect.bottomright, 2)
            if self.flags[r][c]:
                cx, cy = rect.center
                size = self.cell * 0.28
                pygame.draw.line(surf, (200, 208, 226), (cx, cy - size), (cx, cy + size), 3)
                pygame.draw.polygon(
                    surf,
                    FLAG,
                    [(cx + 2, cy - size), (cx + size, cy - size * 0.35), (cx + 2, cy + size * 0.1)],
                )
        else:
            pygame.draw.rect(surf, OPENED, rect)
            pygame.draw.rect(surf, OPENED_EDGE, rect, 1)
            cx, cy = rect.center
            if self.mine_map[r][c]:
                if self.blast == (r, c):
                    pygame.draw.rect(surf, (150, 46, 56), rect)
                radius = self.cell * 0.26
                pygame.draw.circle(surf, (20, 22, 34), (cx, cy), int(radius))
                for i in range(8):
                    angle = i * math.pi / 4
                    end = (cx + math.cos(angle) * radius * 2.1, cy + math.sin(angle) * radius * 2.1)
                    pygame.draw.line(surf, (20, 22, 34), (cx, cy), end, 2)
            elif self.numbers[r][c]:
                value = self.numbers[r][c]
                color = NUM_COLORS.get(value, TEXT)
                font = F_MID if self.cell >= 36 else F_SMALL
                img = font.render(str(value), True, color)
                surf.blit(img, img.get_rect(center=(cx, cy)))

    def draw_hud(self, surf):
        surf.blit(F_TITLE.render("雷区排雷", True, ACCENT), (40, 34))
        surf.blit(F_SMALL.render("首点必安全 · 右键插旗 · 空格/R 重开", True, MUTED), (40, 70))

        remaining = self.mines - self.flags_used
        items = [("剩余雷", str(remaining)), ("用时", f"{int(self.elapsed)}s")]
        x = WIDTH - 40
        for label, value in reversed(items):
            img = F_SMALL.render(label, True, MUTED)
            x -= img.get_width()
            surf.blit(img, (x, 38))
            val = F_MID.render(value, True, TEXT)
            x -= val.get_width() + 4
            surf.blit(val, (x, 32))
            x -= 28

        bx = WIDTH - 300
        for i, (key, (label, *rest)) in enumerate(LEVELS.items()):
            r = pygame.Rect(bx + i * 72, 74, 64, 28)
            active = key == self.level
            pygame.draw.rect(surf, ACCENT if active else PANEL, r, border_radius=6)
            pygame.draw.rect(surf, ACCENT if active else (52, 60, 88), r, 1, border_radius=6)
            color = (14, 18, 30) if active else MUTED
            img = F_SMALL.render(label, True, color)
            surf.blit(img, img.get_rect(center=r.center))

    def draw(self, surf):
        offset = (random.uniform(-4, 4), random.uniform(-4, 4)) if self.shake else (0, 0)
        surf.fill(BG)
        for i in range(0, HEIGHT, 40):
            pygame.draw.line(surf, (24, 26, 44), (0, i), (WIDTH, i))
        self.draw_hud(surf)

        board = pygame.Surface((self.grid_w, self.grid_h))
        board.fill(OPENED)
        for r in range(self.rows):
            for c in range(self.cols):
                self.draw_cell(board, r, c)
        surf.blit(board, (self.origin_x + offset[0], self.origin_y + offset[1]))
        pygame.draw.rect(
            surf,
            (56, 66, 96),
            (self.origin_x - 3, self.origin_y - 3, self.grid_w + 6, self.grid_h + 6),
            2,
            border_radius=4,
        )

        if self.state == "over":
            self.overlay(surf, "踩到雷了", f"时间 {int(self.elapsed)} 秒 · {LEVELS[self.level][0]}", "按 R 换一局")
        elif self.state == "won":
            self.overlay(surf, "全部排干净了", f"{int(self.elapsed)} 秒 · {LEVELS[self.level][0]}", "按 R 再来一局")

    def overlay(self, surf, title, subtitle, note):
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((8, 10, 20, 92))
        surf.blit(veil, (0, 0))
        box = pygame.Rect(WIDTH // 2 - 200, 236, 400, 132)
        pygame.draw.rect(surf, (24, 28, 46), box, border_radius=14)
        pygame.draw.rect(surf, (70, 84, 120), box, 1, border_radius=14)
        for text, font, color, y in (
            (title, F_BIG, TEXT, 258),
            (subtitle, F_MID, ACCENT if self.state == "won" else DANGER, 310),
            (note, F_SMALL, MUTED, 342),
        ):
            img = font.render(text, True, color)
            surf.blit(img, img.get_rect(center=(box.centerx, y)))


game = Minesweeper()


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
