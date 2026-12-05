import asyncio
import pygame
import random
import sys
import math
import struct

# -------------------------- 初始化 --------------------------
pygame.init()
pygame.mixer.pre_init(44100, -16, 2, 512)
pygame.mixer.init()

WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("弓箭手大作战｜蓄力弓箭+粒子特效")
clock = pygame.time.Clock()
FPS = 60

# 颜色常量
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (255, 0, 0)
GREEN = (0, 220, 0)
BLUE = (0, 120, 255)
YELLOW = (255, 220, 0)
PURPLE = (180, 0, 220)
BG_COLOR = (220, 240, 220)
ORANGE = (255,120,0)

# 音效生成（无numpy，兼容Anaconda）
def make_tone(freq, duration=0.1):
    sample_rate = 44100
    n_samples = int(sample_rate * duration)
    wav_data = []
    for i in range(n_samples):
        value = int(32767 * 0.3 * math.sin(2 * math.pi * freq * i / sample_rate))
        wav_data.append(struct.pack('<h', value))
    wav_bytes = b"".join(wav_data)
    snd = pygame.mixer.Sound(buffer=wav_bytes)
    return snd

shoot_sound = make_tone(620, 0.08)
hit_sound = make_tone(240, 0.12)
die_sound = make_tone(110, 0.25)
pickup_sound = make_tone(880, 0.15)
charge_sound = make_tone(400,0.05)

# -------------------------- 粒子类 --------------------------
class Particle(pygame.sprite.Sprite):
    def __init__(self, x, y, color):
        super().__init__()
        self.radius = random.randint(2,6)
        self.image = pygame.Surface((self.radius*2, self.radius*2), pygame.SRCALPHA)
        pygame.draw.circle(self.image, color, (self.radius,self.radius), self.radius)
        self.rect = self.image.get_rect(center=(x,y))
        self.vx = random.uniform(-3,3)
        self.vy = random.uniform(-3,3)
        self.life = 25

    def update(self):
        self.rect.x += self.vx
        self.rect.y += self.vy
        self.life -=1
        self.radius *=0.92
        if self.life <=0 or self.radius <0.5:
            self.kill()

