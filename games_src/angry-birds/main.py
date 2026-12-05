# -*- coding: utf-8 -*-
"""
愤怒的小鸟 · 网页版（张紫蝶 299820260024 原版重写）
=====================================================

原版用 pymunk 做刚体物理，浏览器（pygbag/wasm）里装不了这个 C 扩展，
所以这里保留全部玩法与视觉，只把物理换成一份自写的小型刚体模拟：

* 弹弓：按住小鸟往反方向拉，松手按拉伸量给初速度，拉的时候画抛物线预瞄点
* 结构：木板 + 猪，重力 900 px/s²，木箱会互相堆叠、被撞塌后砸下来
* 判定：小鸟飞行速度超过阈值撞猪/撞木板 → 该目标直接破坏（和原版阈值一致）
* 计分：木板 500、猪 5000；4 只鸟用完还有猪 → GAME OVER；猪全清 → YOU WIN

操作：鼠标拖拽小鸟发射；结束后按 R 或点鼠标重开。
"""

import asyncio
import math

import pygame

# ---------------------------------------------------------------- 基础设置
WIDTH, HEIGHT = 1000, 600
FPS = 60
GROUND_Y = HEIGHT - 60

# 网页版：只起视频驱动和字体，音频单独 try（浏览器里拿不到设备是正常的）
pygame.display.init()
pygame.font.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("愤怒的小鸟 · 网页版")
clock = pygame.time.Clock()
try:
    pygame.mixer.init(22050, -16, 1, 512)
except Exception:
    pass

SKY_TOP = (100, 180, 255)
SKY_BOTTOM = (200, 230, 255)
GREEN_GRASS = (34, 139, 34)
GRASS_DARK = (20, 100, 20)
BROWN = (139, 69, 19)
BIRD_BLUE = (0, 150, 255)
PIG_GREEN = (50, 205, 50)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
YELLOW = (255, 215, 0)

SLINGSHOT_POS = (250, GROUND_Y - 80)
MAX_PULL_DISTANCE = 110
PULL_POWER = 10.0        # 拉伸 1 像素给 10 px/s 初速度（原版数值过大，这里调成可玩）
GRAVITY = 900.0
BIRD_RADIUS = 18

# 中文字体：平台的构建脚本会把包内中文字体挂到 SysFont / Font 上
font = pygame.font.SysFont("simhei,microsoftyahei,arial", 34, bold=True)
font_small = pygame.font.SysFont("simhei,microsoftyahei,arial", 22)
font_big = pygame.font.SysFont("simhei,microsoftyahei,arial", 56, bold=True)


def try_sound(freq, ms, vol=0.4):
    """合成一个短音；浏览器里没有音频设备时安静地返回 None。"""
    try:
        import struct

        sr = 22050
        n = max(1, int(sr * ms / 1000))
        amp = int(32767 * vol)
        buf = bytearray()
        for i in range(n):
            v = int(amp * math.sin(2 * math.pi * freq * i / sr))
            env = min(1.0, (n - i) / (n * 0.3))
            v = int(v * env)
            buf += struct.pack("<hh", v, v)
        return pygame.mixer.Sound(buffer=bytes(buf))
    except Exception:
        return None


snd_launch = try_sound(150, 200, 0.35)
snd_pop = try_sound(800, 120, 0.45)


def play(snd):
    if snd is not None:
        try:
            snd.play()
        except Exception:
            pass


