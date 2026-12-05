import pygame
import math
import random
import asyncio

# 初始化 Pygame
pygame.init()
WIDTH, HEIGHT = 900, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
# 标题修改为“作业”
pygame.display.set_caption("作业")
clock = pygame.time.Clock()

# 颜色配置
SKY_TOP = (100, 170, 240)
SKY_BOTTOM = (200, 230, 255)
LAND_TOP = (150, 210, 140)
LAND_BOTTOM = (80, 140, 90)
WATER_TOP = (40, 120, 170)
WATER_BOTTOM = (10, 40, 80)

random.seed(42)

# ---------- 元素生成 (全屏散布) ----------
clouds = [[random.randint(0, WIDTH), random.randint(0, HEIGHT), random.randint(40, 90), random.uniform(0.2, 0.6)] for _
          in range(15)]
# 鸟群
birds = []
for _ in range(3):
    base_x, base_y = random.randint(100, WIDTH - 100), random.randint(50, HEIGHT - 50)
    for i in range(6):
        birds.append([base_x + random.randint(-60, 60), base_y + random.randint(-40, 40), random.randint(6, 12),
                      random.uniform(0, math.pi * 2), random.uniform(0.5, 1.5), 0, 0, 0])

land_items = [(random.randint(20, WIDTH - 20), random.randint(0, HEIGHT), random.randint(15, 50),
               random.choice(['tree', 'bush', 'flower'])) for _ in range(60)]
# 猫狗：[x, y, 方向, 速度, 状态(0正常, 1被抓)]
cats = [
    [random.randint(50, WIDTH - 50), random.randint(50, HEIGHT - 50), random.choice([-1, 1]), random.uniform(1, 2), 0]
    for _ in range(6)]
dogs = [
    [random.randint(50, WIDTH - 50), random.randint(50, HEIGHT - 50), random.choice([-1, 1]), random.uniform(1.5, 2.5),
     0] for _ in range(5)]
leaves = [[random.randint(0, WIDTH), random.randint(0, HEIGHT), random.randint(4, 8), random.uniform(0.5, 2.0),
           random.uniform(0, math.pi * 2)] for _ in range(40)]

seaweeds = [(random.randint(0, WIDTH), random.randint(50, 600), random.randint(-20, 20)) for _ in range(50)]
# 鱼：[x, y, size, 方向, 速度, 状态(0正常, 1被抓)]
fishes = [[random.randint(0, WIDTH), random.randint(50, HEIGHT - 50), random.randint(8, 20), random.choice([-1, 1]),
           random.uniform(0.5, 1.5), 0] for _ in range(30)]
bubbles = []
caustics = [[random.randint(0, WIDTH), random.randint(0, HEIGHT), random.randint(40, 100), random.uniform(0.5, 1.5)] for
            _ in range(20)]

# 攻击特效存储
lasers = []
grab_effect = 0


# 辅助函数: 绘制渐变背景
def draw_gradient_rect(surface, top_color, bottom_color):
    for i in range(HEIGHT):
        ratio = i / HEIGHT
        r = int(top_color[0] * (1 - ratio) + bottom_color[0] * ratio)
        g = int(top_color[1] * (1 - ratio) + bottom_color[1] * ratio)
        b = int(top_color[2] * (1 - ratio) + bottom_color[2] * ratio)
        pygame.draw.line(surface, (r, g, b), (0, i), (WIDTH, i))


