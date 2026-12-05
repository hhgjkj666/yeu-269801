
import pygame
import random
import math

pygame.init()

W, H = 900, 600
screen = pygame.display.set_mode((W, H))
pygame.display.set_caption("霓虹追击")
clock = pygame.time.Clock()

import os, sys
import asyncio

def _find_cn_font():
    candidates = []
    if sys.platform.startswith("win"):
        winfont = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts")
        candidates = [
            os.path.join(winfont, "msyh.ttc"),    # 微软雅黑
            os.path.join(winfont, "msyh.ttf"),
            os.path.join(winfont, "simhei.ttf"),   # 黑体
            os.path.join(winfont, "simsun.ttc"),   # 宋体
        ]
    elif sys.platform == "darwin":
        candidates = [
            "/System/Library/Fonts/PingFang.ttc",
            "/System/Library/Fonts/STHeiti Light.ttc",
            "/Library/Fonts/Arial Unicode.ttf",
        ]
    else:
        candidates = [
            "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/arphic/uming.ttc",
        ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return None

_CN_FONT_PATH = _find_cn_font()

def get_font(size, bold=False):
    # 优先用系统中文字体文件（最稳，打包成 exe 也不丢字体）
    if _CN_FONT_PATH:
        try:
            return pygame.font.Font(_CN_FONT_PATH, size)
        except Exception:
            pass
    # 兜底：用英文字体名找中文字体
    for name in ("microsoftyahei", "msyh", "simhei", "notosanscjk", "wenquanyimicrohei"):
        try:
            f = pygame.font.SysFont(name, size, bold)
            if f and f.get_name().lower() != "freesansbold":
                return f
        except Exception:
            pass
    return pygame.font.SysFont(None, size, bold)

# 颜色
BG_TOP = (10, 12, 28)
BG_BOT = (28, 16, 48)
CYAN = (120, 240, 255)
BLUE = (80, 140, 255)
YELLOW = (255, 230, 120)
RED = (255, 90, 120)
GREEN = (140, 255, 170)
PINK = (255, 180, 210)
ORANGE = (255,160,60)
PURPLE = (200,120,255)
WHITE = (255,255,255)


class Player:
    def __init__(self):
        self.x = W / 2
        self.y = H / 2
        self.base_r = 16
        self.r = self.base_r
        self.base_speed = 8.5
        self.speed = self.base_speed
        self.trail = []
        self.pulse = 0
        self.grow_timer = 0
        self.blink = 0
        self.shield = 0
        self.speed_boost = 0

    def update(self, mx, my):
        dx = mx - self.x
        dy = my - self.y
        d = math.hypot(dx, dy)
        if d > 3:
            self.x += dx / d * self.speed
            self.y += dy / d * self.speed
        self.x = max(self.r, min(W - self.r, self.x))
        self.y = max(self.r, min(H - self.r, self.y))
        self.trail.append((self.x, self.y))
        if len(self.trail) > 22:
            self.trail.pop(0)
        self.pulse += 0.15
        self.blink += 1

        if self.grow_timer > 0:
            self.grow_timer -= 1
            self.r = min(self.base_r * 2.4, self.r + 0.24)
        else:
            self.r = max(self.base_r, self.r - 0.12)

        if self.shield > 0:
            self.shield -= 1
        if self.speed_boost > 0:
            self.speed_boost -= 1
            self.speed = self.base_speed * 1.6
        else:
            self.speed = self.base_speed

    def draw(self, surf):
        for i, (tx, ty) in enumerate(self.trail):
            a = i / len(self.trail)
            c = (int(CYAN[0] * a), int(CYAN[1] * a), int(CYAN[2] * a))
            pygame.draw.circle(surf, c, (int(tx), int(ty)), int(self.r * a * 0.7))

        body_r = int(self.r)
        if self.shield > 0:
            pygame.draw.circle(surf, PURPLE, (int(self.x), int(self.y)), body_r + 7, 3)
        pygame.draw.circle(surf, CYAN, (int(self.x), int(self.y)), body_r + 3, 2)
        pygame.draw.circle(surf, WHITE, (int(self.x), int(self.y)), body_r)

        eye_r = max(2, int(self.r * 0.18))
        eye_off = max(3, int(self.r * 0.35))
        pygame.draw.circle(surf, BLUE, (int(self.x - eye_off), int(self.y - 2)), eye_r + 2)
        pygame.draw.circle(surf, BLUE, (int(self.x + eye_off), int(self.y - 2)), eye_r + 2)

        if self.blink % 180 < 6:
            pygame.draw.line(surf, (50, 100, 200), (self.x - eye_off - 2, self.y - 2), (self.x - eye_off + 2, self.y - 2), 2)
            pygame.draw.line(surf, (50, 100, 200), (self.x + eye_off - 2, self.y - 2), (self.x + eye_off + 2, self.y - 2), 2)
        else:
            pygame.draw.circle(surf, (0, 0, 0), (int(self.x - eye_off), int(self.y - 2)), eye_r)
            pygame.draw.circle(surf, (0, 0, 0), (int(self.x + eye_off), int(self.y - 2)), eye_r)

        pygame.draw.circle(surf, PINK, (int(self.x - eye_off - 4), int(self.y + 4)), max(1, int(self.r * 0.12)))
        pygame.draw.circle(surf, PINK, (int(self.x + eye_off + 4), int(self.y + 4)), max(1, int(self.r * 0.12)))
        pygame.draw.circle(surf, CYAN, (int(self.x), int(self.y + self.r - 4)), max(2, int(self.r * 0.35)))

    def collide(self, ox, oy, orad):
        return math.hypot(self.x - ox, self.y - oy) < self.r + orad

    def eat_grow(self):
        self.grow_timer = 45


class EnergyRing:
    def __init__(self):
        self.x = random.randint(60, W - 60)
        self.y = random.randint(60, H - 60)
        self.r = 14
        self.phase = random.random() * math.pi * 2

    def update(self):
        self.phase += 0.08

    def draw(self, surf):
        s = 1 + math.sin(self.phase) * 0.25
        pygame.draw.circle(surf, BLUE, (int(self.x), int(self.y)), int(self.r * s), 4)
        pygame.draw.circle(surf, CYAN, (int(self.x), int(self.y)), int(self.r * s * 0.5), 2)

    def collide(self, px, py, pr):
        return math.hypot(self.x - px, self.y - py) < self.r + pr


class PowerUp:
    types = ["shield", "speed", "bomb"]
    def __init__(self):
        self.x = random.randint(60, W - 60)
        self.y = random.randint(60, H - 60)
        self.kind = random.choice(PowerUp.types)
        self.r = 16
        self.phase = 0
        # 修复：定义color属性
        if self.kind == "shield":
            self.color = PURPLE
        elif self.kind == "speed":
            self.color = ORANGE
        else:
            self.color = GREEN

    def update(self):
        self.phase += 0.12

    def draw(self, surf):
        s = 1 + math.sin(self.phase)*0.2
        pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), int(self.r*s), 3)
        pygame.draw.circle(surf, WHITE, (int(self.x), int(self.y)), int(self.r*0.4))

    def collide(self, px, py, pr):
        return math.hypot(self.x - px, self.y - py) < self.r + pr


