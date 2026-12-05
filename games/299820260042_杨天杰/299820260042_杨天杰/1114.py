import pygame
import math
import random

pygame.init()

WIDTH, HEIGHT = 800, 800
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("射击小游戏")
clock = pygame.time.Clock()
FPS = 60

pygame.key.stop_text_input()

WHITE = (255, 255, 255)
RED = (255, 0, 0)
YELLOW = (255, 255, 0)
BLACK = (0, 0, 0)
GRAY = (100, 100, 100)
GRAY_HOVER = (160, 160, 160)

player_radius = 22
player_x = WIDTH // 2
player_y = HEIGHT // 2
player_speed = 7

try:
    bg_image = pygame.image.load("./media/3.jpg").convert()
    bg_image = pygame.transform.smoothscale(bg_image, (WIDTH, HEIGHT))
except:
    bg_image = None

def load_player_with_transparency(path):
    raw = pygame.image.load(path).convert()
    w, h = raw.get_size()
    image = pygame.Surface((w, h), pygame.SRCALPHA)
    bg_color = raw.get_at((w - 2, 2))
    br, bg, bb = bg_color[0], bg_color[1], bg_color[2]
    for x in range(w):
        for y in range(h):
            pixel = raw.get_at((x, y))
            r, g, b = pixel[0], pixel[1], pixel[1]
            if abs(r - br) < 25 and abs(g - bg) < 25 and abs(b - bb) < 25:
                image.set_at((x, y), (0, 0, 0, 0))
            else:
                image.set_at((x, y), (r, g, b, 255))
    return image

# 怪物：兼容 2.jpg 白底，先colorkey再清浅灰白边
def load_monster_jpg_clean(path, size):
    raw = pygame.image.load(path).convert()
    w, h = raw.get_size()

    # 先用colorkey清纯白
    raw.set_colorkey((255, 255, 255))

    # 再逐像素清浅灰白边
    image = pygame.Surface((w, h), pygame.SRCALPHA)
    for x in range(w):
        for y in range(h):
            pixel = raw.get_at((x, y))
            r, g, b, a = pixel[0], pixel[1], pixel[2], pixel[3]

            # 已经透明的保持透明
            if a == 0:
                image.set_at((x, y), (0, 0, 0, 0))
            # 接近白色/浅灰的边缘也变透明
            elif r > 235 and g > 235 and b > 235:
                image.set_at((x, y), (0, 0, 0, 0))
            else:
                image.set_at((x, y), (r, g, b, 255))

    image = pygame.transform.smoothscale(image, (size, size))
    return image


player_image_original = load_player_with_transparency("./media/1.jpeg")
player_image = pygame.transform.smoothscale(player_image_original, (player_radius * 2, player_radius * 2))

monster_size = 40
monster_image = load_monster_jpg_clean("./media/2.jpg", monster_size)

bullets = []
bullet_speed = 12
bullet_size = 6

monsters = []
monster_speed = 1.4

spawn_timer = 0
spawn_interval_normal = 120
spawn_interval_hard = 120
spawn_interval_step = 4
spawn_interval_min = 30

score = 0
font = pygame.font.SysFont("simsun", 40)
font_small = pygame.font.SysFont("simsun", 32)
game_over = False
state = "menu"
game_mode = "normal"

