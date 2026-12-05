"""一杆清台 —— 桌面台球。

核心机制：真实的圆形刚体碰撞（等质量沿法线交换速度）、库边反弹与摩擦衰减，
按住鼠标蓄力、松手出杆；八颗彩球全部进袋即清台，白球落袋要复位并扣分。
网页版：主循环为 async，每帧 await asyncio.sleep(0)。
"""

import asyncio
import math
import os

import pygame

pygame.display.init()
pygame.font.init()

WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("一杆清台")
clock = pygame.time.Clock()

TABLE = pygame.Rect(80, 118, 640, 400)
CUSHION = 22
PLAY = TABLE.inflate(-CUSHION * 2, -CUSHION * 2)
R = 12.0
POCKET_R = 23

BG = (14, 16, 28)
FELT = (26, 96, 74)
FELT_DARK = (20, 78, 60)
WOOD = (108, 74, 54)
WOOD_LIGHT = (146, 104, 74)
POCKET = (10, 12, 18)
TEXT = (234, 240, 250)
MUTED = (138, 148, 172)
ACCENT = (250, 206, 96)

BALL_COLORS = [
    (250, 214, 92),
    (86, 132, 240),
    (232, 76, 84),
    (168, 116, 240),
    (248, 148, 76),
    (80, 190, 128),
    (176, 62, 78),
    (34, 36, 44),
]

POCKETS = [
    (PLAY.left + 4, PLAY.top + 4),
    (PLAY.centerx, PLAY.top - 2),
    (PLAY.right - 4, PLAY.top + 4),
    (PLAY.left + 4, PLAY.bottom - 4),
    (PLAY.centerx, PLAY.bottom + 2),
    (PLAY.right - 4, PLAY.bottom - 4),
]

CUE_START = (PLAY.left + 150, PLAY.centery)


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


class Ball:
    __slots__ = ("x", "y", "vx", "vy", "color", "number", "alive", "spin")

    def __init__(self, x, y, color, number=0):
        self.x, self.y = float(x), float(y)
        self.vx = self.vy = 0.0
        self.color = color
        self.number = number
        self.alive = True
        self.spin = 0.0


