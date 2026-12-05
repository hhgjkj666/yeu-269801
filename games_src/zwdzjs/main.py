# -*- coding: utf-8 -*-
"""
植物大战僵尸（Pygame 精简版）
================================
- 三关挑战，难度逐关递增（僵尸更多、更硬、更快）
- 鼠标拖拽植物卡片到草坪格子完成种植
- 点击掉落的阳光收集阳光；向日葵产阳光，豌豆射手自动攻击，坚果抵挡僵尸

操作说明：
  1. 鼠标按住顶部植物卡片，拖拽到草坪格子上松开即可种植
  2. 点击空中/地上的阳光收集阳光（每颗 +25）
  3. 消灭本关全部僵尸即可进入下一关；僵尸走到最左侧则本关失败
"""

import os
import sys
import random
import math
import pygame

# ------------------------- 基础常量 -------------------------
WIDTH, HEIGHT = 960, 640
FPS = 60

GRID_COLS = 9
GRID_ROWS = 5
GRID_LEFT = 30
GRID_TOP = 110
CELL_W = 100
CELL_H = 100

# 网页版（pygbag）：__file__ 在虚拟文件系统里，abspath 拿不到真实目录，直接用包内相对路径
if sys.platform == "emscripten":
    ASSET_DIR = "assets"
else:
    ASSET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

# 颜色
COL_SKY_TOP = (105, 175, 230)
COL_SKY_BOTTOM = (185, 228, 246)
COL_GRID_A = (124, 179, 66)
COL_GRID_B = (139, 195, 74)
COL_TOPBAR = (46, 82, 34)
COL_CARD = (58, 96, 44)
COL_CARD_EDGE = (230, 220, 160)
COL_SUN = (255, 221, 74)
COL_TEXT = (255, 255, 255)
COL_DARK = (40, 40, 40)

# 植物配置
PLANT_DEFS = {
    "sunflower": {
        "label": "向日葵", "cost": 50, "hp": 80, "cooldown": 5.0,
        "img": "sunflower.png", "size": (78, 78), "produce": 8.0,
    },
    "peashooter": {
        "label": "豌豆射手", "cost": 100, "hp": 100, "cooldown": 5.0,
        "img": "peashooter.png", "size": (82, 82), "shoot": 1.4,
    },
    "wallnut": {
        "label": "坚果", "cost": 50, "hp": 400, "cooldown": 10.0,
        "img": "wallnut.png", "size": (80, 90),
    },
}
CARD_ORDER = ["sunflower", "peashooter", "wallnut"]

# 僵尸配置
ZOMBIE_DEFS = {
    "normal": {"label": "普通僵尸", "hp": 100, "speed": 16, "damage": 25,
               "img": "zombie_normal.png", "size": (66, 115)},
    "cone":   {"label": "路障僵尸", "hp": 230, "speed": 14, "damage": 25,
               "img": "zombie_cone.png", "size": (66, 118)},
    "bucket": {"label": "铁桶僵尸", "hp": 380, "speed": 13, "damage": 25,
               "img": "zombie_bucket.png", "size": (68, 120)},
}

# 三关：僵尸组成、出怪间隔(秒)、开局延迟、速度倍率
LEVELS = [
    {"spawns": [("normal", 6)], "interval": 7.0, "delay": 3.0, "speed_mult": 1.00},
    {"spawns": [("normal", 5), ("cone", 4)], "interval": 5.5, "delay": 2.5, "speed_mult": 1.10},
    {"spawns": [("normal", 4), ("cone", 4), ("bucket", 4)], "interval": 4.3, "delay": 2.0, "speed_mult": 1.25},
]


# ------------------------- 工具函数 -------------------------
import os
import asyncio
def get_font(size, bold=False):
    # Windows黑体绝对路径
    font_path = r"C:\Windows\Fonts\simhei.ttf"
    try:
        f = pygame.font.Font(font_path, size)
    except:
        # 黑体失败就试微软雅黑
        font_path = r"C:\Windows\Fonts\msyh.ttc"
        try:
            f = pygame.font.Font(font_path, size)
        except:
            f = pygame.font.Font(pygame.font.get_default_font(), size)
    if bold:
        f.set_bold(True)
    return f





