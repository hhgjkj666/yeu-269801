import pygame
import sys
import random
import asyncio

# ---------- 初始化 ----------
pygame.init()
WIDTH, HEIGHT = 800, 450
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Pygame 跳跃小游戏")
clock = pygame.time.Clock()

# ---------- 颜色 ----------
SKY = (135, 206, 235)
GROUND_COLOR = (110, 80, 50)
GRASS_COLOR = (60, 170, 60)
PLAYER_COLOR = (220, 60, 60)
COIN_COLOR = (255, 215, 0)
FLAG_COLOR = (50, 200, 100)
TEXT_COLOR = (30, 30, 30)

# ---------- 常量 ----------
GROUND_Y = 380          # 地面顶部 y 坐标
GRAVITY = 0.6
JUMP_POWER = -12
PLAYER_SPEED = 5
PLAYER_W, PLAYER_H = 30, 40

# ---------- 字体 ----------
font = pygame.font.SysFont("arial", 24, bold=True)
big_font = pygame.font.SysFont("arial", 48, bold=True)

# ---------- 玩家 ----------
player = {
    "x": 100.0,
    "y": GROUND_Y - PLAYER_H,
    "vx": 0.0,
    "vy": 0.0,
    "on_ground": False,
    "w": PLAYER_W,
    "h": PLAYER_H,
}

# ---------- 平台 / 地面 ----------
# 每个平台: (x, y, w, h)
platforms = [
    (0, GROUND_Y, 250, 70),      # 左侧地面
    (350, GROUND_Y, 150, 70),    # 中间地面
    (600, GROUND_Y, 200, 70),    # 右侧地面
    (280, 280, 80, 20),          # 空中砖块 1
    (430, 220, 100, 20),         # 空中砖块 2
    (560, 300, 80, 20),          # 空中砖块 3
]

# ---------- 金币 ----------
coins = [
    {"x": 180, "y": GROUND_Y - 30, "r": 12, "got": False},
    {"x": 220, "y": GROUND_Y - 30, "r": 12, "got": False},
    {"x": 310, "y": 250, "r": 12, "got": False},
    {"x": 460, "y": 190, "r": 12, "got": False},
    {"x": 590, "y": 270, "r": 12, "got": False},
    {"x": 660, "y": GROUND_Y - 30, "r": 12, "got": False},
]

# ---------- 旗杆 ----------
flag = {"x": 740, "y": GROUND_Y - 90, "w": 10, "h": 90, "active": True}

# ---------- 状态 ----------
score = 0
win = False


def reset_game():
    """重置整个游戏"""
    global score, win
    player["x"] = 100.0
    player["y"] = GROUND_Y - PLAYER_H
    player["vx"] = 0.0
    player["vy"] = 0.0
    player["on_ground"] = False
    for c in coins:
        c["got"] = False
    flag["active"] = True
    score = 0
    win = False


def rect_collide(r1, r2):
    """矩形碰撞检测：r = (x, y, w, h)"""
    return (r1[0] < r2[0] + r2[2] and r1[0] + r1[2] > r2[0] and
            r1[1] < r2[1] + r2[3] and r1[1] + r1[3] > r2[1])


def update_physics(keys):
    global score, win

    # ---- 水平输入 ----
    if keys[pygame.K_LEFT] or keys[pygame.K_a]:
        player["vx"] = -PLAYER_SPEED
    elif keys[pygame.K_RIGHT] or keys[pygame.K_d]:
        player["vx"] = PLAYER_SPEED
    else:
        player["vx"] *= 0.7
        if abs(player["vx"]) < 0.3:
            player["vx"] = 0

    # ---- 跳跃 ----
    if (keys[pygame.K_SPACE] or keys[pygame.K_UP] or keys[pygame.K_w]) and player["on_ground"]:
        player["vy"] = JUMP_POWER
        player["on_ground"] = False

    # ---- 重力 ----
    player["vy"] += GRAVITY
    if player["vy"] > 18:
        player["vy"] = 18

    # ---- 水平移动 & 碰撞 ----
    player["x"] += player["vx"]
    if player["x"] < 0:
        player["x"] = 0
    if player["x"] + player["w"] > WIDTH:
        player["x"] = WIDTH - player["w"]

    player_rect = (player["x"], player["y"], player["w"], player["h"])
    for p in platforms:
        if rect_collide(player_rect, p):
            if player["vx"] > 0:
                player["x"] = p[0] - player["w"]
            elif player["vx"] < 0:
                player["x"] = p[0] + p[2]
            player["vx"] = 0
            player_rect = (player["x"], player["y"], player["w"], player["h"])

    # ---- 垂直移动 & 碰撞 ----
    player["y"] += player["vy"]
    player["on_ground"] = False
    player_rect = (player["x"], player["y"], player["w"], player["h"])

    for p in platforms:
        if rect_collide(player_rect, p):
            if player["vy"] >= 0:   # 下落 → 落在平台顶部
                player["y"] = p[1] - player["h"]
                player["vy"] = 0
                player["on_ground"] = True
            else:                    # 上升 → 撞到平台底部
                player["y"] = p[1] + p[3]
                player["vy"] = 0
            player_rect = (player["x"], player["y"], player["w"], player["h"])

    # ---- 掉出画面 → 回到起点 ----
    if player["y"] > HEIGHT + 200:
        player["x"] = 100.0
        player["y"] = GROUND_Y - PLAYER_H
        player["vy"] = 0
        player["vx"] = 0

    # ---- 收集金币（圆 vs 矩形 检测）----
    px, py, pw, ph = player["x"], player["y"], player["w"], player["h"]
    for c in coins:
        if c["got"]:
            continue
        cx, cy, cr = c["x"], c["y"], c["r"]
        # 找到矩形上离圆心最近的点
        closest_x = max(px, min(cx, px + pw))
        closest_y = max(py, min(cy, py + ph))
        dx = cx - closest_x
        dy = cy - closest_y
        if dx * dx + dy * dy < cr * cr:
            c["got"] = True
            score += 10

    # ---- 到达旗杆 ----
    if not win and flag["active"]:
        flag_rect = (flag["x"], flag["y"], flag["w"], flag["h"])
        if rect_collide(player_rect, flag_rect):
            win = True
            flag["active"] = False
            score += 100