# -------------------------- 玩家弓箭手 --------------------------
class Archer(pygame.sprite.Sprite):
    def __init__(self):
        super().__init__()
        self.base_img = pygame.Surface((40, 40), pygame.SRCALPHA)
        pygame.draw.circle(self.base_img, BLUE, (20, 20), 18)
        pygame.draw.line(self.base_img, BLACK, (20, 20), (38, 20), 3)
        self.image = self.base_img.copy()
        self.rect = self.image.get_rect(center=(WIDTH//2, HEIGHT//2))
        self.speed = 4
        self.hp = 3
        self.max_hp = 3
        self.three_arrow = False
        self.three_timer = 0
        self.speed_boost = False
        self.speed_timer = 0

        # 蓄力相关
        self.charging = False
        self.charge_time = 0
        self.max_charge = 60  # 最大蓄力帧数

    def update(self):
        keys = pygame.key.get_pressed()
        spd = self.speed * 1.6 if self.speed_boost else self.speed
        if keys[pygame.K_w] and self.rect.top > 0:
            self.rect.y -= spd
        if keys[pygame.K_s] and self.rect.bottom < HEIGHT:
            self.rect.y += spd
        if keys[pygame.K_a] and self.rect.left > 0:
            self.rect.x -= spd
        if keys[pygame.K_d] and self.rect.right < WIDTH:
            self.rect.x += spd

        if self.three_arrow:
            self.three_timer -= 1
            if self.three_timer <= 0:
                self.three_arrow = False
        if self.speed_boost:
            self.speed_timer -= 1
            if self.speed_timer <= 0:
                self.speed_boost = False

        # 蓄力计时
        if self.charging:
            self.charge_time +=1
            if self.charge_time > self.max_charge:
                self.charge_time = self.max_charge

    def rotate_to_mouse(self, mx, my):
        angle = math.degrees(math.atan2(my - self.rect.centery, mx - self.rect.centerx))
        self.image = pygame.transform.rotate(self.base_img, -angle)
        self.rect = self.image.get_rect(center=self.rect.center)

    def draw_charge_bar(self, screen, mx, my):
        """绘制蓄力指示条"""
        if not self.charging:
            return
        ratio = self.charge_time / self.max_charge
        bar_len = 40
        bar_w = 6
        cx, cy = self.rect.center
        angle = math.atan2(my - cy, mx - cx)
        end_x = cx + math.cos(angle)*50
        end_y = cy + math.sin(angle)*50
        # 蓄力条
        pygame.draw.rect(screen, BLACK, (end_x - bar_len/2, end_y-8, bar_len, bar_w))
        pygame.draw.rect(screen, ORANGE, (end_x - bar_len/2, end_y-8, bar_len*ratio, bar_w))

# -------------------------- 箭矢（蓄力决定速度） --------------------------
class Arrow(pygame.sprite.Sprite):
    def __init__(self, x, y, dx, dy, power, is_enemy=False):
        super().__init__()
        base_speed = 7
        self.speed = base_speed + power * 0.12
        self.dx = dx
        self.dy = dy
        angle = math.degrees(math.atan2(dy, dx))
        self.image = pygame.Surface((20, 4), pygame.SRCALPHA)
        color = RED if is_enemy else BLACK
        self.image.fill(color)
        self.image = pygame.transform.rotate(self.image, -angle)
        self.rect = self.image.get_rect(center=(x, y))
        self.is_enemy = is_enemy

    def update(self):
        self.rect.x += self.dx * self.speed
        self.rect.y += self.dy * self.speed
        if self.rect.right < 0 or self.rect.left > WIDTH or self.rect.bottom < 0 or self.rect.top > HEIGHT:
            self.kill()

# -------------------------- 敌人类 --------------------------
class Enemy(pygame.sprite.Sprite):
    def __init__(self, player, is_shooter=False):
        super().__init__()
        self.is_shooter = is_shooter
        self.player = player
        if self.is_shooter:
            self.image = pygame.Surface((38, 38), pygame.SRCALPHA)
            pygame.draw.circle(self.image, PURPLE, (19,19),17)
        else:
            self.image = pygame.Surface((35, 35), pygame.SRCALPHA)
            pygame.draw.circle(self.image, RED, (17,17),15)
        self.rect = self.image.get_rect()
        side = random.choice(["top","bottom","left","right"])
        if side == "top":
            self.rect.center = (random.randint(0,WIDTH), -20)
        elif side == "bottom":
            self.rect.center = (random.randint(0,WIDTH), HEIGHT+20)
        elif side == "left":
            self.rect.center = (-20, random.randint(0,HEIGHT))
        else:
            self.rect.center = (WIDTH+20, random.randint(0,HEIGHT))
        self.speed = 2.0
        self.shoot_cd = 0
        self.hp = 1

    def update(self):
        dx = self.player.rect.centerx - self.rect.centerx
        dy = self.player.rect.centery - self.rect.centery
        dist = max(math.hypot(dx, dy), 1)
        self.rect.x += dx / dist * self.speed
        self.rect.y += dy / dist * self.speed

        if self.is_shooter:
            self.shoot_cd -= 1
            if self.shoot_cd <= 0 and dist < 450:
                self.shoot_cd = 90
                arr = Arrow(self.rect.centerx, self.rect.centery, dx/dist, dy/dist, 0, is_enemy=True)
                all_sprites.add(arr)
                enemy_arrow_group.add(arr)

# -------------------------- 道具类 --------------------------
class Item(pygame.sprite.Sprite):
    def __init__(self, x, y):
        super().__init__()
        self.type = random.choice(["heal", "speed", "triple"])
        self.image = pygame.Surface((24,24), pygame.SRCALPHA)
        if self.type == "heal":
            pygame.draw.circle(self.image, GREEN, (12,12),10)
        elif self.type == "speed":
            pygame.draw.circle(self.image, YELLOW, (12,12),10)
        else:
            pygame.draw.circle(self.image, PURPLE, (12,12),10)
        self.rect = self.image.get_rect(center=(x,y))
        self.life = 400

    def update(self):
        self.life -= 1
        if self.life <= 0:
            self.kill()

# -------------------------- 主游戏循环（无递归，稳定重开） --------------------------
# 网页版改动：精灵组提到模块级。Enemy.update() 里会直接 all_sprites.add(...)，
# 原来它们定义在 run_game() 内部，类方法看不到，会 NameError。
# 重开一局时用 empty() 清空，而不是重新绑定。
all_sprites = pygame.sprite.Group()
arrow_group = pygame.sprite.Group()
enemy_arrow_group = pygame.sprite.Group()
enemy_group = pygame.sprite.Group()
item_group = pygame.sprite.Group()
particle_group = pygame.sprite.Group()


async def run_game():
    player = Archer()
    for _g in (all_sprites, arrow_group, enemy_arrow_group,
               enemy_group, item_group, particle_group):
        _g.empty()
    all_sprites.add(player)

    spawn_timer = 0
    spawn_interval = 110
    score = 0
    game_over = False
    font = pygame.font.SysFont("simhei", 28)

    while True:
        clock.tick(FPS)
        await asyncio.sleep(0)
        screen.fill(BG_COLOR)
        mx, my = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            # 鼠标按下：开始蓄力
            if event.type == pygame.MOUSEBUTTONDOWN and not game_over and event.button == 1:
                player.charging = True
                player.charge_time = 0
            # 鼠标松开：发射弓箭
            if event.type == pygame.MOUSEBUTTONUP and not game_over and event.button == 1:
                if player.charging:
                    px, py = player.rect.center
                    dx = mx - px
                    dy = my - py
                    dist = max(math.hypot(dx, dy), 1)
                    power = player.charge_time
                    if player.three_arrow:
                        ang = math.atan2(dy, dx)
                        for offset in [-0.22, 0, 0.22]:
                            na = ang + offset
                            nx = math.cos(na)
                            ny = math.sin(na)
                            arr = Arrow(px, py, nx, ny, power)
                            all_sprites.add(arr)
                            arrow_group.add(arr)
                    else:
                        arr = Arrow(px, py, dx/dist, dy/dist, power)
                        all_sprites.add(arr)
                        arrow_group.add(arr)
                    shoot_sound.play()
                    player.charging = False
                    player.charge_time = 0

        if not game_over:
            player.rotate_to_mouse(mx, my)
            spawn_timer += 1
            if spawn_timer >= spawn_interval:
                spawn_timer = 0
                is_shoot = random.random() < 0.3
                e = Enemy(player, is_shooter=is_shoot)
                all_sprites.add(e)
                enemy_group.add(e)

            all_sprites.update()
            particle_group.update()

            # 箭矢击中敌人 + 死亡粒子
            hits = pygame.sprite.groupcollide(enemy_group, arrow_group, True, True)
            for enemy in hits:
                hit_sound.play()
                die_sound.play()
                score += 15
                # 生成死亡粒子
                for _ in range(12):
                    p = Particle(enemy.rect.centerx, enemy.rect.centery, RED)
                    particle_group.add(p)
                if random.random() < 0.25:
                    it = Item(enemy.rect.centerx, enemy.rect.centery)
                    all_sprites.add(it)
                    item_group.add(it)

            # 敌人撞到玩家
            hit_player = pygame.sprite.spritecollide(player, enemy_group, True)
            if hit_player:
                player.hp -= 1
                for _ in range(8):
                    p = Particle(player.rect.centerx, player.rect.centery, RED)
                    particle_group.add(p)
            # 敌人箭击中玩家
            hit_by_arrow = pygame.sprite.spritecollide(player, enemy_arrow_group, True)
            if hit_by_arrow:
                player.hp -= 1
                for _ in range(8):
                    p = Particle(player.rect.centerx, player.rect.centery, RED)
                    particle_group.add(p)

            # 拾取道具 + 拾取粒子
            picked = pygame.sprite.spritecollide(player, item_group, True)
            for it in picked:
                pickup_sound.play()
                for _ in range(10):
                    p = Particle(it.rect.centerx, it.rect.centery, YELLOW)
                    particle_group.add(p)
                if it.type == "heal":
                    player.hp = min(player.hp + 1, player.max_hp)
                elif it.type == "speed":
                    player.speed_boost = True
                    player.speed_timer = 300
                elif it.type == "triple":
                    player.three_arrow = True
                    player.three_timer = 300

            if player.hp <= 0:
                game_over = True

        # 绘制所有精灵
        all_sprites.draw(screen)
        particle_group.draw(screen)
        player.draw_charge_bar(screen, mx, my)
        pygame.draw.circle(screen, RED, (mx, my), 6, 2)

        # ========== 绘制玩家血条 ==========
        bar_x, bar_y = 10, 10
        bar_w, bar_h = 120, 16
        pygame.draw.rect(screen, BLACK, (bar_x, bar_y, bar_w, bar_h))
        hp_ratio = player.hp / player.max_hp
        pygame.draw.rect(screen, GREEN, (bar_x, bar_y, bar_w * hp_ratio, bar_h))
        hp_text = font.render(f"HP {player.hp}/{player.max_hp}", True, BLACK)
        screen.blit(hp_text, (bar_x+5, bar_y+18))

        score_text = font.render(f"分数：{score}", True, BLACK)
        buff_txt = ""
        if player.three_arrow:
            buff_txt += "三向箭 "
        if player.speed_boost:
            buff_txt += "加速 "
        buff_surf = font.render(buff_txt, True, PURPLE)
        screen.blit(score_text, (10, 45))
        screen.blit(buff_surf, (10,75))

        if game_over:
            over_surf = font.render("游戏结束！按R重新开始", True, RED)
            screen.blit(over_surf, (WIDTH//2 - 200, HEIGHT//2))
            keys = pygame.key.get_pressed()
            if keys[pygame.K_r]:
                return True

        pygame.display.flip()

    return True

async def _loop():
    while await run_game():
        pass


asyncio.run(_loop())
