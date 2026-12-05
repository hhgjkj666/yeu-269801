"""数字合成 —— 4×4 棋盘上的 2048。

核心机制：同值方块在一次滑动中合并成两倍，每次滑动后随机补一个新块；
合并有缩放弹动、滑动有位移动画；允许悔一步（U），合成出 2048 即通关。
网页版：主循环为 async，每帧 await asyncio.sleep(0)。
"""

import asyncio
import os
import random

import pygame

pygame.display.init()
pygame.font.init()

WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("数字合成")
clock = pygame.time.Clock()

N = 4
CELL, GAP = 98, 12
BOARD = N * CELL + (N - 1) * GAP
BOARD_X = (WIDTH - BOARD) // 2
BOARD_Y = 124

BG = (14, 16, 28)
BOARD_BG = (30, 34, 52)
EMPTY = (40, 46, 68)
TEXT = (235, 240, 250)
MUTED = (132, 142, 168)
ACCENT = (120, 210, 255)

TILE_COLORS = {
    2: (58, 66, 92),
    4: (70, 80, 110),
    8: (86, 118, 164),
    16: (72, 146, 190),
    32: (66, 178, 158),
    64: (110, 194, 112),
    128: (204, 186, 84),
    256: (218, 158, 66),
    512: (222, 126, 64),
    1024: (222, 96, 78),
    2048: (232, 74, 140),
}
HIGH_COLOR = (176, 76, 224)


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


F_TITLE = load_font(30)
F_BIG = load_font(46)
F_MID = load_font(24)
F_SMALL = load_font(17)


def tile_color(value):
    return TILE_COLORS.get(value, HIGH_COLOR)


def tile_rect(r, c):
    return pygame.Rect(
        BOARD_X + c * (CELL + GAP),
        BOARD_Y + r * (CELL + GAP),
        CELL,
        CELL,
    )


class Tile:
    __slots__ = ("value", "r", "c", "vx", "vy", "pop", "born", "merged", "dying")

    def __init__(self, value, r, c):
        self.value = value
        self.r, self.c = r, c
        target = tile_rect(r, c)
        self.vx, self.vy = float(target.x), float(target.y)
        self.pop = 0.0
        self.born = 0.0
        self.merged = False
        self.dying = False


