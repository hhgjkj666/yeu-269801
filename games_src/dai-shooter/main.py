"""星际航线（网页版重写）

原版（戴玮真 299820260051）是 tkinter Canvas 画的纯矢量太空射击，825 行。
浏览器里没有 tkinter，这里用 pygame 按同样的数值重写：同样的画布尺寸、
同样的鼠标缓动、同样的射速与火力等级、同样的三种敌机与三阶段 BOSS、同样的三种道具。

玩法：
· 鼠标控制飞船（缓动跟随），自动开火
· 击杀 30 架后出 BOSS，BOSS 每死一次等级 +1、下一次出得更晚
· F 火力 +1，+ 回血，S 加速；被打中掉血并掉一级火力
· 血量归零结束，按 R 重开

坐标与数值都沿用原版（CW=900, CH=700, fire_rate=8, hp=3 ...）。
"""

import asyncio
import math
import random
import pygame

CW, CH = 900, 700

C = {
    "bg1": (10, 14, 39), "bg2": (26, 35, 126),
    "star_slow": (255, 255, 255), "star_mid": (179, 229, 252), "star_fast": (255, 249, 196),
    "ship_body": (41, 182, 246), "ship_edge": (1, 87, 155), "ship_core": (255, 235, 59),
    "ship_wing": (2, 119, 189),
    "bullet_p": (255, 193, 7), "bullet_p2": (255, 87, 34), "bullet_e": (244, 67, 54),
    "enemy1": (233, 30, 99), "enemy2": (156, 39, 176), "enemy3": (255, 87, 34),
    "boss": (106, 27, 154), "boss_core": (255, 23, 68),
    "power_fire": (255, 110, 64), "power_health": (105, 240, 174), "power_speed": (64, 196, 255),
    "explode": (255, 145, 0),
}
FONT = None


class Bullet:
    def __init__(self, x, y, angle=0.0, vy=-9.0, color=None, r=4, enemy=False):
        self.x, self.y, self.r = x, y, r
        self.vx = math.sin(angle) * abs(vy)
        self.vy = -abs(vy) * math.cos(angle)
        self.alive = True
        self.color = color or (C["bullet_e"] if enemy else C["bullet_p"])

    def update(self, dt):
        self.x += self.vx * dt * 60
        self.y += self.vy * dt * 60
        if self.y < -20 or self.y > CH + 20 or self.x < -20 or self.x > CW + 20:
            self.alive = False

    def draw(self, screen):
        pygame.draw.circle(screen, self.color, (int(self.x), int(self.y)), self.r)
        pygame.draw.circle(screen, (255, 255, 255), (int(self.x), int(self.y)), max(1, self.r - 2))


class Ship:
    def __init__(self):
        self.x = CW // 2
        self.y = CH - 120
        self.tx, self.ty = self.x, self.y
        self.r = 16
        self.hp = self.max_hp = 3
        self.inv = 0
        self.cd = 0
        self.fire_rate = 8
        self.power = 1
        self.speed_mult = 1.0
        self.power_timer = 0
        self.speed_timer = 0
        self.t = 0.0

    def set_target(self, mx, my):
        self.tx = max(self.r, min(CW - self.r, mx))
        self.ty = max(self.r, min(CH - self.r, my))

    def update(self, dt):
        sp = 0.32 * self.speed_mult * (dt * 60)
        self.x += (self.tx - self.x) * sp
        self.y += (self.ty - self.y) * sp
        self.cd = max(0, self.cd - 1)
        self.inv = max(0, self.inv - 1)
        self.power_timer = max(0, self.power_timer - 1)
        self.speed_timer = max(0, self.speed_timer - 1)
        if self.power_timer == 0 and self.power > 1:
            self.power = 1
        if self.speed_timer == 0:
            self.speed_mult = 1.0
        self.t += dt

    def try_fire(self):
        if self.cd > 0:
            return []
        self.cd = self.fire_rate
        bx, by = self.x, self.y - self.r
        p = self.power
        if p == 1:
            return [Bullet(bx, by)]
        if p == 2:
            return [Bullet(bx - 8, by), Bullet(bx + 8, by)]
        if p == 3:
            return [Bullet(bx, by), Bullet(bx - 12, by + 4, -0.12), Bullet(bx + 12, by + 4, 0.12)]
        return [Bullet(bx, by), Bullet(bx - 10, by + 2, -0.08), Bullet(bx + 10, by + 2, 0.08),
                Bullet(bx - 18, by + 8, -0.2), Bullet(bx + 18, by + 8, 0.2)]

    def hit(self):
        if self.inv > 0:
            return False
        self.hp -= 1
        self.inv = 90
        if self.power > 1:
            self.power -= 1
        return True

    def draw(self, screen):
        if self.inv > 0 and int(self.inv / 4) % 2 == 0:
            return
        x, y, r = self.x, self.y, self.r
        wing = [(x - r * 1.6, y + r * 0.9), (x - r * 0.5, y + r * 0.2),
                (x - r * 0.5, y - r * 0.6), (x - r * 1.6, y + r * 0.9)]
        pygame.draw.polygon(screen, C["ship_wing"], [(x - 10, y + 10), (x - 22, y + 18), (x - 6, y + 16)])
        pygame.draw.polygon(screen, C["ship_wing"], [(x + 10, y + 10), (x + 22, y + 18), (x + 6, y + 16)])
        body = [(x, y - r), (x + r * 0.72, y + r * 0.5), (x + r * 0.35, y + r),
                (x - r * 0.35, y + r), (x - r * 0.72, y + r * 0.5)]
        pygame.draw.polygon(screen, C["ship_body"], body)
        pygame.draw.polygon(screen, C["ship_edge"], body, 2)
        pygame.draw.circle(screen, C["ship_core"], (int(x), int(y - r * 0.15)), 5)
        # 尾焰
        flame = 6 + math.sin(self.t * 20) * 4
        pygame.draw.polygon(screen, (255, 167, 38),
                            [(x - 5, y + r), (x + 5, y + r), (x, y + r + flame)])
        del wing