class Pool:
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
        self.cue = Ball(*CUE_START, color=(246, 246, 240), number=0)
        self.balls = [self.cue]
        cx, cy = PLAY.right - 190, PLAY.centery
        layout = [
            (0, 0),
            (-1, 1), (1, 1),
            (-2, 2), (0, 2), (2, 2),
            (-1, 3), (1, 3),
        ]
        for i, (dx, dy) in enumerate(layout):
            self.balls.append(
                Ball(cx + dx * R * 2.02, cy + dy * R * 1.76, BALL_COLORS[i], i + 1)
            )
        self.score = 0
        self.shots = 0
        self.state = "ready"
        self.charging = False
        self.power = 0.0
        self.pointer = CUE_START
        self.potted = 0
        self.floats = []
        self.frame_shake = 0.0
        self.pocket_flash = []
        self.pocketed_numbers = []

    def moving(self):
        return any(abs(b.vx) + abs(b.vy) > 6 for b in self.balls if b.alive)

    def shoot(self):
        if self.state != "play" or self.moving() or self.charging:
            return
        dx = self.pointer[0] - self.cue.x
        dy = self.pointer[1] - self.cue.y
        dist = math.hypot(dx, dy) or 1.0
        speed = 240 + 980 * self.power
        self.cue.vx = dx / dist * speed
        self.cue.vy = dy / dist * speed
        self.shots += 1
        self.power = 0.0

    def pot(self, ball, pocket):
        ball.alive = False
        ball.vx = ball.vy = 0.0
        self.pocket_flash.append([pocket[0], pocket[1], 0.0, 0.5])
        if ball is self.cue:
            self.score = max(0, self.score - 20)
            self.floats.append([pocket[0], pocket[1] - 30, "-20 白球落袋", 1.2, (240, 110, 110)])
            self.respawn_cue()
            return
        self.potted += 1
        self.score += 100
        self.floats.append([pocket[0], pocket[1] - 30, "+100", 1.0, ACCENT])
        self.pocketed_numbers.append(ball.number)
        if self.potted >= 8:
            self.state = "clear"
            self.score += max(0, 400 - self.shots * 20)
            self.best = max(self.best, self.score)
            self.save_best()

    def respawn_cue(self):
        self.cue.alive = True
        self.cue.x, self.cue.y = CUE_START
        self.cue.vx = self.cue.vy = 0.0
        for other in self.balls[1:]:
            if not other.alive:
                continue
            if math.hypot(other.x - self.cue.x, other.y - self.cue.y) < R * 2.2:
                self.cue.x -= R * 3
                break

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.state in ("ready", "over", "clear"):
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
        if event.type == pygame.MOUSEMOTION:
            self.pointer = event.pos
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.pointer = event.pos
            if self.state == "ready":
                self.state = "play"
            if self.state == "play" and not self.moving():
                self.charging = True
                self.power = 0.0
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.charging:
                self.charging = False
                self.shoot()

    def step(self, dt):
        if self.cue.alive:
            balls = self.balls
        else:
            balls = self.balls[1:]
        for _ in range(6):
            sub = dt / 6
            for ball in balls:
                if not ball.alive:
                    continue
                ball.x += ball.vx * sub
                ball.y += ball.vy * sub
                ball.spin += math.hypot(ball.vx, ball.vy) * sub * 0.02
                if ball.x - R < PLAY.left:
                    ball.x = PLAY.left + R
                    ball.vx = -ball.vx * 0.86
                elif ball.x + R > PLAY.right:
                    ball.x = PLAY.right - R
                    ball.vx = -ball.vx * 0.86
                if ball.y - R < PLAY.top:
                    ball.y = PLAY.top + R
                    ball.vy = -ball.vy * 0.86
                elif ball.y + R > PLAY.bottom:
                    ball.y = PLAY.bottom - R
                    ball.vy = -ball.vy * 0.86
                damp = 0.995 ** (sub * 60)
                ball.vx *= damp
                ball.vy *= damp
                if abs(ball.vx) < 4 and abs(ball.vy) < 4:
                    ball.vx = ball.vy = 0.0
            for i in range(len(balls)):
                a = balls[i]
                if not a.alive:
                    continue
                for j in range(i + 1, len(balls)):
                    b = balls[j]
                    if not b.alive:
                        continue
                    dx = b.x - a.x
                    dy = b.y - a.y
                    dist = math.hypot(dx, dy)
                    if dist == 0 or dist >= R * 2:
                        continue
                    nx, ny = dx / dist, dy / dist
                    overlap = R * 2 - dist
                    a.x -= nx * overlap / 2
                    a.y -= ny * overlap / 2
                    b.x += nx * overlap / 2
                    b.y += ny * overlap / 2
                    va = a.vx * nx + a.vy * ny
                    vb = b.vx * nx + b.vy * ny
                    if va - vb <= 0:
                        continue
                    impulse = (va - vb) * 0.92
                    a.vx -= impulse * nx
                    a.vy -= impulse * ny
                    b.vx += impulse * nx
                    b.vy += impulse * ny
            for ball in balls:
                if not ball.alive:
                    continue
                for pocket in POCKETS:
                    if math.hypot(ball.x - pocket[0], ball.y - pocket[1]) < POCKET_R * 0.78:
                        self.pot(ball, pocket)
                        break

    def update(self, dt):
        if self.state == "play":
            self.step(dt)
            if self.charging:
                self.power = min(1.0, self.power + dt * 1.1)
            if self.state == "play" and self.potted < 8 and not self.moving() and not self.charging and self.shots > 0:
                pass
        self.frame_shake = max(0.0, self.frame_shake - dt)
        for f in self.floats[:]:
            f[1] -= 30 * dt
            f[3] -= dt
            if f[3] <= 0:
                self.floats.remove(f)
        for f in self.pocket_flash[:]:
            f[2] += dt
            if f[2] > f[3]:
                self.pocket_flash.remove(f)

    def draw_ball(self, surf, ball):
        x, y = int(ball.x), int(ball.y)
        pygame.draw.circle(surf, (10, 40, 32), (x + 2, y + 3), int(R))
        pygame.draw.circle(surf, ball.color, (x, y), int(R))
        highlight = tuple(min(255, c + 70) for c in ball.color)
        pygame.draw.circle(surf, highlight, (int(x - R * 0.3), int(y - R * 0.35)), max(2, int(R * 0.33)))
        if ball.number:
            pygame.draw.circle(surf, (248, 248, 244), (x, y), int(R * 0.52))
            font = F_SMALL
            img = font.render(str(ball.number), True, (30, 32, 40))
            surf.blit(img, img.get_rect(center=(x, y)))

    def draw(self, surf):
        surf.fill(BG)
        for i in range(0, HEIGHT, 40):
            pygame.draw.line(surf, (22, 26, 42), (0, i), (WIDTH, i))

        surf.blit(F_TITLE.render("一杆清台", True, ACCENT), (80, 30))
        surf.blit(F_SMALL.render("按住蓄力 · 松手出杆方向朝鼠标", True, MUTED), (80, 66))

        stats = [("分数", str(self.score)), ("进球", f"{self.potted}/8"), ("杆数", str(self.shots)), ("最高", str(self.best))]
        x = WIDTH - 80
        for label, value in reversed(stats):
            img = F_SMALL.render(label, True, MUTED)
            x -= img.get_width()
            surf.blit(img, (x, 34))
            val = F_MID.render(value, True, TEXT)
            x -= val.get_width() + 4
            surf.blit(val, (x, 28))
            x -= 26

        pygame.draw.rect(surf, WOOD, TABLE, border_radius=18)
        pygame.draw.rect(surf, WOOD_LIGHT, TABLE, 2, border_radius=18)
        pygame.draw.rect(surf, FELT, PLAY)
        pygame.draw.rect(surf, FELT_DARK, PLAY, 3)
        for i in range(PLAY.top + 10, PLAY.bottom, 26):
            pygame.draw.line(surf, (30, 104, 80), (PLAY.left + 2, i), (PLAY.right - 2, i), 1)

        for pocket in POCKETS:
            pygame.draw.circle(surf, POCKET, pocket, POCKET_R)
            pygame.draw.circle(surf, (28, 32, 44), pocket, POCKET_R, 2)
        for f in self.pocket_flash:
            ratio = 1 - f[2] / f[3]
            pygame.draw.circle(surf, ACCENT, (int(f[0]), int(f[1])), int(POCKET_R * (1 + ratio)), 2)

        for ball in self.balls:
            if ball.alive:
                self.draw_ball(surf, ball)

        if self.state == "play" and not self.moving() and self.cue.alive:
            dx = self.pointer[0] - self.cue.x
            dy = self.pointer[1] - self.cue.y
            dist = math.hypot(dx, dy) or 1.0
            nx, ny = dx / dist, dy / dist
            for t in range(1, 18):
                ratio = t / 18
                px = self.cue.x + nx * (R + 6 + ratio * 150)
                py = self.cue.y + ny * (R + 6 + ratio * 150)
                pygame.draw.circle(surf, (120, 200, 176), (int(px), int(py)), 2)
            # 球杆
            back = 18 + self.power * 40
            start = (self.cue.x - nx * back, self.cue.y - ny * back)
            end = (self.cue.x - nx * (back + 160), self.cue.y - ny * (back + 160))
            pygame.draw.line(surf, (206, 174, 128), start, end, 6)
            pygame.draw.line(surf, (150, 120, 84), end, (end[0], end[1]), 6)
            pygame.draw.circle(surf, (240, 240, 236), (int(start[0]), int(start[1])), 3)
            # 力度条
            bar = pygame.Rect(PLAY.left + 16, PLAY.bottom - 34, 180, 12)
            pygame.draw.rect(surf, (16, 48, 40), bar, border_radius=6)
            fill = bar.copy()
            fill.width = int(bar.width * self.power)
            pygame.draw.rect(surf, ACCENT, fill, border_radius=6)
            label = F_SMALL.render("力度", True, (170, 214, 196))
            surf.blit(label, (bar.right + 10, bar.y - 4))

        for f in self.floats:
            img = F_MID.render(f[2], True, f[4])
            img.set_alpha(int(255 * min(1.0, f[3] / 0.4)))
            surf.blit(img, img.get_rect(center=(f[0], f[1])))

        if self.state == "ready":
            self.overlay(surf, "一杆清台", "把 8 颗彩球全部打进洞", "按回车开始")
        elif self.state == "clear":
            self.overlay(surf, "清台！", f"{self.shots} 杆 · {self.score} 分", "按回车再来一局")

    def overlay(self, surf, title, subtitle, note):
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((8, 10, 20, 92))
        surf.blit(veil, (0, 0))
        card = pygame.Rect(WIDTH // 2 - 220, 214, 440, 164)
        pygame.draw.rect(surf, (22, 26, 44), card, border_radius=16)
        pygame.draw.rect(surf, (72, 86, 126), card, 1, border_radius=16)
        for text, font, color, y in (
            (title, F_BIG, TEXT, 248),
            (subtitle, F_MID, ACCENT, 306),
            (note, F_SMALL, MUTED, 344),
        ):
            img = font.render(text, True, color)
            surf.blit(img, img.get_rect(center=(card.centerx, y)))


game = Pool()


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