# ---------- 绘制场景 ----------
def draw_sky_scene(surface, time_sec):
    draw_gradient_rect(surface, SKY_TOP, SKY_BOTTOM)

    # 阳光
    sun_x, sun_y = WIDTH // 2, -100
    for i in range(15):
        angle = (time_sec * 0.05) + (i * math.pi / 7.5)
        end_x = sun_x + math.cos(angle) * 1500
        end_y = sun_y + math.sin(angle) * 1500
        ray_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        pygame.draw.line(ray_surf, (255, 255, 200, 15), (sun_x, sun_y), (end_x, end_y), 120)
        surface.blit(ray_surf, (0, 0))

    # 云朵
    for cloud in clouds:
        x, y, size, speed = cloud
        draw_x = (x + time_sec * speed * 20) % (WIDTH + size * 2) - size
        cloud_surf = pygame.Surface((size * 2, size * 1.5), pygame.SRCALPHA)
        pygame.draw.ellipse(cloud_surf, (255, 255, 255, 180), (0, size * 0.3, size * 1.8, size * 0.9))
        pygame.draw.ellipse(cloud_surf, (255, 255, 255, 220), (size * 0.4, 0, size * 1.2, size * 1.0))
        surface.blit(cloud_surf, (draw_x, y))

    # 飞鸟
    for bird in birds:
        x, y, size, phase, speed, state, rot, fall_speed = bird
        if state == 0:
            fly_x = (x + time_sec * speed * 30) % (WIDTH + 100) - 50
            fly_y = y + math.sin(time_sec * 2 + phase) * 20
            bird[0], bird[1] = fly_x, fly_y
            wing = math.sin(time_sec * 8 + phase) * 0.8 + 0.8
            bird_color = (60, 60, 80)
            pygame.draw.polygon(surface, bird_color, [(fly_x, fly_y), (fly_x - size * 0.8, fly_y - size * wing),
                                                      (fly_x - size * 1.4, fly_y - size * 0.2)])
            pygame.draw.polygon(surface, bird_color, [(fly_x, fly_y), (fly_x + size * 0.8, fly_y - size * wing),
                                                      (fly_x + size * 1.4, fly_y - size * 0.2)])
        else:
            bird[1] += fall_speed
            bird[6] += 15
            if bird[1] < HEIGHT + 50:
                pygame.draw.circle(surface, (255, 255, 0), (int(bird[0] - 5), int(bird[1] - 10)), 3)
                pygame.draw.circle(surface, (255, 255, 0), (int(bird[0] + 5), int(bird[1] - 10)), 3)
                angle = math.radians(bird[6])
                dx, dy = math.cos(angle) * size, math.sin(angle) * size
                pygame.draw.line(surface, (100, 50, 50), (bird[0] - dx, bird[1] - dy), (bird[0] + dx, bird[1] + dy), 3)

    for laser in lasers[:]:
        lx1, ly1, lx2, ly2, life = laser
        if life > 0:
            pygame.draw.line(surface, (255, 0, 0), (lx1, ly1), (lx2, ly2), 6)
            pygame.draw.line(surface, (255, 255, 200), (lx1, ly1), (lx2, ly2), 2)
            laser[4] -= 1
        else:
            lasers.remove(laser)


