import pygame
import random
import sys
import math
import os
import asyncio

# 获取当前代码文件所在的绝对路径
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 定义常量
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 600
FLY_WIDTH = 64
FLY_HEIGHT = 64

# 游戏状态
STATE_PLAYING = 0
STATE_UPGRADING = 1
STATE_GAME_OVER = 2
STATE_BOSS_WARNING = 3


# ----------------- 特效与投射物类 -----------------

class BombWarning:
    def __init__(self, x, y, radius=80, delay=60):
        self.x = x
        self.y = y
        self.radius = radius
        self.delay = delay
        self.timer = 0
        self.active = True
        self.exploded = False

    def update(self, hero):
        self.timer += 1
        if self.timer < self.delay:
            pass
        elif not self.exploded:
            self.exploded = True
            if math.hypot(self.x - (hero.x + FLY_WIDTH / 2), self.y - (hero.y + FLY_HEIGHT / 2)) < self.radius + 20:
                hero.take_damage(30)

        if self.exploded and self.timer > self.delay + 15:
            self.active = False

    def draw(self, screen):
        if self.timer < self.delay:
            if self.timer % 10 < 5:
                pygame.draw.circle(screen, (255, 0, 0), (int(self.x), int(self.y)), self.radius, 3)
                pygame.draw.line(screen, (255, 0, 0), (self.x - 15, self.y), (self.x + 15, self.y), 2)
                pygame.draw.line(screen, (255, 0, 0), (self.x, self.y - 15), (self.x, self.y + 15), 2)
        elif self.exploded:
            progress = min(1.0, (self.timer - self.delay) / 15.0)
            current_radius = self.radius * (1 + progress * 0.5)
            color = (255, int(255 * (1 - progress)), 0)
            pygame.draw.circle(screen, color, (int(self.x), int(self.y)), int(current_radius))


class Missile:
    def __init__(self, x, y, target_pos, speed=9):
        self.x = x
        self.y = y
        self.speed = speed
        self.angle = -90
        self.target = target_pos
        self.active = True
        self.lifetime = 180

    def update(self, enemies, boss):
        if not self.active: return
        self.lifetime -= 1
        if self.lifetime <= 0:
            self.active = False
            return

        if boss:
            self.target = (boss.x + boss.width / 2, boss.y + boss.height / 2)
        elif enemies:
            closest = min(enemies, key=lambda e: math.hypot(e.x - self.x, e.y - self.y))
            self.target = (closest.x + FLY_WIDTH / 2, closest.y + FLY_HEIGHT / 2)

        dx = self.target[0] - self.x
        dy = self.target[1] - self.y
        dist = math.hypot(dx, dy)

        if dist < 40:
            self.active = False
            return

        target_angle = math.degrees(math.atan2(dy, dx))
        diff = (target_angle - self.angle + 180) % 360 - 180
        self.angle += max(-15, min(15, diff))

        rad = math.radians(self.angle)
        self.x += math.cos(rad) * self.speed
        self.y += math.sin(rad) * self.speed

        if self.y < -50 or self.y > SCREEN_HEIGHT + 50 or self.x < -50 or self.x > SCREEN_WIDTH + 50:
            self.active = False

    def draw(self, screen):
        rad = math.radians(self.angle)
        flame_x = self.x - math.cos(rad) * 15
        flame_y = self.y - math.sin(rad) * 15
        pygame.draw.circle(screen, (255, 100, 0), (int(flame_x), int(flame_y)), 5)
        pygame.draw.circle(screen, (200, 200, 200), (int(self.x), int(self.y)), 6)


class ExplosionEffect:
    def __init__(self, x, y, max_radius=60, damage=8):
        self.x = x
        self.y = y
        self.radius = 5
        self.max_radius = max_radius
        self.damage = damage
        self.active = True
        self.timer = 0

    def update(self, enemies, boss):
        self.radius += 3
        self.timer += 1
        if self.radius > self.max_radius:
            self.active = False

        if self.timer == 5 and self.damage > 0:
            for e in enemies:
                if math.hypot(self.x - (e.x + FLY_WIDTH / 2), self.y - (e.y + FLY_HEIGHT / 2)) < self.max_radius:
                    e.reset()
            if boss and (boss.x < self.x < boss.x + boss.width) and (boss.y < self.y < boss.y + boss.height):
                boss.hp -= self.damage

    def draw(self, screen):
        g_val = max(0, min(255, int(100 * (1 - self.radius / self.max_radius))))
        color = (255, g_val, 0)
        pygame.draw.circle(screen, color, (int(self.x), int(self.y)), self.radius)
        pygame.draw.circle(screen, (255, 255, 255), (int(self.x), int(self.y)), max(1, int(self.radius * 0.5)))


