import pygame
import math
import random
import os
import asyncio

# 网页版（pygbag）：只初始化显示和字体。全量 pygame.init() 会顺带初始化音频，
# 浏览器里会把 SDL 视频驱动抢掉，紧接着的 set_mode 就报 "video driver ... no displays"。
pygame.display.init()
pygame.font.init()
WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("小鱼觅食大冒险")
clock = pygame.time.Clock()

try:
    font = pygame.font.SysFont("simhei", 28)
    font_big = pygame.font.SysFont("simhei", 48)
except:
    font = pygame.font.Font(None, 28)
    font_big = pygame.font.Font(None, 48)

high_score = 0
if os.path.exists("highscore.txt"):  # 网页版：MEMFS 里的存档，刷新即失效，兜住即可
    try:
        with open("highscore.txt", "r") as f:
            high_score = int(f.read())
    except:
        high_score = 0

STATE_START = 0
STATE_PLAY = 1
STATE_END = 2
STATE_PAUSE = 3
game_state = STATE_START

# 道具类型
ITEM_SHIELD = 0
ITEM_MAGNET = 1
ITEM_DOUBLE = 2
ITEM_SLOW = 3
ITEM_BOMB = 4

# 道具配置：颜色、名字
item_info = [
    ((50, 150, 255), "护盾：一段时间免伤"),
    ((200, 50, 200), "磁铁：自动吸引鱼饵"),
    ((255, 200, 0), "双倍分数：吃鱼饵得分×2"),
    ((50, 220, 150), "减速：红色小鱼变慢"),
    ((40, 40, 40), "炸弹：清除所有红色小鱼")
]

class Fish:
    def __init__(self):
        self.x = WIDTH // 2
        self.y = HEIGHT // 2
        self.base_speed = 2.5
        self.speed = self.base_speed
        self.angle = 0
        self.wiggle = 0
        self.unlock_color = False

    def update(self, target_x, target_y):
        dx = target_x - self.x
        dy = target_y - self.y
        dis = math.hypot(dx, dy)

        if dis > 18:
            self.speed = self.base_speed + max(0, (120 - dis) / 40)
            self.x += dx / dis * self.speed
            self.y += dy / dis * self.speed
            self.angle = math.atan2(dy, dx)
        else:
            self.speed = self.base_speed

        self.wiggle += 0.18

    def draw(self):
        fish_surf = pygame.Surface((60, 40), pygame.SRCALPHA)
        bright = min(255, 100 + int(self.speed * 40))

        if self.unlock_color:
            body_color = (
                random.randint(20, 255),
                bright,
                random.randint(80, 255)
            )
        else:
            body_color = (50, bright, 210)

        pygame.draw.ellipse(fish_surf, body_color, (4, 10, 34, 20))

        tail_swing = math.sin(self.wiggle) * 7
        pygame.draw.polygon(fish_surf, (25, 110, 170), [
            (40, 12 + tail_swing),
            (56, 20),
            (40, 28 - tail_swing)
        ])
        pygame.draw.circle(fish_surf, (15, 15, 15), (32, 18), 3)

        rot_surf = pygame.transform.rotate(fish_surf, -math.degrees(self.angle))
        rect = rot_surf.get_rect(center=(self.x, self.y))
        screen.blit(rot_surf, rect)

        for i in range(1, 4):
            trail_alpha = 60 - i * 15
            trail_surf = pygame.Surface((60, 40), pygame.SRCALPHA)
            pygame.draw.ellipse(
                trail_surf,
                (*body_color, trail_alpha),
                (4, 10, 34, 20)
            )
            rot_trail = pygame.transform.rotate(trail_surf, -math.degrees(self.angle))
            tx = self.x - math.cos(self.angle) * i * 8
            ty = self.y - math.sin(self.angle) * i * 8
            screen.blit(rot_trail, rot_trail.get_rect(center=(tx, ty)))


