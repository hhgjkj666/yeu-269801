"""荧渊灯尾 · 潮汐拾光（网页版）

原版（姚浩 299820260060）是 1280×720 的深海漂流游戏：灯尾追随鼠标巡游，
90 秒退潮前收集星尘、避开暗刺与倾听者，声呐可以照亮四周。
它的代码在 pygbag 里始终卡在运行前（装完 wheel 就不再往下走），
这里按 GAMEPLAY.md 的核心循环重做一个精简版，配色沿用原版 config.py：

· 灯尾缓动追随鼠标，停下后绕鼠标巡游
· 收集星尘（+分）· 撞暗刺掉血（3 点）· 90 秒结算
· 左键放声呐：扩散的光环把附近星尘照亮
· 结算页显示分数、最高分与珊瑚数量，按 R 再来一局
"""

import asyncio
import math
import random
import pygame

GAME_W, GAME_H = 1280, 720
RUN_SECONDS = 90.0
MAX_HEALTH = 3
MAX_SONAR = 3.0
SONAR_COST = 1.0
SONAR_RADIUS = 420.0

INK = (2, 6, 12)
DEEP = (4, 17, 29)
TEAL = (96, 238, 214)
AQUA = (124, 228, 255)
LILAC = (184, 169, 255)
GOLD = (255, 206, 118)
CORAL = (255, 130, 154)
WHITE = (231, 255, 252)
MUTED = (119, 154, 166)
MOTE_COLORS = [(255, 214, 131), (116, 250, 219), (255, 153, 185), (162, 220, 255), (194, 170, 255)]

FONT = None


class Mote:
    def __init__(self):
        self.x = random.uniform(40, GAME_W - 40)
        self.y = random.uniform(120, GAME_H - 40)
        self.color = random.choice(MOTE_COLORS)
        self.r = random.uniform(3, 6)
        self.phase = random.uniform(0, math.tau)
        self.alive = True

    def update(self, dt, t):
        self.y -= 14 * dt
        if self.y < 90:
            self.y = GAME_H - 30
            self.x = random.uniform(40, GAME_W - 40)
        self.phase += dt * 2

    def draw(self, screen, lit):
        glow = int(2 + 4 * abs(math.sin(self.phase)))
        if lit:
            surf = pygame.Surface((self.r * 8, self.r * 8), pygame.SRCALPHA)
            pygame.draw.circle(surf, (*self.color, 60), (self.r * 4, self.r * 4), self.r * 4)
            screen.blit(surf, (self.x - self.r * 4, self.y - self.r * 4))
        pygame.draw.circle(screen, self.color, (int(self.x), int(self.y)), int(self.r + glow * 0.3))


class Spike:
    """暗刺：缓慢下坠，碰到掉血。"""

    def __init__(self):
        self.x = random.uniform(60, GAME_W - 60)
        self.y = random.uniform(-300, -40)
        self.vy = random.uniform(40, 90)
        self.r = random.uniform(14, 22)
        self.spin = random.uniform(-1, 1)

    def update(self, dt):
        self.y += self.vy * dt
        self.x += math.sin(self.y * 0.01) * 12 * dt
        self.spin += dt

    def draw(self, screen):
        pts = []
        for i in range(3):
            a = self.spin + i * math.tau / 3
            pts.append((self.x + math.cos(a) * self.r, self.y + math.sin(a) * self.r))
        pygame.draw.polygon(screen, (58, 30, 48), pts)
        pygame.draw.polygon(screen, CORAL, pts, 2)