class EnemyBullet:
    def __init__(self, x, y, vx, vy, color=(255, 50, 255), radius=6):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.color = color
        self.radius = radius
        self.active = True

    def update(self):
        self.x += self.vx
        self.y += self.vy
        if self.y > SCREEN_HEIGHT + 20 or self.y < -20 or self.x < -20 or self.x > SCREEN_WIDTH + 20:
            self.active = False

    def draw(self, screen):
        pygame.draw.circle(screen, self.color, (int(self.x), int(self.y)), self.radius)
        pygame.draw.circle(screen, (255, 255, 255), (int(self.x), int(self.y)), max(1, self.radius - 3))


class BossLaserBeam:
    def __init__(self, x, target_x):
        self.x = x
        self.target_x = target_x
        self.state = 'warning'
        self.timer = 0
        self.active = True

    def update(self):
        self.timer += 1
        if self.state == 'warning' and self.timer > 90:
            self.state = 'firing'
            self.timer = 0
        elif self.state == 'firing' and self.timer > 30:
            self.active = False

    def draw(self, screen):
        if self.state == 'warning':
            if self.timer % 10 < 5:
                s = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
                pygame.draw.line(s, (255, 0, 0, 120), (self.x, 0), (self.target_x, SCREEN_HEIGHT), 40)
                screen.blit(s, (0, 0))
                pygame.draw.line(screen, (255, 0, 0), (self.x, 0), (self.target_x, SCREEN_HEIGHT), 6)
        else:
            pygame.draw.line(screen, (255, 0, 0), (self.x, 0), (self.target_x, SCREEN_HEIGHT), 40)
            pygame.draw.line(screen, (255, 255, 255), (self.x, 0), (self.target_x, SCREEN_HEIGHT), 20)

    def check_hit(self, hero):
        if self.state == 'firing':
            px, py = hero.x + FLY_WIDTH / 2, hero.y + FLY_HEIGHT / 2
            line_len = math.hypot(self.target_x - self.x, SCREEN_HEIGHT)
            if line_len > 0:
                dist = abs((self.target_x - self.x) * (0 - py) - (self.x - px) * (SCREEN_HEIGHT - 0)) / line_len
                if dist < 40:
                    hero.take_damage(30)


# ----------------- 游戏实体类 -----------------

class HeroFly(object):
    def __init__(self):
        self.x = (SCREEN_WIDTH - FLY_WIDTH) / 2
        self.y = SCREEN_HEIGHT - FLY_HEIGHT - 10
        self.fly_img = pygame.image.load(os.path.join(BASE_DIR, 'media', 'player.png'))

        self.max_hp = 100
        self.hp = 100
        self.level = 1
        self.xp = 0
        self.xp_next = 10

        self.base_bullet_speed = 8
        self.base_cooldown = 200
        self.last_shoot_time = 0
        self.base_bullet_count = 1

        self.has_laser = False
        self.laser_level = 0
        self.laser_max_energy = 100.0
        self.laser_energy = 100.0
        self.laser_recover = 0.6
        self.laser_cost = 2.5
        self.is_overheated = False

        self.has_missile = False
        self.missile_level = 0
        self.missile_cooldown = 800
        self.last_missile_time = 0

        self.invincible_time = 0
        self.shield_time = 0
        self.frenzy_time = 0

    def get_current_stats(self):
        if self.frenzy_time > 0:
            return 100, self.base_bullet_count + 2
        return self.base_cooldown, self.base_bullet_count

    def show_hero_fly(self, screen):
        mouse_x = pygame.mouse.get_pos()[0]
        self.x = mouse_x - FLY_WIDTH / 2
        if self.x < 0: self.x = 0
        if self.x > SCREEN_WIDTH - FLY_WIDTH: self.x = SCREEN_WIDTH - FLY_WIDTH

        if self.invincible_time > 0: self.invincible_time -= 1
        if self.shield_time > 0: self.shield_time -= 1
        if self.frenzy_time > 0: self.frenzy_time -= 1

        if self.invincible_time > 0 or self.shield_time > 0:
            if pygame.time.get_ticks() % 100 < 50:
                screen.blit(self.fly_img, (self.x, self.y))
        else:
            screen.blit(self.fly_img, (self.x, self.y))

    def gain_xp(self, amount):
        self.xp += amount
        if self.xp >= self.xp_next:
            self.xp -= self.xp_next
            self.level += 1
            self.xp_next = int(10 * (self.level ** 1.3))
            return True
        return False

    def take_damage(self, damage):
        if self.invincible_time <= 0 and self.shield_time <= 0:
            self.hp -= damage
            self.invincible_time = 90
            return True
        return False