class EnemyFish:
    def __init__(self):
        side = random.choice(["left", "right", "top", "bottom"])
        self.vx = 0
        self.vy = 0
        self.base_spd = random.uniform(1.2, 2.2)

        if side == "left":
            self.x = -30
            self.y = random.randint(50, HEIGHT - 50)
            self.vx = self.base_spd
        elif side == "right":
            self.x = WIDTH + 30
            self.y = random.randint(50, HEIGHT - 50)
            self.vx = -self.base_spd
        elif side == "top":
            self.x = random.randint(50, WIDTH - 50)
            self.y = -30
            self.vy = self.base_spd
        else:
            self.x = random.randint(50, WIDTH - 50)
            self.y = HEIGHT + 30
            self.vy = -self.base_spd

        self.angle = math.atan2(self.vy, self.vx)
        self.wiggle = 0
        self.slowed = False

    def update(self):
        spd = self.base_spd * 0.4 if self.slowed else self.base_spd
        if self.vx != 0:
            self.vx = spd if self.vx > 0 else -spd
        if self.vy != 0:
            self.vy = spd if self.vy > 0 else -spd
        self.x += self.vx
        self.y += self.vy
        self.wiggle += 0.22

    def draw(self):
        fish_surf = pygame.Surface((50, 32), pygame.SRCALPHA)
        pygame.draw.ellipse(fish_surf, (190, 40, 40), (3, 8, 28, 16))

        tail_swing = math.sin(self.wiggle) * 5
        pygame.draw.polygon(fish_surf, (120, 20, 20), [
            (32, 9 + tail_swing),
            (46, 16),
            (32, 23 - tail_swing)
        ])
        pygame.draw.circle(fish_surf, (10, 10, 10), (24, 14), 2)

        rot_surf = pygame.transform.rotate(fish_surf, -math.degrees(self.angle))
        rect = rot_surf.get_rect(center=(self.x, self.y))
        screen.blit(rot_surf, rect)

    def out_of_screen(self):
        return (
            self.x < -60
            or self.x > WIDTH + 60
            or self.y < -60
            or self.y > HEIGHT + 60
        )


class Bubble:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.radius = random.randint(3, 8)
        self.speed_y = random.uniform(0.5, 1.2)
        self.alpha = 255

    def update(self):
        self.y -= self.speed_y
        self.alpha -= 1.2

    def draw(self):
        bubble_surf = pygame.Surface(
            (self.radius * 2, self.radius * 2),
            pygame.SRCALPHA
        )
        c = (220, 240, 255, int(self.alpha))
        pygame.draw.circle(
            bubble_surf,
            c,
            (self.radius, self.radius),
            self.radius,
            1
        )
        screen.blit(bubble_surf, (self.x - self.radius, self.y - self.radius))


class Seaweed:
    def __init__(self, base_x):
        self.base_x = base_x
        self.base_y = HEIGHT
        self.height = random.randint(80, 160)
        self.swing_speed = random.uniform(0.025, 0.045)
        self.phase = random.random() * math.pi * 2

    def draw(self):
        self.phase += self.swing_speed
        offset = math.sin(self.phase) * 6
        points = []
        seg_num = 7

        for i in range(seg_num):
            t = i / (seg_num - 1)
            px = self.base_x + offset * t
            py = self.base_y - self.height * t
            points.append((px, py))

        pygame.draw.lines(screen, (20, 130, 60), False, points, 4)


class Sparkle:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.size = random.uniform(2, 4)
        self.alpha = 255
        self.fade_speed = random.uniform(2, 4)
        self.twinkle_phase = random.random() * math.pi * 2

    def update(self):
        self.twinkle_phase += 0.15
        self.alpha -= self.fade_speed

    def draw(self):
        bright = int(abs(math.sin(self.twinkle_phase)) * self.alpha)
        bright = max(0, min(255, bright))

        sparkle_surf = pygame.Surface((10, 10), pygame.SRCALPHA)
        pygame.draw.circle(
            sparkle_surf,
            (255, 255, 220, bright),
            (5, 5),
            self.size
        )
        screen.blit(sparkle_surf, (self.x, self.y))