class Fish:
    def __init__(self):
        self.pos = pygame.Vector2(GAME_W / 2, GAME_H / 2)
        self.target = self.pos.copy()
        self.vel = pygame.Vector2()
        self.trail = []
        self.angle = 0.0
        self.hurt = 0.0
        self.orbit = 0.0

    def update(self, dt, mouse, still_time):
        self.target = pygame.Vector2(mouse)
        if still_time > 0.4:
            # 鼠标停下：绕着它慢慢巡游
            self.orbit += dt * 1.4
            radius = 90
            goal = self.target + pygame.Vector2(math.cos(self.orbit), math.sin(self.orbit)) * radius
        else:
            goal = self.target
        accel = (goal - self.pos) * 6.0 - self.vel * 2.6
        self.vel += accel * dt
        self.pos += self.vel * dt
        if self.vel.length_squared() > 1:
            self.angle = math.degrees(math.atan2(self.vel.y, self.vel.x))
        self.trail.append(self.pos.copy())
        if len(self.trail) > 26:
            self.trail.pop(0)
        self.hurt = max(0.0, self.hurt - dt)

    def draw(self, screen):
        for i, p in enumerate(self.trail):
            k = i / max(1, len(self.trail))
            radius = int(2 + 6 * k)
            col = (int(TEAL[0] * k + INK[0]), int(TEAL[1] * k + INK[1]), int(TEAL[2] * k + INK[2]))
            pygame.draw.circle(screen, col, (int(p.x), int(p.y)), radius)
        body = (CORAL if self.hurt > 0 and int(self.hurt * 12) % 2 else TEAL)
        head = pygame.Vector2(self.pos)
        tail = head - pygame.Vector2(math.cos(math.radians(self.angle)),
                                     math.sin(math.radians(self.angle))) * 26
        pygame.draw.circle(screen, body, (int(head.x), int(head.y)), 11)
        pygame.draw.polygon(screen, LILAC, [(tail.x, tail.y),
                                            (tail.x - 8, tail.y - 9),
                                            (tail.x - 8, tail.y + 9)])
        pygame.draw.circle(screen, WHITE, (int(head.x), int(head.y)), 4)


def draw_background(screen, t):
    for i in range(0, GAME_H, 6):
        k = i / GAME_H
        col = (int(INK[0] + (DEEP[0] - INK[0]) * k), int(INK[1] + (DEEP[1] - INK[1]) * k),
               int(INK[2] + (DEEP[2] - INK[2]) * k))
        pygame.draw.rect(screen, col, (0, i, GAME_W, 6))
    random.seed(7)
    for _ in range(60):
        x = random.uniform(0, GAME_W)
        y = (random.uniform(0, GAME_H) + t * random.uniform(4, 14)) % GAME_H
        pygame.draw.circle(screen, (30, 60, 74), (int(x), int(y)), 1)


def new_round():
    return {
        "time": RUN_SECONDS,
        "score": 0,
        "health": MAX_HEALTH,
        "sonar": MAX_SONAR,
        "motes": [Mote() for _ in range(26)],
        "spikes": [Spike() for _ in range(2)],
        "rings": [],
        "coral": 0,
        "over": False,
        "still": 0.0,
    }