class EnemyFly(object):
    def __init__(self):
        self.x = random.randint(0, SCREEN_WIDTH - FLY_WIDTH)
        self.y = 10
        self.speed = 2
        self.fly_img = pygame.image.load(os.path.join(BASE_DIR, 'media', 'enemy.png'))
        self.shoot_timer = random.randint(60, 180)

    def show_enemy_fly(self, screen, enemy_bullets):
        screen.blit(self.fly_img, (self.x, self.y))
        self.x += self.speed
        if self.x < 0 or self.x > SCREEN_WIDTH - FLY_WIDTH:
            self.speed = -self.speed
            self.y += 20

        self.shoot_timer -= 1
        if self.shoot_timer <= 0:
            self.shoot_timer = random.randint(120, 240)
            enemy_bullets.append(EnemyBullet(self.x + FLY_WIDTH / 2, self.y + FLY_HEIGHT, 0, 5, (150, 0, 255), 5))

    def reset(self):
        self.x = random.randint(0, SCREEN_WIDTH - FLY_WIDTH)
        self.y = 10
        self.speed = random.uniform(1.5, 3.0)
        self.shoot_timer = random.randint(60, 180)


class BossBase:
    def __init__(self, wave):
        self.wave = wave
        self.width = 120
        self.height = 80
        self.x = SCREEN_WIDTH / 2 - self.width / 2
        self.y = -100
        self.target_y = 50
        self.hp = 150 * wave * 1.5
        self.max_hp = self.hp
        self.last_shoot_time = pygame.time.get_ticks()
        self.shoot_interval = max(300, 1000 - wave * 100)
        self.active = True

    def update_pos(self):
        if self.y < self.target_y: self.y += 2

    def shoot(self, hero_pos, boss_bullets, bombs, lasers):
        pass

    def draw(self, screen):
        pass


class Boss1(BossBase):
    def __init__(self, wave):
        super().__init__(wave)
        self.speed = 3 + wave * 0.5
        self.grenade_timer = 0

    def update_pos(self):
        super().update_pos()
        if self.y >= self.target_y:
            self.x += self.speed
            if self.x < 0 or self.x > SCREEN_WIDTH - self.width:
                self.speed = -self.speed

    def shoot(self, hero_pos, boss_bullets, bombs, lasers):
        now = pygame.time.get_ticks()
        if now - self.last_shoot_time > self.shoot_interval and self.y >= self.target_y:
            self.last_shoot_time = now
            cx = self.x + self.width / 2
            cy = self.y + self.height
            boss_bullets.append(EnemyBullet(cx, cy, 0, 6))
            boss_bullets.append(EnemyBullet(cx, cy, -3, 6))
            boss_bullets.append(EnemyBullet(cx, cy, 3, 6))

        self.grenade_timer += 1
        if self.grenade_timer > 180 and self.y >= self.target_y:
            self.grenade_timer = 0
            bombs.append(BombWarning(hero_pos[0], hero_pos[1], radius=80, delay=60))

    def draw(self, screen):
        pygame.draw.rect(screen, (180, 0, 0), (self.x, self.y, self.width, self.height), border_radius=10)
        pygame.draw.rect(screen, (255, 50, 50), (self.x + 10, self.y + 10, self.width - 20, self.height - 20),
                         border_radius=5)
        pygame.draw.circle(screen, (255, 255, 0), (int(self.x + 30), int(self.y + 40)), 10)
        pygame.draw.circle(screen, (255, 255, 0), (int(self.x + self.width - 30), int(self.y + 40)), 10)


