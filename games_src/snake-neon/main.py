import pygame
import sys
import os
import random
import asyncio

# ---------------- 基础配置 ----------------
CELL = 25
COLS = 32
ROWS = 24
WIDTH = CELL * COLS    # 800
HEIGHT = CELL * ROWS   # 600

# 颜色
GRID_COLOR = (60, 70, 100)
SNAKE_COLOR = (80, 220, 120)
HEAD_COLOR = (150, 255, 180)
FOOD_COLOR = (255, 90, 90)
TEXT_COLOR = (230, 240, 255)

# 初始化
# 网页版（pygbag）：只初始化显示和字体。全量 pygame.init() 会顺带初始化音频，
# 浏览器里会把 SDL 视频驱动抢掉，紧接着的 set_mode 就报 "video driver ... no displays"。
pygame.display.init()
pygame.font.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("贪吃蛇")
clock = pygame.time.Clock()
font = pygame.font.SysFont("simsun", 20)

# ---------------- 加载背景图片 ----------------
bg_image = None
# 网页版：素材实际放在 media/ 下，先按原目录找，再退到 media/
for name in ["bg.jpg", "bg.png", "background.jpg", "background.png",
             "media/bg.jpg", "media/bg.png", "media/background.jpg", "media/background.png"]:
    if os.path.exists(name):
        bg_image = pygame.image.load(name)
        bg_image = pygame.transform.scale(bg_image, (WIDTH, HEIGHT))
        print("已加载背景图片:", name)
        break

if bg_image is None:
    print("警告：没找到背景图片，使用纯色背景")
    bg_image = pygame.Surface((WIDTH, HEIGHT))
    bg_image.fill((18, 24, 40))

# 背景调暗
bg_image = bg_image.copy()
overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
overlay.fill((0, 0, 0, 100))
bg_image.blit(overlay, (0, 0))

# ---------------- 星星 ----------------
stars = []
for _ in range(80):
    stars.append({
        "x": random.randint(0, WIDTH),
        "y": random.randint(0, HEIGHT),
        "speed": random.uniform(10, 40),
        "size": random.choice([1, 1, 2]),
    })

# 方向
UP = (0, -1)
DOWN = (0, 1)
LEFT = (-1, 0)
RIGHT = (1, 0)


def random_food(snake):
    while True:
        x = random.randint(0, COLS - 1)
        y = random.randint(0, ROWS - 1)
        if (x, y) not in snake:
            return (x, y)


def draw_background(dt):
    screen.blit(bg_image, (0, 0))

    for s in stars:
        s["y"] += s["speed"] * dt
        if s["y"] > HEIGHT:
            s["y"] = 0
            s["x"] = random.randint(0, WIDTH)
        c = int(150 + s["y"] / HEIGHT * 100)
        pygame.draw.circle(screen, (c, c, min(255, c + 40)),
                           (int(s["x"]), int(s["y"])), s["size"])

    for x in range(0, WIDTH, CELL):
        pygame.draw.line(screen, GRID_COLOR, (x, 0), (x, HEIGHT))
    for y in range(0, HEIGHT, CELL):
        pygame.draw.line(screen, GRID_COLOR, (0, y), (WIDTH, y))


async def game():
    snake = [(COLS // 2, ROWS // 2),
             (COLS // 2 - 1, ROWS // 2),
             (COLS // 2 - 2, ROWS // 2)]
    direction = RIGHT
    next_direction = RIGHT
    food = random_food(snake)
    score = 0
    move_timer = 0.0
    move_interval = 0.15

    running = True
    while running:
        dt = clock.tick(60) / 1000.0
        await asyncio.sleep(0)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    sys.exit()
                elif event.key in (pygame.K_UP, pygame.K_w):
                    if direction != DOWN:
                        next_direction = UP
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    if direction != UP:
                        next_direction = DOWN
                elif event.key in (pygame.K_LEFT, pygame.K_a):
                    if direction != RIGHT:
                        next_direction = LEFT
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    if direction != LEFT:
                        next_direction = RIGHT

        move_timer += dt
        if move_timer >= move_interval:
            move_timer -= move_interval
            direction = next_direction

            hx, hy = snake[0]
            nx = hx + direction[0]
            ny = hy + direction[1]

            if nx < 0 or nx >= COLS or ny < 0 or ny >= ROWS:
                return score
            if (nx, ny) in snake:
                return score

            snake.insert(0, (nx, ny))
            if (nx, ny) == food:
                score += 10
                food = random_food(snake)
            else:
                snake.pop()

        draw_background(dt)

        fx, fy = food
        pygame.draw.rect(screen, FOOD_COLOR,
                         (fx * CELL + 2, fy * CELL + 2, CELL - 4, CELL - 4),
                         border_radius=6)

        for i, (x, y) in enumerate(snake):
            color = HEAD_COLOR if i == 0 else SNAKE_COLOR
            pygame.draw.rect(screen, color,
                             (x * CELL + 1, y * CELL + 1,
                              CELL - 2, CELL - 2),
                             border_radius=5)

        text = font.render("分数: %d" % score, True, TEXT_COLOR)
        screen.blit(text, (10, 10))

        pygame.display.flip()

    return score


async def main():
    while True:
        score = await game()

        screen.blit(bg_image, (0, 0))
        big_font = pygame.font.SysFont("simsun", 48, bold=True)
        t1 = big_font.render("游戏结束", True, (255, 100, 100))
        t2 = font.render("最终得分: %d" % score, True, TEXT_COLOR)
        t3 = font.render("按 R 重新开始，按 ESC 退出", True, (180, 200, 255))
        screen.blit(t1, (WIDTH // 2 - t1.get_width() // 2, HEIGHT // 2 - 80))
        screen.blit(t2, (WIDTH // 2 - t2.get_width() // 2, HEIGHT // 2))
        screen.blit(t3, (WIDTH // 2 - t3.get_width() // 2, HEIGHT // 2 + 40))
        pygame.display.flip()

        waiting = True
        while waiting:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_r:
                        waiting = False
                    elif event.key == pygame.K_ESCAPE:
                        pygame.quit()
                        sys.exit()
            clock.tick(30)
            await asyncio.sleep(0)


if __name__ == "__main__":
    asyncio.run(main())