class Enemy:
    def __init__(self, mode="chase"):
        self.mode = mode
        if mode == "chase":
            self.x = random.choice([-40, W + 40])
            self.y = random.randint(40, H - 40)
            self.size = 26
            self.speed = 2.1
        elif mode == "dash":
            self.x = random.choice([-40, W + 40])
            self.y = random.randint(40, H - 40)
            self.size = 22
            self.speed = 4.2
            self.dash_cd = 0
        elif mode == "patrol":
            self.x = random.randint(80, W-80)
            self.y = random.randint(80, H-80)
            self.size = 30
            self.speed = 1.4
            self.patrol_angle = random.random()*math.pi*2
        self.angle = 0

    def update(self, tx, ty):
        if self.mode == "chase":
            dx = tx - self.x
            dy = ty - self.y
            d = math.hypot(dx, dy)
            if d > 1:
                self.x += dx / d * self.speed
                self.y += dy / d * self.speed
                self.angle = math.atan2(dy, dx)
        elif self.mode == "dash":
            dx = tx - self.x
            dy = ty - self.y
            d = math.hypot(dx, dy)
            self.dash_cd -=1
            if d>1:
                self.angle = math.atan2(dy, dx)
                if self.dash_cd <=0 and d<300:
                    self.x += math.cos(self.angle)*self.speed*3
                    self.y += math.sin(self.angle)*self.speed*3
                    self.dash_cd = 70
                else:
                    self.x += dx/d * self.speed*0.5
                    self.y += dy/d * self.speed*0.5
        elif self.mode == "patrol":
            self.patrol_angle += 0.025
            self.x += math.cos(self.patrol_angle)*self.speed
            self.y += math.sin(self.patrol_angle)*self.speed
            if self.x<40 or self.x>W-40: self.patrol_angle = math.pi - self.patrol_angle
            if self.y<40 or self.y>H-40: self.patrol_angle = -self.patrol_angle

    def draw(self, surf):
        cx = self.x
        cy = self.y
        if self.mode == "chase":
            pygame.draw.circle(surf, RED, (int(cx), int(cy)), int(self.size * 0.9), 3)
            pts = []
            for i in range(3):
                a = self.angle + i * (math.pi * 2 / 3)
                pts.append((cx + math.cos(a) * self.size * 0.6, cy + math.sin(a) * self.size * 0.6))
            pygame.draw.polygon(surf, RED, pts)
        elif self.mode == "dash":
            pygame.draw.circle(surf, ORANGE, (int(cx), int(cy)), int(self.size * 0.9), 3)
            pts = []
            for i in range(4):
                a = self.angle + i * (math.pi * 2 / 4)
                pts.append((cx + math.cos(a) * self.size * 0.6, cy + math.sin(a) * self.size * 0.6))
            pygame.draw.polygon(surf, ORANGE, pts)
        elif self.mode == "patrol":
            pygame.draw.circle(surf, PURPLE, (int(cx), int(cy)), int(self.size * 0.9), 3)
            pygame.draw.circle(surf, PURPLE, (int(cx), int(cy)), int(self.size * 0.5))

    def collide(self, px, py, pr):
        return math.hypot(px - self.x, py - self.y) < pr + self.size * 0.55