class Boss2(BossBase):
    def __init__(self, wave):
        super().__init__(wave)
        self.width = 100
        self.height = 100
        self.x = SCREEN_WIDTH / 2 - self.width / 2
        self.speed_x = 2 + wave * 0.5
        self.speed_y = 1.5
        self.float_dir = 1
        self.laser_timer = 0

    def update_pos(self):
        super().update_pos()
        if self.y >= self.target_y:
            self.x += self.speed_x
            if self.x < 0 or self.x > SCREEN_WIDTH - self.width:
                self.speed_x = -self.speed_x

            self.y += self.speed_y * self.float_dir
            if self.y > self.target_y + 50 or self.y < self.target_y - 20:
                self.float_dir = -self.float_dir

    def shoot(self, hero_pos, boss_bullets, bombs, lasers):
        now = pygame.time.get_ticks()
        if now - self.last_shoot_time > self.shoot_interval and self.y >= self.target_y:
            self.last_shoot_time = now
            cx = self.x + self.width / 2
            cy = self.y + self.height / 2
            dx = hero_pos[0] - cx
            dy = hero_pos[1] - cy
            dist = math.hypot(dx, dy)
            if dist == 0: dist = 1
            speed = 5 + self.wave * 0.5
            boss_bullets.append(EnemyBullet(cx, cy, (dx / dist) * speed, (dy / dist) * speed, (200, 0, 255), 10))

        self.laser_timer += 1
        if self.laser_timer > 240 and self.y >= self.target_y:
            self.laser_timer = 0
            lasers.append(BossLaserBeam(self.x + self.width / 2, hero_pos[0]))

    def draw(self, screen):
        cx = self.x + self.width / 2
        cy = self.y + self.height / 2
        points = [(cx, self.y), (self.x + self.width, cy), (cx, self.y + self.height), (self.x, cy)]
        pygame.draw.polygon(screen, (100, 0, 150), points)
        pygame.draw.polygon(screen, (200, 0, 255), points, 3)
        pygame.draw.circle(screen, (0, 255, 255), (int(cx), int(cy)), 15)


class Boss3(BossBase):
    def __init__(self, wave):
        super().__init__(wave)
        self.width = 140
        self.height = 140
        self.x = SCREEN_WIDTH / 2 - self.width / 2
        self.angle = 0
        self.bomb_timer = 0

    def update_pos(self):
        super().update_pos()
        self.angle += 1

    def shoot(self, hero_pos, boss_bullets, bombs, lasers):
        now = pygame.time.get_ticks()
        if now - self.last_shoot_time > self.shoot_interval and self.y >= self.target_y:
            self.last_shoot_time = now
            cx = self.x + self.width / 2
            cy = self.y + self.height / 2
            num_bullets = 12 + self.wave * 2
            offset_angle = random.uniform(0, math.pi * 2)
            for i in range(num_bullets):
                angle = offset_angle + (i * (2 * math.pi / num_bullets))
                boss_bullets.append(EnemyBullet(cx, cy, math.cos(angle) * 4, math.sin(angle) * 4, (0, 255, 100), 6))

        self.bomb_timer += 1
        if self.bomb_timer > 150 and self.y >= self.target_y:
            self.bomb_timer = 0
            for _ in range(3):
                rx = random.randint(50, SCREEN_WIDTH - 50)
                ry = random.randint(150, SCREEN_HEIGHT - 100)
                bombs.append(BombWarning(rx, ry, radius=70, delay=60))

    def draw(self, screen):
        cx = self.x + self.width / 2
        cy = self.y + self.height / 2
        radius = self.width / 2
        points = []
        for i in range(6):
            angle_rad = math.radians(self.angle + i * 60)
            points.append((cx + radius * math.cos(angle_rad), cy + radius * math.sin(angle_rad)))
        pygame.draw.polygon(screen, (0, 100, 0), points)
        pygame.draw.polygon(screen, (0, 255, 100), points, 4)
        pygame.draw.circle(screen, (255, 0, 0), (int(cx), int(cy)), 20)


class Bullet(object):
    def __init__(self, x, y, speed):
        self.x = x
        self.y = y
        self.speed = speed
        self.fly_img = pygame.image.load(os.path.join(BASE_DIR, 'media', 'bullet.png'))

    def show_bullet(self, screen):
        screen.blit(self.fly_img, (self.x, self.y))
        self.y -= self.speed


