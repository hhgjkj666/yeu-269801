import pygame
from pygame.locals import *
from sys import exit
import random
import os
import math
import array
import asyncio

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

pygame.init()
pygame.mixer.pre_init(frequency=44100, size=-16, channels=1, buffer=512)
pygame.mixer.init()

SCREEN_WIDTH = 1200
SCREEN_HEIGHT = 600
FPS = 60

screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("煤球闯关")
clock = pygame.time.Clock()

try:
    font_main = pygame.font.SysFont("Microsoft YaHei", 36)
    font_small = pygame.font.SysFont("Microsoft YaHei", 24)
    font_count = pygame.font.SysFont("Microsoft YaHei", 28)
except:
    try:
        font_main = pygame.font.SysFont("SimHei", 36)
        font_small = pygame.font.SysFont("SimHei", 24)
        font_count = pygame.font.SysFont("SimHei", 28)
    except:
        font_main = pygame.font.Font(None, 36)
        font_small = pygame.font.Font(None, 24)
        font_count = pygame.font.Font(None, 28)


def make_beep(freq, duration=0.12):
    sample_rate = 44100
    length = int(sample_rate * duration)
    buf = array.array("h")
    for i in range(length):
        t = i / sample_rate
        val = int(32000 * math.sin(2 * math.pi * freq * t) * (1 - t / duration))
        buf.append(val)
    return pygame.mixer.Sound(buffer=buf)


def make_win_sound():
    sample_rate = 44100
    notes = [523, 659, 784, 1047]
    note_len = 0.18
    buf = array.array("h")
    for f in notes:
        l = int(sample_rate * note_len)
        for i in range(l):
            t = i / sample_rate
            env = 1 - t / note_len
            val = int(28000 * math.sin(2 * math.pi * f * t) * env)
            buf.append(val)
    return pygame.mixer.Sound(buffer=buf)


coin_sound = make_beep(980, 0.13)
win_sound = make_win_sound()