def draw_cloud(cx, cy, size):
    pygame.draw.circle(screen, (255, 255, 255), (cx, cy), size)
    pygame.draw.circle(screen, (255, 255, 255), (cx + size, cy - size // 3), size * 2 // 3)
    pygame.draw.circle(screen, (255, 255, 255), (cx - size, cy - size // 4), size * 2 // 3)


def draw():
    # ---- 天空 ----
    screen.fill(SKY)
    # ---- 云朵 ----
    draw_cloud(120, 80, 30)
    draw_cloud(500, 60, 40)
    draw_cloud(700, 120, 25)

    # ---- 平台/地面 ----
    for p in platforms:
        x, y, w, h = p
        if h > 40:  # 地面
            pygame.draw.rect(screen, GROUND_COLOR, (x, y, w, h))
            pygame.draw.rect(screen, GRASS_COLOR, (x, y, w, 10))
        else:        # 砖块
            pygame.draw.rect(screen, (200, 120, 50), (x, y, w, h))
            pygame.draw.rect(screen, (140, 80, 30), (x, y, w, h), 3)

    # ---- 金币 ----
    for c in coins:
        if not c["got"]:
            pygame.draw.circle(screen, COIN_COLOR, (c["x"], c["y"]), c["r"])
            pygame.draw.circle(screen, (200, 160, 0), (c["x"], c["y"]), c["r"], 2)
            pygame.draw.circle(screen, (255, 255, 200),
                               (c["x"] - 3, c["y"] - 3), 3)

    # ---- 旗杆 ----
    if flag["active"]:
        pygame.draw.rect(screen, (100, 70, 40),
                         (flag["x"], flag["y"], flag["w"], flag["h"]))
        # 旗子
        pygame.draw.polygon(screen, FLAG_COLOR, [
            (flag["x"] + flag["w"], flag["y"] + 8),
            (flag["x"] + flag["w"] + 35, flag["y"] + 22),
            (flag["x"] + flag["w"], flag["y"] + 38),
        ])

    # ---- 玩家 ----
    px, py, pw, ph = player["x"], player["y"], player["w"], player["h"]
    # 帽子
    pygame.draw.rect(screen, (200, 40, 40), (px, py, pw, 10))
    pygame.draw.rect(screen, (200, 40, 40), (px + 5, py - 5, pw - 10, 8))
    # 脸
    pygame.draw.rect(screen, (250, 220, 180), (px + 3, py + 8, pw - 6, 12))
    # 眼睛
    pygame.draw.circle(screen, (0, 0, 0), (px + 10, py + 13), 2)
    pygame.draw.circle(screen, (0, 0, 0), (px + 20, py + 13), 2)
    # 身体
    pygame.draw.rect(screen, PLAYER_COLOR, (px + 2, py + 20, pw - 4, 12))
    # 腿
    pygame.draw.rect(screen, (50, 50, 150), (px + 3, py + 32, 10, 8))
    pygame.draw.rect(screen, (50, 50, 150), (px + pw - 13, py + 32, 10, 8))

    # ---- 分数 ----
    score_surf = font.render(f"Score: {score}", True, TEXT_COLOR)
    screen.blit(score_surf, (20, 20))

    # ---- 胜利文字 ----
    if win:
        win_surf = big_font.render("YOU WIN!", True, (255, 255, 255))
        win_rect = win_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 30))
        # 半透明背景
        bg = pygame.Surface((win_rect.width + 40, win_rect.height + 40))
        bg.set_alpha(180)
        bg.fill((0, 0, 0))
        screen.blit(bg, (win_rect.x - 20, win_rect.y - 20))
        screen.blit(win_surf, win_rect)

        tip_surf = font.render("Press R to restart", True, (255, 255, 100))
        tip_rect = tip_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 30))
        screen.blit(tip_surf, tip_rect)


async def main():
    running = True
    while running:
        clock.tick(60)  # 60 FPS
        await asyncio.sleep(0)

        # ---- 事件处理 ----
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    reset_game()
                if event.key == pygame.K_ESCAPE:
                    running = False

        keys = pygame.key.get_pressed()
        if not win:
            update_physics(keys)
        draw()
        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    asyncio.run(main())