class Enemy:
    SHOOT_CHANCE = 0.0
    BULLET_SPEED = 0
    TYPE = 1

    def __init__(self, x, y, level=1):
        self.x, self.y = x, y
        self.level = level
        self.alive = True
        self.hp = self.max_hp = level
        self.r = 14
        self.vy = 2.0
        self.vx = 0.0
        self.shoot_timer = 60
        self.flash = 0
        self.type = self.TYPE
        self.t = 0.0

    def update(self, dt, ship):
        self.y += self.vy * dt * 60
        if self.type == 2:
            self.x += math.sin(self.y * 0.04) * 2.5 * dt * 60
        self.x = max(self.r, min(CW - self.r, self.x))
        self.t += dt
        self.flash = max(0, self.flash - 1)
        if self.y > CH + 40:
            self.alive = False
            return []
        self.shoot_timer -= 1
        if self.shoot_timer <= 0 and self.SHOOT_CHANCE > 0:
            self.shoot_timer = random.randint(40, 120)
            if random.random() < self.SHOOT_CHANCE:
                dx, dy = ship.x - self.x, ship.y - self.y
                d = math.hypot(dx, dy) or 1
                return [Bullet(self.x, self.y + self.r, math.atan2(dx, -dy) * -1,
                               vy=self.BULLET_SPEED, enemy=True, r=5)]
        return []

    def hit(self):
        self.hp -= 1
        self.flash = 6
        if self.hp <= 0:
            self.alive = False
            return True
        return False

    def color(self):
        return {1: C["enemy1"], 2: C["enemy2"], 3: C["enemy3"]}.get(self.type, C["enemy1"])

    def draw(self, screen):
        x, y, r = int(self.x), int(self.y), self.r
        col = (255, 255, 255) if self.flash else self.color()
        if self.type == 1:
            pts = [(x, y + r), (x - r, y - r * 0.7), (x, y - r * 0.2), (x + r, y - r * 0.7)]
        elif self.type == 2:
            pts = [(x, y + r), (x - r, y), (x - r * 0.5, y - r), (x + r * 0.5, y - r), (x + r, y)]
        else:
            pts = [(x, y + r), (x - r, y - r * 0.2), (x - r * 0.4, y - r), (x + r * 0.4, y - r),
                   (x + r, y - r * 0.2)]
        pygame.draw.polygon(screen, col, pts)
        pygame.draw.polygon(screen, (30, 30, 30), pts, 2)
        pygame.draw.circle(screen, (255, 255, 255), (x, y), max(2, r // 3))


class Enemy1(Enemy):
    SHOOT_CHANCE = 0.15
    BULLET_SPEED = 3.5
    TYPE = 1

    def __init__(self, x, y):
        super().__init__(x, y, 1)
        self.r = 14
        self.vy = random.uniform(3.0, 4.5)


class Enemy2(Enemy):
    SHOOT_CHANCE = 0.6
    BULLET_SPEED = 5.0
    TYPE = 2

    def __init__(self, x, y):
        super().__init__(x, y, 2)
        self.r = 16
        self.vy = random.uniform(2.0, 3.5)


class Enemy3(Enemy):
    SHOOT_CHANCE = 0.9
    BULLET_SPEED = 6.5
    TYPE = 3

    def __init__(self, x, y):
        super().__init__(x, y, 3)
        self.r = 18
        self.vy = random.uniform(1.2, 2.0)


class Boss(Enemy):
    BULLET_SPEED = 5.0
    TYPE = 99

    def __init__(self, x, y, level):
        super().__init__(x, y, 1)
        self.r = 45
        self.vy = 1.0
        self.target_y = 120
        self.hp = self.max_hp = 30 + level * 15
        self.shoot_timer = 30
        self.phase = 0
        self.phase_t = 0.0
        self.level = level

    def update(self, dt, ship):
        if self.y < self.target_y:
            self.y += self.vy * dt * 60
        else:
            self.phase_t += dt * 60
            self.x += math.sin(self.phase_t * 0.02) * 4 * dt * 60
        self.x = max(self.r, min(CW - self.r, self.x))
        self.flash = max(0, self.flash - 1)
        self.shoot_timer -= 1
        if self.shoot_timer <= 0:
            self.shoot_timer = 40
            return self.fire(ship)
        return []

    def fire(self, ship):
        self.phase += 1
        out = []
        if self.phase % 3 == 1:
            for i in range(5):
                a = math.pi / 2 + (i - 2) * 0.2
                out.append(Bullet(self.x, self.y + self.r, 0, vy=self.BULLET_SPEED, enemy=True,
                                  r=5))
                out[-1].vx = math.cos(a) * self.BULLET_SPEED
                out[-1].vy = math.sin(-a) * self.BULLET_SPEED
        elif self.phase % 3 == 2:
            dx, dy = ship.x - self.x, ship.y - self.y
            d = math.hypot(dx, dy) or 1
            b = Bullet(self.x, self.y + self.r, 0, vy=1, enemy=True, r=6)
            b.vx = dx / d * self.BULLET_SPEED * 1.3
            b.vy = dy / d * self.BULLET_SPEED * 1.3
            out.append(b)
        else:
            for i in range(8):
                a = i * math.pi / 4
                b = Bullet(self.x, self.y, 0, vy=1, enemy=True, r=5)
                b.vx = math.cos(a) * self.BULLET_SPEED * 0.8
                b.vy = math.sin(a) * self.BULLET_SPEED * 0.8
                out.append(b)
        return out

    def draw(self, screen):
        x, y, r = int(self.x), int(self.y), self.r
        col = C["boss_core"] if self.flash else C["boss"]
        pts = [(x, y - r), (x + r * 0.87, y - r * 0.5), (x + r * 0.87, y + r * 0.5),
               (x, y + r), (x - r * 0.87, y + r * 0.5), (x - r * 0.87, y - r * 0.5)]
        pygame.draw.polygon(screen, col, pts)
        pygame.draw.polygon(screen, (240, 240, 255), pts, 3)
        pygame.draw.circle(screen, C["boss_core"], (x, y), int(r * 0.45))
        pygame.draw.circle(screen, (255, 255, 255), (x, y), int(r * 0.2))
        # 血条
        w = 120
        ratio = max(0.0, self.hp / self.max_hp)
        pygame.draw.rect(screen, (40, 20, 50), (x - w // 2, y - r - 16, w, 8), border_radius=4)
        pygame.draw.rect(screen, (255, 23, 68), (x - w // 2, y - r - 16, int(w * ratio), 8),
                         border_radius=4)


class PowerUp:
    TYPES = {"fire": (C["power_fire"], "F"), "health": (C["power_health"], "+"),
             "speed": (C["power_speed"], "S")}

    def __init__(self, x, y, kind=None):
        self.x, self.y = x, y
        self.r = 12
        self.vy = 1.8
        self.alive = True
        self.kind = kind or random.choice(list(self.TYPES))
        self.t = 0.0

    def update(self, dt):
        self.y += self.vy * dt * 60
        self.t += dt * 60
        if self.y > CH + 20:
            self.alive = False

    def draw(self, screen):
        color, label = self.TYPES[self.kind]
        yy = self.y + math.sin(self.t * 0.15) * 2
        pygame.draw.circle(screen, color, (int(self.x), int(yy)), self.r)
        pygame.draw.circle(screen, (255, 255, 255), (int(self.x), int(yy)), self.r, 2)
        if FONT:
            t = FONT.render(label, True, (255, 255, 255))
            screen.blit(t, t.get_rect(center=(int(self.x), int(yy))))


class Particle:
    def __init__(self, x, y, color):
        self.x, self.y = x, y
        self.vx = random.uniform(-3.5, 3.5)
        self.vy = random.uniform(-3.5, 3.5)
        self.life = random.randint(16, 32)
        self.max_life = self.life
        self.color = color
        self.size = random.randint(2, 4)

    def update(self, dt):
        self.x += self.vx * dt * 60
        self.y += self.vy * dt * 60
        self.vx *= 0.97
        self.vy *= 0.97
        self.life -= 1
        return self.life > 0

    def draw(self, screen):
        k = self.life / self.max_life
        pygame.draw.circle(screen, self.color, (int(self.x), int(self.y)),
                           max(1, int(self.size * k)))


class Game:
    def __init__(self, screen):
        self.screen = screen
        self.reset()
        self.stars = [(random.uniform(0, CW), random.uniform(0, CH),
                       random.choice([0.6, 1.2, 2.0]),
                       random.choice([C["star_slow"], C["star_mid"], C["star_fast"]]))
                      for _ in range(90)]

    def reset(self):
        self.ship = Ship()
        self.pb, self.eb = [], []
        self.enemies, self.powerups, self.particles = [], [], []
        self.score = 0
        self.level = 1
        self.kill_count = 0
        self.kills_for_boss = 30
        self.spawn_timer = 60
        self.boss_active = False
        self.over = False

    def explode(self, x, y, color, n=14):
        for _ in range(n):
            self.particles.append(Particle(x, y, color))

    def spawn(self):
        if self.boss_active:
            return
        self.spawn_timer -= 1
        if self.spawn_timer > 0:
            return
        if self.kill_count > 0 and self.kill_count % self.kills_for_boss == 0:
            self.boss_active = True
            self.enemies.append(Boss(CW // 2, -80, self.level))
            return

        batch = 1
        if self.level >= 2:
            batch = random.choices([1, 2, 3], weights=[50, 35, 15])[0]
        if self.level >= 4:
            batch = random.choices([1, 2, 3, 4], weights=[30, 35, 25, 10])[0]

        for _ in range(batch):
            r = random.random()
            y = -20 - random.randint(0, 120)
            if self.level <= 1:
                e = Enemy1(random.randint(30, CW - 30), y)
            elif self.level <= 2:
                e = Enemy1(random.randint(30, CW - 30), y) if r < 0.55 \
                    else Enemy2(random.randint(30, CW - 30), y)
            elif self.level <= 4:
                e = Enemy1(random.randint(30, CW - 30), y) if r < 0.4 else \
                    (Enemy2(random.randint(30, CW - 30), y) if r < 0.75
                     else Enemy3(random.randint(30, CW - 30), y))
            else:
                e = Enemy1(random.randint(30, CW - 30), y) if r < 0.3 else \
                    (Enemy2(random.randint(30, CW - 30), y) if r < 0.6
                     else Enemy3(random.randint(30, CW - 30), y))
            self.enemies.append(e)
        self.spawn_timer = max(15, random.randint(28, 55) - self.level * 4)

    def maybe_drop(self, x, y, etype):
        chance = {1: 0.08, 2: 0.18, 3: 0.3, 99: 1.0}.get(etype, 0.1)
        if random.random() < chance:
            self.powerups.append(PowerUp(x, y))

    def update(self, dt, mouse, events):
        if self.over:
            for e in events:
                if e.type == pygame.KEYDOWN and e.key == pygame.K_r:
                    self.reset()
            return

        self.ship.set_target(*mouse)
        self.ship.update(dt)
        self.pb += self.ship.try_fire()
        self.spawn()

        for b in self.pb:
            b.update(dt)
        for b in self.eb:
            b.update(dt)
        for e in self.enemies:
            self.eb += e.update(dt, self.ship)
        for p in self.powerups:
            p.update(dt)
        self.particles = [p for p in self.particles if p.update(dt)]

        self.collide()
        self.pb = [b for b in self.pb if b.alive]
        self.eb = [b for b in self.eb if b.alive]
        self.enemies = [e for e in self.enemies if e.alive]
        self.powerups = [p for p in self.powerups if p.alive]
        if self.ship.hp <= 0:
            self.over = True

    def collide(self):
        ship = self.ship
        for b in self.pb:
            if not b.alive:
                continue
            for e in self.enemies:
                if not e.alive:
                    continue
                if math.hypot(b.x - e.x, b.y - e.y) < e.r + 4:
                    b.alive = False
                    if e.hit():
                        self.score += e.max_hp * 10
                        self.kill_count += 1
                        self.explode(e.x, e.y, C["explode"])
                        self.maybe_drop(e.x, e.y, e.type)
                        if isinstance(e, Boss):
                            self.boss_active = False
                            self.level += 1
                            self.kills_for_boss += 15
                    break
        for b in self.eb:
            if b.alive and math.hypot(b.x - ship.x, b.y - ship.y) < ship.r + b.r - 4:
                b.alive = False
                if ship.hit():
                    self.explode(ship.x, ship.y, C["ship_body"])
        for e in self.enemies:
            if isinstance(e, Boss) or not e.alive:
                continue
            if math.hypot(e.x - ship.x, e.y - ship.y) < e.r + ship.r - 4:
                self.explode(e.x, e.y, C["explode"])
                e.alive = False
                if ship.hit():
                    self.explode(ship.x, ship.y, C["ship_body"])
        for p in self.powerups:
            if p.alive and math.hypot(p.x - ship.x, p.y - ship.y) < p.r + ship.r:
                p.alive = False
                if p.kind == "fire":
                    ship.power = min(4, ship.power + 1)
                    ship.power_timer = 600
                elif p.kind == "health":
                    ship.hp = min(ship.max_hp, ship.hp + 1)
                else:
                    ship.speed_mult = 1.7
                    ship.speed_timer = 420

    def draw(self, dt):
        s = self.screen
        # 背景渐变
        for i in range(0, CH, 4):
            k = i / CH
            col = (int(C["bg1"][0] + (C["bg2"][0] - C["bg1"][0]) * k * 0.75),
                   int(C["bg1"][1] + (C["bg2"][1] - C["bg1"][1]) * k * 0.75),
                   int(C["bg1"][2] + (C["bg2"][2] - C["bg1"][2]) * k * 0.75))
            pygame.draw.rect(s, col, (0, i, CW, 4))

        new_stars = []
        for x, y, spd, col in self.stars:
            y += spd * dt * 60
            if y > CH:
                y = 0
                x = random.uniform(0, CW)
            pygame.draw.circle(s, col, (int(x), int(y)), 1 if spd < 1 else 2)
            new_stars.append((x, y, spd, col))
        self.stars = new_stars

        for p in self.particles:
            p.draw(s)
        for p in self.powerups:
            p.draw(s)
        for e in self.enemies:
            e.draw(s)
        for b in self.pb:
            b.draw(s)
        for b in self.eb:
            b.draw(s)
        self.ship.draw(s)

        # HUD
        if FONT:
            s.blit(FONT.render(f"得分 {self.score}", True, (255, 255, 255)), (16, 12))
            s.blit(FONT.render(f"第 {self.level} 关", True, (179, 229, 252)), (16, 42))
            for i in range(self.ship.max_hp):
                col = (255, 82, 82) if i < self.ship.hp else (90, 90, 110)
                pygame.draw.circle(s, col, (CW - 30 - i * 26, 26), 9)
            s.blit(FONT.render(f"火力 {self.ship.power}", True, C["bullet_p"]), (CW - 120, 46))

        if self.over:
            panel = pygame.Surface((CW, CH), pygame.SRCALPHA)
            panel.fill((0, 0, 0, 170))
            s.blit(panel, (0, 0))
            if FONT:
                t1 = FONT.render("飞船被击落", True, (255, 255, 255))
                t2 = FONT.render(f"最终得分 {self.score}", True, C["ship_core"])
                t3 = FONT.render("按 R 重新开始", True, (200, 200, 220))
                s.blit(t1, t1.get_rect(center=(CW // 2, CH // 2 - 60)))
                s.blit(t2, t2.get_rect(center=(CW // 2, CH // 2)))
                s.blit(t3, t3.get_rect(center=(CW // 2, CH // 2 + 60)))


async def main():
    global FONT
    pygame.display.init()
    pygame.font.init()
    screen = pygame.display.set_mode((CW, CH))
    pygame.display.set_caption("星际航线")
    clock = pygame.time.Clock()
    FONT = pygame.font.SysFont("simhei", 22)
    game = Game(screen)

    running = True
    while running:
        events = pygame.event.get()
        for e in events:
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                running = False
        dt = min(clock.tick(60) / 1000.0, 0.05)
        game.update(dt, pygame.mouse.get_pos(), events)
        game.draw(dt)
        pygame.display.flip()
        await asyncio.sleep(0)
    pygame.quit()


asyncio.run(main())
