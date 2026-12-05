import pygame
import random
import math
import sys
import os
import asyncio

# ===================== 初始化 =====================
pygame.init()
pygame.mixer.init()
WIDTH, HEIGHT = 1200, 800
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("巨兽派对：吞噬与毁灭 V2.2")
clock = pygame.time.Clock()
FPS = 60

# ===================== 资源加载 =====================
base_path = os.path.dirname(os.path.abspath(__file__))
bgm_path = os.path.join(base_path, "money.mp3")

sound_files = {
    "eat_car": "eat_car.wav",
    "eat_building": "eat_build.wav",
    "powerup": "powerup.wav",
    "collide": "collide.wav",
    "death": "death.wav",
}


class Audio:
    def __init__(self):
        self.sounds = {}
        try:
            pygame.mixer.music.load(bgm_path)
            pygame.mixer.music.set_volume(0.5)
            pygame.mixer.music.play(-1)
        except Exception as e:
            print("警告：未找到 money.mp3，无背景音乐", e)
        for name, fname in sound_files.items():
            try:
                s = pygame.mixer.Sound(os.path.join(base_path, fname))
                s.set_volume(0.35)
                self.sounds[name] = s
            except Exception:
                self.sounds[name] = None

    def play(self, name):
        s = self.sounds.get(name)
        if s:
            s.play()


audio = Audio()

# ===================== 颜色常量 =====================
BLACK = (10, 10, 15)
WHITE = (255, 255, 255)
NEON_COLORS = [
    (0, 255, 255),
    (255, 0, 128),
    (255, 220, 0),
    (50, 255, 100),
    (180, 0, 255),
]
CITY_COLOR = (40, 40, 60)
RUIN_COLOR = (80, 70, 90)
RED_DANGER = (220, 20, 20)

# ===================== 字体 =====================
font_small = pygame.font.SysFont("simhei", 18, bold=True)
font_mid = pygame.font.SysFont("simhei", 30, bold=True)
font_big = pygame.font.SysFont("simhei", 72, bold=True)
font_title = pygame.font.SysFont("simhei", 90, bold=True)

# ===================== 全局参数 =====================
CITY_SIZE = 3000
MOVE_SPEED = 4
FRICTION = 0.9
MAX_KAJU_SIZE = 150
PARTICLE_LIMIT = 600