class PowerUpItem(object):
    def __init__(self):
        self.x = random.randint(50, SCREEN_WIDTH - 50)
        self.y = -30
        self.speed = 2
        self.type = random.choice(['heal', 'shield', 'frenzy'])

    def show_item(self, screen):
        self.y += self.speed
        if self.type == 'heal':
            pygame.draw.rect(screen, (0, 200, 0), (self.x - 15, self.y - 5, 30, 10))
            pygame.draw.rect(screen, (0, 200, 0), (self.x - 5, self.y - 15, 10, 30))
        elif self.type == 'shield':
            pygame.draw.circle(screen, (0, 150, 255), (int(self.x), int(self.y)), 15)
        elif self.type == 'frenzy':
            pygame.draw.polygon(screen, (255, 215, 0),
                                [(self.x, self.y - 15), (self.x + 10, self.y + 5), (self.x, self.y + 5),
                                 (self.x + 5, self.y + 15), (self.x - 10, self.y - 5), (self.x, self.y - 5)])


class Sound(object):
    def __init__(self):
        pygame.mixer.music.load(os.path.join(BASE_DIR, 'media', 'bg.wav'))
        pygame.mixer.music.play(-1)
        self.hit_sound = pygame.mixer.Sound(os.path.join(BASE_DIR, 'media', 'exp.wav'))
        self.fail_sound = pygame.mixer.Sound(os.path.join(BASE_DIR, 'media', 'laser.wav'))

    def hit(self): self.hit_sound.play()

    def fail(self): self.fail_sound.play()

    def level_up(self): self.hit_sound.play()


def draw_bar(screen, x, y, width, height, value, max_value, color, bg_color):
    ratio = max(0, min(1, value / max_value))
    pygame.draw.rect(screen, bg_color, (x, y, width, height))
    pygame.draw.rect(screen, color, (x, y, width * ratio, height))
    pygame.draw.rect(screen, (255, 255, 255), (x, y, width, height), 2)


