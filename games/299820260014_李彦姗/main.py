"""方块风暴 —— 七袋随机的俄罗斯方块。

核心机制：七袋随机（7-bag）保证七种方块各出现一次、矩阵旋转 + 踢墙、
幽灵块预览硬降落点、消行按 100/300/500/800 递增、每 10 行升一级加速。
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
pygame.display.set_caption("方块风暴")
clock = pygame.time.Clock()

CELL = 26
COLS, ROWS = 10, 20
BOARD_W, BOARD_H = COLS * CELL, ROWS * CELL
BOARD_X = 60
BOARD_Y = 40

BG = (12, 14, 26)
PANEL = (20, 24, 42)
GRID = (32, 38, 60)
TEXT = (226, 232, 245)
MUTED = (128, 140, 168)
ACCENT = (110, 220, 255)

COLORS = {
    "I": (86, 216, 245),
    "O": (250, 206, 88),
    "T": (178, 126, 250),
    "S": (118, 232, 160),
    "Z": (250, 96, 116),
    "J": (92, 140, 250),
    "L": (250, 158, 72),
}

SHAPES = {
    "I": [[0, 0, 0, 0], [1, 1, 1, 1], [0, 0, 0, 0], [0, 0, 0, 0]],
    "O": [[1, 1], [1, 1]],
    "T": [[0, 1, 0], [1, 1, 1], [0, 0, 0]],
    "S": [[0, 1, 1], [1, 1, 0], [0, 0, 0]],
    "Z": [[1, 1, 0], [0, 1, 1], [0, 0, 0]],
    "J": [[1, 0, 0], [1, 1, 1], [0, 0, 0]],
    "L": [[0, 0, 1], [1, 1, 1], [0, 0, 0]],
}

KICKS = [(0, 0), (-1, 0), (1, 0), (-2, 0), (2, 0), (0, -1), (-1, -1), (1, -1)]
LINE_SCORE = [0, 100, 300, 500, 800]


def load_font(size, bold=False):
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
F_MID = load_font(22)
F_SMALL = load_font(17)


def rotate(matrix):
    return [list(row) for row in zip(*matrix[::-1])]


def draw_block(surf, x, y, size, color, alpha=255, ghost=False):
    rect = pygame.Rect(x, y, size, size)
    if ghost:
        pygame.draw.rect(surf, color, rect, 1)
        return
    pygame.draw.rect(surf, color, rect, border_radius=4)
    inner = pygame.Rect(x + 2, y + 2, size - 4, size - 4)
    shade = tuple(min(255, c + 46) for c in color)
    pygame.draw.rect(surf, shade, inner, border_radius=3, width=2)
    pygame.draw.line(surf, shade, (x + 3, y + 3), (x + size - 4, y + 3), 2)


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "color", "size")

    def __init__(self, x, y, vx, vy, life, color, size):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.life = self.max_life = life
        self.color = color
        self.size = size


class Tetris:
    def __init__(self):
        self.best = self.read_best()
        self.reset()

    def read_best(self):
        try:
            with open("highscore.txt", "r", encoding="utf-8") as fh:
                return int(fh.read().strip() or 0)
        except Exception:
            return 0

    def save_best(self):
        try:
            with open("highscore.txt", "w", encoding="utf-8") as fh:
                fh.write(str(self.best))
        except Exception:
            pass

    def reset(self):
        self.grid = [[None for _ in range(COLS)] for _ in range(ROWS)]
        self.bag = []
        self.piece = None
        self.next_piece = self.take_from_bag()
        self.score = 0
        self.lines = 0
        self.level = 1
        self.state = "ready"
        self.fall_timer = 0.0
        self.move_timer = 0.0
        self.move_dir = 0
        self.particles = []
        self.shake = 0.0
        self.clearing = []
        self.spawn()

    def take_from_bag(self):
        if not self.bag:
            self.bag = list(SHAPES.keys())
            random.shuffle(self.bag)
        return self.bag.pop()

    def spawn(self):
        name = self.next_piece
        self.next_piece = self.take_from_bag()
        matrix = [row[:] for row in SHAPES[name]]
        self.piece = {
            "name": name,
            "matrix": matrix,
            "x": (COLS - len(matrix[0])) // 2,
            "y": 0,
        }
        if self.collides(self.piece["matrix"], self.piece["x"], self.piece["y"]):
            self.state = "over"
            self.best = max(self.best, self.score)
            self.save_best()

    def collides(self, matrix, px, py):
        for r, row in enumerate(matrix):
            for c, cell in enumerate(row):
                if not cell:
                    continue
                x, y = px + c, py + r
                if x < 0 or x >= COLS or y >= ROWS:
                    return True
                if y >= 0 and self.grid[y][x]:
                    return True
        return False

    def move(self, dx):
        if self.state != "play":
            return
        if not self.collides(self.piece["matrix"], self.piece["x"] + dx, self.piece["y"]):
            self.piece["x"] += dx

    def soft_drop(self):
        if self.state != "play":
            return
        if not self.collides(self.piece["matrix"], self.piece["x"], self.piece["y"] + 1):
            self.piece["y"] += 1
            self.score += 1
        else:
            self.lock()

    def hard_drop(self):
        if self.state != "play":
            return
        distance = 0
        while not self.collides(self.piece["matrix"], self.piece["x"], self.piece["y"] + 1):
            self.piece["y"] += 1
            distance += 1
        self.score += distance * 2
        self.lock()

    def try_rotate(self, direction=1):
        if self.state != "play":
            return
        matrix = self.piece["matrix"]
        if self.piece["name"] == "O":
            return
        for _ in range(2 if direction < 0 else 1):
            matrix = rotate(matrix) if direction > 0 else [list(r) for r in zip(*matrix)][::-1]
        for dx, dy in KICKS:
            if not self.collides(matrix, self.piece["x"] + dx, self.piece["y"] + dy):
                self.piece["matrix"] = matrix
                self.piece["x"] += dx
                self.piece["y"] += dy
                return

    def lock(self):
        for r, row in enumerate(self.piece["matrix"]):
            for c, cell in enumerate(row):
                if cell:
                    y, x = self.piece["y"] + r, self.piece["x"] + c
                    if 0 <= y < ROWS:
                        self.grid[y][x] = self.piece["name"]
        full = [y for y in range(ROWS) if all(self.grid[y])]
        if full:
            self.clear_rows(full)
        self.spawn()

    def clear_rows(self, rows):
        gift = LINE_SCORE[min(len(rows), 4)] * self.level
        self.score += gift
        self.lines += len(rows)
        self.level = 1 + self.lines // 10
        self.shake = min(0.32, 0.09 * len(rows))
        for y in rows:
            for x in range(COLS):
                color = COLORS.get(self.grid[y][x], ACCENT)
                cx = BOARD_X + x * CELL + CELL / 2
                cy = BOARD_Y + y * CELL + CELL / 2
                for _ in range(2):
                    self.particles.append(
                        Particle(
                            cx + random.uniform(-8, 8),
                            cy + random.uniform(-8, 8),
                            random.uniform(-70, 70),
                            random.uniform(-150, -30),
                            random.uniform(0.35, 0.7),
                            color,
                            random.uniform(2, 4),
                        )
                    )
        keep = [row for y, row in enumerate(self.grid) if y not in rows]
        self.grid = [[None] * COLS for _ in range(len(rows))] + keep
        self.best = max(self.best, self.score)

    def ghost_y(self):
        y = self.piece["y"]
        while not self.collides(self.piece["matrix"], self.piece["x"], y + 1):
            y += 1
        return y

    def fall_interval(self):
        return max(0.06, 0.62 - (self.level - 1) * 0.055)

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            key = event.key
            if self.state in ("ready", "over"):
                if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_r):
                    if self.state == "over":
                        best = self.best
                        self.reset()
                        self.best = best
                        self.save_best()
                    self.state = "play"
                return
            if key == pygame.K_p:
                self.state = "pause" if self.state == "play" else "play"
                return
            if self.state != "play":
                return
            if key == pygame.K_r:
                best = self.best
                self.reset()
                self.best = best
                self.state = "play"
            elif key == pygame.K_LEFT:
                self.move(-1)
                self.move_dir = -1
                self.move_timer = 0.17
            elif key == pygame.K_RIGHT:
                self.move(1)
                self.move_dir = 1
                self.move_timer = 0.17
            elif key == pygame.K_DOWN:
                self.soft_drop()
            elif key == pygame.K_UP or key == pygame.K_x:
                self.try_rotate(1)
            elif key == pygame.K_z:
                self.try_rotate(-1)
            elif key == pygame.K_SPACE:
                self.hard_drop()
        elif event.type == pygame.KEYUP:
            if event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                self.move_dir = 0

    def update(self, dt):
        self.shake = max(0.0, self.shake - dt)
        for p in self.particles[:]:
            p.life -= dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.vy += 420 * dt
            if p.life <= 0:
                self.particles.remove(p)
        if self.state != "play":
            return
        if self.move_dir:
            self.move_timer -= dt
            if self.move_timer <= 0:
                self.move(self.move_dir)
                self.move_timer = 0.055
        self.fall_timer += dt
        if self.fall_timer >= self.fall_interval():
            self.fall_timer = 0.0
            self.soft_drop()

    def draw_board(self, surf):
        offset_x = random.uniform(-3, 3) * (self.shake / 0.32) if self.shake else 0
        offset_y = random.uniform(-3, 3) * (self.shake / 0.32) if self.shake else 0
        board = pygame.Surface((BOARD_W, BOARD_H))
        board.fill(BG)
        for x in range(COLS + 1):
            pygame.draw.line(board, GRID, (x * CELL, 0), (x * CELL, BOARD_H))
        for y in range(ROWS + 1):
            pygame.draw.line(board, GRID, (0, y * CELL), (BOARD_W, y * CELL))
        for r, row in enumerate(self.grid):
            for c, name in enumerate(row):
                if name:
                    draw_block(board, c * CELL, r * CELL, CELL, COLORS[name])
        if self.piece and self.state in ("play", "pause"):
            gy = self.ghost_y()
            color = COLORS[self.piece["name"]]
            for r, row in enumerate(self.piece["matrix"]):
                for c, cell in enumerate(row):
                    if cell and gy + r >= 0:
                        draw_block(
                            board,
                            (self.piece["x"] + c) * CELL,
                            (gy + r) * CELL,
                            CELL,
                            color,
                            ghost=True,
                        )
            for r, row in enumerate(self.piece["matrix"]):
                for c, cell in enumerate(row):
                    if cell and self.piece["y"] + r >= 0:
                        draw_block(
                            board,
                            (self.piece["x"] + c) * CELL,
                            (self.piece["y"] + r) * CELL,
                            CELL,
                            color,
                        )
        surf.blit(board, (BOARD_X + offset_x, BOARD_Y + offset_y))
        pygame.draw.rect(surf, (56, 66, 96), (BOARD_X - 2, BOARD_Y - 2, BOARD_W + 4, BOARD_H + 4), 2, border_radius=4)

    def draw_panel(self, surf):
        px = BOARD_X + BOARD_W + 46
        pw = WIDTH - px - 40
        pygame.draw.rect(surf, PANEL, (px, BOARD_Y, pw, BOARD_H), border_radius=10)
        pygame.draw.rect(surf, GRID, (px, BOARD_Y, pw, BOARD_H), 1, border_radius=10)

        surf.blit(F_TITLE.render("方块风暴", True, ACCENT), (px + 20, BOARD_Y + 18))
        surf.blit(F_SMALL.render("七袋随机 · 幽灵落点", True, MUTED), (px + 20, BOARD_Y + 54))

        labels = [("分数", self.score), ("最高", self.best), ("行数", self.lines), ("等级", self.level)]
        y = BOARD_Y + 96
        for name, value in labels:
            surf.blit(F_SMALL.render(name, True, MUTED), (px + 20, y))
            img = F_MID.render(str(value), True, TEXT)
            surf.blit(img, (px + pw - 20 - img.get_width(), y - 4))
            y += 40

        y += 6
        surf.blit(F_SMALL.render("下一个", True, MUTED), (px + 20, y))
        preview = pygame.Rect(px + 20, y + 26, pw - 40, 96)
        pygame.draw.rect(surf, (16, 19, 34), preview, border_radius=8)
        pygame.draw.rect(surf, GRID, preview, 1, border_radius=8)
        matrix = SHAPES[self.next_piece]
        cells = [(c, r) for r, row in enumerate(matrix) for c, cell in enumerate(row) if cell]
        if cells:
            min_c = min(c for c, _ in cells)
            max_c = max(c for c, _ in cells)
            min_r = min(r for _, r in cells)
            max_r = max(r for _, r in cells)
            size = 20
            w = (max_c - min_c + 1) * size
            h = (max_r - min_r + 1) * size
            ox = preview.centerx - w // 2
            oy = preview.centery - h // 2
            for c, r in cells:
                draw_block(
                    surf,
                    ox + (c - min_c) * size,
                    oy + (r - min_r) * size,
                    size,
                    COLORS[self.next_piece],
                )

        y = preview.bottom + 26
        tips = ["← → 移动", "↑ / X 旋转", "↓ 软降", "空格 硬降", "P 暂停  R 重开"]
        for tip in tips:
            surf.blit(F_SMALL.render(tip, True, MUTED), (px + 20, y))
            y += 24

        if self.state == "ready":
            self.overlay(surf, "方块风暴", "按回车开始", "堆满之前尽量多消几行")
        elif self.state == "pause":
            self.overlay(surf, "暂停中", "按 P 继续", "深呼吸一下")
        elif self.state == "over":
            self.overlay(surf, "堆到顶了", f"本局 {self.score} 分 · 最高 {self.best}", "按回车再来一局")

    def overlay(self, surf, title, subtitle, note):
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((6, 8, 18, 92))
        surf.blit(veil, (0, 0))
        card = pygame.Rect(WIDTH // 2 - 210, 210, 420, 168)
        pygame.draw.rect(surf, (22, 26, 44), card, border_radius=16)
        pygame.draw.rect(surf, (72, 86, 126), card, 1, border_radius=16)
        for text, font, color, y in (
            (title, F_BIG, TEXT, 244),
            (subtitle, F_MID, ACCENT, 300),
            (note, F_SMALL, MUTED, 338),
        ):
            img = font.render(text, True, color)
            surf.blit(img, img.get_rect(center=(card.centerx, y)))

    def draw(self, surf):
        surf.fill(BG)
        for i in range(0, HEIGHT, 40):
            pygame.draw.line(surf, (20, 24, 40), (0, i), (WIDTH, i))
        self.draw_board(surf)
        self.draw_panel(surf)
        for p in self.particles:
            ratio = max(0.0, p.life / p.max_life)
            color = tuple(int(c * ratio) for c in p.color)
            pygame.draw.circle(surf, color, (int(p.x), int(p.y)), int(p.size))


game = Tetris()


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