class Food:
    def __init__(self, speed, is_gold=False):
        self.x = random.randint(20, WIDTH - 20)
        self.y = -12
        self.is_gold = is_gold
        if self.is_gold:
            self.radius = 12
            self.point = 50
        else:
            self.type = random.choice(["small", "mid", "big"])
            if self.type == "small":
                self.radius = 3
                self.point = 5
            elif self.type == "mid":
                self.radius = 6
                self.point = 10
            else:
                self.radius = 10
                self.point = 20
        self.speed_y = speed
        self.alpha = 255

    def update(self):
        self.y += self.speed_y
        self.alpha -= 0.35

    def draw(self):
        food_surf = pygame.Surface(
            (self.radius * 2, self.radius * 2),
            pygame.SRCALPHA
        )
        if self.is_gold:
            color = (255, 215, 0, int(self.alpha))
        else:
            color = (255, 210, 80, int(self.alpha))
        pygame.draw.circle(
            food_surf,
            color,
            (self.radius, self.radius),
            self.radius
        )
        screen.blit(food_surf, (self.x - self.radius, self.y - self.radius))


class Item:
    def __init__(self, speed):
        self.x = random.randint(30, WIDTH - 30)
        self.y = -15
        self.speed_y = speed
        self.type = random.choice([ITEM_SHIELD, ITEM_MAGNET, ITEM_DOUBLE, ITEM_SLOW, ITEM_BOMB])
        self.radius = 14
        self.alpha = 255

    def update(self):
        self.y += self.speed_y
        self.alpha -= 0.2

    def draw(self):
        surf = pygame.Surface((self.radius*2, self.radius*2), pygame.SRCALPHA)
        colors = {
            ITEM_SHIELD:(50,150,255),
            ITEM_MAGNET:(200,50,200),
            ITEM_DOUBLE:(255,200,0),
            ITEM_SLOW:(50,220,150),
            ITEM_BOMB:(40,40,40)
        }
        c = colors[self.type]
        pygame.draw.circle(surf, (*c, int(self.alpha)), (self.radius,self.radius), self.radius)
        screen.blit(surf, (self.x-self.radius, self.y-self.radius))


class EatEffect:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.r = 5
        self.max_r = 40
        self.alpha = 220

    def update(self):
        self.r += 2
        self.alpha -= 8

    def draw(self):
        if self.alpha <=0:
            return
        surf = pygame.Surface((self.max_r*2, self.max_r*2), pygame.SRCALPHA)
        pygame.draw.circle(surf, (255,220,80, int(self.alpha)), (self.max_r,self.max_r), self.r, 2)
        screen.blit(surf, (self.x-self.max_r, self.y-self.max_r))

class Flash:
    def __init__(self):
        self.alpha = 0
    def trigger(self):
        self.alpha = 120
    def update(self):
        self.alpha = max(0, self.alpha - 6)
    def draw(self):
        if self.alpha <=0:
            return
        surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        surf.fill((255,30,30, self.alpha))
        screen.blit(surf, (0,0))


def reset_game():
    global fish, bubble_list, sparkle_list, tail_bubbles
    global ripples, food_list, enemy_list, item_list, eat_effects
    global score, hp, start_ticks, light_on, food_timer, flash
    global shield_time, magnet_time, double_time, slow_time
    global combo, max_combo, new_record
    fish = Fish()
    bubble_list = []
    sparkle_list = []
    tail_bubbles = []
    ripples = []
    food_list = []
    enemy_list = []
    item_list = []
    eat_effects = []
    score = 0
    hp = 3
    start_ticks = pygame.time.get_ticks()
    light_on = True
    food_timer = 0
    flash = Flash()
    shield_time = 0
    magnet_time = 0
    double_time = 0
    slow_time = 0
    combo = 0
    max_combo = 0
    new_record = False