async def main():
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption("Sky Warriors - Random Boss & Overheat")
    background = pygame.image.load(os.path.join(BASE_DIR, 'media', 'bg.png'))
    sound = Sound()

    font_small = pygame.font.Font(None, 28)
    font_medium = pygame.font.Font(None, 40)
    font_large = pygame.font.Font(None, 72)

    def reset_game():
        nonlocal hero, enemies, bullets, boss_bullets, items, boss, score, game_state, upgrade_options, kill_count, next_item_spawn_time, warning_timer, boss_wave, effects, missiles, lasers, bombs
        hero = HeroFly()
        enemies = [EnemyFly() for _ in range(6)]
        bullets = []
        boss_bullets = []
        missiles = []
        lasers = []
        effects = []
        bombs = []
        items = []
        boss = None
        score = 0
        kill_count = 0
        boss_wave = 1
        game_state = STATE_PLAYING
        upgrade_options = []
        next_item_spawn_time = pygame.time.get_ticks() + 8000
        warning_timer = 0

    hero = None
    enemies = []
    bullets = []
    boss_bullets = []
    missiles = []
    lasers = []
    effects = []
    bombs = []
    items = []
    boss = None
    score = 0
    kill_count = 0
    boss_wave = 1
    game_state = STATE_PLAYING
    upgrade_options = []
    next_item_spawn_time = 0
    warning_timer = 0

    base_upgrade_pool = [
        {"name": "Power Up", "desc": "Add Bullet", "color": (255, 100, 100), "action": "bullet_count"},
        {"name": "Rapid Fire", "desc": "Faster Shooting", "color": (100, 255, 100), "action": "attack_cooldown"},
        {"name": "Repair Kit", "desc": "Restore HP & Max", "color": (100, 100, 255), "action": "heal"},
        {"name": "Laser Core", "desc": "Unlock/Upgrade Laser", "color": (255, 0, 0), "action": "laser"},
        {"name": "Missile Bay", "desc": "Unlock/Upgrade Missiles", "color": (255, 150, 50), "action": "missile"}
    ]

    reset_game()
    clock = pygame.time.Clock()

    while True:
        dt = clock.tick(60)
        await asyncio.sleep(0)
        mouse_pos = pygame.mouse.get_pos()
        mouse_click = False
        mouse_pressed = pygame.mouse.get_pressed()[0]

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mouse_click = True

        # ================= 逻辑更新区 =================
        if game_state == STATE_PLAYING or game_state == STATE_BOSS_WARNING:
            screen.blit(background, (0, 0))

            hero.show_hero_fly(screen)
            current_cooldown, current_bullets = hero.get_current_stats()
            now = pygame.time.get_ticks()

            if mouse_pressed:
                if now - hero.last_shoot_time > current_cooldown:
                    if current_bullets == 1:
                        bullets.append(Bullet(hero.x + FLY_WIDTH / 2 - 16, hero.y - 10, hero.base_bullet_speed))
                    else:
                        for i in range(current_bullets):
                            offset = (i - current_bullets / 2) * 20
                            bullets.append(
                                Bullet(hero.x + FLY_WIDTH / 2 - 16 + offset, hero.y - 10, hero.base_bullet_speed))
                    hero.last_shoot_time = now

                if hero.has_missile and now - hero.last_missile_time > hero.missile_cooldown:
                    hero.last_missile_time = now
                    missiles.append(Missile(hero.x + FLY_WIDTH / 2, hero.y, (SCREEN_WIDTH / 2, 0)))

            if hero.has_laser:
                if hero.is_overheated:
                    hero.laser_energy = min(hero.laser_max_energy, hero.laser_energy + hero.laser_recover)
                    if hero.laser_energy > hero.laser_max_energy * 0.3:
                        hero.is_overheated = False
                else:
                    if mouse_pressed and hero.laser_energy > 0:
                        hero.laser_energy -= hero.laser_cost
                        if hero.laser_energy <= 0:
                            hero.laser_energy = 0
                            hero.is_overheated = True

                        laser_width = 10 + hero.laser_level * 5
                        pygame.draw.line(screen, (255, 0, 0), (hero.x + FLY_WIDTH / 2, hero.y),
                                         (hero.x + FLY_WIDTH / 2, 0), laser_width)
                        pygame.draw.line(screen, (255, 255, 255), (hero.x + FLY_WIDTH / 2, hero.y),
                                         (hero.x + FLY_WIDTH / 2, 0), laser_width // 2)

                        laser_rect = pygame.Rect(hero.x + FLY_WIDTH / 2 - laser_width / 2, 0, laser_width, hero.y)
                        for enemy in enemies:
                            if laser_rect.colliderect(pygame.Rect(enemy.x, enemy.y, FLY_WIDTH, FLY_HEIGHT)):
                                if random.random() < 0.2:
                                    sound.hit()
                                    enemy.reset()
                                    score += 1
                                    kill_count += 1
                                    if hero.gain_xp(1):
                                        sound.level_up()
                                        game_state = STATE_UPGRADING
                                        upgrade_options = random.sample(base_upgrade_pool, 3)
                        if boss and laser_rect.colliderect(pygame.Rect(boss.x, boss.y, boss.width, boss.height)):
                            if random.random() < 0.2: boss.hp -= 1
                    else:
                        hero.laser_energy = min(hero.laser_max_energy, hero.laser_energy + hero.laser_recover)

            for enemy in enemies:
                enemy.show_enemy_fly(screen, boss_bullets)
                if (enemy.x < hero.x + FLY_WIDTH and enemy.x + FLY_WIDTH > hero.x) and \
                        (enemy.y < hero.y + FLY_HEIGHT and enemy.y + FLY_HEIGHT > hero.y):
                    if hero.take_damage(20):
                        sound.fail()
                        enemy.reset()
                    if hero.hp <= 0: game_state = STATE_GAME_OVER

            for bullet in bullets[:]:
                bullet.show_bullet(screen)
                if bullet.y < -32:
                    bullets.remove(bullet)
                    continue

                bullet_hit = False
                for enemy in enemies:
                    if (enemy.x - 10 < bullet.x < enemy.x + FLY_WIDTH - 10) and \
                            (enemy.y < bullet.y < enemy.y + FLY_HEIGHT):
                        sound.hit()
                        enemy.reset()
                        score += 1
                        kill_count += 1
                        if hero.gain_xp(1):
                            sound.level_up()
                            game_state = STATE_UPGRADING
                            upgrade_options = random.sample(base_upgrade_pool, 3)
                        bullet_hit = True
                        break

                if not bullet_hit and boss and (boss.x < bullet.x < boss.x + boss.width) and (
                        boss.y < bullet.y < boss.y + boss.height):
                    sound.hit()
                    boss.hp -= 1
                    bullet_hit = True

                if bullet_hit:
                    bullets.remove(bullet)

            for m in missiles[:]:
                m.update(enemies, boss)
                m.draw(screen)
                if not m.active:
                    effects.append(ExplosionEffect(m.x, m.y, 60, damage=8))
                    missiles.remove(m)

            for eff in effects[:]:
                eff.update(enemies, boss)
                eff.draw(screen)
                if not eff.active: effects.remove(eff)

            for bomb in bombs[:]:
                bomb.update(hero)
                bomb.draw(screen)
                if not bomb.active: bombs.remove(bomb)

            if now > next_item_spawn_time and len(items) < 3:
                items.append(PowerUpItem())
                next_item_spawn_time = now + random.randint(8000, 12000)

            for item in items[:]:
                item.show_item(screen)
                if item.y > SCREEN_HEIGHT: items.remove(item); continue
                if math.hypot(item.x - (hero.x + FLY_WIDTH / 2), item.y - (hero.y + FLY_HEIGHT / 2)) < 40:
                    if item.type == 'heal':
                        hero.hp = min(hero.max_hp, hero.hp + 30)
                    elif item.type == 'shield':
                        hero.shield_time = 300
                    elif item.type == 'frenzy':
                        hero.frenzy_time = 480
                    items.remove(item)

            if kill_count >= 10 and boss is None and game_state == STATE_PLAYING:
                game_state = STATE_BOSS_WARNING
                warning_timer = now

            if game_state == STATE_BOSS_WARNING:
                if (now // 200) % 2 == 0:
                    warning_text = font_large.render(f"BOSS WAVE {boss_wave}!", True, (255, 0, 0))
                    screen.blit(warning_text, (SCREEN_WIDTH / 2 - warning_text.get_width() / 2, SCREEN_HEIGHT / 2 - 50))
                if now - warning_timer > 2500:
                    boss_type = random.choice([Boss1, Boss2, Boss3])
                    boss = boss_type(boss_wave)
                    game_state = STATE_PLAYING

            if boss:
                boss.update_pos()
                boss.draw(screen)
                draw_bar(screen, SCREEN_WIDTH / 2 - 200, 20, 400, 25, boss.hp, boss.max_hp, (255, 0, 0), (50, 50, 50))
                boss.shoot((hero.x + FLY_WIDTH / 2, hero.y), boss_bullets, bombs, lasers)

                if boss.hp <= 0:
                    score += 100 * boss_wave
                    kill_count = 0
                    boss_wave += 1
                    boss = None
                    items.append(PowerUpItem())
                    if hero.gain_xp(15 + boss_wave * 3):
                        game_state = STATE_UPGRADING
                        upgrade_options = random.sample(base_upgrade_pool, 3)

                if boss and (boss.x < hero.x + FLY_WIDTH and boss.x + boss.width > hero.x) and \
                        (boss.y < hero.y + FLY_HEIGHT and boss.y + boss.height > hero.y):
                    if hero.take_damage(50): sound.fail()
                    if hero.hp <= 0: game_state = STATE_GAME_OVER

            for b_bullet in boss_bullets[:]:
                b_bullet.update()
                b_bullet.draw(screen)
                if not b_bullet.active: boss_bullets.remove(b_bullet); continue
                if math.hypot(b_bullet.x - (hero.x + FLY_WIDTH / 2), b_bullet.y - (hero.y + FLY_HEIGHT / 2)) < 30:
                    if hero.take_damage(15): sound.fail()
                    boss_bullets.remove(b_bullet)
                    if hero.hp <= 0: game_state = STATE_GAME_OVER

            for l in lasers[:]:
                l.update()
                l.draw(screen)
                if l.state == 'firing': l.check_hit(hero)
                if not l.active: lasers.remove(l)

        elif game_state == STATE_UPGRADING:
            overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
            overlay.set_alpha(200)
            overlay.fill((0, 0, 0))
            screen.blit(overlay, (0, 0))
            title_text = font_large.render("LEVEL UP!", True, (255, 215, 0))
            screen.blit(title_text, (SCREEN_WIDTH / 2 - title_text.get_width() / 2, 80))
            card_width, card_height = 200, 250
            spacing = 40
            start_x = (SCREEN_WIDTH - (card_width * 3 + spacing * 2)) / 2

            for i, opt in enumerate(upgrade_options):
                card_x = start_x + i * (card_width + spacing)
                card_y = 180
                card_rect = pygame.Rect(card_x, card_y, card_width, card_height)
                is_hover = card_rect.collidepoint(mouse_pos)
                bg_color = (50, 50, 50) if not is_hover else (80, 80, 80)
                pygame.draw.rect(screen, bg_color, card_rect, border_radius=10)
                pygame.draw.rect(screen, opt["color"], card_rect, 3, border_radius=10)
                name_surf = font_medium.render(opt["name"], True, opt["color"])
                desc_surf = font_small.render(opt["desc"], True, (200, 200, 200))
                screen.blit(name_surf, (card_x + card_width / 2 - name_surf.get_width() / 2, card_y + 80))
                screen.blit(desc_surf, (card_x + card_width / 2 - desc_surf.get_width() / 2, card_y + 140))

                if is_hover and mouse_click:
                    if opt["action"] == "bullet_count":
                        hero.base_bullet_count += 1 if hero.base_bullet_count < 5 else 0
                    elif opt["action"] == "attack_cooldown":
                        hero.base_cooldown = max(50, hero.base_cooldown - 30)
                    elif opt["action"] == "heal":
                        hero.max_hp += 20; hero.hp = hero.max_hp
                    elif opt["action"] == "laser":
                        hero.has_laser = True; hero.laser_level += 1; hero.laser_max_energy += 20; hero.laser_energy = hero.laser_max_energy; hero.is_overheated = False
                    elif opt["action"] == "missile":
                        hero.has_missile = True; hero.missile_level += 1; hero.missile_cooldown = max(300,
                                                                                                      hero.missile_cooldown - 200)
                    game_state = STATE_PLAYING

        elif game_state == STATE_GAME_OVER:
            overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
            overlay.set_alpha(150)
            overlay.fill((0, 0, 0))
            screen.blit(overlay, (0, 0))
            go_text = font_large.render("GAME OVER", True, (255, 0, 0))
            score_text = font_medium.render(f"Final Score: {score}", True, (255, 255, 255))
            restart_text = font_medium.render("Click to Restart", True, (100, 255, 100))
            screen.blit(go_text, (SCREEN_WIDTH / 2 - go_text.get_width() / 2, 200))
            screen.blit(score_text, (SCREEN_WIDTH / 2 - score_text.get_width() / 2, 300))
            screen.blit(restart_text, (SCREEN_WIDTH / 2 - restart_text.get_width() / 2, 400))
            if mouse_click: reset_game()

        if game_state != STATE_UPGRADING and game_state != STATE_BOSS_WARNING:
            draw_bar(screen, 10, 10, 200, 20, hero.hp, hero.max_hp, (255, 50, 50), (50, 50, 50))
            hp_text = font_small.render(f"HP: {int(hero.hp)}/{hero.max_hp}", True, (255, 255, 255))
            screen.blit(hp_text, (15, 12))

            draw_bar(screen, 10, 40, 200, 15, hero.xp, hero.xp_next, (50, 150, 255), (50, 50, 50))
            level_text = font_small.render(f"Level: {hero.level}", True, (255, 215, 0))
            xp_text = font_small.render(f"XP: {hero.xp}/{hero.xp_next}", True, (100, 200, 255))
            score_text = font_small.render(f"Score: {score}  Kills: {kill_count}/10", True, (255, 255, 255))
            screen.blit(level_text, (220, 12))
            screen.blit(xp_text, (220, 40))
            screen.blit(score_text, (10, 65))

            buff_y = 95
            if hero.shield_time > 0:
                buff_text = font_small.render(f"Shield: {math.ceil(hero.shield_time / 60)}s", True, (0, 255, 255))
                screen.blit(buff_text, (10, buff_y));
                buff_y += 25
            if hero.frenzy_time > 0:
                buff_text = font_small.render(f"Frenzy: {math.ceil(hero.frenzy_time / 60)}s", True, (255, 215, 0))
                screen.blit(buff_text, (10, buff_y));
                buff_y += 25

            if hero.has_laser:
                bar_color = (255, 50, 50) if hero.is_overheated else (255, 200, 0)
                draw_bar(screen, 10, buff_y, 150, 10, hero.laser_energy, hero.laser_max_energy, bar_color, (50, 50, 50))
                l_text = font_small.render(f"Laser Lv.{hero.laser_level}", True, bar_color)
                screen.blit(l_text, (170, buff_y - 5))

                if hero.is_overheated:
                    over_text = font_small.render("OVERHEAT!", True, (255, 50, 50))
                    screen.blit(over_text, (10, buff_y + 12))

                buff_y += 25

            if hero.has_missile:
                m_text = font_small.render(f"Missile Lv.{hero.missile_level}", True, (255, 150, 50))
                screen.blit(m_text, (10, buff_y))

        pygame.display.update()


if __name__ == '__main__':
    asyncio.run(main())