class Particle:
    def __init__(self, x, y, color):
        self.x = x
        self.y = y
        self.vx = random.uniform(-5, 5)
        self.vy = random.uniform(-5, 5)
        self.life = 40
        self.color = color

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vx *= 0.91
        self.vy *= 0.91
        self.life -= 1

    def draw(self, surf):
        a = max(0, self.life / 40)
        c = (int(self.color[0] * a), int(self.color[1] * a), int(self.color[2] * a))
        pygame.draw.circle(surf, c, (int(self.x), int(self.y)), int(4 * a))


class Shockwave:
    def __init__(self, x, y, color=RED):
        self.x = x
        self.y = y
        self.r = 20
        self.max_r = 280
        self.life = 40
        self.color = color

    def update(self):
        self.r += (self.max_r - self.r) * 0.09
        self.life -= 1

    def draw(self, surf):
        a = max(0, self.life / 40)
        pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), int(self.r), int(6 * a))


class DeathRay:
    def __init__(self):
        self.life = 35

    def update(self):
        self.life -= 1

    def draw(self, surf):
        a = max(0, self.life / 35)
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        overlay.fill((int(255 * a * 0.3), 0, 0, int(255 * a * 0.5)))
        surf.blit(overlay, (0, 0))
        for _ in range(12):
            gx = random.randint(0, W)
            gy = random.randint(0, H)
            gw = random.randint(60, 240)
            gh = random.randint(6, 20)
            pygame.draw.rect(surf, WHITE, (gx, gy, gw, gh))


def reset():
    player = Player()
    rings = [EnergyRing() for _ in range(6)]
    powerups = []
    enemies = [Enemy("chase") for _ in range(3)]
    particles = []
    score = 0
    combo = 0
    combo_multi = 1.0
    over = False
    paused = False
    shake = 0
    shockwaves = []
    death_rays = []
    death_timer = 0
    return player, rings, powerups, enemies, particles, score, combo, combo_multi, over, paused, shake, shockwaves, death_rays, death_timer


player, rings, powerups, enemies, particles, score, combo, combo_multi, game_over, paused, shake, shockwaves, death_rays, death_timer = reset()
high_score = 0
run = True