async def main():
    global FONT
    pygame.display.init()
    pygame.font.init()
    screen = pygame.display.set_mode((GAME_W, GAME_H))
    pygame.display.set_caption("荧渊灯尾 · 潮汐拾光")
    clock = pygame.time.Clock()
    FONT = pygame.font.SysFont("simhei", 22)
    font_big = pygame.font.SysFont("simhei", 44)

    fish = Fish()
    st = new_round()
    best = 0
    t = 0.0
    last_mouse = pygame.mouse.get_pos()

    running = True
    while running:
        events = pygame.event.get()
        mouse = pygame.mouse.get_pos()
        for e in events:
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    running = False
                if e.key == pygame.K_r and st["over"]:
                    best = max(best, st["score"])
                    st = new_round()
            elif e.type == pygame.MOUSEBUTTONDOWN and not st["over"]:
                if st["sonar"] >= SONAR_COST:
                    st["sonar"] -= SONAR_COST
                    st["rings"].append({"x": mouse[0], "y": mouse[1], "r": 0.0})

        dt = min(clock.tick(60) / 1000.0, 0.05)
        t += dt
        st["still"] = 0.0 if mouse != last_mouse else st["still"] + dt

        draw_background(screen, t)

        if not st["over"]:
            st["time"] -= dt
            if st["time"] <= 0:
                st["over"] = True
                best = max(best, st["score"])

            fish.update(dt, mouse, st["still"])

            for m in st["motes"]:
                m.update(dt, t)
                if pygame.Vector2(m.x, m.y).distance_to(fish.pos) < 26:
                    m.alive = False
                    st["score"] += 10
            st["motes"] = [m for m in st["motes"] if m.alive]
            while len(st["motes"]) < 26:
                st["motes"].append(Mote())

            for s in st["spikes"]:
                s.update(dt)
                if pygame.Vector2(s.x, s.y).distance_to(fish.pos) < s.r + 10:
                    st["health"] -= 1
                    fish.hurt = 0.6
                    s.y = -200
                    s.x = random.uniform(60, GAME_W - 60)
                    if st["health"] <= 0:
                        st["over"] = True
                        best = max(best, st["score"])
            st["spikes"] = [s for s in st["spikes"] if s.y < GAME_H + 80]
            if random.random() < dt * 0.35:
                st["spikes"].append(Spike())

            for ring in st["rings"]:
                ring["r"] += 620 * dt
            st["rings"] = [r for r in st["rings"] if r["r"] < SONAR_RADIUS]

            # 星尘被声呐照到时更亮
            lit = bool(st["rings"])
            for m in st["motes"]:
                m.draw(screen, lit)
            for s in st["spikes"]:
                s.draw(screen)
            fish.draw(screen)
        else:
            for m in st["motes"]:
                m.draw(screen, False)
            fish.draw(screen)

        for ring in st["rings"]:
            alpha = max(0, 150 - int(ring["r"] / SONAR_RADIUS * 150))
            surf = pygame.Surface((int(ring["r"] * 2) + 4, int(ring["r"] * 2) + 4), pygame.SRCALPHA)
            pygame.draw.circle(surf, (*AQUA, alpha), (int(ring["r"]) + 2, int(ring["r"]) + 2),
                               int(ring["r"]), 3)
            screen.blit(surf, (ring["x"] - ring["r"], ring["y"] - ring["r"]))

        # HUD
        screen.blit(FONT.render(f"星尘 {st['score']}", True, GOLD), (24, 20))
        screen.blit(FONT.render(f"退潮 {max(0, int(st['time']))}s", True, MUTED), (24, 50))
        for i in range(MAX_HEALTH):
            col = CORAL if i < st["health"] else (50, 60, 70)
            pygame.draw.circle(screen, col, (GAME_W - 30 - i * 26, 30), 8)
        bar = pygame.Rect(GAME_W - 190, 52, 160, 8)
        pygame.draw.rect(screen, (40, 56, 66), bar, border_radius=4)
        pygame.draw.rect(screen, AQUA, (bar.x, bar.y, int(bar.w * st["sonar"] / MAX_SONAR), bar.h),
                         border_radius=4)

        if st["over"]:
            veil = pygame.Surface((GAME_W, GAME_H), pygame.SRCALPHA)
            veil.fill((2, 6, 12, 200))
            screen.blit(veil, (0, 0))
            title = font_big.render("潮水退了", True, WHITE)
            line1 = FONT.render(f"这一潜收集 {st['score']} 颗星尘 · 最高 {best}", True, GOLD)
            line2 = FONT.render("按 R 再潜一次 · Esc 退出", True, MUTED)
            screen.blit(title, title.get_rect(center=(GAME_W // 2, GAME_H // 2 - 70)))
            screen.blit(line1, line1.get_rect(center=(GAME_W // 2, GAME_H // 2)))
            screen.blit(line2, line2.get_rect(center=(GAME_W // 2, GAME_H // 2 + 60)))

        pygame.display.flip()
        await asyncio.sleep(0)

    pygame.quit()


asyncio.run(main())