# ---------------------------------------------------------------- 刚体
class Box:
    """轴对齐木板：够用、稳定，能表现「堆起来—被撞塌」。"""

    def __init__(self, cx, cy, w, h):
        self.x, self.y = float(cx), float(cy)
        self.w, self.h = float(w), float(h)
        self.vx = self.vy = 0.0
        self.dead = False
        self.hit_flash = 0.0

    @property
    def left(self):
        return self.x - self.w / 2

    @property
    def right(self):
        return self.x + self.w / 2

    @property
    def top(self):
        return self.y - self.h / 2

    @property
    def bottom(self):
        return self.y + self.h / 2

    def update(self, dt):
        if self.dead:
            return
        self.vy += GRAVITY * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= 0.995
        self.hit_flash = max(0.0, self.hit_flash - dt * 4)

    def draw(self, surf):
        if self.dead:
            return
        r = pygame.Rect(int(self.left), int(self.top), int(self.w), int(self.h))
        color = (215, 120, 70) if self.hit_flash > 0 else BROWN
        pygame.draw.rect(surf, color, r)
        pygame.draw.rect(surf, BLACK, r, 2)
        for yy in range(r.top + 10, r.bottom, 10):
            pygame.draw.line(surf, (110, 55, 20), (r.left + 2, yy), (r.right - 2, yy), 1)


class Pig:
    def __init__(self, cx, cy, radius=18):
        self.x, self.y = float(cx), float(cy)
        self.r = radius
        self.vx = self.vy = 0.0
        self.dead = False

    def update(self, dt):
        if self.dead:
            return
        self.vy += GRAVITY * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= 0.98

    def draw(self, surf):
        if self.dead:
            return
        x, y = int(self.x), int(self.y)
        pygame.draw.circle(surf, PIG_GREEN, (x, y), self.r)
        pygame.draw.circle(surf, (0, 150, 0), (x, y), self.r, 2)
        for dx in (-6, 6):
            pygame.draw.circle(surf, WHITE, (x + dx, y - 5), 5)
            pygame.draw.circle(surf, BLACK, (x + dx, y - 5), 2)
        pygame.draw.circle(surf, (0, 200, 0), (x, y + 6), 6)
        pygame.draw.circle(surf, BLACK, (x - 2, y + 6), 1)
        pygame.draw.circle(surf, BLACK, (x + 2, y + 6), 1)
        pygame.draw.circle(surf, (0, 170, 0), (x - self.r + 3, y - self.r + 4), 5)
        pygame.draw.circle(surf, (0, 170, 0), (x + self.r - 3, y - self.r + 4), 5)


class Bird:
    def __init__(self, x, y):
        self.x, self.y = float(x), float(y)
        self.vx = self.vy = 0.0
        self.launched = False
        self.grounded = False
        self.trail = []
        self.angle = 0.0

    @property
    def speed(self):
        return math.hypot(self.vx, self.vy)

    def update(self, dt):
        if not self.launched:
            return
        self.vy += GRAVITY * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.angle = math.atan2(self.vy, self.vx)
        if self.y + BIRD_RADIUS >= GROUND_Y:
            self.y = GROUND_Y - BIRD_RADIUS
            self.grounded = True
        self.trail.append((self.x, self.y))
        if len(self.trail) > 36:
            self.trail.pop(0)

    def draw(self, surf):
        x, y = int(self.x), int(self.y)
        a = self.angle
        if self.launched and len(self.trail) > 2:
            pygame.draw.lines(surf, (255, 255, 255), False, self.trail, 2)
        p1 = (x + math.cos(a) * BIRD_RADIUS, y + math.sin(a) * BIRD_RADIUS)
        p2 = (x + math.cos(a + 2.5) * BIRD_RADIUS, y + math.sin(a + 2.5) * BIRD_RADIUS)
        p3 = (x + math.cos(a - 2.5) * BIRD_RADIUS, y + math.sin(a - 2.5) * BIRD_RADIUS)
        pygame.draw.polygon(surf, BIRD_BLUE, [p1, p2, p3])
        pygame.draw.polygon(surf, BLACK, [p1, p2, p3], 2)
        beak = [(x + math.cos(a) * BIRD_RADIUS * 1.2, y + math.sin(a) * BIRD_RADIUS * 1.2),
                (x + math.cos(a + 0.3) * BIRD_RADIUS * 1.6, y + math.sin(a + 0.3) * BIRD_RADIUS * 1.6),
                (x + math.cos(a - 0.3) * BIRD_RADIUS * 1.6, y + math.sin(a - 0.3) * BIRD_RADIUS * 1.6)]
        pygame.draw.polygon(surf, YELLOW, beak)
        pygame.draw.polygon(surf, BLACK, beak, 1)
        ex = x + math.cos(a) * 6 - math.sin(a) * 5
        ey = y + math.sin(a) * 6 + math.cos(a) * 5
        pygame.draw.circle(surf, WHITE, (int(ex), int(ey)), 4)
        pygame.draw.circle(surf, BLACK, (int(ex), int(ey)), 2)