class Game2048:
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
        self.tiles = []
        self.score = 0
        self.state = "ready"
        self.undo = None
        self.history_taken = False
        self.shake = 0.0
        self.banner = 0.0
        self.gain_val = 0
        self.gain_timer = 0.0
        self.spawn()
        self.spawn()

    def spawn(self):
        empties = [(r, c) for r in range(N) for c in range(N) if self.grid[r][c] is None]
        if not empties:
            return None
        r, c = random.choice(empties)
        tile = Tile(4 if random.random() < 0.12 else 2, r, c)
        tile.born = 1.0
        self.grid[r][c] = tile
        self.tiles.append(tile)
        return tile

    def snapshot(self):
        return (
            [[self.grid[r][c].value if self.grid[r][c] else 0 for c in range(N)] for r in range(N)],
            self.score,
        )

    def restore(self):
        if not self.undo:
            return False
        values, score = self.undo
        self.undo = None
        self.grid = [[None] * N for _ in range(N)]
        self.tiles = []
        for r in range(N):
            for c in range(N):
                if values[r][c]:
                    tile = Tile(values[r][c], r, c)
                    self.grid[r][c] = tile
                    self.tiles.append(tile)
        self.score = score
        self.state = "play"
        return True

    def can_move(self):
        if any(self.grid[r][c] is None for r in range(N) for c in range(N)):
            return True
        for r in range(N):
            for c in range(N):
                v = self.grid[r][c].value
                if c + 1 < N and self.grid[r][c + 1].value == v:
                    return True
                if r + 1 < N and self.grid[r + 1][c].value == v:
                    return True
        return False

    def move(self, dr, dc):
        if self.state != "play":
            return
        before = self.snapshot()
        for tile in self.tiles:
            tile.merged = False
        rows = list(range(N)) if dr > 0 else list(range(N - 1, -1, -1))
        cols = list(range(N)) if dc > 0 else list(range(N - 1, -1, -1))
        moved = False
        gained = 0

        for r in rows:
            for c in cols:
                tile = self.grid[r][c]
                if tile is None:
                    continue
                nr, nc = r, c
                while True:
                    tr, tc = nr + dr, nc + dc
                    if not (0 <= tr < N and 0 <= tc < N):
                        break
                    other = self.grid[tr][tc]
                    if other is None:
                        self.grid[tr][tc] = tile
                        self.grid[nr][nc] = None
                        nr, nc = tr, tc
                        tile.r, tile.c = nr, nc
                        moved = True
                    elif other.value == tile.value and not other.merged:
                        self.grid[nr][nc] = None
                        self.grid[tr][tc] = other
                        other.value *= 2
                        other.merged = True
                        other.pop = 1.0
                        gained += other.value
                        tile.dying = True
                        tile.vx, tile.vy = float(tile_rect(nr, nc).x), float(tile_rect(nr, nc).y)
                        moved = True
                        break
                    else:
                        break
                if tile.dying:
                    continue

        self.tiles = [t for t in self.tiles if not t.dying]
        if moved:
            self.undo = before
            self.score += gained
            self.best = max(self.best, self.score)
            self.save_best()
            new_tile = self.spawn()
            if new_tile:
                new_tile.born = 1.0
            if gained:
                self.gain_val = gained
                self.gain_timer = 0.9
            if not self.can_move():
                self.state = "over"
                self.best = max(self.best, self.score)
                self.save_best()
            elif any(t.value >= 2048 for t in self.tiles):
                self.state = "win"

    def handle(self, event):
        if event.type != pygame.KEYDOWN:
            return
        key = event.key
        if self.state in ("ready", "win"):
            if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_r):
                best = self.best
                self.reset()
                self.best = best
                self.state = "play"
            return
        if self.state == "over":
            if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_r):
                best = self.best
                self.reset()
                self.best = best
                self.state = "play"
            return
        if key in (pygame.K_UP, pygame.K_w):
            self.move(-1, 0)
        elif key in (pygame.K_DOWN, pygame.K_s):
            self.move(1, 0)
        elif key in (pygame.K_LEFT, pygame.K_a):
            self.move(0, -1)
        elif key in (pygame.K_RIGHT, pygame.K_d):
            self.move(0, 1)
        elif key == pygame.K_u:
            self.restore()
        elif key == pygame.K_r:
            best = self.best
            self.reset()
            self.best = best
            self.state = "play"

    def update(self, dt):
        self.shake = max(0.0, self.shake - dt)
        self.banner = max(0.0, self.banner - dt * 1.6)
        self.gain_timer = max(0.0, self.gain_timer - dt)
        for tile in self.tiles:
            target = tile_rect(tile.r, tile.c)
            k = min(1.0, dt * 14.0)
            tile.vx += (target.x - tile.vx) * k
            tile.vy += (target.y - tile.vy) * k
            if abs(target.x - tile.vx) < 0.6:
                tile.vx = float(target.x)
            if abs(target.y - tile.vy) < 0.6:
                tile.vy = float(target.y)
            tile.pop = max(0.0, tile.pop - dt * 4.2)
            tile.born = max(0.0, tile.born - dt * 3.4)

    def draw_tile(self, surf, value, rect, pop=0.0, born=0.0, alpha=255):
        color = tile_color(value)
        scale = 1.0 + 0.16 * pop + 0.1 * born
        w = int(rect.width * scale)
        h = int(rect.height * scale)
        r = pygame.Rect(0, 0, w, h)
        r.center = rect.center
        if alpha < 255:
            layer = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(layer, (*color, alpha), (0, 0, w, h), border_radius=10)
            surf.blit(layer, r.topleft)
        else:
            pygame.draw.rect(surf, color, r, border_radius=10)
            lighter = tuple(min(255, int(c + 26)) for c in color)
            pygame.draw.rect(surf, lighter, r, 1, border_radius=10)
        font = F_BIG if value < 1000 else F_MID
        img = font.render(str(value), True, TEXT)
        img.set_alpha(alpha)
        surf.blit(img, img.get_rect(center=r.center))

    def draw(self, surf):
        surf.fill(BG)
        for i in range(0, HEIGHT, 40):
            pygame.draw.line(surf, (22, 26, 42), (0, i), (WIDTH, i))

        surf.blit(F_TITLE.render("数字合成", True, ACCENT), (BOARD_X, 34))
        surf.blit(F_SMALL.render("同数相撞翻倍 · U 悔一步", True, MUTED), (BOARD_X, 72))

        for label, value, x in (("分数", self.score, BOARD_X + BOARD - 190), ("最高", self.best, BOARD_X + BOARD - 96)):
            img = F_SMALL.render(label, True, MUTED)
            surf.blit(img, (x, 38))
            val = F_MID.render(str(value), True, TEXT)
            surf.blit(val, (x, 60))

        board = pygame.Rect(BOARD_X - 10, BOARD_Y - 10, BOARD + 20, BOARD + 20)
        pygame.draw.rect(surf, BOARD_BG, board, border_radius=14)
        for r in range(N):
            for c in range(N):
                pygame.draw.rect(surf, EMPTY, tile_rect(r, c), border_radius=10)

        for tile in self.tiles:
            rect = pygame.Rect(int(tile.vx), int(tile.vy), CELL, CELL)
            self.draw_tile(surf, tile.value, rect, tile.pop, tile.born)

        if self.gain_timer > 0:
            gain = F_MID.render(f"+{self.gain_val}", True, ACCENT)
            gain.set_alpha(int(255 * min(1.0, self.gain_timer / 0.5)))
            surf.blit(gain, (BOARD_X + BOARD + 24, BOARD_Y + 8))

        if self.state == "ready":
            self.overlay(surf, "数字合成", "方向键滑动 · 同数合并", "按回车开始，目标 2048")
        elif self.state == "over":
            self.overlay(surf, "没有可走的步了", f"本局 {self.score} 分 · 最高 {self.best}", "按回车再来一局")
        elif self.state == "win":
            self.overlay(surf, "合成出 2048", f"本局 {self.score} 分", "按回车可以再来一局")

    def overlay(self, surf, title, subtitle, note):
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((8, 10, 20, 92))
        surf.blit(veil, (0, 0))
        card = pygame.Rect(WIDTH // 2 - 210, 214, 420, 162)
        pygame.draw.rect(surf, (22, 26, 44), card, border_radius=16)
        pygame.draw.rect(surf, (72, 86, 126), card, 1, border_radius=16)
        for text, font, color, y in (
            (title, F_BIG, TEXT, 250),
            (subtitle, F_MID, ACCENT, 306),
            (note, F_SMALL, MUTED, 344),
        ):
            img = font.render(text, True, color)
            surf.blit(img, img.get_rect(center=(card.centerx, y)))


game = Game2048()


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