async def _pygbag_loop():
    global _, combo, combo_multi, death_rays, death_timer, enemies, game_over, high_score, p, particles, paused, player, powerups, rings, run, score, shake, shockwaves
    while run:
        for y in range(H):
            ratio = y / H
            r = int(BG_TOP[0] * (1 - ratio) + BG_BOT[0] * ratio)
            g = int(BG_TOP[1] * (1 - ratio) + BG_BOT[1] * ratio)
            b = int(BG_TOP[2] * (1 - ratio) + BG_BOT[2] * ratio)
            pygame.draw.line(screen, (r, g, b), (0, y), (W, y))

        mx, my = pygame.mouse.get_pos()

        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                run = False
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_SPACE and game_over:
                    if score > high_score:
                        high_score = score
                    player, rings, powerups, enemies, particles, score, combo, combo_multi, game_over, paused, shake, shockwaves, death_rays, death_timer = reset()
                if e.key == pygame.K_p and not game_over:
                    paused = not paused

        if not game_over and not paused:
            player.update(mx, my)
            for r in rings:
                r.update()
            for pu in powerups:
                pu.update()
            for en in enemies:
                en.update(player.x, player.y)
            for p in particles:
                p.update()
            particles = [p for p in particles if p.life > 0]

            new_rings = []
            for r in rings:
                if player.collide(r.x, r.y, r.r):
                    add = int(20 * combo_multi)
                    score += add
                    combo += 1
                    combo_multi = min(3.0, 1.0 + combo * 0.08)
                    player.eat_grow()
                    for _ in range(18):
                        particles.append(Particle(r.x, r.y, CYAN))
                else:
                    new_rings.append(r)
            rings = new_rings
            while len(rings) < 6:
                rings.append(EnergyRing())

            new_pu = []
            for pu in powerups:
                if player.collide(pu.x, pu.y, pu.r):
                    if pu.kind == "shield":
                        player.shield = 180
                    elif pu.kind == "speed":
                        player.speed_boost = 180
                    elif pu.kind == "bomb":
                        shockwaves.append(Shockwave(player.x, player.y, GREEN))
                        for en in enemies[:]:
                            for _ in range(25):
                                particles.append(Particle(en.x, en.y, RED))
                        enemies.clear()
                    for _ in range(22):
                        particles.append(Particle(pu.x, pu.y, pu.color))
                else:
                    new_pu.append(pu)
            powerups = new_pu
            if random.random() < 0.008 and len(powerups) < 2:
                powerups.append(PowerUp())

            new_enemy_list = []
            for en in enemies:
                if en.collide(player.x, player.y, player.r):
                    if player.shield > 0:
                        player.shield = max(0, player.shield - 60)
                        score += 50
                        combo += 2
                        shockwaves.append(Shockwave(en.x, en.y, PURPLE))
                        for _ in range(30):
                            particles.append(Particle(en.x, en.y, RED))
                    else:
                        game_over = True
                        shake = 28
                        shockwaves.append(Shockwave(player.x, player.y))
                        death_rays.append(DeathRay())
                        death_timer = 100
                        for _ in range(60):
                            particles.append(Particle(player.x, player.y, RED))
                        for _ in range(25):
                            particles.append(Particle(player.x, player.y, YELLOW))
                else:
                    new_enemy_list.append(en)
            enemies = new_enemy_list

            max_enemy = 3 + int(score / 180)
            if len(enemies) < max_enemy:
                mode = random.choice(["chase","dash","patrol"])
                enemies.append(Enemy(mode))

            for r in rings:
                r.draw(screen)
            for pu in powerups:
                pu.draw(screen)
            for en in enemies:
                en.draw(screen)
            player.draw(screen)
            for p in particles:
                p.draw(screen)

            if shake > 0:
                screen.scroll(int(random.uniform(-5, 5)), int(random.uniform(-5, 5)))
                shake -= 1

            font = get_font(42)
            font_small = get_font(32)
            txt_score = font.render(f"分数 {score}  倍率 x{combo_multi:.1f}", True, YELLOW)
            txt_high = font_small.render(f"最高分：{high_score}", True, WHITE)
            txt_tip = font_small.render("P暂停", True, CYAN)
            screen.blit(txt_score, (16, 14))
            screen.blit(txt_high, (16, 60))
            screen.blit(txt_tip, (W - 90, 14))

            status_y = H - 40
            if player.shield>0:
                s = font_small.render("护盾", True, PURPLE)
                screen.blit(s,(16, status_y))
            if player.speed_boost>0:
                s = font_small.render("加速", True, ORANGE)
                screen.blit(s,(120, status_y))

        elif paused:
            pause_font = get_font(72)
            pause_text = pause_font.render("暂停", True, WHITE)
            tip_text = get_font(36).render("按 P 继续游戏", True, CYAN)
            screen.blit(pause_text, (W//2 - pause_text.get_width()//2, H//2 - 50))
            screen.blit(tip_text, (W//2 - tip_text.get_width()//2, H//2 + 20))
        else:
            for r in shockwaves:
                r.update()
                r.draw(screen)
            for ray in death_rays:
                ray.update()
                ray.draw(screen)
            for p in particles:
                p.update()
                p.draw(screen)
            particles = [p for p in particles if p.life > 0]

            if shake > 0:
                screen.scroll(int(random.uniform(-7, 7)), int(random.uniform(-7, 7)))
                shake -= 1
            death_timer -= 1

            font = get_font(56)
            over = font.render("游戏结束", True, RED)
            tip = get_font(36).render("按空格重新开始", True, WHITE)
            score_txt = get_font(40).render(f"本次得分：{score} | 最高：{high_score}", True, YELLOW)
            screen.blit(over, (W // 2 - over.get_width() // 2, H // 2 - 70))
            screen.blit(score_txt, (W // 2 - score_txt.get_width() // 2, H // 2 - 10))
            screen.blit(tip, (W // 2 - tip.get_width() // 2, H // 2 + 30))

        pygame.display.flip()
        clock.tick(60)
        await asyncio.sleep(0)

    pygame.quit()

asyncio.run(_pygbag_loop())
