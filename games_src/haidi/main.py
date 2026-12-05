import pygame
import sys
import math
import random
import asyncio
pygame.init()
WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("小鱼海底冒险【升级版】")
clock = pygame.time.Clock()
# 颜色
WHITE = (255, 255, 255)
RED = (255, 60, 60)
GREEN = (60, 255, 100)
BLUE_LIGHT = (120, 200, 255)
YELLOW = (255, 255, 100)
DARK_BLUE = (5, 20, 60)
# 字体
font_big = pygame.font.SysFont("simhei", 48)
font_mid = pygame.font.SysFont("simhei", 32)
font_small = pygame.font.SysFont("simhei", 24)
# 资源（已修改路径，图片在media文件夹）
bg = pygame.image.load("media/sea_bg.jpg").convert()
bg = pygame.transform.scale(bg, (WIDTH, HEIGHT))
fish_img = pygame.image.load("media/yu.jpg").convert_alpha()
fish_img = pygame.transform.scale(fish_img, (160, 140))
fish_original = fish_img.copy()
# 游戏状态
STATE_START = 0
STATE_PLAY = 1
STATE_GAMEOVER = 2
game_state = STATE_START
score = 0
high_score = 0
hp = 3
max_hp = 3
fc_x = 200
fc_y = 260
fish_speed = 6
sway_timer = 0
# 无敌状态
invincible = False
invincible_timer = 0
INV_TIME = 1200
collect_list = []
danger_list = []
particle_list = []
# 气泡
bubbles = []
for _ in range(22):
    bx = random.randint(0, WIDTH)
    by = random.randint(0, HEIGHT)
    br = random.randint(2, 9)
    speed = random.uniform(0.4, 1.3)
    bubbles.append([bx, by, br, speed])
# 背景粒子
particles = []
for _ in range(40):
    px = random.randint(0, WIDTH)
    py = random.randint(0, HEIGHT)
    ps = random.uniform(0.2, 0.8)
    particles.append([px, py, ps])
def spawn_collect():
    r = random.randint(12, 20)
    x = random.randint(50, WIDTH - 50)
    y = random.randint(50, HEIGHT - 50)
    return {"x": x, "y": y, "r": r, "vy": random.uniform(-0.6, -0.2)}
def spawn_danger():
    r = random.randint(25, 40)
    x = random.randint(50, WIDTH - 50)
    y = random.randint(50, HEIGHT - 50)
    # 根据分数提高危险物速度
    spd = -0.15 - min(score / 300, 0.4)
    return {"x": x, "y": y, "r": r, "vy": spd}
def add_particle(x, y):
    """吃到光点的闪光粒子"""
    for _ in range(8):
        angle = random.random() * math.pi * 2
        spd = random.uniform(1, 3)
        particle_list.append({
            "x": x, "y": y,
            "vx": math.cos(angle) * spd,
            "vy": math.sin(angle) * spd,
            "life": 25,
            "color": YELLOW
        })
# 初始生成
for _ in range(6):
    collect_list.append(spawn_collect())
for _ in range(3):
    danger_list.append(spawn_danger())