# ---------------------------------------------------------------- 背景（预渲染一次）
def build_background():
    bg = pygame.Surface((WIDTH, HEIGHT))
    for y in range(GROUND_Y):
        k = y / GROUND_Y
        color = (int(SKY_TOP[0] + (SKY_BOTTOM[0] - SKY_TOP[0]) * k),
                 int(SKY_TOP[1] + (SKY_BOTTOM[1] - SKY_TOP[1]) * k),
                 int(SKY_TOP[2] + (SKY_BOTTOM[2] - SKY_TOP[2]) * k))
        pygame.draw.line(bg, color, (0, y), (WIDTH, y))
    pygame.draw.polygon(bg, (120, 160, 180),
                        [(0, GROUND_Y), (0, 400), (150, 250), (300, 450), (450, 300),
                         (700, 480), (900, 280), (WIDTH, 400), (WIDTH, GROUND_Y)])
    pygame.draw.polygon(bg, (90, 130, 150),
                        [(0, GROUND_Y), (100, 480), (350, 380), (600, 520), (850, 400),
                         (WIDTH, 500), (WIDTH, GROUND_Y)])
    for cx, cy, scale in [(100, 100, 1.5), (600, 150, 2), (850, 80, 1.2)]:
        pygame.draw.ellipse(bg, (250, 250, 250), (cx, cy, 80 * scale, 30 * scale))
        pygame.draw.ellipse(bg, (250, 250, 250), (cx + 20 * scale, cy - 15 * scale,
                                                   50 * scale, 40 * scale))
    pygame.draw.rect(bg, GREEN_GRASS, (0, GROUND_Y, WIDTH, HEIGHT - GROUND_Y))
    pygame.draw.line(bg, GRASS_DARK, (0, GROUND_Y), (WIDTH, GROUND_Y), 4)
    return bg


BACKGROUND = build_background()


def draw_hand(surf, pos, grabbing):
    x, y = pos
    if grabbing:
        pygame.draw.ellipse(surf, WHITE, (x - 15, y - 10, 30, 25))
        pygame.draw.ellipse(surf, BLACK, (x - 15, y - 10, 30, 25), 2)
        pygame.draw.circle(surf, WHITE, (x + 15, y), 8)
        pygame.draw.circle(surf, BLACK, (x + 15, y), 8, 2)
    else:
        pygame.draw.ellipse(surf, WHITE, (x - 15, y - 5, 25, 22))
        pygame.draw.ellipse(surf, BLACK, (x - 15, y - 5, 25, 22), 2)
        pygame.draw.ellipse(surf, WHITE, (x + 5, y + 5, 15, 10))
        pygame.draw.ellipse(surf, BLACK, (x + 5, y + 5, 15, 10), 2)
        for dx, dy, w, h in ((-5, -20, 8, 20), (4, -18, 8, 18), (13, -12, 8, 15)):
            pygame.draw.ellipse(surf, WHITE, (x + dx, y + dy, w, h))
            pygame.draw.ellipse(surf, BLACK, (x + dx, y + dy, w, h), 2)


