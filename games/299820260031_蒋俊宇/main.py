"""箱子回家 —— 推箱子（Sokoban）。

核心机制：网格内一次只能推一个箱子、推了就不能拉，靠撤销栈（Z）回退死局；
内置 6 关手工关卡，把每个箱子都推到金点上即通关。
网页版：主循环为 async，每帧 await asyncio.sleep(0)。
"""

import asyncio
import os

import pygame

pygame.display.init()
pygame.font.init()

WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("箱子回家")
clock = pygame.time.Clock()

BG = (17, 20, 32)
FLOOR = (38, 44, 66)
FLOOR_ALT = (34, 40, 60)
WALL = (56, 66, 96)
WALL_TOP = (80, 94, 132)
GOAL = (250, 200, 96)
BOX = (188, 132, 78)
BOX_EDGE = (228, 178, 118)
BOX_DONE = (108, 196, 128)
TEXT = (232, 238, 250)
MUTED = (134, 144, 170)
ACCENT = (120, 210, 255)
PLAYER = (108, 196, 250)

LEVELS = [
    [
        "########",
        "#      #",
        "# .$@  #",
        "#      #",
        "########",
    ],
    [
        "#########",
        "#       #",
        "# . $   #",
        "#   #   #",
        "#   @   #",
        "#########",
    ],
    [
        "#########",
        "#  . .  #",
        "#  $ $  #",
        "#       #",
        "#   @   #",
        "#########",
    ],
    [
        "##########",
        "#        #",
        "#  #  #  #",
        "#  $..$  #",
        "#   @    #",
        "#        #",
        "##########",
    ],
    [
        "##########",
        "#        #",
        "# . $ $ .#",
        "#        #",
        "#   @    #",
        "##########",
    ],
    [
        "###########",
        "#         #",
        "#  #   #  #",
        "# .$   $. #",
        "#    @    #",
        "#         #",
        "###########",
    ],
]

# 关卡里的字符含义
WALL_CH, FLOOR_CH, GOAL_CH, BOX_CH, BOX_ON_GOAL_CH, PLAYER_CH, PLAYER_ON_GOAL_CH = (
    "#",
    " ",
    ".",
    "$",
    "*",
    "@",
    "+",
)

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
F_BIG = load_font(42)
F_MID = load_font(22)
F_SMALL = load_font(16)