def draw_land_scene(surface, time_sec, mouse_x, mouse_y):
    draw_gradient_rect(surface, LAND_TOP, LAND_BOTTOM)

    # 远山
    for i in range(5):
        base_x = (i * 250 + (time_sec * 10) % 250) % (WIDTH + 300) - 150
        pygame.draw.ellipse(surface, (110, 170, 110), (base_x, HEIGHT // 2 - 50, 350, 120))

    for (x, y, size, typ) in land_items:
        if typ == 'tree':
            pygame.draw.rect(surface, (100, 60, 30), (x - 4, y, 8, size * 0.8))
            pygame.draw.circle(surface, (50, 120, 50), (int(x), int(y - 4)), int(size * 0.7))
            pygame.draw.circle(surface, (80, 160, 80), (int(x - 10), int(y - 15)), int(size * 0.5))
        elif typ == 'bush':
            pygame.draw.ellipse(surface, (60, 130, 60), (x - size * 0.6, y, size * 1.2, size * 0.5))
        elif typ == 'flower':
            pygame.draw.line(surface, (70, 120, 50), (x, y), (x, y - size * 0.6), 3)
            petal_color = (255, 150, 180) if random.random() > 0.5 else (255, 220, 100)
            for ang in range(0, 360, 60):
                rad = math.radians(ang)
                px = x + math.cos(rad) * size * 0.25
                py = y - size * 0.6 + math.sin(rad) * size * 0.25
                pygame.draw.circle(surface, petal_color, (int(px), int(py)), int(size * 0.15))

    for l in leaves:
        x, y, size, speed, phase = l
        l[1] += speed
        l[0] += math.sin(time_sec * 3 + phase) * 2
        if l[1] > HEIGHT:
            l[1] = -10
            l[0] = random.randint(0, WIDTH)
        pygame.draw.ellipse(surface, (200, 180, 100), (l[0], l[1], size, size * 0.6))

    # 猫狗
    for entity_list, is_dog in [(cats, False), (dogs, True)]:
        for ent in entity_list:
            x, y, direction, speed, state = ent
            if state == 0:
                ent[0] += direction * speed
                if ent[0] > WIDTH + 40 or ent[0] < -40: ent[2] *= -1
                dist = math.hypot(ent[0] - mouse_x, ent[1] - mouse_y)
                if grab_effect > 0 and dist < 100:
                    ent[4] = 1
                    continue
                if is_dog:
                    pygame.draw.ellipse(surface, (160, 110, 80), (x, y, 40, 20))
                    pygame.draw.circle(surface, (160, 110, 80), (int(x + 40 * direction), int(y + 10)), 12)
                    pygame.draw.ellipse(surface, (120, 80, 60), (x + 35 * direction, y, 10, 15))
                    tail_swing = math.sin(time_sec * 15) * 5
                    pygame.draw.line(surface, (160, 110, 80), (x, y + 10), (x - 15, y + 5 + tail_swing), 4)
                else:
                    pygame.draw.ellipse(surface, (220, 150, 100), (x, y, 30, 15))
                    pygame.draw.circle(surface, (220, 150, 100), (int(x + 30 * direction), int(y + 5)), 10)
                    pygame.draw.polygon(surface, (220, 150, 100),
                                        [(x + 25 * direction, y - 2), (x + 30 * direction, y - 12),
                                         (x + 35 * direction, y - 2)])
                    pygame.draw.arc(surface, (220, 150, 100), (x - 15, y - 10, 20, 20), 0, math.pi, 3)
            else:
                dx = mouse_x - ent[0]
                dy = mouse_y - ent[1]
                dist = math.hypot(dx, dy)
                if dist > 5:
                    ent[0] += dx * 0.2
                    ent[1] += dy * 0.2
                else:
                    ent[0] = -100
                if ent[0] > 0:
                    pygame.draw.circle(surface, (255, 255, 255), (int(ent[0]), int(ent[1])), 5)


def draw_water_scene(surface, time_sec, mouse_x, mouse_y):
    draw_gradient_rect(surface, WATER_TOP, WATER_BOTTOM)

    for c in caustics:
        x, y, r, speed = c
        offset_x = math.sin(time_sec * speed + y) * 30
        caustic_surf = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.circle(caustic_surf, (100, 200, 255, 25), (r, r), r)
        surface.blit(caustic_surf, (x + offset_x - r, y - r))

    for (x, h, color_var) in seaweeds:
        points = []
        for i in range(9):
            ratio = i / 8
            sway = math.sin(time_sec * 2 + x * 0.05 + ratio * 4) * 20 * ratio
            points.append((x + sway, HEIGHT - h * ratio))
        pygame.draw.lines(surface, (20 + color_var, 100 + color_var, 50), False, points, 6)
        pygame.draw.lines(surface, (50 + color_var, 160 + color_var, 80), False, points, 2)

    # 鱼
    for fish in fishes:
        x, y, size, direction, speed, state = fish
        if state == 0:
            fish[0] += direction * speed * 2
            if fish[0] > WIDTH + 30: fish[0] = -30
            if fish[0] < -30: fish[0] = WIDTH + 30
            dist = math.hypot(fish[0] - mouse_x, fish[1] - mouse_y)
            if grab_effect > 0 and dist < 120:
                fish[5] = 1
                continue
            body_color = (250, 180, 100) if size % 2 == 0 else (100, 200, 255)
            pygame.draw.ellipse(surface, body_color, (fish[0] - size, y - size * 0.5, size * 2, size * 0.8))
            pygame.draw.polygon(surface, body_color,
                                [(fish[0] - size * direction, y), (fish[0] - size * 1.8 * direction, y - size * 0.5),
                                 (fish[0] - size * 1.8 * direction, y + size * 0.5)])
        else:
            dx = mouse_x - fish[0]
            dy = mouse_y - fish[1]
            dist = math.hypot(dx, dy)
            if dist > 10:
                fish[0] += dx * 0.2
                fish[1] += dy * 0.2
            else:
                fish[0] = -100
            if fish[0] > 0:
                pygame.draw.circle(surface, (255, 255, 255), (int(fish[0]), int(fish[1])), 3)

    # 气泡
    if len(bubbles) < 40:
        if random.random() < 0.15:
            bubbles.append([random.randint(0, WIDTH), HEIGHT, random.randint(3, 6), random.uniform(1.0, 2.0),
                            random.uniform(0, math.pi * 2)])
    for bubble in bubbles[:]:
        x, y, r, speed, phase = bubble
        bubble[1] -= speed
        bubble[0] += math.sin(time_sec * 5 + phase) * 1
        if bubble[1] < 0:
            bubbles.remove(bubble)
        else:
            pygame.draw.circle(surface, (200, 240, 255), (int(bubble[0]), int(bubble[1])), r, 1)
            pygame.draw.circle(surface, (255, 255, 255), (int(bubble[0] - r * 0.3), int(bubble[1] - r * 0.3)),
                               max(1, r // 3))

    if grab_effect > 0:
        pygame.draw.circle(surface, (150, 220, 255), (int(mouse_x), int(mouse_y)), int(120 * (grab_effect / 15)), 2)


# ---------- 绘制小人形态 ----------
def draw_little_man(surface, x, y, scene, vel_x, vel_y):
    face_dir = 1 if vel_x >= 0 else -1
    glow = pygame.Surface((100, 100), pygame.SRCALPHA)
    pygame.draw.circle(glow, (255, 255, 200, 30), (50, 50), 50)
    surface.blit(glow, (x - 50, y - 50))

    if scene == "sky":
        time_ms = pygame.time.get_ticks()
        tilt = max(-0.4, min(0.4, vel_y * 0.015))
        angle_rad = tilt * face_dir
        body_len = 35

        cape_wave = math.sin(time_ms * 0.01) * 10
        cape_root_x = x - 15 * math.cos(angle_rad) * face_dir
        cape_root_y = y - 15 * math.sin(angle_rad) * face_dir
        cape_points = [(cape_root_x, cape_root_y)]
        for i in range(4):
            ratio = i / 3
            px = cape_root_x - (30 + ratio * 20) * face_dir
            py = cape_root_y + (ratio * 30) + math.sin(time_ms * 0.015 + i) * cape_wave
            cape_points.append((px, py))
        cape_points.append((cape_root_x - 30 * face_dir, cape_root_y + 35))
        cape_points.append((cape_root_x + 5 * face_dir, cape_root_y + 25))
        pygame.draw.polygon(surface, (220, 40, 40), cape_points)

        head_x = x + body_len * math.cos(angle_rad) * face_dir
        head_y = y + body_len * math.sin(angle_rad) * face_dir
        pygame.draw.line(surface, (30, 100, 220), (x, y), (head_x, head_y), 16)
        pygame.draw.line(surface, (220, 40, 40),
                         (x - 5 * math.cos(angle_rad) * face_dir, y - 5 * math.sin(angle_rad) * face_dir),
                         (x + 5 * math.cos(angle_rad) * face_dir, y + 5 * math.sin(angle_rad) * face_dir), 16)

        leg_len = 25
        lx1 = x - leg_len * math.cos(angle_rad) * face_dir + 5
        ly1 = y - leg_len * math.sin(angle_rad) * face_dir + 5
        pygame.draw.line(surface, (30, 100, 220), (x, y), (lx1, ly1), 8)
        pygame.draw.line(surface, (220, 40, 40), (lx1, ly1), (lx1 - 10 * face_dir, ly1 + 2), 6)
        lx2 = x - leg_len * math.cos(angle_rad) * face_dir - 5
        ly2 = y - leg_len * math.sin(angle_rad) * face_dir - 5
        pygame.draw.line(surface, (30, 100, 220), (x, y), (lx2, ly2), 8)
        pygame.draw.line(surface, (220, 40, 40), (lx2, ly2), (lx2 - 10 * face_dir, ly2 - 2), 6)

        arm_len = 25
        ax = head_x + arm_len * math.cos(angle_rad) * face_dir
        ay = head_y + arm_len * math.sin(angle_rad) * face_dir
        pygame.draw.line(surface, (30, 100, 220), (head_x, head_y), (ax, ay), 8)
        pygame.draw.circle(surface, (255, 240, 220), (int(ax), int(ay)), 5)
        hx = x + 10 * math.cos(angle_rad) * face_dir
        hy = y + 10 * math.sin(angle_rad) * face_dir
        pygame.draw.line(surface, (30, 100, 220), (head_x, head_y), (hx, hy), 6)

        pygame.draw.circle(surface, (255, 240, 220), (int(head_x), int(head_y)), 10)
        pygame.draw.arc(surface, (20, 20, 20), (head_x - 10, head_y - 10, 20, 20), math.pi, 2 * math.pi, 5)
        pygame.draw.circle(surface, (0, 0, 0), (int(head_x + 5 * face_dir), int(head_y - 2)), 2)
        chest_x = x + 15 * math.cos(angle_rad) * face_dir
        chest_y = y + 15 * math.sin(angle_rad) * face_dir
        pygame.draw.circle(surface, (255, 255, 0), (int(chest_x), int(chest_y)), 4)

    elif scene == "land":
        pygame.draw.ellipse(surface, (0, 0, 0, 50), (x - 15, y + 20, 30, 10))
        body_offset = math.sin(pygame.time.get_ticks() * 0.01) * 3
        head_x = x + (vel_x * 0.1)
        head_y = y - 15 + body_offset
        leg_swing = math.sin(pygame.time.get_ticks() * 0.02) * 15
        pygame.draw.line(surface, (40, 40, 50), (x, y + 5), (x - 10 + leg_swing, y + 25), 5)
        pygame.draw.line(surface, (40, 40, 50), (x, y + 5), (x + 10 - leg_swing, y + 25), 5)
        pygame.draw.circle(surface, (255, 50, 50), (int(x - 10 + leg_swing), int(y + 25)), 5)
        pygame.draw.circle(surface, (255, 50, 50), (int(x + 10 - leg_swing), int(y + 25)), 5)
        pygame.draw.ellipse(surface, (255, 140, 0), (x - 10, y - 10 + body_offset, 20, 20))
        arm_swing = math.sin(pygame.time.get_ticks() * 0.02 + math.pi) * 10
        extra_arm = 20 if grab_effect > 0 else 0
        pygame.draw.line(surface, (255, 200, 150), (x - 5, y - 5), (x - 15 - arm_swing - extra_arm, y + 5), 4)
        pygame.draw.line(surface, (255, 200, 150), (x + 5, y - 5), (x + 15 + arm_swing + extra_arm, y + 5), 4)
        pygame.draw.circle(surface, (255, 240, 220), (int(head_x), int(head_y)), 10)
        pygame.draw.arc(surface, (255, 50, 50), (head_x - 10, head_y - 10, 20, 20), 0, math.pi, 3)
        pygame.draw.circle(surface, (0, 0, 0), (int(head_x + 3), int(head_y - 2)), 2)

    elif scene == "water":
        tilt = max(-0.3, min(0.3, vel_y * 0.01))
        angle_rad = tilt * face_dir
        time_ms = pygame.time.get_ticks()
        kick_angle = math.sin(time_ms * 0.015) * 0.6
        leg_len = 25
        lx1 = x - leg_len * math.cos(angle_rad)
        ly1 = y - leg_len * math.sin(angle_rad) + math.sin(kick_angle) * 10
        lx2 = x - leg_len * math.cos(angle_rad)
        ly2 = y - leg_len * math.sin(angle_rad) - math.sin(kick_angle) * 10
        pygame.draw.ellipse(surface, (255, 255, 0), (lx1 - 5 * face_dir, ly1 - 2, 15 * face_dir, 6))
        pygame.draw.ellipse(surface, (255, 255, 0), (lx2 - 5 * face_dir, ly2 - 2, 15 * face_dir, 6))
        pygame.draw.line(surface, (30, 60, 100), (x, y), (lx1, ly1), 6)
        pygame.draw.line(surface, (30, 60, 100), (x, y), (lx2, ly2), 6)
        tank_offset_x = -15 * math.cos(angle_rad) - 8 * math.sin(angle_rad)
        tank_offset_y = -15 * math.sin(angle_rad) + 8 * math.cos(angle_rad)
        pygame.draw.rect(surface, (200, 200, 200), (x + tank_offset_x * face_dir, y + tank_offset_y - 5, 10, 20),
                         border_radius=4)
        body_len = 30
        pygame.draw.line(surface, (20, 50, 90), (x, y),
                         (x + body_len * math.cos(angle_rad) * face_dir, y + body_len * math.sin(angle_rad) * face_dir),
                         18)
        arm_swing = math.sin(time_ms * 0.015) * 15
        hx1 = x + 20 * math.cos(angle_rad) * face_dir + arm_swing * face_dir
        hy1 = y + 20 * math.sin(angle_rad) * face_dir - 10
        hx2 = x + 20 * math.cos(angle_rad) * face_dir - arm_swing * face_dir
        hy2 = y + 20 * math.sin(angle_rad) * face_dir + 10
        pygame.draw.line(surface, (30, 60, 100),
                         (x + 10 * math.cos(angle_rad) * face_dir, y + 10 * math.sin(angle_rad) * face_dir), (hx1, hy1),
                         6)
        pygame.draw.line(surface, (30, 60, 100),
                         (x + 10 * math.cos(angle_rad) * face_dir, y + 10 * math.sin(angle_rad) * face_dir), (hx2, hy2),
                         6)
        head_x = x + 38 * math.cos(angle_rad) * face_dir
        head_y = y + 38 * math.sin(angle_rad) * face_dir
        pygame.draw.circle(surface, (150, 200, 255), (int(head_x), int(head_y)), 16)
        pygame.draw.circle(surface, (255, 240, 220), (int(head_x), int(head_y)), 12)
        pygame.draw.circle(surface, (0, 0, 0), (int(head_x + 6 * face_dir), int(head_y - 2)), 2)
        pygame.draw.circle(surface, (100, 150, 200), (int(head_x - 12 * face_dir), int(head_y + 5)), 5)
        pygame.draw.arc(surface, (255, 255, 255), (head_x - 14, head_y - 14, 28, 28), 0.5, 2.5, 3)
        bubble_x = head_x + 15 * face_dir
        bubble_y = head_y - 10 + math.sin(time_ms * 0.01) * 5
        pygame.draw.circle(surface, (200, 240, 255), (int(bubble_x), int(bubble_y)), 4, 1)
        pygame.draw.circle(surface, (200, 240, 255), (int(bubble_x + 8 * face_dir), int(bubble_y - 12)), 3, 1)


# ---------- 主循环 ----------
running = True
mouse_x, mouse_y = WIDTH // 2, HEIGHT // 2
prev_x, prev_y = mouse_x, mouse_y
velocity_x, velocity_y = 0, 0
attack_cooldown = 0

# 新增：当前场景状态 (0=天空, 1=陆地, 2=水下)
current_scene_idx = 1
scenes = ["sky", "land", "water"]


async def _pygbag_loop():
    global attack_cooldown, bird, current_scene_idx, grab_effect, mouse_x, mouse_y, prev_x, prev_y, running, velocity_x, velocity_y
    while running:
        time_sec = pygame.time.get_ticks() / 1000.0
        velocity_x = mouse_x - prev_x
        velocity_y = mouse_y - prev_y
        prev_x, prev_y = mouse_x, mouse_y

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEMOTION:
                mouse_x, mouse_y = event.pos
            elif event.type == pygame.MOUSEWHEEL:
                # 滚轮控制场景：向上滑(scroll > 0)切到天空，向下滑切到水下
                if event.y > 0:
                    current_scene_idx = max(0, current_scene_idx - 1)
                elif event.y < 0:
                    current_scene_idx = min(2, current_scene_idx + 1)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1 and attack_cooldown <= 0:
                    attack_cooldown = 30
                    # 根据当前场景触发不同的攻击
                    if current_scene_idx == 0:  # 天空
                        face_dir = 1 if velocity_x >= 0 else -1
                        lasers.append([mouse_x, mouse_y, mouse_x + 300 * face_dir, mouse_y, 10])
                        for bird in birds:
                            if bird[5] == 0 and ((face_dir == 1 and bird[0] > mouse_x and bird[1] < mouse_y + 100) or (
                                    face_dir == -1 and bird[0] < mouse_x and bird[1] < mouse_y + 100)):
                                bird[5] = 1
                                bird[6] = 0
                                bird[7] = random.uniform(3, 6)
                    else:  # 陆地/水下 都触发抓取
                        grab_effect = 15

        if attack_cooldown > 0: attack_cooldown -= 1
        if grab_effect > 0: grab_effect -= 1

        current_scene = scenes[current_scene_idx]

        if current_scene == "sky":
            draw_sky_scene(screen, time_sec)
        elif current_scene == "land":
            draw_land_scene(screen, time_sec, mouse_x, mouse_y)
        else:
            draw_water_scene(screen, time_sec, mouse_x, mouse_y)

        draw_little_man(screen, mouse_x, mouse_y, current_scene, velocity_x, velocity_y)

        vignette = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        pygame.draw.ellipse(vignette, (0, 0, 0, 60), (-200, -200, WIDTH + 400, HEIGHT + 400), 200)
        screen.blit(vignette, (0, 0))

        pygame.display.flip()
        clock.tick(60)
        await asyncio.sleep(0)

    pygame.quit()

asyncio.run(_pygbag_loop())
