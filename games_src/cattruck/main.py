import pygame
import sys
import random
import math
import asyncio

pygame.init()

SCREEN_W, SCREEN_H = 900, 650
screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
pygame.display.set_caption("Cat Truck Game")

clock = pygame.time.Clock()


def load_image(path, w, h):
    img = pygame.image.load(path).convert_alpha()
    img = pygame.transform.scale(img, (w, h))
    return img


def remove_white_border(img, threshold=240):
    img = img.copy()
    width, height = img.get_size()
    for x in range(width):
        for y in range(height):
            r, g, b, a = img.get_at((x, y))
            if a > 0 and r >= threshold and g >= threshold and b >= threshold:
                img.set_at((x, y), (r, g, b, 0))
    return img


bg_img = pygame.image.load("grass.png").convert()
bg_img = pygame.transform.scale(bg_img, (SCREEN_W, SCREEN_H))

# 猫：正常60×74，压扁60×18
cat_normal_img = load_image("cat.png", 60, 74)
cat_normal_img = remove_white_border(cat_normal_img)
cat_hurt_img = load_image("cat.png", 60, 18)
cat_hurt_img = remove_white_border(cat_hurt_img)

food_img = load_image("food.png", 48, 62)
food_img = remove_white_border(food_img)

truck_img = load_image("truck.png", 130, 150)
truck_img = remove_white_border(truck_img)

cat_normal_mask = pygame.mask.from_surface(cat_normal_img)
cat_hurt_mask = pygame.mask.from_surface(cat_hurt_img)
food_mask = pygame.mask.from_surface(food_img)
truck_mask = pygame.mask.from_surface(truck_img)


class Cat:
    def __init__(self):
        self.x = SCREEN_W // 2
        self.y = SCREEN_H // 2
        self.speed = 6
        self.hurt = False
        self.life = 3
        self.invincible = False
        self.inv_time = 0

    def update(self):
        # 无敌倒计时
        if self.invincible:
            self.inv_time -= 1
            if self.inv_time <= 0:
                self.invincible = False

        mx, my = pygame.mouse.get_pos()
        dx = mx - self.x
        dy = my - self.y
        dist = math.hypot(dx, dy)
        if dist > 1:
            self.x += dx / dist * self.speed
            self.y += dy / dist * self.speed

        if not self.hurt:
            self.x = max(30, min(SCREEN_W - 30, self.x))
            self.y = max(37, min(SCREEN_H - 37, self.y))
        else:
            self.x = max(30, min(SCREEN_W - 30, self.x))
            self.y = max(9, min(SCREEN_H - 9, self.y))

    def draw(self):
        # 无敌时闪烁
        if self.invincible and self.inv_time % 10 < 5:
            return
        if not self.hurt:
            screen.blit(cat_normal_img, (self.x - 30, self.y - 37))
        else:
            screen.blit(cat_hurt_img, (self.x - 30, self.y - 9))

    def get_mask(self):
        return cat_normal_mask if not self.hurt else cat_hurt_mask

    def get_pos(self):
        if not self.hurt:
            return (self.x - 30, self.y - 37)
        else:
            return (self.x - 30, self.y - 9)

    def hit(self):
        if self.invincible:
            return False
        self.life -= 1
        self.invincible = True
        self.inv_time = 90  # 1.5秒无敌
        if self.life <= 0:
            self.hurt = True
            return True
        return False


class Food:
    def __init__(self):
        self.reset()

    def reset(self):
        self.x = random.randint(40, SCREEN_W - 40)
        self.y = random.randint(40, SCREEN_H - 40)

    def draw(self):
        screen.blit(food_img, (self.x - 24, self.y - 31))

    def get_mask(self):
        return food_mask

    def get_pos(self):
        return (self.x - 24, self.y - 31)


class Truck:
    def __init__(self, x=0, y=0, vx=0, vy=0, is_barrage=False):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.is_barrage = is_barrage

    def reset_random(self, base_speed_mult=1.0):
        side = random.randint(0, 3)
        if side == 0:
            self.x = random.randint(0, SCREEN_W)
            self.y = -150
        elif side == 1:
            self.x = SCREEN_W + 130
            self.y = random.randint(0, SCREEN_H)
        elif side == 2:
            self.x = random.randint(0, SCREEN_W)
            self.y = SCREEN_H + 150
        else:
            self.x = -130
            self.y = random.randint(0, SCREEN_H)

        tx = SCREEN_W // 2 + random.randint(-200, 200)
        ty = SCREEN_H // 2 + random.randint(-200, 200)
        dx = tx - self.x
        dy = ty - self.y
        d = math.hypot(dx, dy)
        # 基础速度随分数倍率放大
        spd = random.uniform(2.2, 4.2) * base_speed_mult
        self.vx = dx / d * spd
        self.vy = dy / d * spd

    def update(self):
        self.x += self.vx
        self.y += self.vy

    def is_out(self):
        return self.x < -200 or self.x > SCREEN_W + 200 or self.y < -200 or self.y > SCREEN_H + 200

    def draw(self):
        screen.blit(truck_img, (self.x - 65, self.y - 75))

    def get_mask(self):
        return truck_mask

    def get_pos(self):
        return (self.x - 65, self.y - 75)


def mask_collide(mask_a, pos_a, mask_b, pos_b):
    offset = (pos_b[0] - pos_a[0], pos_b[1] - pos_a[1])
    return mask_a.overlap(mask_b, offset) is not None


