"""霓虹贪吃蛇 —— 用 Python + Pygame 写的示例游戏。

运行：
    pip install pygame-ce
    python main.py

打包成 exe：
    pyinstaller -F -w -n 霓虹贪吃蛇 main.py

打包成网页版（浏览器里玩）：
    pip install pygbag
    pygbag --build main.py

说明：
- 游戏画面全部由代码绘制，不依赖任何图片/字体素材，因此打包最省心；
- 主循环写成 async 形式，是为了兼容 pygbag 的 WebAssembly 运行时；
- 最高分保存在用户目录下的 .neon_snake_best 文件里，写不进去也不影响游戏。
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pygame

from logic import (
    EVENT_DIED,
    EVENT_EAT,
    EVENT_WON,
    SnakeGame,
)

# ---------------------------------------------------------------- 基本参数
COLS, ROWS = 24, 18
MARGIN = 26
HUD_HEIGHT = 78
WINDOW_W = 880

BG_TOP = (8, 12, 26)
BG_BOTTOM = (16, 24, 52)
GRID_LINE = (255, 255, 255, 14)
PANEL = (17, 24, 48)
TEXT = (233, 238, 252)
MUTED = (142, 155, 189)
SNAKE_HEAD = (60, 240, 180)
SNAKE_BODY = (36, 190, 140)
FOOD = (255, 107, 157)
ACCENT = (110, 168, 255)

BEST_FILE = Path.home() / ".neon_snake_best"


def load_best() -> int:
    try:
        return int(json.loads(BEST_FILE.read_text(encoding="utf-8")).get("best", 0))
    except (OSError, ValueError, TypeError):
        return 0


def save_best(best: int) -> None:
    try:
        BEST_FILE.write_text(json.dumps({"best": best}), encoding="utf-8")
    except OSError:
        pass  # 网页版或只读目录下写不进去，忽略即可


def make_glow(radius: int, color: tuple[int, int, int], alpha: int = 90) -> pygame.Surface:
    """预渲染一张柔光贴图，避免每帧重复计算。"""
    size = radius * 2
    surface = pygame.Surface((size, size), pygame.SRCALPHA)
    steps = 10
    for i in range(steps, 0, -1):
        r = max(1, int(radius * i / steps))
        a = int(alpha * (1 - i / steps) ** 2) + 4
        pygame.draw.circle(surface, (*color, a), (radius, radius), r)
    return surface


class App:
    def __init__(self) -> None:
        pygame.init()
        self.cell = (WINDOW_W - MARGIN * 2) // COLS
        self.board_w = self.cell * COLS
        self.board_h = self.cell * ROWS
        self.window_w = self.board_w + MARGIN * 2
        self.window_h = self.board_h + MARGIN * 2 + HUD_HEIGHT

        pygame.display.set_caption("霓虹贪吃蛇 · Neon Snake")
        self.screen = pygame.display.set_mode((self.window_w, self.window_h))
        self.clock = pygame.time.Clock()

        self.font_big = self._font(34, bold=True)
        self.font_mid = self._font(18, bold=True)
        self.font_small = self._font(14)

        self.game = SnakeGame(cols=COLS, rows=ROWS)
        self.best = load_best()
        self.game.best = self.best
        self.accumulator = 0.0
        self.paused = False
        self.running = True
        self.flash = 0.0
        self.glow_food = make_glow(int(self.cell * 0.9), FOOD, 110)
        self.glow_head = make_glow(int(self.cell * 0.8), SNAKE_HEAD, 70)
        self.background = self._build_background()

    def _font(self, size: int, bold: bool = False) -> pygame.font.Font:
        for name in ("Consolas", "Courier New", "DejaVu Sans Mono"):
            path = pygame.font.match_font(name, bold=bold)
            if path:
                return pygame.font.Font(path, size)
        return pygame.font.Font(None, size)

    def _build_background(self) -> pygame.Surface:
        surface = pygame.Surface((self.window_w, self.window_h))
        for y in range(self.window_h):
            t = y / max(1, self.window_h - 1)
            color = tuple(
                int(BG_TOP[i] + (BG_BOTTOM[i] - BG_TOP[i]) * t) for i in range(3)
            )
            pygame.draw.line(surface, color, (0, y), (self.window_w, y))
        # 棋盘网格
        grid = pygame.Surface((self.board_w, self.board_h), pygame.SRCALPHA)
        for c in range(COLS + 1):
            x = c * self.cell
            pygame.draw.line(grid, GRID_LINE, (x, 0), (x, self.board_h))
        for r in range(ROWS + 1):
            y = r * self.cell
            pygame.draw.line(grid, GRID_LINE, (0, y), (self.board_w, y))
        surface.blit(grid, (MARGIN, MARGIN + HUD_HEIGHT))
        return surface

    # ------------------------------------------------------------ 坐标换算
    def cell_rect(self, cell: tuple[int, int], inset: int = 2) -> pygame.Rect:
        x, y = cell
        return pygame.Rect(
            MARGIN + x * self.cell + inset,
            MARGIN + HUD_HEIGHT + y * self.cell + inset,
            self.cell - inset * 2,
            self.cell - inset * 2,
        )

    def cell_center(self, cell: tuple[int, int]) -> tuple[int, int]:
        rect = self.cell_rect(cell, inset=0)
        return rect.center

    # ------------------------------------------------------------ 输入
    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_LEFT, pygame.K_a):
                    self.game.turn("left")
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    self.game.turn("right")
                elif event.key in (pygame.K_UP, pygame.K_w):
                    self.game.turn("up")
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    self.game.turn("down")
                elif event.key == pygame.K_SPACE and self.game.alive:
                    self.paused = not self.paused
                elif event.key in (pygame.K_r, pygame.K_RETURN) and not self.game.alive:
                    self.restart()
                elif event.key == pygame.K_ESCAPE:
                    self.running = False

    def restart(self) -> None:
        self.game.reset()
        self.game.best = self.best
        self.accumulator = 0.0
        self.paused = False

    # ------------------------------------------------------------ 更新
    def update(self, dt: float) -> None:
        self.flash = max(0.0, self.flash - dt * 3.5)
        if self.paused or not self.game.alive:
            return

        self.accumulator += dt
        step_time = 1.0 / self.game.moves_per_second
        # 一帧内最多补两步，避免卡顿后蛇瞬移
        steps = 0
        while self.accumulator >= step_time and steps < 2:
            self.accumulator -= step_time
            event = self.game.step()
            steps += 1
            if event == EVENT_EAT:
                self.flash = 0.35
            elif event in (EVENT_DIED, EVENT_WON):
                if self.game.score > self.best:
                    self.best = self.game.score
                    save_best(self.best)
                self.accumulator = 0.0
                break

    # ------------------------------------------------------------ 绘制
    def draw(self) -> None:
        self.screen.blit(self.background, (0, 0))
        self.draw_hud()
        self.draw_board()
        self.draw_snake()
        self.draw_food()
        if self.paused:
            self.draw_overlay("已暂停", "按空格继续 · Esc 退出")
        elif not self.game.alive:
            title = "通关啦！" if self.game.won else "游戏结束"
            self.draw_overlay(title, f"得分 {self.game.score} · 按 R 再来一局")
        pygame.display.flip()

    def draw_hud(self) -> None:
        pygame.draw.rect(self.screen, PANEL, (MARGIN, MARGIN - 6, self.board_w, HUD_HEIGHT - 12), border_radius=14)
        score = self.font_big.render(f"{self.game.score:03d}", True, TEXT)
        self.screen.blit(score, (MARGIN + 20, MARGIN + 12))
        label = self.font_small.render("SCORE", True, MUTED)
        self.screen.blit(label, (MARGIN + 20, MARGIN + 50))

        best = self.font_mid.render(f"BEST {self.best:03d}", True, ACCENT)
        self.screen.blit(best, (MARGIN + 110, MARGIN + 26))

        level = self.font_mid.render(f"LEVEL {self.game.level}", True, TEXT)
        self.screen.blit(level, (MARGIN + 250, MARGIN + 26))

        length = self.font_mid.render(f"LEN {self.game.length}", True, TEXT)
        self.screen.blit(length, (MARGIN + 370, MARGIN + 26))

        hint = self.font_small.render("方向键/WASD 移动 · 空格暂停 · R 重开", True, MUTED)
        hint_rect = hint.get_rect(right=self.window_w - MARGIN - 20, top=MARGIN + 28)
        self.screen.blit(hint, hint_rect)

    def draw_board(self) -> None:
        rect = pygame.Rect(MARGIN, MARGIN + HUD_HEIGHT, self.board_w, self.board_h)
        pygame.draw.rect(self.screen, (6, 9, 20), rect, border_radius=16)
        pygame.draw.rect(self.screen, (58, 70, 96), rect, width=1, border_radius=16)

    def draw_food(self) -> None:
        if self.game.food == (-1, -1):
            return
        cx, cy = self.cell_center(self.game.food)
        pulse = 1.0 + 0.12 * (self.flash / 0.35 if self.flash else 0)
        self.screen.blit(
            self.glow_food,
            (cx - self.glow_food.get_width() // 2, cy - self.glow_food.get_height() // 2),
        )
        pygame.draw.circle(self.screen, FOOD, (cx, cy), int(self.cell * 0.32 * pulse))
        pygame.draw.circle(self.screen, (255, 220, 235), (cx, cy), int(self.cell * 0.12))

    def draw_snake(self) -> None:
        body = list(self.game.body)
        for index, cell in enumerate(body):
            rect = self.cell_rect(cell, inset=2)
            is_head = index == len(body) - 1
            color = SNAKE_HEAD if is_head else SNAKE_BODY
            # 越靠后的身体越暗，形成一点渐隐
            fade = 0.55 + 0.45 * (index / max(1, len(body) - 1))
            color = tuple(int(c * fade) for c in color)
            pygame.draw.rect(self.screen, color, rect, border_radius=max(4, self.cell // 4))
            if is_head:
                cx, cy = rect.center
                self.screen.blit(
                    self.glow_head,
                    (cx - self.glow_head.get_width() // 2, cy - self.glow_head.get_height() // 2),
                )
                eye_r = max(2, self.cell // 9)
                dx, dy = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}[
                    self.game.direction
                ]
                offset = self.cell // 5
                for sign in (-1, 1):
                    ex = cx + dx * offset + (dy * offset * sign)
                    ey = cy + dy * offset + (dx * offset * sign)
                    pygame.draw.circle(self.screen, (10, 16, 30), (ex, ey), eye_r)

    def draw_overlay(self, title: str, subtitle: str) -> None:
        layer = pygame.Surface((self.board_w, self.board_h), pygame.SRCALPHA)
        layer.fill((5, 8, 18, 205))
        self.screen.blit(layer, (MARGIN, MARGIN + HUD_HEIGHT))
        title_surface = self.font_big.render(title, True, TEXT)
        sub_surface = self.font_small.render(subtitle, True, MUTED)
        cx = MARGIN + self.board_w // 2
        cy = MARGIN + HUD_HEIGHT + self.board_h // 2
        self.screen.blit(title_surface, title_surface.get_rect(center=(cx, cy - 18)))
        self.screen.blit(sub_surface, sub_surface.get_rect(center=(cx, cy + 24)))

    # ------------------------------------------------------------ 主循环
    async def run(self) -> None:
        while self.running:
            dt = self.clock.tick(60) / 1000.0
            self.handle_events()
            self.update(dt)
            self.draw()
            # pygbag 要求每帧让出一次控制权，桌面端几乎没有开销
            await asyncio.sleep(0)

        pygame.quit()


def main() -> None:
    # pygbag 在浏览器里会自己跑事件循环，这里用 asyncio.run 兼容两端
    asyncio.run(App().run())


if __name__ == "__main__":
    main()
