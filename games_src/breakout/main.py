import pygame
import sys
import random
import asyncio

# ================= 初始化 =================
pygame.init()
pygame.mixer.init()
WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Breakout")
clock = pygame.time.Clock()
FPS = 60

# ================= 颜色 =================
TEXT_COLOR = (255, 255, 255)

BRICK_COLORS = [
    (255, 220, 140),
    (175, 215, 255),
    (255, 185, 210),
    (255, 196, 110),
    (185, 235, 210),
]
TRAIL_COLORS = [
    (255, 130, 190),
    (140, 210, 255),
    (255, 245, 150),
    (190, 255, 210),
]

# ================= 字体 =================
font = pygame.font.Font(None, 28)
big_font = pygame.font.Font(None, 64)

# ================= 背景图加载 =================
bg_img = None
bg_surface = None
try:
    raw_bg = pygame.image.load("media/xx.jpg").convert()
    bg_img = pygame.transform.scale(raw_bg, (WIDTH, HEIGHT))
    bg_surface = pygame.Surface((WIDTH, HEIGHT))
    bg_surface.set_alpha(35)
    bg_surface.fill((10, 10, 30))
except Exception as e:
    print("警告：没有找到 xx.jpg，将使用默认深蓝背景", e)
    bg_img = None

# ================= 音效 & BGM =================
def safe_load_sound(path):
    try:
        return pygame.mixer.Sound(path)
    except:
        class DummySound:
            def play(self): pass
        return DummySound()

# 砖块撞击音效
sound_brick = safe_load_sound("media/hit_brick.wav")

# 背景音乐（单独通道循环播放）
bgm_on = True
try:
    pygame.mixer.music.load("media/bgm.mp3")
    pygame.mixer.music.set_volume(0.3)
    pygame.mixer.music.play(-1)
except Exception as e:
    print("警告：没有找到 bgm.mp3，无背景音乐", e)
    bgm_on = False