btn_w = 300
btn_h = 60
btn_normal_rect = pygame.Rect((WIDTH - btn_w)//2, 280, btn_w, btn_h)
btn_hard_rect = pygame.Rect((WIDTH - btn_w)//2, 380, btn_w, btn_h)


def reset_game(mode):
    global player_x, player_y, bullets, monsters, spawn_timer, spawn_interval, score, game_over
    player_x = WIDTH // 2
    player_y = HEIGHT // 2
    bullets.clear()
    monsters.clear()
    spawn_timer = 0
    score = 0
    game_over = False
    if mode == "normal":
        spawn_interval = spawn_interval_normal
    else:
        spawn_interval = spawn_interval_hard


while True:
    clock.tick(FPS)
    screen.fill(BLACK)
    mx, my = pygame.mouse.get_pos()

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            exit()

        if state == "menu":
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if btn_normal_rect.collidepoint(mx, my):
                    game_mode = "normal"
                    reset_game("normal")
                    state = "game"
                if btn_hard_rect.collidepoint(mx, my):
                    game_mode = "hard"
                    reset_game("hard")
                    state = "game"

        elif state == "game":
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1 and not game_over:
                    dx = mx - player_x
                    dy = my - player_y
                    dist = math.hypot(dx, dy)
                    if dist > 1e-6:
                        vx = dx / dist * bullet_speed
                        vy = dy / dist * bullet_speed
                        bullets.append([player_x, player_y, vx, vy])

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE and game_over:
                    state = "menu"

    if state == "menu":
        pygame.mouse.set_visible(True)
    else:
        pygame.mouse.set_visible(False)

    if state == "menu":
        title = font.render("请选择游戏模式", True, WHITE)
        screen.blit(title, ((WIDTH - title.get_width()) // 2, 180))

        color_n = GRAY_HOVER if btn_normal_rect.collidepoint(mx, my) else GRAY
        color_h = GRAY_HOVER if btn_hard_rect.collidepoint(mx, my) else GRAY

        pygame.draw.rect(screen, color_n, btn_normal_rect)
        t1 = font_small.render("普通模式", True, WHITE)
        screen.blit(t1, (btn_normal_rect.x + (btn_w - t1.get_width())//2, btn_normal_rect.y + 12))

        pygame.draw.rect(screen, color_h, btn_hard_rect)
        t2 = font_small.render("困难模式", True, WHITE)
        screen.blit(t2, (btn_hard_rect.x + (btn_w - t2.get_width())//2, btn_hard_rect.y + 12))

    elif state == "game":
        if not game_over:
            keys = pygame.key.get_pressed()
            if keys[pygame.K_a] and player_x - player_radius > 0:
                player_x -= player_speed
            if keys[pygame.K_d] and player_x + player_radius < WIDTH:
                player_x += player_speed
            if keys[pygame.K_w] and player_y - player_radius > 0:
                player_y -= player_speed
            if keys[pygame.K_s] and player_y + player_radius < HEIGHT:
                player_y += player_speed

            spawn_timer += 1
            if spawn_timer >= spawn_interval:
                spawn_timer = 0
                side = random.randint(0, 3)
                if side == 0:
                    sx = random.randint(0, WIDTH - monster_size)
                    sy = -monster_size
                elif side == 1:
                    sx = WIDTH
                    sy = random.randint(0, HEIGHT - monster_size)
                elif side == 2:
                    sx = random.randint(0, WIDTH - monster_size)
                    sy = HEIGHT
                else:
                    sx = -monster_size
                    sy = random.randint(0, HEIGHT - monster_size)
                monsters.append([sx, sy])

            for b in bullets[:]:
                b[0] += b[2]
                b[1] += b[3]
                if b[0] < -20 or b[0] > WIDTH + 20 or b[1] < -20 or b[1] > HEIGHT + 20:
                    bullets.remove(b)

            for m in monsters[:]:
                mx_m, my_m = m
                dx = player_x - (mx_m + monster_size / 2)
                dy = player_y - (my_m + monster_size / 2)
                d = math.hypot(dx, dy)
                if d > 1e-6:
                    mx_m += dx / d * monster_speed
                    my_m += dy / d * monster_speed
                m[0], m[1] = mx_m, my_m

            for bullet in bullets[:]:
                bx, by, _, _ = bullet
                for m in monsters[:]:
                    mx_m, my_m = m
                    if mx_m < bx < mx_m + monster_size and my_m < by < my_m + monster_size:
                        monsters.remove(m)
                        bullets.remove(bullet)
                        score += 1
                        if game_mode == "hard":
                            spawn_interval = max(spawn_interval_min, spawn_interval - spawn_interval_step)
                        break

            for (mx_m, my_m) in monsters:
                cx = mx_m + monster_size / 2
                cy = my_m + monster_size / 2
                d = math.hypot(player_x - cx, player_y - cy)
                if d < player_radius + monster_size / 2:
                    game_over = True
                    break

        if bg_image:
            screen.blit(bg_image, (0, 0))
        else:
            screen.fill(BLACK)

        screen.blit(player_image, (player_x - player_radius, player_y - player_radius))

        for bx, by, _, _ in bullets:
            pygame.draw.circle(screen, YELLOW, (int(bx), int(by)), bullet_size)

        for mx_m, my_m in monsters:
            screen.blit(monster_image, (int(mx_m), int(my_m)))

        score_text = font.render(f"击败: {score}", True, WHITE)
        screen.blit(score_text, (10, 10))

        cross_len = 8
        cross_thick = 2
        pygame.draw.line(screen, RED, (mx - cross_len, my), (mx + cross_len, my), cross_thick)
        pygame.draw.line(screen, RED, (mx, my - cross_len), (mx, my + cross_len), cross_thick)

        if game_over:
            over_text = font.render("GAME OVER! 按空格重新游戏", True, WHITE)
            screen.blit(over_text, ((WIDTH - over_text.get_width()) // 2, (HEIGHT - over_text.get_height()) // 2))

    pygame.display.flip()