def ease_out_back(t):
    """回弹缓动，用于植物种下去的弹跳动画。"""
    t = max(0.0, min(1.0, t))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def cell_center(col, row):
    return (GRID_LEFT + col * CELL_W + CELL_W // 2,
            GRID_TOP + row * CELL_H + CELL_H // 2)


def point_to_cell(x, y):
    if not (GRID_LEFT <= x < GRID_LEFT + GRID_COLS * CELL_W):
        return None
    if not (GRID_TOP <= y < GRID_TOP + GRID_ROWS * CELL_H):
        return None
    col = (x - GRID_LEFT) // CELL_W
    row = (y - GRID_TOP) // CELL_H
    return col, row


# ------------------------- 资源加载 -------------------------
class Assets:
    def __init__(self):
        self.plant_imgs = {}
        self.zombie_imgs = {}
        self.zombie_white = {}  # 受击白闪剪影

        for key, defn in PLANT_DEFS.items():
            im = pygame.image.load(os.path.join(ASSET_DIR, defn["img"])).convert_alpha()
            im = pygame.transform.smoothscale(im, defn["size"])
            self.plant_imgs[key] = im

        for key, defn in ZOMBIE_DEFS.items():
            im = pygame.image.load(os.path.join(ASSET_DIR, defn["img"])).convert_alpha()
            im = pygame.transform.smoothscale(im, defn["size"])
            self.zombie_imgs[key] = im
            mask = pygame.mask.from_surface(im)
            self.zombie_white[key] = mask.to_surface(
                setcolor=(255, 255, 255, 210), unsetcolor=(0, 0, 0, 0))


# ------------------------- 阳光 -------------------------
class Sun:
    def __init__(self, x, y, target_y=None, value=25):
        self.x = x
        self.y = y
        self.value = value
        self.r = 22
        self.vy = 42
        self.target_y = target_y if target_y is not None else y
        self.life = 9.0
        self.collected = False
        self.done = False
        self.t = random.random() * 6.28
        self.rect = pygame.Rect(x - self.r, y - self.r, self.r * 2, self.r * 2)

    def update(self, dt):
        self.t += dt
        if self.collected:
            # 飞向左上角阳光计数器
            tx, ty = 70, 48
            self.x += (tx - self.x) * min(1, dt * 6)
            self.y += (ty - self.y) * min(1, dt * 6)
            if abs(self.x - tx) < 12 and abs(self.y - ty) < 12:
                self.done = True
        else:
            if self.y < self.target_y:
                self.y += self.vy * dt
            else:
                self.life -= dt
        self.rect.center = (self.x, self.y)

    def draw(self, surf):
        pulse = 1 + 0.08 * math.sin(self.t * 4)
        r = int(self.r * pulse)
        glow = pygame.Surface((r * 2 + 16, r * 2 + 16), pygame.SRCALPHA)
        pygame.draw.circle(glow, (255, 236, 130, 90), (r + 8, r + 8), r + 6)
        surf.blit(glow, (self.x - r - 8, self.y - r - 8))
        pygame.draw.circle(surf, COL_SUN, (self.x, self.y), r)
        pygame.draw.circle(surf, (255, 244, 180),
                           (self.x - r // 3, self.y - r // 3), r // 2)


# ------------------------- 豌豆子弹 -------------------------
class Pea:
    def __init__(self, x, y, row, damage=20):
        self.x, self.y, self.row, self.damage = x, y, row, damage
        self.speed = 320
        self.alive = True
        self.r = 9

    def update(self, dt):
        self.x += self.speed * dt

    def draw(self, surf):
        pygame.draw.circle(surf, (76, 175, 80), (int(self.x), int(self.y)), self.r)
        pygame.draw.circle(surf, (165, 214, 105),
                           (int(self.x) - 3, int(self.y) - 3), 3)


# ------------------------- 植物 -------------------------
class Plant:
    def __init__(self, ptype, col, row, assets):
        self.type = ptype
        self.defn = PLANT_DEFS[ptype]
        self.col, self.row = col, row
        self.x, self.y = cell_center(col, row)
        self.hp = self.defn["hp"]
        self.max_hp = self.defn["hp"]
        self.assets = assets
        self.timer = 0.0
        self.born = 0.0
        self.wobble = random.random() * 6.28
        self.alive = True

    def update(self, dt, game):
        self.born += dt
        self.wobble += dt
        self.timer += dt

        if self.type == "sunflower":
            if self.timer >= self.defn["produce"]:
                self.timer = 0
                game.spawn_sun(self.x + random.randint(-20, 20), self.y - 10, drop=True)
        elif self.type == "peashooter":
            if game.zombie_in_row(self.row) and self.timer >= self.defn["shoot"]:
                self.timer = 0
                game.peas.append(Pea(self.x + 28, self.y - 8, self.row))

    def draw(self, surf, now):
        img = self.assets.plant_imgs[self.type]
        scale = ease_out_back(self.born / 0.28)
        w, h = img.get_size()
        draw_w, draw_h = max(1, int(w * scale)), max(1, int(h * scale))
        im = pygame.transform.smoothscale(img, (draw_w, draw_h))
        offset_y = 0 if self.type == "wallnut" else int(2 * math.sin(self.wobble * 2))
        rect = im.get_rect(center=(self.x, self.y + offset_y))
        surf.blit(im, rect)

        if self.hp < self.max_hp:
            bar_w = 60
            ratio = max(0, self.hp / self.max_hp)
            pygame.draw.rect(surf, (60, 60, 60),
                             (self.x - bar_w // 2, self.y - 52, bar_w, 6))
            pygame.draw.rect(surf, (90, 200, 90),
                             (self.x - bar_w // 2, self.y - 52, int(bar_w * ratio), 6))


# ------------------------- 僵尸 -------------------------
class Zombie:
    def __init__(self, ztype, row, speed_mult, assets):
        self.type = ztype
        self.defn = ZOMBIE_DEFS[ztype]
        self.row = row
        self.assets = assets
        self.hp = self.defn["hp"]
        self.max_hp = self.defn["hp"]
        self.speed = self.defn["speed"] * speed_mult
        self.damage = self.defn["damage"]
        self.x = WIDTH + 40
        self.y = GRID_TOP + row * CELL_H + CELL_H // 2
        self.eating = False
        self.flash = 0.0
        self.t = random.random() * 6.28
        self.attack_timer = 0.0
        self.alive = True

    def update(self, dt, game):
        self.t += dt
        if self.flash > 0:
            self.flash -= dt

        target = game.plant_at_row_front(self.row, self.x)
        self.eating = target is not None
        if self.eating:
            self.attack_timer += dt
            if self.attack_timer >= 1.0:
                self.attack_timer -= 1.0
                target.hp -= self.damage
                if target.hp <= 0:
                    target.alive = False
        else:
            self.x -= self.speed * dt

    def hit(self, dmg):
        self.hp -= dmg
        self.flash = 0.12
        if self.hp <= 0:
            self.alive = False

    def draw(self, surf):
        img = self.assets.zombie_imgs[self.type]
        bob = int(4 * math.sin(self.t * 6))
        angle = 3 * math.sin(self.t * 3)
        im = pygame.transform.rotate(img, angle)
        rect = im.get_rect(center=(self.x, self.y + bob))
        if self.flash > 0:
            white = pygame.transform.rotate(self.assets.zombie_white[self.type], angle)
            surf.blit(white, white.get_rect(center=(self.x, self.y + bob)))
        surf.blit(im, rect)

        if self.hp < self.max_hp:
            bar_w = 56
            ratio = max(0, self.hp / self.max_hp)
            pygame.draw.rect(surf, (50, 50, 50),
                             (self.x - bar_w // 2, self.y - 78, bar_w, 7))
            if ratio > 0.5:
                col = (90, 200, 90)
            elif ratio > 0.25:
                col = (230, 180, 60)
            else:
                col = (220, 70, 70)
            pygame.draw.rect(surf, col,
                             (self.x - bar_w // 2, self.y - 78, int(bar_w * ratio), 7))


# ------------------------- 游戏主类 -------------------------
class Game:
    CARD_X0 = 150
    CARD_Y = 18
    CARD_W, CARD_H, CARD_GAP = 72, 72, 14

    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("植物大战僵尸 · 三关挑战")
        self.clock = pygame.time.Clock()
        self.assets = Assets()

        self.font_s = get_font(18)
        self.font_m = get_font(26, bold=True)
        self.font_l = get_font(46, bold=True)
        self.font_xl = get_font(60, bold=True)

        self.state = "menu"  # menu / playing / clear / win / lose
        self.level_idx = 0
        self.dragging = None
        self.mouse_pos = (0, 0)
        self.clear_timer = 0.0
        self.clouds = [
            {"x": 100, "y": 42, "vx": 8},
            {"x": 420, "y": 62, "vx": 5},
            {"x": 720, "y": 32, "vx": 6},
        ]
        self.reset_level(0)
        self.state = "menu"

    # ---------- 关卡初始化 ----------
    def reset_level(self, idx):
        self.level_idx = idx
        cfg = LEVELS[idx]
        self.sun = 150
        self.plants = [[None] * GRID_COLS for _ in range(GRID_ROWS)]
        self.zombies = []
        self.peas = []
        self.suns = []

        queue = []
        for ztype, count in cfg["spawns"]:
            queue += [ztype] * count
        random.shuffle(queue)
        self.spawn_queue = queue
        self.spawn_timer = cfg["delay"]
        self.interval = cfg["interval"]
        self.speed_mult = cfg["speed_mult"]
        self.natural_sun_timer = 5.0
        self.card_cd = {k: -99.0 for k in PLANT_DEFS}
        self.elapsed = 0.0
        self.dragging = None
        self.state = "playing"

    # ---------- 辅助查询 ----------
    def cell_free(self, col, row):
        return (0 <= col < GRID_COLS and 0 <= row < GRID_ROWS
                and self.plants[row][col] is None)

    def zombie_in_row(self, row):
        return any(z.alive and z.row == row and z.x > GRID_LEFT for z in self.zombies)

    def plant_at_row_front(self, row, x):
        best, best_dist = None, 999.0
        for c in range(GRID_COLS):
            p = self.plants[row][c]
            if p and p.alive:
                dist = x - p.x
                if 0 < dist < 45 and dist < best_dist:
                    best, best_dist = p, dist
        return best

    def spawn_sun(self, x, y, drop=True):
        ty = random.randint(GRID_TOP + 40, GRID_TOP + GRID_ROWS * CELL_H - 30) if drop else y
        self.suns.append(Sun(x, y, target_y=ty))

    def card_rect(self, i):
        return pygame.Rect(self.CARD_X0 + i * (self.CARD_W + self.CARD_GAP),
                           self.CARD_Y, self.CARD_W, self.CARD_H)

    def card_at(self, mx, my):
        for i, key in enumerate(CARD_ORDER):
            if self.card_rect(i).collidepoint(mx, my):
                return key
        return None

    # ---------- 事件 ----------
    def handle_event(self, e):
        if e.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            mx, my = e.pos
            if self.state == "menu":
                self.reset_level(0)
                return
            if self.state == "win":
                self.reset_level(0)
                return
            if self.state == "lose":
                self.reset_level(self.level_idx)
                return
            if self.state != "playing":
                return

            # 1) 优先收集阳光
            for s in self.suns:
                if not s.collected and s.rect.collidepoint(mx, my):
                    s.collected = True
                    return

            # 2) 按住卡片开始拖拽
            card = self.card_at(mx, my)
            if card:
                defn = PLANT_DEFS[card]
                cd_ok = self.elapsed - self.card_cd[card] >= defn["cooldown"]
                if self.sun >= defn["cost"] and cd_ok:
                    self.dragging = card

        if e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            if self.dragging and self.state == "playing":
                mx, my = e.pos
                cell = point_to_cell(mx, my)
                if cell:
                    col, row = cell
                    defn = PLANT_DEFS[self.dragging]
                    if self.cell_free(col, row) and self.sun >= defn["cost"]:
                        self.sun -= defn["cost"]
                        self.plants[row][col] = Plant(self.dragging, col, row, self.assets)
                        self.card_cd[self.dragging] = self.elapsed
                self.dragging = None

        if e.type == pygame.MOUSEMOTION:
            self.mouse_pos = e.pos

    # ---------- 更新 ----------
    def update(self, dt):
        # 云朵始终飘动
        for cloud in self.clouds:
            cloud["x"] += cloud["vx"] * dt
            if cloud["x"] > WIDTH + 80:
                cloud["x"] = -80

        if self.state == "clear":
            self.clear_timer -= dt
            if self.clear_timer <= 0:
                self.reset_level(self.level_idx + 1)
            return

        if self.state != "playing":
            return

        self.elapsed += dt

        # 自然掉落阳光
        self.natural_sun_timer -= dt
        if self.natural_sun_timer <= 0:
            self.natural_sun_timer = random.uniform(6, 8)
            x = random.randint(GRID_LEFT + 40, GRID_LEFT + GRID_COLS * CELL_W - 40)
            self.spawn_sun(x, GRID_TOP - 20, drop=True)

        # 按队列出怪
        if self.spawn_queue:
            self.spawn_timer -= dt
            if self.spawn_timer <= 0:
                self.spawn_timer = self.interval
                ztype = self.spawn_queue.pop(0)
                row = random.randint(0, GRID_ROWS - 1)
                self.zombies.append(Zombie(ztype, row, self.speed_mult, self.assets))

        # 植物行为
        for row in self.plants:
            for p in row:
                if p and p.alive:
                    p.update(dt, self)
        for r in range(GRID_ROWS):
            for c in range(GRID_COLS):
                p = self.plants[r][c]
                if p and not p.alive:
                    self.plants[r][c] = None

        # 豌豆移动与命中
        for pea in self.peas:
            pea.update(dt)
            for z in self.zombies:
                if z.alive and z.row == pea.row and abs(pea.x - z.x) < 30:
                    z.hit(pea.damage)
                    pea.alive = False
                    break
        self.peas = [p for p in self.peas if p.alive and p.x < WIDTH + 20]

        # 僵尸移动与失败判定
        for z in self.zombies:
            if z.alive:
                z.update(dt, self)
                if z.x < GRID_LEFT - 20:
                    self.state = "lose"
        self.zombies = [z for z in self.zombies if z.alive]

        # 阳光收集与过期
        for s in self.suns:
            s.update(dt)
            if s.done:
                self.sun += s.value
        self.suns = [s for s in self.suns if not s.done and s.life > 0]

        # 过关判定
        if not self.spawn_queue and not self.zombies:
            if self.level_idx >= len(LEVELS) - 1:
                self.state = "win"
            else:
                self.state = "clear"
                self.clear_timer = 2.5

    # ---------- 绘制 ----------
    def draw_background(self):
        # 先全屏打底草地绿，避免格子外露出黑边
        self.screen.fill(COL_GRID_B)
        for y in range(GRID_TOP):
            ratio = y / GRID_TOP
            c = tuple(int(COL_SKY_TOP[i] + (COL_SKY_BOTTOM[i] - COL_SKY_TOP[i]) * ratio)
                      for i in range(3))
            pygame.draw.line(self.screen, c, (0, y), (WIDTH, y))
        # 草坪区域整体打底
        pygame.draw.rect(self.screen, COL_GRID_B,
                         (0, GRID_TOP, WIDTH, HEIGHT - GRID_TOP))

        # 云朵
        for cloud in self.clouds:
            cx, cy = int(cloud["x"]), int(cloud["y"])
            pygame.draw.ellipse(self.screen, (255, 255, 255, 220), (cx, cy, 90, 34))
            pygame.draw.ellipse(self.screen, (255, 255, 255, 220), (cx + 25, cy - 12, 60, 34))
            pygame.draw.ellipse(self.screen, (255, 255, 255, 220), (cx + 50, cy, 70, 30))

        # 草坪格子
        for r in range(GRID_ROWS):
            for c in range(GRID_COLS):
                col = COL_GRID_A if (r + c) % 2 == 0 else COL_GRID_B
                pygame.draw.rect(self.screen, col,
                                 (GRID_LEFT + c * CELL_W, GRID_TOP + r * CELL_H,
                                  CELL_W, CELL_H))

    def draw_topbar(self):
        pygame.draw.rect(self.screen, COL_TOPBAR, (0, 0, WIDTH, 96))

        # 阳光计数
        pygame.draw.circle(self.screen, COL_SUN, (70, 48), 24)
        pygame.draw.circle(self.screen, (255, 244, 180), (62, 42), 8)
        txt = self.font_m.render(str(self.sun), True, COL_DARK)
        self.screen.blit(txt, (105, 36))

        # 植物卡片
        for i, key in enumerate(CARD_ORDER):
            rect = self.card_rect(i)
            defn = PLANT_DEFS[key]
            cd_left = max(0.0, defn["cooldown"] - (self.elapsed - self.card_cd[key]))
            affordable = self.sun >= defn["cost"]

            pygame.draw.rect(self.screen, COL_CARD, rect, border_radius=10)
            pygame.draw.rect(self.screen, COL_CARD_EDGE, rect, 2, border_radius=10)
            img = self.assets.plant_imgs[key]
            self.screen.blit(img, img.get_rect(center=rect.center))

            price_color = COL_SUN if affordable else (150, 150, 150)
            price = self.font_s.render(str(defn["cost"]), True, price_color)
            self.screen.blit(price, (rect.x + 8, rect.bottom - 24))

            if cd_left > 0:
                ratio = cd_left / defn["cooldown"]
                mask_h = int(rect.height * ratio)
                overlay = pygame.Surface((rect.width, mask_h), pygame.SRCALPHA)
                overlay.fill((0, 0, 0, 150))
                self.screen.blit(overlay, (rect.x, rect.y))
            if not affordable:
                gray = pygame.Surface(rect.size, pygame.SRCALPHA)
                gray.fill((0, 0, 0, 90))
                self.screen.blit(gray, rect)

        # 关卡与剩余僵尸
        info = self.font_s.render(f"第 {self.level_idx + 1} / {len(LEVELS)} 关", True, COL_TEXT)
        self.screen.blit(info, (WIDTH - 160, 20))
        remain = self.font_s.render(f"剩余僵尸 {len(self.spawn_queue) + len(self.zombies)}",
                                    True, COL_TEXT)
        self.screen.blit(remain, (WIDTH - 160, 48))

    def draw_dragging(self):
        if not self.dragging:
            return
        mx, my = self.mouse_pos
        cell = point_to_cell(mx, my)
        if cell and self.cell_free(*cell):
            col, row = cell
            highlight = pygame.Surface((CELL_W, CELL_H), pygame.SRCALPHA)
            highlight.fill((255, 255, 255, 80))
            self.screen.blit(highlight,
                             (GRID_LEFT + col * CELL_W, GRID_TOP + row * CELL_H))
        im = self.assets.plant_imgs[self.dragging].copy()
        im.set_alpha(180)
        self.screen.blit(im, im.get_rect(center=(mx, my)))

    def draw_overlay(self):
        if self.state == "menu":
            veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            veil.fill((0, 0, 0, 130))
            self.screen.blit(veil, (0, 0))
            title = self.font_xl.render("植物大战僵尸", True, (255, 235, 130))
            self.screen.blit(title, title.get_rect(center=(WIDTH // 2, 230)))
            sub = self.font_m.render("三关挑战 · 拖拽卡片种植植物", True, COL_TEXT)
            self.screen.blit(sub, sub.get_rect(center=(WIDTH // 2, 310)))
            tip = self.font_s.render("点击任意位置开始游戏", True, (220, 240, 200))
            self.screen.blit(tip, tip.get_rect(center=(WIDTH // 2, 380)))

        elif self.state == "clear":
            veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            veil.fill((0, 0, 0, 110))
            self.screen.blit(veil, (0, 0))
            text = self.font_l.render(f"第 {self.level_idx + 1} 关通过！", True, (255, 235, 130))
            self.screen.blit(text, text.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 20)))
            tip = self.font_s.render("准备迎接下一波僵尸…", True, COL_TEXT)
            self.screen.blit(tip, tip.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 40)))

        elif self.state == "win":
            veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            veil.fill((0, 0, 0, 140))
            self.screen.blit(veil, (0, 0))
            text = self.font_l.render("恭喜通关全部三关！", True, (255, 235, 130))
            self.screen.blit(text, text.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 30)))
            tip = self.font_s.render("点击任意位置重新开始", True, COL_TEXT)
            self.screen.blit(tip, tip.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 30)))

        elif self.state == "lose":
            veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            veil.fill((0, 0, 0, 150))
            self.screen.blit(veil, (0, 0))
            text = self.font_l.render("僵尸闯入了你的院子…", True, (255, 120, 120))
            self.screen.blit(text, text.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 30)))
            tip = self.font_s.render("点击任意位置重试本关", True, COL_TEXT)
            self.screen.blit(tip, tip.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 30)))

    def draw(self):
        self.draw_background()
        for row in self.plants:
            for p in row:
                if p:
                    p.draw(self.screen, self.elapsed)
        for s in self.suns:
            s.draw(self.screen)
        for pea in self.peas:
            pea.draw(self.screen)
        for z in self.zombies:
            z.draw(self.screen)
        self.draw_topbar()
        self.draw_dragging()
        self.draw_overlay()

    # ---------- 主循环 ----------
    async def run(self):
        while True:
            dt = min(self.clock.tick(FPS) / 1000, 0.05)
            await asyncio.sleep(0)
            for e in pygame.event.get():
                self.handle_event(e)
            self.update(dt)
            self.draw()
            pygame.display.flip()


async def main():
    game = Game()
    await game.run()


if __name__ == "__main__":
    asyncio.run(main())