def draw_start_screen():
    screen.blit(bg, (0, 0))
    title = font_big.render("小鱼海底冒险", True, WHITE)
    tip1 = font_mid.render("鼠标控制小鱼游动", True, WHITE)
    tip2 = font_mid.render("收集光点加分，避开红色危险物", True, WHITE)
    tip3 = font_mid.render("按空格键开始游戏", True, BLUE_LIGHT)
    screen.blit(title, title.get_rect(center=(WIDTH//2, HEIGHT//2 - 120)))
    screen.blit(tip1, tip1.get_rect(center=(WIDTH//2, HEIGHT//2 - 40)))
    screen.blit(tip2, tip2.get_rect(center=(WIDTH//2, HEIGHT//2 + 10)))
    screen.blit(tip3, tip3.get_rect(center=(WIDTH//2, HEIGHT//2 + 70)))
def draw_gameover_screen():
    screen.blit(bg, (0, 0))
    over_text = font_big.render("游戏结束", True, RED)
    score_text = font_mid.render(f"本次得分：{score}", True, WHITE)
    best_text = font_mid.render(f"最高分：{high_score}", True, YELLOW)
    tip = font_mid.render("按空格键重新开始", True, BLUE_LIGHT)
    screen.blit(over_text, over_text.get_rect(center=(WIDTH//2, HEIGHT//2 - 120)))
    screen.blit(score_text, score_text.get_rect(center=(WIDTH//2, HEIGHT//2 - 60)))
    screen.blit(best_text, best_text.get_rect(center=(WIDTH//2, HEIGHT//2 - 10)))
    screen.blit(tip, tip.get_rect(center=(WIDTH//2, HEIGHT//2 + 50)))
def reset_game():
    global score, hp, fc_x, fc_y, collect_list, danger_list, particle_list, invincible
    score = 0
    hp = 3
    fc_x = 200
    fc_y = 260
    invincible = False
    collect_list.clear()
    danger_list.clear()
    particle_list.clear()
    for _ in range(6):
        collect_list.append(spawn_collect())
    for _ in range(3):
        danger_list.append(spawn_danger())
running = True
pygame.mouse.set_visible(False)  # 隐藏鼠标光标

async def _pygbag_loop():
    global fc_x, fc_y, game_state, high_score, hp, invincible, invincible_timer, running, score, sway_timer
    while running:
        time_now = pygame.time.get_ticks()
        dt = clock.tick(60)
        await asyncio.sleep(0)
        sway_timer += dt
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                if event.key == pygame.K_SPACE:
                    if game_state == STATE_START or game_state == STATE_GAMEOVER:
                        reset_game()
                        game_state = STATE_PLAY
        if game_state == STATE_START:
            draw_start_screen()
            pygame.display.flip()
            continue
        if game_state == STATE_GAMEOVER:
            if score > high_score:
                high_score = score
            draw_gameover_screen()
            pygame.display.flip()
            continue
        # ========== 游戏进行中 ==========
        screen.blit(bg, (0, 0))
        # 水层蒙版，缓慢明暗变化
        water_alpha = 20 + 10 * math.sin(time_now / 2000)
        water_overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        water_overlay.fill((8, 55, 100, int(water_alpha)))
        screen.blit(water_overlay, (0, 0))
        # 光束
        for i in range(5):
            beam_x = 140 + i * 140 + math.sin(time_now / 1500 + i) * 25
            beam_w = 70 + math.sin(time_now / 1100 + i) * 12
            beam = pygame.Surface((beam_w, HEIGHT // 2), pygame.SRCALPHA)
            pygame.draw.polygon(
                beam,
                (255, 255, 220, 22),
                [(0, 0), (beam_w, 0), (beam_w * 0.7, HEIGHT // 2), (beam_w * 0.3, HEIGHT // 2)]
            )
            screen.blit(beam, (beam_x - beam_w // 2, 0))
        # 气泡
        for b in bubbles:
            b[1] -= b[3]
            b[0] += math.sin(time_now / 500 + b[2]) * 0.3
            pygame.draw.circle(screen, (230, 255, 255, 180), (int(b[0]), int(b[1])), b[2], 1)
            if b[1] < -20:
                b[0] = random.randint(0, WIDTH)
                b[1] = HEIGHT + 20
                b[2] = random.randint(2, 9)
                b[3] = random.uniform(0.4, 1.3)
        # 背景微光粒子
        for p in particles:
            p[1] -= p[2] * 0.3
            p[0] += math.sin(time_now / 700 + p[2] * 10) * 0.15
            pygame.draw.circle(screen, (255, 255, 255, 40), (int(p[0]), int(p[1])), 1)
            if p[1] < -10:
                p[0] = random.randint(0, WIDTH)
                p[1] = HEIGHT + 10
                p[2] = random.uniform(0.2, 0.8)
        # 无敌计时
        if invincible:
            invincible_timer -= dt
            if invincible_timer <= 0:
                invincible = False
        mx, my = pygame.mouse.get_pos()
        dx = mx - fc_x
        dy = my - fc_y
        dist = math.hypot(dx, dy)
        if dist > 1:
            fc_x += dx / dist * fish_speed
            fc_y += dy / dist * fish_speed
        # 鱼水平翻转逻辑（原图鱼头朝左）
        if mx > fc_x:
            draw_fish = pygame.transform.flip(fish_original, True, False)
        else:
            draw_fish = fish_original.copy()
        # 游动摆动（上下偏移）
        sway = math.sin(sway_timer / 180) * 2
        # 无敌闪烁
        show_fish = True
        if invincible:
            if (time_now // 100) % 2 == 0:
                show_fish = False
        if show_fish:
            rect = draw_fish.get_rect(center=(fc_x, fc_y + sway))
            screen.blit(draw_fish, rect)
        # 边界限制
        if fc_x < 80: fc_x = 80
        if fc_x > WIDTH - 80: fc_x = WIDTH - 80
        if fc_y < 70: fc_y = 70
        if fc_y > HEIGHT - 70: fc_y = HEIGHT - 70
        # 收集光点
        for c in collect_list:
            c["y"] += c["vy"]
            pygame.draw.circle(screen, (255, 255, 120), (int(c["x"]), int(c["y"])), c["r"])
            pygame.draw.circle(screen, (255, 255, 255), (int(c["x"]), int(c["y"])), c["r"] - 4)
            dist_c = math.hypot(c["x"] - fc_x, c["y"] - fc_y)
            if dist_c < c["r"] + 50:
                score += 10
                add_particle(c["x"], c["y"])
                c.update(spawn_collect())
            if c["y"] < -20:
                c.update(spawn_collect())
        # 危险障碍物
        for d in danger_list:
            d["y"] += d["vy"]
            pygame.draw.circle(screen, (220, 40, 40), (int(d["x"]), int(d["y"])), d["r"])
            pygame.draw.circle(screen, (80, 0, 0), (int(d["x"]), int(d["y"])), d["r"] - 6)
            dist_d = math.hypot(d["x"] - fc_x, d["y"] - fc_y)
            if dist_d < d["r"] + 45 and not invincible:
                hp -= 1
                invincible = True
                invincible_timer = INV_TIME
                d.update(spawn_danger())
                if hp <= 0:
                    game_state = STATE_GAMEOVER
            if d["y"] < -20:
                d.update(spawn_danger())
        # 更新吃到光点的粒子
        for pt in particle_list[:]:
            pt["x"] += pt["vx"]
            pt["y"] += pt["vy"]
            pt["life"] -= 1
            pygame.draw.circle(screen, pt["color"], (int(pt["x"]), int(pt["y"])), 4)
            if pt["life"] <= 0:
                particle_list.remove(pt)
        # ========= UI 血条 + 分数 =========
        score_surf = font_small.render(f"分数：{score}", True, WHITE)
        screen.blit(score_surf, (10, 10))
        # 血条
        bar_w = 120
        bar_h = 16
        pygame.draw.rect(screen, (60, 60, 60), (10, 40, bar_w, bar_h))
        hp_fill = (hp / max_hp) * bar_w
        pygame.draw.rect(screen, RED, (10, 40, hp_fill, bar_h))
        if invincible:
            inv_text = font_small.render("无敌！", True, GREEN)
            screen.blit(inv_text, (10, 65))
        pygame.display.flip()
    pygame.quit()
    sys.exit()


asyncio.run(_pygbag_loop())