def create_black_ball(size=90):
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    cx = size // 2
    cy = size // 2
    r = size // 2 - 4
    pygame.draw.circle(surf, (28, 28, 28), (cx, cy), r)
    pygame.draw.circle(surf, (60, 60, 60), (cx - r // 3, cy - r // 3), r // 3)
    pygame.draw.circle(surf, (255, 255, 255), (cx - r // 3, cy - r // 6), r // 4)
    pygame.draw.circle(surf, (255, 255, 255), (cx + r // 3, cy - r // 6), r // 4)
    pygame.draw.circle(surf, (0, 0, 0), (cx - r // 3, cy - r // 6), r // 8)
    pygame.draw.circle(surf, (0, 0, 0), (cx + r // 3, cy - r // 6), r // 8)
    pygame.draw.circle(surf, (0, 0, 0), (cx, cy + r // 4), r // 6)
    return surf


ball_img = create_black_ball(90)
ball_img_flip = pygame.transform.flip(ball_img, True, False)

cat_img = None
cat_img_flip = None
cat_path = os.path.join(BASE_DIR, "cat4.png")
try:
    cat_img = pygame.image.load(cat_path).convert_alpha()
    cat_img = pygame.transform.scale(cat_img, (90, 90))
    cat_img_flip = pygame.transform.flip(cat_img, True, False)
    print("✅检测到 cat4.png，使用图片角色")
except:
    print("ℹ没有图片，使用黑球球")

GRAVITY = 0.8
JUMP_POWER = 16
SPEED = 6
GROUND_BASE_Y = 460
FINISH_X = 5200

ball_x = 120
ball_y = GROUND_BASE_Y
ball_vx = 0
ball_vy = 0
on_ground = True
facing_right = True
run_frame = 0

camera_x = 0
game_state = "playing"
sparkles = []
coin_total = 0
win_played = False

platforms = [
    {"x": 400, "w": 180, "y": GROUND_BASE_Y - 80},
    {"x": 700, "w": 160, "y": GROUND_BASE_Y - 130},
    {"x": 1000, "w": 200, "y": GROUND_BASE_Y - 70},
    {"x": 1400, "w": 170, "y": GROUND_BASE_Y - 140},
    {"x": 1800, "w": 220, "y": GROUND_BASE_Y - 60},
    {"x": 2200, "w": 160, "y": GROUND_BASE_Y - 120},
    {"x": 2600, "w": 190, "y": GROUND_BASE_Y - 80},
    {"x": 3000, "w": 210, "y": GROUND_BASE_Y - 135},
    {"x": 3400, "w": 180, "y": GROUND_BASE_Y - 75},
    {"x": 3800, "w": 200, "y": GROUND_BASE_Y - 110},
    {"x": 4200, "w": 170, "y": GROUND_BASE_Y - 90},
    {"x": 4600, "w": 230, "y": GROUND_BASE_Y - 125},
]

coins = []
for p in platforms:
    coin_num = random.randint(2, 4)
    for i in range(coin_num):
        coins.append({
            "x": p["x"] + 30 + i * 45,
            "y": p["y"] - 55,
            "radius": 16,
            "alive": True
        })

trees = []
flowers = []
for i in range(50):
    trees.append({"x": i * 240 + 60, "y": GROUND_BASE_Y})
for i in range(110):
    flowers.append({
        "x": i * 95 + 20,
        "y": GROUND_BASE_Y,
        "color": random.choice([(255, 210, 120), (255, 150, 180), (220, 255, 220), (255, 180, 220)])
    })


def point_in_circle(px, py, cx, cy, r):
    return (px - cx) ** 2 + (py - cy) ** 2 < r * r


def ball_on_platform(cx, cy, cw, ch, vy, plats):
    bottom = cy + ch
    left = cx + 15
    right = cx + cw - 15
    on_g = False
    if bottom >= GROUND_BASE_Y and vy >= 0:
        cy = GROUND_BASE_Y - ch
        vy = 0
        on_g = True
    for plat in plats:
        pt = plat["y"]
        if bottom >= pt and bottom <= pt + 18:
            if right > plat["x"] and left < plat["x"] + plat["w"]:
                cy = pt - ch
                vy = 0
                on_g = True
                break
    return cy, vy, on_g


running = True

async def _pygbag_loop():
    global ball_vx, ball_vy, ball_x, ball_y, camera_x, coin_total, facing_right, game_state, on_ground, plat, run_frame, running, sparkles, win_played
    while running:
        clock.tick(FPS)
        await asyncio.sleep(0)
        for event in pygame.event.get():
            if event.type == QUIT:
                running = False
            if event.type == KEYDOWN:
                if event.key == K_ESCAPE:
                    running = False
                if game_state == "playing":
                    if event.key in (K_SPACE, K_w, K_UP):
                        if on_ground:
                            ball_vy = -JUMP_POWER
                            on_ground = False
                if game_state in ("win", "fail"):
                    if event.key == K_r:
                        ball_x = 120
                        ball_y = GROUND_BASE_Y
                        ball_vx = 0
                        ball_vy = 0
                        on_ground = True
                        camera_x = 0
                        sparkles = []
                        coin_total = 0
                        win_played = False
                        for c in coins:
                            c["alive"] = True
                        game_state = "playing"

        if game_state == "playing":
            keys = pygame.key.get_pressed()
            if keys[K_RIGHT] or keys[K_d]:
                ball_vx = SPEED
                facing_right = True
            elif keys[K_LEFT] or keys[K_a]:
                ball_vx = -SPEED
                facing_right = False
            else:
                ball_vx = 0

            ball_vy += GRAVITY
            ball_x += ball_vx
            ball_y += ball_vy

            ball_y, ball_vy, on_ground = ball_on_platform(ball_x, ball_y, 90, 90, ball_vy, platforms)
            if ball_x < 0:
                ball_x = 0

            if ball_vx != 0 and on_ground:
                run_frame += 1
                sp_x = ball_x + 10 if facing_right else ball_x + 80
                sparkles.append({"x": sp_x, "y": ball_y + 70, "life": 22, "size": random.randint(2, 4)})

            new_spark = []
            for s in sparkles:
                s["life"] -= 1
                if s["life"] > 0:
                    new_spark.append(s)
            sparkles = new_spark

            ccx = ball_x + 45
            ccy = ball_y + 45
            for coin in coins:
                if coin["alive"]:
                    if point_in_circle(ccx, ccy, coin["x"], coin["y"], coin["radius"] + 35):
                        coin["alive"] = False
                        coin_total += 1
                        coin_sound.play()

            if ball_y > 700:
                game_state = "fail"
            if ball_x >= FINISH_X:
                game_state = "win"

        if game_state == "win" and not win_played:
            win_sound.play()
            win_played = True

        target_cam = ball_x - SCREEN_WIDTH // 3
        camera_x += (target_cam - camera_x) * 0.1
        if camera_x < 0:
            camera_x = 0

        screen.fill((180, 230, 170))
        for tree in trees:
            tx = tree["x"] - camera_x
            pygame.draw.rect(screen, (90, 60, 40), (tx + 12, tree["y"] - 90, 24, 90))
            pygame.draw.circle(screen, (40, 130, 45), (tx + 24, tree["y"] - 110), 45)
            pygame.draw.circle(screen, (55, 155, 60), (tx + 8, tree["y"] - 95), 30)
            pygame.draw.circle(screen, (55, 155, 60), (tx + 40, tree["y"] - 95), 30)

        for flower in flowers:
            fx = flower["x"] - camera_x
            pygame.draw.circle(screen, flower["color"], (fx, flower["y"] - 12), 7)

        pygame.draw.rect(screen, (82, 148, 52), (0, GROUND_BASE_Y, SCREEN_WIDTH, 140))
        for plat in platforms:
            px = plat["x"] - camera_x
            pygame.draw.rect(screen, (100, 72, 42), (px, plat["y"], plat["w"], 22))
            pygame.draw.rect(screen, (78, 170, 48), (px, plat["y"], plat["w"], 8))

        for coin in coins:
            if coin["alive"]:
                cx = coin["x"] - camera_x
                pygame.draw.circle(screen, (255, 210, 0), (cx, coin["y"]), coin["radius"])
                pygame.draw.circle(screen, (255, 235, 120), (cx - 4, coin["y"] - 4), 5)

        f_x = FINISH_X - camera_x
        pygame.draw.rect(screen, (70, 70, 70), (f_x, GROUND_BASE_Y - 60, 6, 60))
        pygame.draw.polygon(screen, (255, 60, 60), [
            (f_x + 6, GROUND_BASE_Y - 60),
            (f_x + 70, GROUND_BASE_Y - 48),
            (f_x + 6, GROUND_BASE_Y - 36)
        ])

        for s in sparkles:
            alpha = int(255 * (s["life"] / 22))
            surf = pygame.Surface((s["size"] * 2, s["size"] * 2), pygame.SRCALPHA)
            pygame.draw.circle(surf, (255, 255, 200, alpha), (s["size"], s["size"]), s["size"])
            screen.blit(surf, (s["x"] - camera_x, s["y"]))

        draw_x = ball_x - camera_x
        draw_y = ball_y
        if cat_img is not None:
            current_ball = cat_img_flip if not facing_right else cat_img
        else:
            current_ball = ball_img_flip if not facing_right else ball_img
        offset = (run_frame // 8 % 2) * 4 - 2 if (ball_vx != 0 and on_ground) else 0
        screen.blit(current_ball, (draw_x, draw_y + offset))

        text_count = font_count.render(f"金币：{coin_total}", True, (20, 20, 20))
        screen.blit(text_count, (20, 60))

        if game_state == "win":
            t = font_main.render(f"恭喜通关！收集金币：{coin_total}，按 R 重新开始", True, (255, 255, 255))
            bg = pygame.Surface((700, 60), pygame.SRCALPHA)
            pygame.draw.rect(bg, (0, 0, 0, 180), bg.get_rect())
            screen.blit(bg, (SCREEN_WIDTH // 2 - 350, SCREEN_HEIGHT // 2 - 30))
            screen.blit(t, (SCREEN_WIDTH // 2 - t.get_width() // 2, SCREEN_HEIGHT // 2 - 12))
        if game_state == "fail":
            t = font_main.render("掉下去啦！按 R 重新开始", True, (255, 255, 255))
            bg = pygame.Surface((460, 60), pygame.SRCALPHA)
            pygame.draw.rect(bg, (0, 0, 0, 180), bg.get_rect())
            screen.blit(bg, (SCREEN_WIDTH // 2 - 230, SCREEN_HEIGHT // 2 - 30))
            screen.blit(t, (SCREEN_WIDTH // 2 - t.get_width() // 2, SCREEN_HEIGHT // 2 - 12))

        hint = font_small.render("A/D 方向移动 | 空格跳跃 | R 重开 | ESC 退出", True, (30, 30, 30))
        screen.blit(hint, (20, 20))

        pygame.display.update()

    pygame.quit()
    exit()


asyncio.run(_pygbag_loop())