# ---------------------------------------------------------------- 游戏
class Game:
    def __init__(self):
        pygame.mouse.set_visible(False)
        self.setup()

    # ---------------- 建关
    def setup(self):
        self.score = 0
        self.game_over = False
        self.is_win = False
        self.dragging = False
        self.pigs = []
        self.blocks = []
        self.bird = None
        self.queue = []

        bx = 750
        g = GROUND_Y
        # 下层：两根立柱撑起一块横板，两只猪蹲在地面上（原版几何会让猪卡进柱子，
        # 这里按经典造型重排，保证结构能真正站住）
        self.blocks.append(Box(bx - 60, g - 55, 22, 110))
        self.blocks.append(Box(bx + 60, g - 55, 22, 110))
        self.blocks.append(Box(bx, g - 121, 160, 22))
        self.pigs.append(Pig(bx - 26, g - 18, 18))
        self.pigs.append(Pig(bx + 26, g - 18, 18))
        # 上层：两根短柱 + 顶板 + 顶上一只猪
        self.blocks.append(Box(bx - 40, g - 178, 20, 70))
        self.blocks.append(Box(bx + 40, g - 178, 20, 70))
        self.blocks.append(Box(bx, g - 223, 120, 20))
        self.pigs.append(Pig(bx, g - 253, 20))

        # 先让结构自然坐稳，再把残余速度清零
        for _ in range(60):
            self.physics(1.0 / 60, allow_damage=False)
        for b in self.blocks:
            b.vx = b.vy = 0.0
        for pg in self.pigs:
            pg.vx = pg.vy = 0.0

        for i in range(4):
            self.queue.append(Bird(SLINGSHOT_POS[0] - 60 - i * 50, SLINGSHOT_POS[1]))
        self.next_bird()

    def next_bird(self):
        self.bird = None
        while self.queue:
            b = self.queue.pop(0)
            b.x, b.y = SLINGSHOT_POS
            b.vx = b.vy = 0
            b.launched = False
            b.grounded = False
            b.trail = []
            self.bird = b
            return
        if self.pigs and not self.is_win:
            self.game_over = True

    # ---------------- 物理
    def physics(self, dt, allow_damage=True):
        for b in self.blocks:
            b.update(dt)
        for p in self.pigs:
            p.update(dt)
        if self.bird:
            self.bird.update(dt)

        moving = [b for b in self.blocks if not b.dead]
        for _ in range(4):
            for b in moving:
                if b.bottom > GROUND_Y:
                    b.y = GROUND_Y - b.h / 2
                    if b.vy > 0:
                        b.vy = 0
                    b.vx *= 0.8
            for i in range(len(moving)):
                a = moving[i]
                for j in range(i + 1, len(moving)):
                    self.resolve_boxes(a, moving[j])
        for b in moving:
            for p in self.pigs:
                if not p.dead:
                    self.resolve_circle_box(p, b)
        for p in self.pigs:
            if p.y + p.r > GROUND_Y:
                p.y = GROUND_Y - p.r
                if p.vy > 0:
                    p.vy = 0
                p.vx *= 0.8
        if allow_damage:
            for p in self.pigs:
                if p.dead:
                    continue
                for b in moving:
                    if abs(b.vy) > 450 and self.circle_hits_box(p, b):
                        p.dead = True
            if self.bird and self.bird.launched and not self.bird.grounded:
                self.bird_hits()
        # 清理与计分
        for b in list(self.blocks):
            if b.dead or b.top > HEIGHT + 200:
                self.blocks.remove(b)
                if b.dead:
                    self.score += 500
        for p in list(self.pigs):
            if p.dead or p.y > HEIGHT + 100:
                self.pigs.remove(p)
                if p.dead:
                    self.score += 5000
        if not self.pigs and not self.game_over:
            self.game_over = True
            self.is_win = True

    def resolve_boxes(self, a, c):
        if a.dead or c.dead:
            return
        if a.right <= c.left or c.right <= a.left or a.bottom <= c.top or c.bottom <= a.top:
            return
        ox = min(a.right - c.left, c.right - a.left)
        oy = min(a.bottom - c.top, c.bottom - a.top)
        if oy <= ox:
            if a.y < c.y:
                a.y -= oy / 2
                c.y += oy / 2
                if a.vy > 0:
                    a.vy = 0
                if c.vy < 0:
                    c.vy = 0
            else:
                a.y += oy / 2
                c.y -= oy / 2
                if a.vy < 0:
                    a.vy = 0
                if c.vy > 0:
                    c.vy = 0
            a.vx *= 0.9
            c.vx *= 0.9
        else:
            if a.x < c.x:
                a.x -= ox / 2
                c.x += ox / 2
            else:
                a.x += ox / 2
                c.x -= ox / 2

    def circle_hits_box(self, p, b):
        nx = max(b.left, min(p.x, b.right))
        ny = max(b.top, min(p.y, b.bottom))
        return (p.x - nx) ** 2 + (p.y - ny) ** 2 <= p.r ** 2

    def resolve_circle_box(self, p, b):
        if b.dead:
            return
        nx = max(b.left, min(p.x, b.right))
        ny = max(b.top, min(p.y, b.bottom))
        dx, dy = p.x - nx, p.y - ny
        dist = math.hypot(dx, dy)
        if dist >= p.r:
            return
        if dist == 0:
            dx, dy = 0, -1
            dist = 1
        push = p.r - dist
        ux, uy = dx / dist, dy / dist
        p.x += ux * push
        p.y += uy * push
        if uy < -0.7 and p.vy > 0:
            p.vy = 0
            p.vx *= 0.85

    def bird_hits(self):
        bd = self.bird
        if bd.speed < 150:
            return
        for p in self.pigs:
            if p.dead:
                continue
            if math.hypot(bd.x - p.x, bd.y - p.y) <= p.r + BIRD_RADIUS:
                if bd.speed > 220:
                    p.dead = True
                    play(snd_pop)
        if bd.speed > 300:
            for b in self.blocks:
                if b.dead:
                    continue
                if (b.left - BIRD_RADIUS <= bd.x <= b.right + BIRD_RADIUS and
                        b.top - BIRD_RADIUS <= bd.y <= b.bottom + BIRD_RADIUS):
                    b.dead = True
                    play(snd_pop)
                    bd.vx *= 0.75
                    bd.vy *= 0.75

    # ---------------- 输入
    def handle(self):
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return False
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_r:
                    self.setup()
                if e.key == pygame.K_ESCAPE:
                    return False
            if self.game_over:
                if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                    self.setup()
                continue
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.bird \
                    and not self.bird.launched:
                if math.hypot(e.pos[0] - self.bird.x, e.pos[1] - self.bird.y) < 80:
                    self.dragging = True
            elif e.type == pygame.MOUSEMOTION and self.dragging and self.bird:
                dx = e.pos[0] - SLINGSHOT_POS[0]
                dy = e.pos[1] - SLINGSHOT_POS[1]
                d = math.hypot(dx, dy)
                if d > MAX_PULL_DISTANCE:
                    dx, dy = dx / d * MAX_PULL_DISTANCE, dy / d * MAX_PULL_DISTANCE
                self.bird.x = SLINGSHOT_POS[0] + dx
                self.bird.y = SLINGSHOT_POS[1] + dy
            elif e.type == pygame.MOUSEBUTTONUP and e.button == 1 and self.dragging:
                self.dragging = False
                if self.bird:
                    dx = SLINGSHOT_POS[0] - self.bird.x
                    dy = SLINGSHOT_POS[1] - self.bird.y
                    if math.hypot(dx, dy) < 15:
                        self.bird.x, self.bird.y = SLINGSHOT_POS
                    else:
                        self.bird.vx = dx * PULL_POWER
                        self.bird.vy = dy * PULL_POWER
                        self.bird.launched = True
                        play(snd_launch)
        return True

    def update(self):
        was_launched = self.bird.launched if self.bird else False
        self.physics(1.0 / FPS)
        for i, b in enumerate(self.queue):
            tx = SLINGSHOT_POS[0] - 60 - i * 50
            b.x += (tx - b.x) * 0.15
            b.y += (SLINGSHOT_POS[1] - b.y) * 0.15
        if self.bird and was_launched:
            bd = self.bird
            if bd.grounded or bd.x > WIDTH + 120 or bd.y > HEIGHT + 120:
                if not self.pigs:
                    self.bird = None
                else:
                    self.next_bird()

    # ---------------- 绘制
    def draw(self):
        screen.blit(BACKGROUND, (0, 0))
        pygame.draw.line(screen, (80, 40, 20), (SLINGSHOT_POS[0], GROUND_Y),
                         (SLINGSHOT_POS[0], SLINGSHOT_POS[1]), 10)
        pygame.draw.line(screen, (80, 40, 20), (SLINGSHOT_POS[0] - 15, SLINGSHOT_POS[1]),
                         (SLINGSHOT_POS[0] + 15, SLINGSHOT_POS[1]), 10)

        for b in self.queue:
            b.draw(screen)
        for b in self.blocks:
            b.draw(screen)
        for p in self.pigs:
            p.draw(screen)
        if self.bird:
            if self.dragging:
                bx, by = self.bird.x, self.bird.y
                pygame.draw.line(screen, (80, 40, 20), (SLINGSHOT_POS[0] - 10, SLINGSHOT_POS[1]),
                                 (bx, by), 8)
                pygame.draw.line(screen, (80, 40, 20), (SLINGSHOT_POS[0] + 10, SLINGSHOT_POS[1]),
                                 (bx, by), 8)
                vx = (SLINGSHOT_POS[0] - bx) * PULL_POWER
                vy = (SLINGSHOT_POS[1] - by) * PULL_POWER
                sx, sy = bx, by
                for i in range(1, 45):
                    sx += vx / FPS
                    sy += vy / FPS
                    vy += GRAVITY / FPS
                    if i % 3 == 0 and sy < GROUND_Y:
                        pygame.draw.circle(screen, (255, 255, 255), (int(sx), int(sy)), 3)
            self.bird.draw(screen)

        score_text = font.render("得分: %d" % self.score, True, BLACK)
        screen.blit(score_text, (WIDTH - score_text.get_width() - 30, 20))

        x = 50
        if self.bird:
            pygame.draw.circle(screen, BIRD_BLUE, (x, 50), 10)
            pygame.draw.circle(screen, BLACK, (x, 50), 10, 2)
            x += 30
        for i in range(len(self.queue)):
            pygame.draw.circle(screen, (50, 100, 150), (x + i * 30, 50), 10)
        hint = font_small.render("按住小鸟往后拉，松手发射 · R 重开", True, (40, 60, 90))
        screen.blit(hint, (30, HEIGHT - 32))

        if self.game_over:
            msg = "YOU WIN! 恭喜通关" if self.is_win else "GAME OVER! 小鸟用尽"
            t = font_big.render(msg, True, (200, 0, 0))
            rect = t.get_rect(center=(WIDTH // 2, HEIGHT // 2))
            s = pygame.Surface((rect.width + 60, rect.height + 40), pygame.SRCALPHA)
            s.fill((255, 255, 255, 220))
            screen.blit(s, (rect.x - 30, rect.y - 20))
            screen.blit(t, rect)
            again = font_small.render("点击画面重新开始", True, (80, 80, 80))
            screen.blit(again, again.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 60)))

        draw_hand(screen, pygame.mouse.get_pos(), self.dragging)
        pygame.display.flip()

    async def run(self):
        running = True
        while running:
            running = self.handle()
            self.update()
            self.draw()
            clock.tick(FPS)
            await asyncio.sleep(0)   # 把控制权还给浏览器


game = Game()

# 网页版：asyncio.run 必须在模块级，pygbag 才能接管
asyncio.run(game.run())