# ===================== 空间分区 =====================
class SpatialHash:
    """均匀网格空间索引，用于快速邻近查询"""

    def __init__(self, cell_size=200, world_size=CITY_SIZE):
        self.cell_size = cell_size
        self.world_size = world_size
        self.cols = (world_size // cell_size) + 1
        self.grid = {}

    def _key(self, x, y):
        cx = int(x // self.cell_size)
        cy = int(y // self.cell_size)
        cx = max(0, min(self.cols - 1, cx))
        cy = max(0, min(self.cols - 1, cy))
        return (cx, cy)

    def clear(self):
        self.grid.clear()

    def insert(self, obj, x=None, y=None):
        px = x if x is not None else obj.x
        py = y if y is not None else obj.y
        key = self._key(px, py)
        self.grid.setdefault(key, []).append(obj)

    def query_radius(self, x, y, radius):
        result = []
        min_cx = max(0, int((x - radius) // self.cell_size))
        max_cx = min(self.cols - 1, int((x + radius) // self.cell_size))
        min_cy = max(0, int((y - radius) // self.cell_size))
        max_cy = min(self.cols - 1, int((y + radius) // self.cell_size))
        for cx in range(min_cx, max_cx + 1):
            for cy in range(min_cy, max_cy + 1):
                bucket = self.grid.get((cx, cy))
                if bucket:
                    result.extend(bucket)
        return result


# ===================== 特效类 =====================
class ShockRing:
    def __init__(self, x, y, color, max_r=120):
        self.x = x
        self.y = y
        self.r = 10
        self.max_r = max_r
        self.color = color
        self.alpha = 220

    def update(self):
        self.r += 6
        self.alpha -= 8
        return self.alpha > 0

    def draw(self, surf, cam_x, cam_y):
        rx = self.x - cam_x
        ry = self.y - cam_y
        size = int(self.r * 2)
        if size <= 0:
            return
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.color, max(0, self.alpha)),
                           (int(self.r), int(self.r)), int(self.r), 4)
        surf.blit(s, (rx - self.r, ry - self.r),
                  special_flags=pygame.BLEND_ADD)


class TrailPoint:
    def __init__(self, x, y, color, size):
        self.x = x
        self.y = y
        self.color = color
        self.size = size
        self.life = 35

    def update(self):
        self.life -= 1
        self.size *= 0.94
        return self.life > 0 and self.size > 0.5

    def draw(self, surf, cam_x, cam_y):
        rx = self.x - cam_x
        ry = self.y - cam_y
        a = int(255 * (self.life / 35))
        s_size = max(2, int(self.size * 2))
        s = pygame.Surface((s_size, s_size), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.color, max(0, a)),
                           (int(self.size), int(self.size)), int(self.size))
        surf.blit(s, (rx - self.size, ry - self.size),
                  special_flags=pygame.BLEND_ADD)


class Particle:
    def __init__(self, x, y, color, is_explosion=False, is_debris=False):
        self.x, self.y = x, y
        angle = random.uniform(0, math.tau)
        if is_explosion:
            speed = random.uniform(5, 20)
        elif is_debris:
            speed = random.uniform(3, 12)
        else:
            speed = random.uniform(2, 6)
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        if is_debris:
            self.vy += random.uniform(-3, 2)
        self.color = color
        self.life = random.randint(20, 50)
        self.max_life = self.life
        if is_explosion:
            self.size = random.uniform(3, 8)
        else:
            self.size = random.uniform(1, 4)
        self.is_debris = is_debris
        self.rot = random.uniform(0, math.tau)

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vx *= 0.95
        self.vy *= 0.95
        if self.is_debris:
            self.rot += 0.12
        self.life -= 1

    def draw(self, surf, cam_x, cam_y):
        if self.life <= 0:
            return
        alpha = int(255 * (self.life / self.max_life))
        r = max(1, int(self.size * (self.life / self.max_life)))
        s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        if self.is_debris:
            pygame.draw.rect(s, (*self.color, alpha), (0, 0, r * 2, r * 2))
        else:
            pygame.draw.circle(s, (*self.color, alpha), (r, r), r)
        surf.blit(s, (self.x - cam_x - r, self.y - cam_y - r),
                  special_flags=pygame.BLEND_ADD)


particles = []
shock_rings = []
trail_list = []


def spawn_effect(x, y, color, count=10, is_explosion=False, is_debris=False):
    for _ in range(count):
        if len(particles) < PARTICLE_LIMIT:
            particles.append(Particle(x, y, color, is_explosion, is_debris))


# ===================== 道具 =====================
class PowerUp:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.radius = 18
        self.type = random.choice(["rage", "magnet", "shield", "speed", "decoy"])
        self.life = 600
        self.bob = random.uniform(0, math.tau)
        self.rot = 0
        if self.type == "rage":
            self.color = (255, 80, 80)
            self.icon = "怒"
        elif self.type == "magnet":
            self.color = (255, 255, 0)
            self.icon = "磁"
        elif self.type == "shield":
            self.color = (0, 200, 255)
            self.icon = "盾"
        elif self.type == "speed":
            self.color = (0, 255, 120)
            self.icon = "迅"
        else:
            self.color = (200, 100, 255)
            self.icon = "诱"

    def update(self):
        self.life -= 1
        self.bob += 0.08
        self.rot += 0.05

    def draw(self, surf, cam_x, cam_y):
        rx = self.x - cam_x
        ry = self.y - cam_y + math.sin(self.bob) * 4
        glow = pygame.Surface((60, 60), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*self.color, 60), (30, 30), 30)
        surf.blit(glow, (rx - 30, ry - 30), special_flags=pygame.BLEND_ADD)
        pygame.draw.circle(surf, self.color, (int(rx), int(ry)), self.radius)
        pygame.draw.circle(surf, WHITE, (int(rx), int(ry)), self.radius, 2)
        ring_s = pygame.Surface((70, 70), pygame.SRCALPHA)
        rr = 32
        cx, cy = 35, 35
        for i in range(6):
            a = self.rot + i * math.pi / 3
            px = cx + math.cos(a) * rr
            py = cy + math.sin(a) * rr
            pygame.draw.circle(ring_s, (*self.color, 120),
                               (int(px), int(py)), 3)
        surf.blit(ring_s, (rx - 35, ry - 35), special_flags=pygame.BLEND_ADD)
        icon_txt = font_small.render(self.icon, True, BLACK)
        surf.blit(icon_txt, (rx - icon_txt.get_width() // 2,
                             ry - icon_txt.get_height() // 2))


# ===================== 实体 =====================
class Building:
    def __init__(self, x, y, w, h):
        self.x = x
        self.y = y
        self.w = w
        self.h = h
        self.color = random.choice(NEON_COLORS)
        self.alive = True
        self.ruin = False
        self.center_x = x + w / 2
        self.center_y = y + h / 2

    def draw(self, surf, cam_x, cam_y):
        rect = pygame.Rect(int(self.x - cam_x), int(self.y - cam_y),
                           self.w, self.h)
        if rect.right < -50 or rect.left > WIDTH + 50 or \
           rect.bottom < -50 or rect.top > HEIGHT + 50:
            return
        if self.alive:
            pygame.draw.rect(surf, CITY_COLOR, rect)
            pygame.draw.rect(surf, self.color, rect, 2)
            for i in range(3):
                wx = rect.x + 10
                wy = rect.y + 15 + i * 20
                if wy < rect.bottom - 5:
                    pygame.draw.rect(surf, self.color, (wx, wy, 10, 10))
        else:
            pygame.draw.rect(surf, RUIN_COLOR, rect)
            pygame.draw.rect(surf, (60, 60, 80), rect, 2)
            for _ in range(3):
                rx = rect.x + random.randint(5, max(5, self.w - 15))
                ry = rect.y + random.randint(5, max(5, self.h - 15))
                pygame.draw.rect(surf, (50, 50, 70), (rx, ry, 8, 8))


class Car:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.w = random.randint(30, 50)
        self.h = random.randint(20, 30)
        self.color = random.choice(NEON_COLORS)
        self.alive = True
        self.vx = random.uniform(-0.6, 0.6)
        self.vy = random.uniform(-0.6, 0.6)

    def update(self):
        if not self.alive:
            return
        self.x += self.vx
        self.y += self.vy
        self.x = max(0, min(CITY_SIZE, self.x))
        self.y = max(0, min(CITY_SIZE, self.y))

    def draw(self, surf, cam_x, cam_y):
        if not self.alive:
            return
        rect = pygame.Rect(int(self.x - cam_x), int(self.y - cam_y),
                           self.w, self.h)
        if rect.right < -50 or rect.left > WIDTH + 50 or \
           rect.bottom < -50 or rect.top > HEIGHT + 50:
            return
        pygame.draw.rect(surf, self.color, rect, border_radius=5)
        pygame.draw.rect(surf, WHITE, rect, 1, border_radius=5)


class Decoy:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.life = 240
        self.radius = 22
        self.color = (200, 100, 255)

    def update(self):
        self.life -= 1
        return self.life > 0

    def draw(self, surf, cam_x, cam_y):
        rx = self.x - cam_x
        ry = self.y - cam_y
        alpha = int(255 * (self.life / 240))
        s = pygame.Surface((self.radius * 3, self.radius * 3),
                           pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.color, alpha),
                           (int(self.radius * 1.5), int(self.radius * 1.5)),
                           self.radius, 3)
        surf.blit(s, (rx - self.radius * 1.5, ry - self.radius * 1.5),
                  special_flags=pygame.BLEND_ADD)


class Kaiju:
    # 状态常量
    HUNT = "hunt"
    FLEE = "flee"
    EAT = "eat"
    WANDER = "wander"

    STATE_LABEL = {"hunt": "猎", "flee": "逃", "eat": "食", "wander": "游"}

    def __init__(self, x, y, color, is_player=False):
        self.x = x
        self.y = y
        self.vx = 0
        self.vy = 0
        self.color = color
        self.is_player = is_player
        self.radius = 20
        self.score = 0
        self.is_boost = False
        self.boost_timer = 0
        self.boost_stamina = 100
        self.speed = MOVE_SPEED
        self.angle = random.uniform(0, math.tau)
        self.magnet_timer = 0
        self.shield_timer = 0
        self.shield_flash = 0
        self.speed_timer = 0
        # AI 状态机
        self.state = Kaiju.WANDER
        self.state_timer = random.randint(30, 60)
        self.wander_target = None

    def get_stage(self):
        if self.radius > 60:
            return 3
        elif self.radius > 35:
            return 2
        return 1

    def _decide_state(self, player):
        if player is None:
            return Kaiju.WANDER
        dist_p = max(0.01, math.hypot(player.x - self.x, player.y - self.y))
        ratio = self.radius / max(1.0, player.radius)
        if ratio < 0.75 and dist_p < 450:
            return Kaiju.FLEE
        if ratio > 1.25 and dist_p < 500:
            return Kaiju.HUNT
        return Kaiju.EAT

    def _pick_wander_target(self, cars):
        alive = [c for c in cars if c.alive]
        if not alive:
            return None
        return random.choice(alive)

    def update(self, keys, cars, buildings, kaijus, decoys):
        accel = 1.5
        max_base_speed = self.speed
        if self.speed_timer > 0:
            max_base_speed = self.speed * 1.5
            self.speed_timer -= 1

        if self.is_player:
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                self.vx -= accel
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                self.vx += accel
            if keys[pygame.K_w] or keys[pygame.K_UP]:
                self.vy -= accel
            if keys[pygame.K_s] or keys[pygame.K_DOWN]:
                self.vy += accel
            if keys[pygame.K_SPACE] and self.boost_stamina >= 20 \
               and self.boost_timer <= 0:
                self.is_boost = True
                self.boost_timer = 120
                self.boost_stamina -= 20
            if not self.is_boost:
                self.boost_stamina = min(100, self.boost_stamina + 0.3)
        else:
            players = [k for k in kaijus if k.is_player]
            pl = players[0] if players else None

            self.state_timer -= 1
            if self.state_timer <= 0:
                new_state = self._decide_state(pl)
                if new_state != self.state:
                    self.state = new_state
                    self.wander_target = None
                self.state_timer = random.randint(30, 60)

            target = None
            if decoys:
                closest = min(decoys, key=lambda d: math.hypot(
                    d.x - self.x, d.y - self.y))
                if math.hypot(closest.x - self.x,
                              closest.y - self.y) < 500:
                    target = closest

            if target is None:
                if self.state == Kaiju.HUNT and pl is not None:
                    target = pl
                elif self.state == Kaiju.FLEE and pl is not None:
                    dist_p = max(0.01, math.hypot(pl.x - self.x,
                                                  pl.y - self.y))
                    self.vx -= ((pl.x - self.x) / dist_p) * 2.2
                    self.vy -= ((pl.y - self.y) / dist_p) * 2.2
                elif self.state == Kaiju.EAT:
                    alive_cars = [c for c in cars if c.alive]
                    if alive_cars:
                        target = min(
                            alive_cars,
                            key=lambda c: math.hypot(c.x - self.x,
                                                     c.y - self.y))
                else:
                    if self.wander_target is None or \
                       not getattr(self.wander_target, "alive", True):
                        self.wander_target = self._pick_wander_target(cars)
                    target = self.wander_target

            if target is pl and pl.shield_timer > 0:
                target = None

            if target is not None:
                tdx = target.x - self.x
                tdy = target.y - self.y
                dd = math.hypot(tdx, tdy)
                if dd > 0.01:
                    force = 1.1 if self.state != Kaiju.FLEE else 1.6
                    self.vx += (tdx / dd) * force
                    self.vy += (tdy / dd) * force

        # 物理
        self.vx *= FRICTION
        self.vy *= FRICTION
        speed = math.hypot(self.vx, self.vy)
        max_speed = max_base_speed * (1.8 if self.is_boost else 1.0)
        if speed > max_speed and speed > 0.01:
            self.vx = (self.vx / speed) * max_speed
            self.vy = (self.vy / speed) * max_speed

        self.x += self.vx
        self.y += self.vy
        r = self.radius
        self.x = max(r, min(CITY_SIZE - r, self.x))
        self.y = max(r, min(CITY_SIZE - r, self.y))

        if self.boost_timer > 0:
            self.boost_timer -= 1
            if self.boost_timer <= 0:
                self.is_boost = False
        if self.magnet_timer > 0:
            self.magnet_timer -= 1
        if self.shield_timer > 0:
            self.shield_timer -= 1
            self.shield_flash = (self.shield_flash + 1) % 12
        else:
            self.shield_flash = 0

        if speed > 0.1:
            self.angle = math.atan2(self.vy, self.vx)

    def draw(self, surf, cam_x, cam_y):
        rx = self.x - cam_x
        ry = self.y - cam_y
        stage = self.get_stage()
        if stage == 1:
            glow_r = self.radius * 2.2
        elif stage == 2:
            glow_r = self.radius * 2.6
        else:
            glow_r = self.radius * 3.2
        gs = int(glow_r * 2)
        if gs > 0:
            glow = pygame.Surface((gs, gs), pygame.SRCALPHA)
            pygame.draw.circle(glow, (*self.color, 80),
                               (int(glow_r), int(glow_r)), int(glow_r))
            surf.blit(glow, (rx - glow_r, ry - glow_r),
                      special_flags=pygame.BLEND_ADD)

        pygame.draw.circle(surf, self.color, (int(rx), int(ry)),
                           int(self.radius))
        border_color = NEON_COLORS[2] if self.is_boost else WHITE
        pygame.draw.circle(surf, border_color, (int(rx), int(ry)),
                           int(self.radius), 3)

        eye_dist = self.radius * 0.5
        ex1 = rx + math.cos(self.angle - 0.5) * eye_dist
        ey1 = ry + math.sin(self.angle - 0.5) * eye_dist
        ex2 = rx + math.cos(self.angle + 0.5) * eye_dist
        ey2 = ry + math.sin(self.angle + 0.5) * eye_dist
        eye_r = max(3, int(self.radius // 4))
        pygame.draw.circle(surf, BLACK, (int(ex1), int(ey1)), eye_r)
        pygame.draw.circle(surf, BLACK, (int(ex2), int(ey2)), eye_r)

        if self.is_boost:
            rs = int(self.radius * 4)
            if rs > 0:
                ring_s = pygame.Surface((rs, rs), pygame.SRCALPHA)
                cx = self.radius * 2
                cy = self.radius * 2
                for i in range(8):
                    ang = pygame.time.get_ticks() / 180 + i * math.pi / 4
                    px = cx + math.cos(ang) * self.radius * 1.3
                    py = cy + math.sin(ang) * self.radius * 1.3
                    pygame.draw.circle(ring_s, NEON_COLORS[2],
                                       (int(px), int(py)), 5)
                surf.blit(ring_s,
                          (rx - self.radius * 2, ry - self.radius * 2),
                          special_flags=pygame.BLEND_ADD)

        if self.shield_timer > 0:
            alpha = 120 if self.shield_flash < 6 else 60
            ss = int(self.radius * 4)
            if ss > 0:
                shield = pygame.Surface((ss, ss), pygame.SRCALPHA)
                pygame.draw.circle(shield, (0, 200, 255, alpha),
                                   (int(self.radius * 2),
                                    int(self.radius * 2)),
                                   int(self.radius * 1.4), 4)
                surf.blit(shield,
                          (rx - self.radius * 2, ry - self.radius * 2),
                          special_flags=pygame.BLEND_ADD)

        if not self.is_player:
            ws = int(self.radius * 3)
            if ws > 0:
                warn_s = pygame.Surface((ws, ws), pygame.SRCALPHA)
                pygame.draw.circle(warn_s, (255, 30, 30, 50),
                                   (int(self.radius * 1.5),
                                    int(self.radius * 1.5)),
                                   int(self.radius * 1.1))
                surf.blit(warn_s,
                          (rx - self.radius * 1.5, ry - self.radius * 1.5),
                          special_flags=pygame.BLEND_ADD)
            st = Kaiju.STATE_LABEL.get(self.state, "")
            if st:
                t = font_small.render(st, True, self.color)
                surf.blit(t, (rx - t.get_width() // 2,
                              ry - self.radius - 22))

        if self.is_player:
            pygame.draw.polygon(surf, WHITE, [
                (rx, ry - self.radius - 15),
                (rx - 5, ry - self.radius - 5),
                (rx + 5, ry - self.radius - 5),
            ])
            bar_w = 40
            bx = rx - bar_w // 2
            by = ry + self.radius + 6
            pygame.draw.rect(surf, (30, 30, 30), (bx, by, bar_w, 6))
            pygame.draw.rect(surf, (255, 180, 0),
                             (bx, by, bar_w * (self.boost_stamina / 100), 6))


# ===================== 主游戏 =====================
class Game:
    def __init__(self):
        self.state = "menu"
        self.death_timer = 0
        self.reset()

    def reset(self):
        particles.clear()
        shock_rings.clear()
        trail_list.clear()

        self.decoys = []
        self.buildings = []
        for _ in range(150):
            w = random.randint(60, 150)
            h = random.randint(60, 150)
            x = random.randint(0, CITY_SIZE - w)
            y = random.randint(0, CITY_SIZE - h)
            self.buildings.append(Building(x, y, w, h))

        self.cars = []
        for _ in range(200):
            x = random.randint(0, CITY_SIZE)
            y = random.randint(0, CITY_SIZE)
            self.cars.append(Car(x, y))

        self.player = Kaiju(CITY_SIZE // 2, CITY_SIZE // 2,
                            NEON_COLORS[0], is_player=True)
        self.ai_kaijus = [
            Kaiju(CITY_SIZE // 3, CITY_SIZE // 3, NEON_COLORS[1]),
            Kaiju(CITY_SIZE // 3, CITY_SIZE * 2 // 3, NEON_COLORS[2]),
            Kaiju(CITY_SIZE * 2 // 3, CITY_SIZE // 3, NEON_COLORS[3]),
        ]
        self.all_kaijus = [self.player] + self.ai_kaijus
        self.cam_x = self.player.x - WIDTH // 2
        self.cam_y = self.player.y - HEIGHT // 2
        self.shake = 0
        self.time_left = 60 * FPS
        self.powerups = []
        self.powerup_spawn_timer = 0
        self.trail_timer = 0
        self.danger_timer = 0
        self.death_timer = 0

        # 空间索引
        self.car_grid = SpatialHash()
        self.building_grid = SpatialHash()
        self._rebuild_grids()

    def _rebuild_grids(self):
        self.car_grid.clear()
        self.building_grid.clear()
        for c in self.cars:
            if c.alive:
                self.car_grid.insert(c)
        for b in self.buildings:
            if b.alive:
                self.building_grid.insert(b, b.center_x, b.center_y)

    def spawn_powerup(self):
        x = random.randint(50, CITY_SIZE - 50)
        y = random.randint(50, CITY_SIZE - 50)
        self.powerups.append(PowerUp(x, y))

    def update(self):
        if self.state == "menu":
            self._update_effects()
            return

        if self.state == "gameover":
            self._update_effects()
            if self.death_timer > 0:
                self.death_timer -= 1
                for _ in range(4):
                    spawn_effect(
                        self.player.x + random.randint(-60, 60),
                        self.player.y + random.randint(-60, 60),
                        random.choice([WHITE, (255, 80, 80),
                                       (255, 200, 0)]),
                        3, True,
                    )
            return

        self.time_left -= 1
        if self.time_left <= 0:
            self.state = "gameover"
            self.death_timer = 0
            return

        keys = pygame.key.get_pressed()
        for c in self.cars:
            c.update()
        for k in self.all_kaijus:
            k.update(keys, self.cars, self.buildings,
                     self.all_kaijus, self.decoys)
        for d in self.decoys[:]:
            if not d.update():
                self.decoys.remove(d)

        self.cam_x += (self.player.x - WIDTH // 2 - self.cam_x) * 0.1
        self.cam_y += (self.player.y - HEIGHT // 2 - self.cam_y) * 0.1

        self.powerup_spawn_timer += 1
        if self.powerup_spawn_timer >= 360 and len(self.powerups) < 4:
            self.powerup_spawn_timer = 0
            self.spawn_powerup()
        for p in self.powerups:
            p.update()

        # 磁铁
        if self.player.magnet_timer > 0:
            near = self.car_grid.query_radius(self.player.x,
                                              self.player.y, 400)
            for c in near:
                if c.alive:
                    c.x += (self.player.x - c.x) * 0.08
                    c.y += (self.player.y - c.y) * 0.08

        self._handle_powerups()
        self._handle_eating()
        self._handle_collisions()
        self._handle_danger()
        self._handle_trails()
        self._update_effects()

        if self.shake > 0:
            self.shake = max(0, self.shake - 1)

    def _update_effects(self):
        for p in particles[:]:
            p.update()
            if p.life <= 0:
                particles.remove(p)
        for r in shock_rings[:]:
            if not r.update():
                shock_rings.remove(r)
        for t in trail_list[:]:
            if not t.update():
                trail_list.remove(t)

    def _handle_powerups(self):
        for p in self.powerups[:]:
            if p.life <= 0:
                self.powerups.remove(p)
                continue
            if math.hypot(p.x - self.player.x,
                          p.y - self.player.y) < \
               self.player.radius + p.radius:
                if p.type == "rage":
                    self.player.is_boost = True
                    self.player.boost_timer = 300
                elif p.type == "magnet":
                    self.player.magnet_timer = 480
                elif p.type == "shield":
                    self.player.shield_timer = 420
                elif p.type == "speed":
                    self.player.speed_timer = 360
                elif p.type == "decoy":
                    if len(self.decoys) < 2:
                        self.decoys.append(
                            Decoy(self.player.x, self.player.y))
                audio.play("powerup")
                spawn_effect(p.x, p.y, p.color, 15, True)
                shock_rings.append(ShockRing(p.x, p.y, p.color, 100))
                self.powerups.remove(p)

    def _handle_eating(self):
        self.car_grid.clear()
        for c in self.cars:
            if c.alive:
                self.car_grid.insert(c)

        for k in self.all_kaijus:
            near_cars = self.car_grid.query_radius(k.x, k.y,
                                                   k.radius + 40)
            for c in near_cars:
                if not c.alive:
                    continue
                if math.hypot(c.x - k.x, c.y - k.y) < \
                   k.radius + c.w // 2:
                    c.alive = False
                    k.radius += 0.5
                    k.score += 10
                    if k.is_player:
                        audio.play("eat_car")
                        self.shake = 3
                    spawn_effect(c.x, c.y, c.color, 5, True)
                    shock_rings.append(ShockRing(c.x, c.y, c.color, 70))
                    if k.radius > MAX_KAJU_SIZE:
                        k.radius = MAX_KAJU_SIZE

            near_builds = self.building_grid.query_radius(
                k.x, k.y, k.radius + 150)
            for b in near_builds:
                if not b.alive:
                    continue
                b_r = max(b.w, b.h) / 2
                dist = math.hypot(b.center_x - k.x, b.center_y - k.y)
                if dist < k.radius + b_r and k.radius > b_r * 0.55:
                    if k.is_boost:
                        b.alive = False
                        b.ruin = True
                        k.radius += 2
                        k.score += 50
                        if k.is_player:
                            audio.play("eat_building")
                            self.shake = 8
                        spawn_effect(b.center_x, b.center_y, b.color,
                                     20, True, is_debris=True)
                        shock_rings.append(
                            ShockRing(b.center_x, b.center_y,
                                      b.color, 140))
                    elif k.radius > b_r * 0.8:
                        b.alive = False
                        b.ruin = True
                        k.radius += 1
                        k.score += 20
                        if k.is_player:
                            audio.play("eat_building")
                            self.shake = 5
                        spawn_effect(b.center_x, b.center_y, b.color,
                                     15, True, is_debris=True)
                        shock_rings.append(
                            ShockRing(b.center_x, b.center_y,
                                      b.color, 110))
                    if k.radius > MAX_KAJU_SIZE:
                        k.radius = MAX_KAJU_SIZE

    def _absorb(self, big, small):
        big.radius += small.radius * 0.5
        big.score += int(small.score * 0.5)
        if big.radius > MAX_KAJU_SIZE:
            big.radius = MAX_KAJU_SIZE
        small.radius *= 0.5
        small.score = int(small.score * 0.5)
        small.x += random.randint(-100, 100)
        small.y += random.randint(-100, 100)
        audio.play("collide")
        spawn_effect(small.x, small.y, WHITE, 20, True)
        shock_rings.append(ShockRing(small.x, small.y, WHITE, 130))
        self.shake = 10

    def _handle_collisions(self):
        for i in range(len(self.all_kaijus)):
            for j in range(i + 1, len(self.all_kaijus)):
                k1 = self.all_kaijus[i]
                k2 = self.all_kaijus[j]
                dist = math.hypot(k1.x - k2.x, k1.y - k2.y)
                if dist >= k1.radius + k2.radius:
                    continue

                if k1.shield_timer > 0 or k2.shield_timer > 0:
                    dx = k1.x - k2.x
                    dy = k1.y - k2.y
                    dd = max(0.01, math.hypot(dx, dy))
                    k1.vx += dx / dd * 1.2
                    k1.vy += dy / dd * 1.2
                    k2.vx -= dx / dd * 1.2
                    k2.vy -= dy / dd * 1.2
                    continue

                if k1.radius > k2.radius * 1.2:
                    if k2.is_player:
                        self._player_death()
                    else:
                        self._absorb(k1, k2)
                elif k2.radius > k1.radius * 1.2:
                    if k1.is_player:
                        self._player_death()
                    else:
                        self._absorb(k2, k1)
                else:
                    dx = k1.x - k2.x
                    dy = k1.y - k2.y
                    dd = max(0.01, math.hypot(dx, dy))
                    k1.vx += dx / dd * 2
                    k1.vy += dy / dd * 2
                    k2.vx -= dx / dd * 2
                    k2.vy -= dy / dd * 2
            if self.state == "gameover":
                return

    def _player_death(self):
        self.state = "gameover"
        self.death_timer = 120
        self.shake = 20
        audio.play("death")
        for _ in range(40):
            spawn_effect(self.player.x, self.player.y, WHITE, 2, True)

    def _handle_danger(self):
        self.danger_timer = max(self.danger_timer - 1, 0)
        for k in self.all_kaijus:
            if not k.is_player and k.score > self.player.score:
                if math.hypot(k.x - self.player.x,
                              k.y - self.player.y) < 300:
                    self.danger_timer = 120

    def _handle_trails(self):
        self.trail_timer += 1
        if self.trail_timer >= 3:
            self.trail_timer = 0
            for k in self.all_kaijus:
                spd = math.hypot(k.vx, k.vy)
                if spd > 0.6:
                    trail_list.append(
                        TrailPoint(k.x, k.y, k.color, k.radius * 0.35))

    # ---------- 绘制 ----------
    def draw_menu(self, surf):
        surf.fill(BLACK)
        title = font_title.render("巨兽派对", True, NEON_COLORS[0])
        sub = font_mid.render("吞噬与毁灭", True, NEON_COLORS[1])
        hint = font_mid.render(
            "按 空格 开始游戏 | WASD移动 | 空格狂暴", True, WHITE)
        surf.blit(title, (WIDTH // 2 - title.get_width() // 2,
                          HEIGHT // 2 - 160))
        surf.blit(sub, (WIDTH // 2 - sub.get_width() // 2,
                        HEIGHT // 2 - 70))
        surf.blit(hint, (WIDTH // 2 - hint.get_width() // 2,
                         HEIGHT // 2 + 20))
        for p in particles:
            p.draw(surf, 0, 0)
        for r in shock_rings:
            r.draw(surf, 0, 0)

    def draw(self, surf):
        if self.state == "menu":
            self.draw_menu(surf)
            return

        surf.fill(BLACK)

        pulse_overlay = None
        if self.time_left // FPS <= 10 and self.state == "playing":
            pulse_alpha = int(
                35 * abs(math.sin(pygame.time.get_ticks() / 140)))
            pulse_overlay = pygame.Surface((WIDTH, HEIGHT),
                                           pygame.SRCALPHA)
            pulse_overlay.fill((255, 40, 40, pulse_alpha))

        if self.danger_timer > 0:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((180, 20, 20,
                          int(self.danger_timer * 1.8)))
            surf.blit(overlay, (0, 0))

        shake_x = random.randint(-self.shake, self.shake) \
            if self.shake > 0 else 0
        shake_y = random.randint(-self.shake, self.shake) \
            if self.shake > 0 else 0

        game_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)

        start_cx = int(self.cam_x // 100) * 100
        start_cy = int(self.cam_y // 100) * 100
        for x in range(start_cx, start_cx + WIDTH + 200, 100):
            for y in range(start_cy, start_cy + HEIGHT + 200, 100):
                rx = x - self.cam_x
                ry = y - self.cam_y
                if -100 < rx < WIDTH and -100 < ry < HEIGHT:
                    pygame.draw.rect(game_surf, (15, 15, 25),
                                     (rx, ry, 100, 100), 1)

        for t in trail_list:
            t.draw(game_surf, self.cam_x, self.cam_y)
        for b in self.buildings:
            b.draw(game_surf, self.cam_x, self.cam_y)
        for c in self.cars:
            c.draw(game_surf, self.cam_x, self.cam_y)
        for p in self.powerups:
            p.draw(game_surf, self.cam_x, self.cam_y)
        for d in self.decoys:
            d.draw(game_surf, self.cam_x, self.cam_y)
        for k in self.all_kaijus:
            k.draw(game_surf, self.cam_x, self.cam_y)

        if self.danger_timer > 0 and self.state == "playing":
            rx = self.player.x - self.cam_x
            ry = self.player.y - self.cam_y
            warn = pygame.Surface((120, 120), pygame.SRCALPHA)
            pygame.draw.circle(warn, (255, 40, 40, 100), (60, 60), 55, 6)
            game_surf.blit(warn, (rx - 60, ry - 60),
                           special_flags=pygame.BLEND_ADD)

        for p in particles:
            p.draw(game_surf, self.cam_x, self.cam_y)
        for ring in shock_rings:
            ring.draw(game_surf, self.cam_x, self.cam_y)

        surf.blit(game_surf, (shake_x, shake_y))

        if pulse_overlay:
            surf.blit(pulse_overlay, (0, 0))

        ui_glow = pygame.Surface((WIDTH - 20, HEIGHT - 20),
                                 pygame.SRCALPHA)
        pygame.draw.rect(ui_glow, (0, 200, 255, 40),
                         (0, 0, WIDTH - 20, HEIGHT - 20), 3)
        surf.blit(ui_glow, (10, 10),
                  special_flags=pygame.BLEND_ADD)

        time_sec = max(0, self.time_left // FPS)
        m, s = divmod(time_sec, 60)
        time_txt = font_big.render(
            f"{m:02d}:{s:02d}", True,
            WHITE if time_sec > 10 else NEON_COLORS[1])
        surf.blit(time_txt,
                  (WIDTH // 2 - time_txt.get_width() // 2, 20))

        sorted_kaijus = sorted(self.all_kaijus,
                               key=lambda k: k.score, reverse=True)
        for idx, k in enumerate(sorted_kaijus):
            rank = idx + 1
            label = f"第{rank} {'玩家' if k.is_player else 'AI'}"
            score_txt = font_mid.render(
                f"{label} : {k.score}", True,
                k.color if k.is_player else (150, 150, 150))
            surf.blit(score_txt, (20, 20 + idx * 40))

        st_x = WIDTH - 220
        if self.player.is_boost:
            boost_txt = font_mid.render("狂暴中!", True, NEON_COLORS[2])
        elif self.player.magnet_timer > 0:
            boost_txt = font_mid.render("磁铁!", True, (255, 255, 0))
        elif self.player.shield_timer > 0:
            boost_txt = font_mid.render("护盾!", True, (0, 200, 255))
        elif self.player.speed_timer > 0:
            boost_txt = font_mid.render("迅疾!", True, (0, 255, 120))
        else:
            boost_txt = font_mid.render("SPACE 狂暴", True,
                                        (100, 100, 100))
        surf.blit(boost_txt, (st_x, 20))

        self._draw_minimap(surf)

        if self.state == "gameover":
            overlay = pygame.Surface((WIDTH, HEIGHT),
                                     pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 220))
            surf.blit(overlay, (0, 0))
            winner = sorted_kaijus[0]
            if winner.is_player:
                title = font_big.render(
                    "YOU ARE THE KAIJU KING!", True, NEON_COLORS[2])
            else:
                title = font_big.render("YOU LOSE!", True,
                                        NEON_COLORS[1])
            surf.blit(title,
                      (WIDTH // 2 - title.get_width() // 2,
                       HEIGHT // 2 - 150))
            txt = font_mid.render(
                f"最高得分: {winner.score}", True, WHITE)
            surf.blit(txt,
                      (WIDTH // 2 - txt.get_width() // 2,
                       HEIGHT // 2))
            again_txt = font_small.render(
                "按 空格键 重新开始", True, (200, 200, 200))
            surf.blit(again_txt,
                      (WIDTH // 2 - again_txt.get_width() // 2,
                       HEIGHT // 2 + 100))

    def _draw_minimap(self, surf):
        map_size = 180
        map_x = WIDTH - map_size - 20
        map_y = HEIGHT - map_size - 20
        pygame.draw.rect(surf, (20, 20, 30),
                         (map_x, map_y, map_size, map_size))
        pygame.draw.rect(surf, (60, 60, 80),
                         (map_x, map_y, map_size, map_size), 2)
        for b in self.buildings:
            if b.alive:
                mx = map_x + int((b.x / CITY_SIZE) * map_size)
                my = map_y + int((b.y / CITY_SIZE) * map_size)
                pygame.draw.rect(surf, (100, 100, 120),
                                 (mx, my, 3, 3))
        for d in self.decoys:
            mx = map_x + int((d.x / CITY_SIZE) * map_size)
            my = map_y + int((d.y / CITY_SIZE) * map_size)
            pygame.draw.circle(surf, d.color, (mx, my), 2)
        for k in self.all_kaijus:
            mx = map_x + int((k.x / CITY_SIZE) * map_size)
            my = map_y + int((k.y / CITY_SIZE) * map_size)
            r = 4 if k.is_player else 3
            if not k.is_player and k.score > self.player.score:
                flash = int(abs(math.sin(
                    pygame.time.get_ticks() / 90)) * 255)
                pygame.draw.circle(surf, (255, flash, flash),
                                   (mx, my), r + 2)
            pygame.draw.circle(surf, k.color, (mx, my), r)


# ===================== 主循环 =====================
async def main():
    game = Game()
    running = True
    while running:
        clock.tick(FPS)
        await asyncio.sleep(0)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                if event.key == pygame.K_SPACE:
                    if game.state == "menu":
                        game.reset()
                        game.state = "playing"
                    elif game.state == "gameover":
                        game.reset()
                        game.state = "playing"
        game.update()
        game.draw(screen)
        pygame.display.flip()

    pygame.mixer.music.stop()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    asyncio.run(main())
