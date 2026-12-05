"""泡泡射手 —— 六边形网格的泡泡龙。

核心机制：从底部炮台按鼠标角度发射泡泡，撞墙反弹一次后吸附到最近的空网格；
同色连通 3 个及以上一起炸掉，失去支撑的泡泡整串掉落并额外加分；
60 秒内清空全场即进入下一关，关卡越高起步行数越多。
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
pygame.display.set_caption("泡泡射手")
clock = pygame.time.Clock()

D = 40
R = D / 2
ROW_H = D * 0.866
COLS = 10
ROWS = 12
ORIGIN_X = (WIDTH - COLS * D) // 2
ORIGIN_Y = 88
SHOOTER = (WIDTH // 2, HEIGHT - 44)
DEADLINE = ORIGIN_Y + ROWS * ROW_H

BG = (14, 16, 30)
TEXT = (232, 238, 250)
MUTED = (132, 142, 168)
ACCENT = (120, 210, 255)
PANEL = (24, 28, 46)

COLORS = [
    (240, 92, 112),
    (86, 176, 250),
    (110, 214, 150),
    (250, 200, 92),
    (176, 128, 246),
]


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


def cell_center(r, c):
    x = ORIGIN_X + c * D + (D / 2 if r % 2 else 0) + R
    y = ORIGIN_Y + r * ROW_H + R
    return x, y


def row_cols(r):
    return COLS - (r % 2)


def neighbors(r, c):
    if r % 2 == 0:
        cand = [(r, c - 1), (r, c + 1), (r - 1, c - 1), (r - 1, c), (r + 1, c - 1), (r + 1, c)]
    else:
        cand = [(r, c - 1), (r, c + 1), (r - 1, c), (r - 1, c + 1), (r + 1, c), (r + 1, c + 1)]
    return [(rr, cc) for rr, cc in cand if 0 <= rr < ROWS and 0 <= cc < row_cols(rr)]


class Bubble:
    __slots__ = ("color", "pop", "born", "vy", "falling", "vx")

    def __init__(self, color):
        self.color = color
        self.pop = 0.0
        self.born = 0.0
        self.vy = 0.0
        self.vx = 0.0
        self.falling = False


class Shooter:
    def __init__(self):
        self.grid = [[None] * COLS for _ in range(ROWS)]
        self.level = 1
        self.score = 0
        self.best = self.read_best()
        self.time_left = 60.0
        self.state = "ready"
        self.angle = -math.pi / 2
        self.flying = None
        self.bounces = 0
        self.particles = []
        self.popups = []
        self.current = random.randrange(len(COLORS))
        self.next_color = random.randrange(len(COLORS))
        self.shake = 0.0
        self.build_level()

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

    def build_level(self):
        self.grid = [[None] * COLS for _ in range(ROWS)]
        filled = min(ROWS - 2, 4 + self.level)
        kinds = min(len(COLORS), 3 + self.level // 2)
        for r in range(filled):
            for c in range(row_cols(r)):
                self.grid[r][c] = Bubble(random.randrange(kinds))
                self.grid[r][c].born = 0.6

    def start_level(self, level):
        self.level = level
        self.time_left = max(35.0, 62.0 - level * 3)
        self.flying = None
        self.build_level()

    def aim(self, pos):
        dx = pos[0] - SHOOTER[0]
        dy = pos[1] - SHOOTER[1]
        angle = math.atan2(dy, dx)
        self.angle = max(math.radians(-172), min(math.radians(-8), angle))

    def fire(self):
        if self.state != "play" or self.flying is not None:
            return
        color = self.current
        self.current = self.next_color
        self.next_color = random.randrange(len(COLORS))
        px = SHOOTER[0] + math.cos(self.angle) * (R + 6)
        py = SHOOTER[1] + math.sin(self.angle) * (R + 6)
        self.flying = {
            "x": px,
            "y": py,
            "vx": math.cos(self.angle) * 780,
            "vy": math.sin(self.angle) * 780,
            "color": color,
        }
        self.bounces = 0

    def landing_cell(self, x, y):
        best = None
        best_dist = 1e9
        for r in range(ROWS):
            for c in range(row_cols(r)):
                if self.grid[r][c] is not None:
                    continue
                cx, cy = cell_center(r, c)
                if cy > DEADLINE + R:
                    continue
                dist = (cx - x) ** 2 + (cy - y) ** 2
                if dist < best_dist:
                    best_dist = dist
                    best = (r, c)
        if best and best_dist < (D * 1.4) ** 2:
            return best
        return None

    def attach(self, cell, color):
        r, c = cell
        bubble = Bubble(color)
        bubble.born = 1.0
        self.grid[r][c] = bubble
        cx, cy = cell_center(r, c)
        cluster = self.same_color_cluster(r, c)
        if len(cluster) >= 3:
            gained = 0
            for rr, cc in cluster:
                bubble = self.grid[rr][cc]
                if not bubble:
                    continue
                px, py = cell_center(rr, cc)
                self.burst(px, py, bubble.color)
                self.grid[rr][cc] = None
                gained += 10
            self.popups.append([cx, cy, f"+{gained}", 1.0])
            self.score += gained
            dropped = self.drop_floating()
            if dropped:
                self.score += dropped * 15
                self.popups.append([cx, cy - 24, f"掉落 +{dropped * 15}", 1.2])
            self.shake = 0.18
            if self.is_clear():
                self.state = "clear"
                self.score += int(self.time_left) * 5
                self.best = max(self.best, self.score)
                self.save_best()
        elif cy + R >= DEADLINE:
            self.state = "over"
            self.best = max(self.best, self.score)
            self.save_best()

    def same_color_cluster(self, r, c):
        color = self.grid[r][c].color
        seen = {(r, c)}
        stack = [(r, c)]
        while stack:
            cr, cc = stack.pop()
            for nr, nc in neighbors(cr, cc):
                if (nr, nc) in seen:
                    continue
                b = self.grid[nr][nc]
                if b is not None and b.color == color:
                    seen.add((nr, nc))
                    stack.append((nr, nc))
        return list(seen)

    def drop_floating(self):
        anchored = set()
        stack = []
        for c in range(row_cols(0)):
            if self.grid[0][c] is not None:
                anchored.add((0, c))
                stack.append((0, c))
        while stack:
            cr, cc = stack.pop()
            for nr, nc in neighbors(cr, cc):
                if (nr, nc) in anchored:
                    continue
                if self.grid[nr][nc] is not None:
                    anchored.add((nr, nc))
                    stack.append((nr, nc))
        count = 0
        for r in range(ROWS):
            for c in range(row_cols(r)):
                b = self.grid[r][c]
                if b is not None and (r, c) not in anchored:
                    b.falling = True
                    b.vx = random.uniform(-40, 40)
                    count += 1
                    self.grid[r][c] = None
        if count:
            self.shake = max(self.shake, 0.12)
        return count

    def is_clear(self):
        return all(self.grid[r][c] is None for r in range(ROWS) for c in range(row_cols(r)))

    def burst(self, x, y, color):
        for _ in range(10):
            ang = random.uniform(0, math.tau)
            speed = random.uniform(40, 200)
            self.particles.append(
                [x, y, math.cos(ang) * speed, math.sin(ang) * speed, 0.5, color]
            )

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.state in ("ready", "over"):
                    self.score = 0
                    self.state = "play"
                    self.start_level(1)
                elif self.state == "clear":
                    self.state = "play"
                    self.start_level(self.level + 1)
            elif event.key == pygame.K_r:
                self.score = 0
                self.state = "play"
                self.start_level(1)
            return
        if event.type == pygame.MOUSEMOTION:
            if self.state == "play":
                self.aim(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.state == "ready":
                self.state = "play"
                self.aim(event.pos)
                self.start_level(1)
            elif self.state == "play":
                self.aim(event.pos)
                self.fire()

    def update(self, dt):
        self.shake = max(0.0, self.shake - dt)
        for p in self.particles[:]:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += 300 * dt
            p[4] -= dt
            if p[4] <= 0:
                self.particles.remove(p)
        for popup in self.popups[:]:
            popup[1] -= 26 * dt
            popup[3] -= dt
            if popup[3] <= 0:
                self.popups.remove(popup)
        for r in range(ROWS):
            for c in range(row_cols(r)):
                b = self.grid[r][c]
                if b is not None:
                    b.born = max(0.0, b.born - dt * 4)

        if self.state != "play":
            return
        self.time_left -= dt
        if self.time_left <= 0:
            self.state = "over"
            self.best = max(self.best, self.score)
            self.save_best()
            return

        if self.flying:
            f = self.flying
            steps = 4
            for _ in range(steps):
                f["x"] += f["vx"] * dt / steps
                f["y"] += f["vy"] * dt / steps
                if f["x"] - R < ORIGIN_X:
                    f["x"] = ORIGIN_X + R
                    f["vx"] *= -1
                    self.bounces += 1
                elif f["x"] + R > ORIGIN_X + COLS * D:
                    f["x"] = ORIGIN_X + COLS * D - R
                    f["vx"] *= -1
                    self.bounces += 1
                cy = f["y"]
                if cy - R <= ORIGIN_Y + ROW_H * 0.2:
                    cell = self.landing_cell(f["x"], f["y"])
                    if cell:
                        self.attach(cell, f["color"])
                        self.flying = None
                        break
                hit = None
                for r in range(ROWS):
                    for c in range(row_cols(r)):
                        if self.grid[r][c] is None:
                            continue
                        cx, cyy = cell_center(r, c)
                        if (cx - f["x"]) ** 2 + (cyy - f["y"]) ** 2 <= (D * 0.94) ** 2:
                            hit = (r, c)
                            break
                    if hit:
                        break
                if hit:
                    cell = self.landing_cell(f["x"], f["y"])
                    if cell:
                        self.attach(cell, f["color"])
                    self.flying = None
                    break
                if f["y"] < ORIGIN_Y - 80 or self.bounces > 4:
                    self.flying = None
                    break

    def draw_bubble(self, surf, x, y, color, scale=1.0, alpha=255):
        radius = int(R * scale)
        if radius < 2:
            return
        if alpha < 255:
            layer = pygame.Surface((radius * 2 + 4, radius * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(layer, (*color, alpha), (radius + 2, radius + 2), radius)
            surf.blit(layer, (int(x) - radius - 2, int(y) - radius - 2))
        else:
            pygame.draw.circle(surf, color, (int(x), int(y)), radius)
            shade = tuple(min(255, int(c + 46)) for c in color)
            pygame.draw.circle(surf, shade, (int(x - radius * 0.28), int(y - radius * 0.3)), max(2, radius // 3))
            pygame.draw.circle(surf, (18, 20, 34), (int(x), int(y)), radius, 1)

    def draw(self, surf):
        offset = (random.uniform(-3, 3), random.uniform(-3, 3)) if self.shake else (0, 0)
        surf.fill(BG)
        for i in range(0, HEIGHT, 40):
            pygame.draw.line(surf, (22, 26, 42), (0, i), (WIDTH, i))

        surf.blit(F_TITLE.render("泡泡射手", True, ACCENT), (40, 28))
        surf.blit(F_SMALL.render("鼠标瞄准 · 左键发射 · 同色三个起爆", True, MUTED), (40, 64))

        stats = [("分数", str(self.score)), ("关卡", str(self.level)), ("剩余", f"{int(self.time_left)}s"), ("最高", str(self.best))]
        x = WIDTH - 40
        for label, value in reversed(stats):
            img = F_SMALL.render(label, True, MUTED)
            x -= img.get_width()
            surf.blit(img, (x, 32))
            val = F_MID.render(value, True, TEXT)
            x -= val.get_width() + 4
            surf.blit(val, (x, 26))
            x -= 26

        pygame.draw.rect(surf, PANEL, (ORIGIN_X - 6, ORIGIN_Y - 6, COLS * D + 12, ROWS * ROW_H + 12), border_radius=10)
        pygame.draw.line(
            surf, (226, 92, 96), (ORIGIN_X - 6, DEADLINE), (ORIGIN_X + COLS * D + 6, DEADLINE), 2
        )

        for r in range(ROWS):
            for c in range(row_cols(r)):
                b = self.grid[r][c]
                if b is None:
                    continue
                cx, cy = cell_center(r, c)
                scale = 1.0 + 0.25 * b.born
                self.draw_bubble(surf, cx + offset[0], cy + offset[1], COLORS[b.color], scale)

        if self.state == "play" and self.flying is None:
            ex = SHOOTER[0] + math.cos(self.angle) * 900
            ey = SHOOTER[1] + math.sin(self.angle) * 900
            for t in range(1, 22):
                ratio = t / 22
                px = SHOOTER[0] + (ex - SHOOTER[0]) * ratio
                py = SHOOTER[1] + (ey - SHOOTER[1]) * ratio
                if not (ORIGIN_X <= px <= ORIGIN_X + COLS * D):
                    break
                if t % 2 == 0:
                    pygame.draw.circle(surf, (86, 94, 120), (int(px), int(py)), 2)

        if self.flying:
            f = self.flying
            self.draw_bubble(surf, f["x"], f["y"], COLORS[f["color"]])

        pygame.draw.circle(surf, (40, 46, 70), SHOOTER, int(R))
        pygame.draw.circle(surf, (70, 80, 114), SHOOTER, int(R), 2)
        self.draw_bubble(surf, SHOOTER[0], SHOOTER[1], COLORS[self.current], 1.0)
        pygame.draw.circle(surf, (40, 46, 70), (SHOOTER[0] + R * 2.1, SHOOTER[1]), int(R * 0.62))
        self.draw_bubble(surf, SHOOTER[0] + R * 2.1, SHOOTER[1], COLORS[self.next_color], 0.6)

        for p in self.particles:
            alpha = max(0.0, min(1.0, p[4] / 0.5))
            color = tuple(int(c * alpha) for c in p[5])
            pygame.draw.circle(surf, color, (int(p[0]), int(p[1])), 3)

        for popup in self.popups:
            img = F_MID.render(popup[2], True, (250, 214, 120))
            img.set_alpha(int(255 * min(1.0, popup[3])))
            surf.blit(img, img.get_rect(center=(popup[0], popup[1])))

        if self.state == "ready":
            self.overlay(surf, "泡泡射手", "点一下开始 · 鼠标瞄准", "同色连成三个就能炸")
        elif self.state == "over":
            self.overlay(surf, "时间到 / 泡泡压线", f"本局 {self.score} 分 · 第 {self.level} 关", "按回车重新开始")
        elif self.state == "clear":
            self.overlay(surf, "清场！", f"第 {self.level} 关完成 · 剩余 {int(self.time_left)} 秒", "按回车进下一关")

    def overlay(self, surf, title, subtitle, note):
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((8, 10, 20, 92))
        surf.blit(veil, (0, 0))
        for text, font, color, y in (
            (title, F_BIG, TEXT, 244),
            (subtitle, F_MID, ACCENT, 306),
            (note, F_SMALL, MUTED, 346),
        ):
            img = font.render(text, True, color)
            surf.blit(img, img.get_rect(center=(WIDTH // 2, y)))


game = Shooter()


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