# ================= 挡板 =================
paddle_width, paddle_height = 220, 60
PADDLE_TOP_LIMIT = 300
paddle = pygame.Rect(WIDTH // 2 - paddle_width // 2, HEIGHT - 70, paddle_width, paddle_height)
paddle_speed = 8

paddle_img = None
try:
    raw_img = pygame.image.load("media/lbxx.jpg").convert_alpha()
    paddle_img = pygame.transform.scale(raw_img, (paddle_width, paddle_height))
except Exception as e:
    print("警告：没有找到 lbxx.jpg，将使用默认挡板", e)

# ================= 球 + 拖尾 =================
ball_radius = 8
ball = pygame.Rect(0, 0, ball_radius * 2, ball_radius * 2)
ball_speed_x = 5
ball_speed_y = -5
ball_stuck = True
trail = []
max_trail = 15

# ================= 砖块 =================
brick_rows = 5
brick_cols = 10
brick_width = 70
brick_height = 25
brick_padding = 5
bricks = []

def create_bricks(rows, cols):
    bricks.clear()
    offset_x = (WIDTH - (cols * (brick_width + brick_padding) - brick_padding)) // 2
    offset_y = 60
    for row in range(rows):
        for col in range(cols):
            x = offset_x + col * (brick_width + brick_padding)
            y = offset_y + row * (brick_height + brick_padding)
            color = BRICK_COLORS[row % len(BRICK_COLORS)]
            bricks.append((pygame.Rect(x, y, brick_width, brick_height), color))

# ================= 游戏状态 =================
score = 0
lives = 3
game_over = False
win = False

def reset_ball():
    global ball, ball_speed_x, ball_speed_y, ball_stuck, trail
    ball.centerx = paddle.centerx
    ball.bottom = paddle.top - 2
    ball_speed_x = 5 * random.choice([-1, 1])
    ball_speed_y = -5
    ball_stuck = True
    trail.clear()

def reset_game():
    global score, lives, game_over, win
    score = 0
    lives = 3
    game_over = False
    win = False
    paddle.centerx = WIDTH // 2
    paddle.top = HEIGHT - 70
    create_bricks(brick_rows, brick_cols)
    reset_ball()

reset_game()

# ================= 主循环 =================
running = True

async def _pygbag_loop():
    global ball_speed_x, ball_speed_y, ball_stuck, bgm_on, game_over, lives, running, score, win
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE and ball_stuck and not game_over and not win:
                    ball_stuck = False
                if event.key == pygame.K_ESCAPE:
                    running = False
                if event.key == pygame.K_m:
                    if bgm_on:
                        pygame.mixer.music.pause()
                        bgm_on = False
                    else:
                        pygame.mixer.music.unpause()
                        bgm_on = True

            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    if ball_stuck and not game_over and not win:
                        ball_stuck = False
                    elif game_over or win:
                        reset_game()

            if event.type == pygame.MOUSEMOTION:
                if not game_over and not win:
                    mx, my = pygame.mouse.get_pos()
                    paddle.centerx = mx
                    paddle.centery = my
                    if paddle.top < PADDLE_TOP_LIMIT:
                        paddle.top = PADDLE_TOP_LIMIT
                    if paddle.left < 0: paddle.left = 0
                    if paddle.right > WIDTH: paddle.right = WIDTH
                    if paddle.bottom > HEIGHT: paddle.bottom = HEIGHT

        keys = pygame.key.get_pressed()
        if not game_over and not win:
            if keys[pygame.K_LEFT]:
                paddle.x -= paddle_speed
            if keys[pygame.K_RIGHT]:
                paddle.x += paddle_speed
            if keys[pygame.K_UP]:
                paddle.y -= paddle_speed
            if keys[pygame.K_DOWN]:
                paddle.y += paddle_speed

            if paddle.top < PADDLE_TOP_LIMIT:
                paddle.top = PADDLE_TOP_LIMIT
            if paddle.left < 0: paddle.left = 0
            if paddle.right > WIDTH: paddle.right = WIDTH
            if paddle.bottom > HEIGHT: paddle.bottom = HEIGHT

            if ball_stuck:
                ball.centerx = paddle.centerx
                ball.bottom = paddle.top - 2
                trail.clear()
            else:
                trail.append((ball.centerx, ball.centery))
                if len(trail) > max_trail:
                    trail.pop(0)

                ball.x += ball_speed_x
                ball.y += ball_speed_y

                if ball.left <= 0 or ball.right >= WIDTH:
                    ball_speed_x *= -1
                    if ball.left < 0: ball.left = 0
                    if ball.right > WIDTH: ball.right = WIDTH
                if ball.top <= 0:
                    ball_speed_y *= -1
                    ball.top = 0

                if ball.colliderect(paddle) and ball_speed_y > 0:
                    hit_pos = (ball.centerx - paddle.centerx) / (paddle_width / 2)
                    ball_speed_x = 5 * hit_pos
                    ball_speed_y = -abs(ball_speed_y)
                    ball.bottom = paddle.top

                for brick, color in bricks[:]:
                    if ball.colliderect(brick):
                        overlap_x = min(ball.right, brick.right) - max(ball.left, brick.left)
                        overlap_y = min(ball.bottom, brick.bottom) - max(ball.top, brick.top)
                        if overlap_x < overlap_y:
                            ball_speed_x *= -1
                        else:
                            ball_speed_y *= -1
                        bricks.remove((brick, color))
                        score += 10
                        sound_brick.play()
                        break

                if ball.top > HEIGHT:
                    lives -= 1
                    trail.clear()
                    if lives <= 0:
                        game_over = True
                    else:
                        reset_ball()
                if len(bricks) == 0:
                    win = True

        # 绘制背景
        if bg_img:
            screen.blit(bg_img, (0, 0))
            if bg_surface:
                screen.blit(bg_surface, (0, 0))
        else:
            screen.fill((15, 20, 35))

        # ✨ 修复后的闪烁拖尾
        for idx, pos in enumerate(trail):
            ratio = idx / max_trail
            c = TRAIL_COLORS[idx % len(TRAIL_COLORS)]
            base_bright = 1 + 0.45 * (1 - ratio)
            flicker = random.uniform(0.7, 1.3)
            bright = base_bright * flicker

            r = min(255, int(c[0] * bright))
            g = min(255, int(c[1] * bright))
            b = min(255, int(c[2] * bright))
            alpha = int((1 - ratio) * 230)
            radius = int(ball_radius * (0.32 + 0.82 * ratio))

            surf = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(surf, (r, g, b), (radius, radius), radius)
            surf.set_alpha(alpha)
            screen.blit(surf, (pos[0] - radius, pos[1] - radius))

            # 中心亮点
            if idx > len(trail) // 2:
                core_flicker = random.uniform(0.6, 1.4)
                core_alpha = int(200 * core_flicker)
                core_surf = pygame.Surface((8, 8), pygame.SRCALPHA)
                pygame.draw.circle(core_surf, (255, 255, 255), (4, 4), 4)
                core_surf.set_alpha(core_alpha)
                screen.blit(core_surf, (pos[0] - 4, pos[1] - 4))

        # 砖块
        for brick, color in bricks:
            pygame.draw.rect(screen, color, brick)
            pygame.draw.rect(screen, (255, 255, 255), brick, 1)

        # 挡板
        if paddle_img:
            screen.blit(paddle_img, (paddle.x, paddle.y))
        else:
            pygame.draw.rect(screen, (200, 220, 255), paddle)

        # 小球
        pygame.draw.circle(screen, (255, 255, 255), ball.center, ball_radius)

        # UI文字
        score_text = font.render(f"Score: {score}", True, TEXT_COLOR)
        lives_text = font.render(f"Lives: {lives}", True, TEXT_COLOR)
        screen.blit(score_text, (20, 10))
        screen.blit(lives_text, (WIDTH - 140, 10))

        bgm_text = font.render(f"BGM: {'ON' if bgm_on else 'OFF'} (M)", True, TEXT_COLOR)
        screen.blit(bgm_text, (20, 40))

        if ball_stuck and not game_over and not win:
            hint = font.render("Press SPACE or Click Mouse to launch", True, TEXT_COLOR)
            screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT // 2)))

        if game_over:
            over_text = big_font.render("GAME OVER", True, (255, 100, 100))
            restart_text = font.render("Click Mouse to restart", True, TEXT_COLOR)
            screen.blit(over_text, over_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 40)))
            screen.blit(restart_text, restart_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 40)))

        if win:
            win_text = big_font.render("YOU WIN!", True, (255, 220, 110))
            restart_text = font.render("Click Mouse to play again", True, TEXT_COLOR)
            screen.blit(win_text, win_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 40)))
            screen.blit(restart_text, restart_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 40)))

        pygame.display.flip()
        clock.tick(FPS)
        await asyncio.sleep(0)

    pygame.quit()
    sys.exit()


asyncio.run(_pygbag_loop())