def spawn_barrage(direction):
    """direction: up(从上往下), down(从下往上), left(从左往右), right(从右往左)"""
    gap_index = random.randint(0, 3)
    count = 4
    speed = 3.2
    spacing = 210
    if direction == "up":
        start_y = -150
        start_x = 80
        for i in range(count):
            if i == gap_index:
                continue
            tx = start_x + i * spacing
            t = Truck(tx, start_y, 0, speed, is_barrage=True)
            trucks.append(t)
    elif direction == "down":
        start_y = SCREEN_H + 150
        start_x = 80
        for i in range(count):
            if i == gap_index:
                continue
            tx = start_x + i * spacing
            t = Truck(tx, start_y, 0, -speed, is_barrage=True)
            trucks.append(t)
    elif direction == "left":
        start_x = -130
        start_y = 60
        for i in range(count):
            if i == gap_index:
                continue
            ty = start_y + i * spacing
            t = Truck(start_x, ty, speed, 0, is_barrage=True)
            trucks.append(t)
    elif direction == "right":
        start_x = SCREEN_W + 130
        start_y = 60
        for i in range(count):
            if i == gap_index:
                continue
            ty = start_y + i * spacing
            t = Truck(start_x, ty, -speed, 0, is_barrage=True)
            trucks.append(t)


cat = Cat()
food = Food()
trucks = []
NORMAL_TRUCK_COUNT = 5  # 普通卡车固定5辆

score = 0
game_over = False
barrage_round_left = 0
barrage_dir = ""
next_barrage_score = 10

font = pygame.font.SysFont("arial", 32)
tip_font = pygame.font.SysFont("arial", 38)

running = True

async def _pygbag_loop():
    global barrage_dir, barrage_round_left, cat, food, game_over, next_barrage_score, running, score, trucks
    while running:
        clock.tick(60)
        await asyncio.sleep(0)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r and game_over:
                    cat = Cat()
                    food = Food()
                    trucks = []
                    score = 0
                    game_over = False
                    barrage_round_left = 0
                    next_barrage_score = 10
                    # 重置5辆普通卡车
                    for _ in range(NORMAL_TRUCK_COUNT):
                        t0 = Truck(is_barrage=False)
                        t0.reset_random(base_speed_mult=1.0)
                        trucks.append(t0)

        if not game_over:
            cat.update()

            # 速度倍率：每吃1分增加0.04倍，上限2.5倍防止太快
            speed_mult = 1.0 + score * 0.04
            if speed_mult > 2.5:
                speed_mult = 2.5

            # 统计普通卡车，不够5辆就新建
            normal_truck_list = [t for t in trucks if not t.is_barrage]
            while len(normal_truck_list) < NORMAL_TRUCK_COUNT:
                new_t = Truck(is_barrage=False)
                new_t.reset_random(base_speed_mult=speed_mult)
                trucks.append(new_t)
                normal_truck_list.append(new_t)

            for t in trucks:
                t.update()
            # 清除跑出屏幕的卡车
            trucks = [t for t in trucks if not t.is_out()]

            # 检测吃到食物
            if mask_collide(cat.get_mask(), cat.get_pos(), food.get_mask(), food.get_pos()):
                score += 1
                food.reset()
                if score >= next_barrage_score:
                    barrage_round_left = 2
                    next_barrage_score += 10
                    barrage_dir = random.choice(["up", "down", "left", "right"])

            # 弹幕生成逻辑
            if barrage_round_left > 0:
                active = False
                if barrage_dir in ("up", "down"):
                    for t in trucks:
                        if t.is_barrage and t.vx == 0:
                            active = True
                            break
                else:
                    for t in trucks:
                        if t.is_barrage and t.vy == 0:
                            active = True
                            break
                if not active:
                    spawn_barrage(barrage_dir)
                    barrage_round_left -= 1

            # 碰撞检测扣血
            for t in trucks:
                if mask_collide(cat.get_mask(), cat.get_pos(), t.get_mask(), t.get_pos()):
                    if cat.hit():
                        game_over = True
                    break

        screen.blit(bg_img, (0, 0))
        food.draw()
        for t in trucks:
            t.draw()
        cat.draw()

        score_text = font.render(f"Score: {score}", True, (255, 255, 255))
        life_text = font.render(f"Life: {cat.life}", True, (255,80,80))
        truck_text = font.render(f"Trucks: {len(trucks)}", True, (255, 255, 255))
        screen.blit(score_text, (20, 20))
        screen.blit(life_text, (20, 55))
        screen.blit(truck_text, (20, 90))

        dir_name = {"up":"⬇从上往下","down":"⬆从下往上","left":"➡从左向右","right":"⬅从右向左"}
        if barrage_round_left > 0:
            tip_text = tip_font.render(f"⚠️弹幕 {dir_name[barrage_dir]} 剩余:{barrage_round_left}", True, (255, 220, 0))
            screen.blit(tip_text, (SCREEN_W//2 - 300, 20))

        if game_over:
            over_text = font.render("Hit! Cat is squashed. Press R to restart", True, (255, 60, 60))
            screen.blit(over_text, (SCREEN_W // 2 - 240, SCREEN_H // 2))

        pygame.display.flip()

    pygame.quit()
    sys.exit()


asyncio.run(_pygbag_loop())