fish = Fish()
seaweeds = [Seaweed(x) for x in range(40, WIDTH, 90)]
enemy_list = []
item_list = []
eat_effects = []
score = 0
hp = 3
game_time = 60
start_ticks = 0
light_on = True
tail_bubbles = []
ripples = []
food_list = []
bubble_list = []
sparkle_list = []
food_timer = 0
flash = Flash()
shield_time = 0
magnet_time = 0
double_time = 0
slow_time = 0
combo = 0
max_combo = 0
new_record = False

run = True

async def _pygbag_loop():
    global combo, food_timer, game_state, high_score, hp, light_on, new_record, run, score
    while run:
        mouse_x, mouse_y = pygame.mouse.get_pos()
        screen.fill((18, 55, 85))

        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                run = False
            if e.type == pygame.KEYDOWN:
                if game_state == STATE_END:
                    game_state = STATE_START
                elif game_state == STATE_START:
                    game_state = STATE_PLAY
                    reset_game()
                elif game_state == STATE_PLAY:
                    if e.key == pygame.K_SPACE:
                        light_on = not light_on
                    if e.key == pygame.K_p:
                        game_state = STATE_PAUSE
                elif game_state == STATE_PAUSE:
                    if e.key == pygame.K_p:
                        game_state = STATE_PLAY

            if e.type == pygame.MOUSEMOTION:
                if game_state == STATE_PLAY and random.random() < 0.12:
                    ripples.append({
                        'x': e.pos[0],
                        'y': e.pos[1],
                        'radius': 5,
                        'alpha': 180
                    })

        for sw in seaweeds:
            sw.draw()

        if game_state == STATE_START:
            title = font_big.render("🐟 小鱼觅食大冒险", True, (220, 240, 255))
            hint = font.render("按任意键开始 | P键暂停", True, (200, 220, 240))
            t1 = font.render("鼠标移动控制小鱼", True, (180, 210, 230))
            t2 = font.render("鱼饵从天掉落，金色鱼饵高分", True, (180, 210, 230))
            t4 = font.render("连续吃鱼饵触发连击加成！300分解锁彩色皮肤", True, (180, 210, 230))
            t5 = font.render(f"历史最高分：{high_score}", True, (255, 220, 100))

            screen.blit(title, title.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 160)))
            screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 100)))
            screen.blit(t1, t1.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 60)))
            screen.blit(t2, t2.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 30)))
            screen.blit(t4, t4.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 20)))

            # ========== 道具图例在这里 ==========
            y_start = HEIGHT // 2 + 60
            for idx, (color, txt) in enumerate(item_info):
                cy = y_start + idx * 32
                pygame.draw.circle(screen, color, (WIDTH//2 - 120, cy), 12)
                text_surf = font.render(txt, True, (220,220,220))
                screen.blit(text_surf, (WIDTH//2 - 90, cy - 14))

            screen.blit(t5, t5.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 230)))

        elif game_state == STATE_PLAY:
            passed_sec = (pygame.time.get_ticks() - start_ticks) / 1000
            remain_sec = max(0, game_time - passed_sec)
            diff = 1 + passed_sec / 60

            if remain_sec <= 0 or hp <= 0:
                game_state = STATE_END
                if score > high_score:
                    high_score = score
                    new_record = True
                    with open("highscore.txt", "w") as f:
                        f.write(str(high_score))

            fish.update(mouse_x, mouse_y)
            if score >= 300:
                fish.unlock_color = True

            # 道具计时
            if shield_time > 0: shield_time -= 1
            if magnet_time > 0: magnet_time -= 1
            if double_time > 0: double_time -= 1
            if slow_time > 0: slow_time -= 1

            # 生成敌人
            if random.random() < 0.008 * diff:
                en = EnemyFish()
                enemy_list.append(en)

            if random.random() < 0.08:
                bubble_list.append(Bubble(fish.x + random.randint(-15,15), fish.y + random.randint(-15,15)))
            if random.random() < 0.3:
                sparkle_list.append(Sparkle(fish.x + random.randint(-30,30), fish.y + random.randint(-30,30)))
            if random.random() < 0.35:
                tail_bubbles.append({
                    'x': fish.x - math.cos(fish.angle) * 25,
                    'y': fish.y - math.sin(fish.angle) * 25,
                    'alpha': 180,
                    'size': random.randint(2,5)
                })

            food_timer += 1
            food_interval = max(25, 70 - int(passed_sec * 1.4))
            if food_timer >= food_interval:
                food_timer = 0
                fall_speed = 0.9 + random.uniform(0,0.6) + passed_sec / 90
                if random.random() < 0.08:
                    food_list.append(Food(fall_speed, is_gold=True))
                else:
                    food_list.append(Food(fall_speed))
                if random.random() < 0.04:
                    item_list.append(Item(fall_speed))

            # 磁铁吸引鱼饵
            if magnet_time > 0:
                for fd in food_list:
                    dx = fish.x - fd.x
                    dy = fish.y - fd.y
                    d = math.hypot(dx, dy)
                    if d < 160 and d > 0:
                        fd.x += dx / d * 3
                        fd.y += dy / d * 3

            # 更新气泡、闪光、尾泡、涟漪
            for b in bubble_list[:]:
                b.update()
                b.draw()
                if b.alpha <=0 or b.y <0: bubble_list.remove(b)
            for s in sparkle_list[:]:
                dist = math.hypot(s.x-fish.x, s.y-fish.y)
                if dist <22: sparkle_list.remove(s)
                else:
                    s.update()
                    s.draw()
                    if s.alpha <=0: sparkle_list.remove(s)
            for tb in tail_bubbles[:]:
                tb['alpha'] -=4
                tb['x'] += random.uniform(-0.4,0.4)
                tb['y'] += random.uniform(-0.2,0.6)
                tb_surf = pygame.Surface((tb['size']*2, tb['size']*2), pygame.SRCALPHA)
                c = (180,220,255, int(tb['alpha']))
                pygame.draw.circle(tb_surf, c, (tb['size'], tb['size']), tb['size'])
                screen.blit(tb_surf, (tb['x']-tb['size'], tb['y']-tb['size']))
                if tb['alpha'] <=0: tail_bubbles.remove(tb)
            for rp in ripples[:]:
                rp['radius'] +=0.9
                rp['alpha'] -=3
                rp_surf = pygame.Surface((rp['radius']*2, rp['radius']*2), pygame.SRCALPHA)
                c = (120,200,255, int(rp['alpha']))
                pygame.draw.circle(rp_surf, c, (rp['radius'], rp['radius']), rp['radius'], 1)
                screen.blit(rp_surf, (rp['x']-rp['radius'], rp['y']-rp['radius']))
                if rp['alpha'] <=0: ripples.remove(rp)

            # 鱼饵碰撞
            for fd in food_list[:]:
                fd.update()
                fd.draw()
                d = math.hypot(fd.x - fish.x, fd.y - fish.y)
                if d < 30:
                    add = fd.point
                    if double_time>0: add *=2
                    add += int(add * combo * 0.1)
                    score += add
                    combo +=1
                    if combo > max_combo: max_combo = combo
                    eat_effects.append(EatEffect(fd.x, fd.y))
                    food_list.remove(fd)
                    continue
                if fd.alpha <=0 or fd.y>HEIGHT+20:
                    food_list.remove(fd)
                    combo = 0

            # 道具碰撞
            for it in item_list[:]:
                it.update()
                it.draw()
                d = math.hypot(it.x-fish.x, it.y-fish.y)
                if d < 28:
                    if it.type == ITEM_SHIELD: shield_time = 300
                    elif it.type == ITEM_MAGNET: magnet_time = 300
                    elif it.type == ITEM_DOUBLE: double_time = 300
                    elif it.type == ITEM_SLOW: slow_time = 300
                    elif it.type == ITEM_BOMB: enemy_list.clear()
                    item_list.remove(it)
                    continue
                if it.alpha <=0 or it.y>HEIGHT+20:
                    item_list.remove(it)

            # 敌人
            for en in enemy_list[:]:
                en.slowed = slow_time>0
                en.update()
                en.draw()
                d = math.hypot(en.x-fish.x, en.y-fish.y)
                if d <32:
                    if shield_time <=0:
                        hp -=1
                        flash.trigger()
                        combo =0
                    enemy_list.remove(en)
                    continue
                if en.out_of_screen(): enemy_list.remove(en)

            # 吃饵光圈特效
            for ef in eat_effects[:]:
                ef.update()
                ef.draw()
                if ef.alpha <=0: eat_effects.remove(ef)

            fish.draw()
            # 护盾圈
            if shield_time>0:
                pygame.draw.circle(screen, (80,180,255, 120), (int(fish.x), int(fish.y)), 35, 2)

            flash.update()
            flash.draw()

            if light_on:
                light_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                light_surf.fill((0,0,0,210))
                pygame.draw.circle(light_surf, (0,0,0,0), (mouse_x, mouse_y), 170)
                screen.blit(light_surf, (0,0))

            # UI文字
            score_text = font.render(f"分数：{score}", True, (220,240,255))
            time_text = font.render(f"剩余时间：{int(remain_sec)}s", True, (220,240,255))
            hp_text = font.render(f"生命：{'❤️'*hp}", True, (255,100,100))
            high_text = font.render(f"最高：{high_score}", True, (255,220,100))
            combo_text = font.render(f"连击：{combo}", True, (255,255,120))
            screen.blit(score_text, (15,15))
            screen.blit(time_text, (15,50))
            screen.blit(hp_text, (15,85))
            screen.blit(high_text, (15,120))
            screen.blit(combo_text, (15,155))
            if score >=300:
                tip = font.render("✨ 皮肤已解锁！", True, (255,220,100))
                screen.blit(tip, (15,185))

        elif game_state == STATE_PAUSE:
            fish.draw()
            pause_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            pause_surf.fill((0,0,0,150))
            screen.blit(pause_surf, (0,0))
            pause_text = font_big.render("暂停", True, (255,255,255))
            hint_p = font.render("按 P 继续游戏", True, (220,220,220))
            screen.blit(pause_text, pause_text.get_rect(center=(WIDTH//2, HEIGHT//2 - 40)))
            screen.blit(hint_p, hint_p.get_rect(center=(WIDTH//2, HEIGHT//2 + 20)))

        elif game_state == STATE_END:
            fish.draw()
            end_title = font_big.render("游戏结束！", True, (255,220,220))
            score_show = font_big.render(f"得分：{score}", True, (220,240,255))
            best = font.render(f"历史最高：{high_score}", True, (255,220,100))
            combo_info = font.render(f"最高连击：{max_combo}", True, (220,220,220))
            restart_hint = font.render("按任意键返回主页", True, (200,220,240))
            screen.blit(end_title, end_title.get_rect(center=(WIDTH//2, HEIGHT//2 - 110)))
            screen.blit(score_show, score_show.get_rect(center=(WIDTH//2, HEIGHT//2 - 50)))
            screen.blit(best, best.get_rect(center=(WIDTH//2, HEIGHT//2 - 10)))
            screen.blit(combo_info, combo_info.get_rect(center=(WIDTH//2, HEIGHT//2 + 30)))
            if new_record:
                new_rec = font_big.render("🎉 新纪录！", True, (255,215,0))
                screen.blit(new_rec, new_rec.get_rect(center=(WIDTH//2, HEIGHT//2 + 80)))
            screen.blit(restart_hint, restart_hint.get_rect(center=(WIDTH//2, HEIGHT//2 + 140)))

        pygame.display.flip()
        clock.tick(60)
        await asyncio.sleep(0)

    pygame.quit()


asyncio.run(_pygbag_loop())