class Sokoban:
    def __init__(self):
        self.index = 0
        self.load(0)

    def load(self, index):
        self.index = index % len(LEVELS)
        raw = LEVELS[self.index]
        self.rows = len(raw)
        self.cols = max(len(line) for line in raw)
        self.walls = set()
        self.goals = set()
        self.boxes = set()
        self.player = (0, 0)
        for r, line in enumerate(raw):
            for c, ch in enumerate(line):
                if ch == WALL_CH:
                    self.walls.add((c, r))
                elif ch == GOAL_CH:
                    self.goals.add((c, r))
                elif ch == BOX_CH:
                    self.boxes.add((c, r))
                elif ch == BOX_ON_GOAL_CH:
                    self.boxes.add((c, r))
                    self.goals.add((c, r))
                elif ch == PLAYER_CH:
                    self.player = (c, r)
                elif ch == PLAYER_ON_GOAL_CH:
                    self.player = (c, r)
                    self.goals.add((c, r))
        self.cell = min(64, (HEIGHT - 210) // self.rows, (WIDTH - 120) // self.cols)
        self.origin_x = (WIDTH - self.cols * self.cell) // 2
        self.origin_y = 156 + ((HEIGHT - 156 - 30) - self.rows * self.cell) // 2
        self.moves = 0
        self.pushes = 0
        self.undo = []
        self.state = "play"
        self.bump = None
        self.bump_timer = 0.0
        self.hop = 0.0
        self.player_draw = (float(self.player[0]), float(self.player[1]))
        self.sparkles = []

    def box_done(self, cell):
        return cell in self.goals

    def solved(self):
        return all(box in self.goals for box in self.boxes)

    def attempt(self, dx, dy):
        if self.state != "play":
            return
        px, py = self.player
        nx, ny = px + dx, py + dy
        if (nx, ny) in self.walls:
            self.bump = (nx, ny)
            self.bump_timer = 0.16
            return
        if (nx, ny) in self.boxes:
            bx, by = nx + dx, ny + dy
            if (bx, by) in self.walls or (bx, by) in self.boxes:
                self.bump = (nx, ny)
                self.bump_timer = 0.16
                return
            self.undo.append((self.player, set(self.boxes)))
            self.boxes.remove((nx, ny))
            self.boxes.add((bx, by))
            self.player = (nx, ny)
            self.moves += 1
            self.pushes += 1
            if (bx, by) in self.goals:
                for i in range(10):
                    self.sparkles.append([bx, by, 0.0, 0.6, i])
        else:
            self.undo.append((self.player, set(self.boxes)))
            self.player = (nx, ny)
            self.moves += 1
        self.hop = 1.0
        if self.solved():
            self.state = "clear"
            for cell in self.goals:
                self.sparkles.append([cell[0], cell[1], 0.0, 0.9, 3])

    def back(self):
        if not self.undo:
            return
        self.player, self.boxes = self.undo.pop()
        self.moves = max(0, self.moves - 1)
        self.state = "play"

    def handle(self, event):
        if event.type != pygame.KEYDOWN:
            return
        key = event.key
        if key in DIRS:
            self.attempt(*DIRS[key])
        elif key == pygame.K_z or key == pygame.K_BACKSPACE:
            self.back()
        elif key == pygame.K_r:
            self.load(self.index)
        elif key in (pygame.K_RETURN, pygame.K_SPACE):
            if self.state == "clear":
                self.load(self.index + 1)
            elif self.state == "play" and not self.undo:
                pass
        elif key == pygame.K_n:
            self.load(self.index + 1)

    def update(self, dt):
        self.bump_timer = max(0.0, self.bump_timer - dt)
        self.hop = max(0.0, self.hop - dt * 4.0)
        tx, ty = float(self.player[0]), float(self.player[1])
        k = min(1.0, dt * 16.0)
        self.player_draw = (
            self.player_draw[0] + (tx - self.player_draw[0]) * k,
            self.player_draw[1] + (ty - self.player_draw[1]) * k,
        )
        for s in self.sparkles[:]:
            s[2] += dt
            if s[2] > s[3]:
                self.sparkles.remove(s)

    def cell_rect(self, c, r):
        return pygame.Rect(
            self.origin_x + c * self.cell,
            self.origin_y + r * self.cell,
            self.cell,
            self.cell,
        )

    def draw_tile(self, surf, c, r):
        # 画在棋盘 Surface 上，用局部坐标；cell_rect 是带 origin 的屏幕坐标
        rect = pygame.Rect(c * self.cell, r * self.cell, self.cell, self.cell)
        pos = (c, r)
        if pos in self.walls:
            pygame.draw.rect(surf, WALL, rect)
            pygame.draw.line(surf, WALL_TOP, rect.topleft, rect.topright, 3)
            pygame.draw.line(surf, (44, 52, 76), rect.bottomleft, rect.bottomright, 2)
            pygame.draw.rect(surf, (46, 54, 78), rect, 1)
            return
        base = FLOOR_ALT if (c + r) % 2 else FLOOR
        pygame.draw.rect(surf, base, rect)
        if pos in self.goals:
            center = rect.center
            pygame.draw.circle(surf, GOAL, center, max(3, self.cell // 8), 2)
            pygame.draw.circle(surf, (250, 214, 140), center, max(1, self.cell // 18))
        if pos in self.boxes:
            done = pos in self.goals
            color = BOX_DONE if done else BOX
            inner = rect.inflate(-self.cell * 0.16, -self.cell * 0.16)
            pygame.draw.rect(surf, color, inner, border_radius=6)
            edge = (168, 226, 182) if done else BOX_EDGE
            pygame.draw.rect(surf, edge, inner, 2, border_radius=6)
            pad = inner.inflate(-12, -12)
            pygame.draw.line(surf, edge, pad.topleft, pad.bottomright, 2)
            pygame.draw.line(surf, edge, pad.bottomleft, pad.topright, 2)
            if self.bump_timer > 0 and self.bump == pos:
                pygame.draw.rect(surf, (250, 120, 120), inner, 2, border_radius=6)

    def draw_player(self, surf):
        cx = self.origin_x + (self.player_draw[0] + 0.5) * self.cell
        cy = self.origin_y + (self.player_draw[1] + 0.5) * self.cell - self.hop * 6
        radius = self.cell * 0.3
        pygame.draw.circle(surf, (10, 14, 24), (int(cx), int(cy + radius * 0.9)), int(radius * 0.9))
        pygame.draw.circle(surf, PLAYER, (int(cx), int(cy)), int(radius))
        pygame.draw.circle(surf, (200, 236, 255), (int(cx - radius * 0.32), int(cy - radius * 0.2)), max(2, int(radius * 0.18)))
        pygame.draw.circle(surf, (200, 236, 255), (int(cx + radius * 0.32), int(cy - radius * 0.2)), max(2, int(radius * 0.18)))

    def draw_hud(self, surf):
        surf.blit(F_TITLE.render("箱子回家", True, ACCENT), (40, 32))
        surf.blit(F_SMALL.render("方向键 / WASD 移动 · Z 撤销 · R 重开", True, MUTED), (40, 68))

        info = [
            ("关卡", f"{self.index + 1}/{len(LEVELS)}"),
            ("步数", str(self.moves)),
            ("推动", str(self.pushes)),
            ("完成", f"{sum(1 for b in self.boxes if b in self.goals)}/{len(self.boxes)}"),
        ]
        x = WIDTH - 40
        for label, value in reversed(info):
            img = F_SMALL.render(label, True, MUTED)
            x -= img.get_width()
            surf.blit(img, (x, 38))
            val = F_MID.render(value, True, TEXT)
            x -= val.get_width() + 4
            surf.blit(val, (x, 32))
            x -= 26

    def draw(self, surf):
        surf.fill(BG)
        for i in range(0, HEIGHT, 40):
            pygame.draw.line(surf, (23, 27, 44), (0, i), (WIDTH, i))
        self.draw_hud(surf)

        board = pygame.Surface((self.cols * self.cell, self.rows * self.cell))
        for r in range(self.rows):
            for c in range(self.cols):
                self.draw_tile(board, c, r)
        surf.blit(board, (self.origin_x, self.origin_y))
        self.draw_player(surf)

        for s in self.sparkles:
            rect = self.cell_rect(s[0], s[1])
            ratio = 1.0 - s[2] / s[3]
            radius = self.cell * (0.2 + 0.3 * (1 - ratio))
            pygame.draw.circle(surf, GOAL, rect.center, int(radius), 2)

        if self.state == "clear":
            self.overlay(surf, "这一关通了", f"{self.moves} 步 · 推了 {self.pushes} 次", "按回车进下一关")
        elif self.moves == 0:
            img = F_SMALL.render("每个金点都要放一个箱子", True, MUTED)
            surf.blit(img, img.get_rect(center=(WIDTH // 2, HEIGHT - 42)))

    def overlay(self, surf, title, subtitle, note):
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((8, 10, 20, 92))
        surf.blit(veil, (0, 0))
        box = pygame.Rect(WIDTH // 2 - 190, 244, 380, 128)
        pygame.draw.rect(surf, (24, 28, 46), box, border_radius=14)
        pygame.draw.rect(surf, (72, 86, 124), box, 1, border_radius=14)
        for text, font, color, y in (
            (title, F_BIG, TEXT, 266),
            (subtitle, F_MID, ACCENT, 316),
            (note, F_SMALL, MUTED, 348),
        ):
            img = font.render(text, True, color)
            surf.blit(img, img.get_rect(center=(box.centerx, y)))


game = Sokoban()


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
