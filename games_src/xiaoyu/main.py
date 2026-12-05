import pygame
import random
import os
import asyncio

pygame.init()

WIDTH, HEIGHT = 480, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("小鱼躲泡泡")

bg_img = pygame.image.load("media/sea_bg.jpeg").convert()
bg_img = pygame.transform.scale(bg_img, (WIDTH, HEIGHT))
fish_img = pygame.image.load("media/fish.png").convert_alpha()
fish_size = 60
fish_img = pygame.transform.scale(fish_img, (fish_size, fish_size))

BUBBLE_COLOR = (120, 200, 255)
SCORE_COLOR = (255, 120, 180)
TEXT_COLOR = (255, 255, 255)

font_path = r"C:\Windows\Fonts\simhei.ttf"
if os.path.exists(font_path):
    font = pygame.font.Font(font_path, 48)
    small_font = pygame.font.Font(font_path, 28)
else:
    font = pygame.font.Font(None, 48)
    small_font = pygame.font.Font(None, 28)

# 按钮
start_btn_rect = pygame.Rect(WIDTH//2 - 70, HEIGHT//2 - 25, 140, 50)
restart_btn_rect = pygame.Rect(WIDTH//2 - 70, HEIGHT//2 + 30, 140, 50)
btn_normal = (50, 150, 220)
btn_hover = (80, 180, 255)

fish_x = WIDTH // 2
fish_y = HEIGHT - 80
target_x = fish_x
smooth_speed = 0.12  # 鼠标平滑跟随

bubbles = []
bubble_speed = 4
bubble_spawn = 80
clock = pygame.time.Clock()
score = 0
game_over = False
game_start = False
flash = False
flash_timer = 0

running = True

async def _pygbag_loop():
    global bubble_speed, fish_x, flash, flash_timer, game_over, game_start, running, score, target_x
    while running:
        screen.blit(bg_img, (0, 0))
        mx, my = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.MOUSEBUTTONDOWN:
                if not game_start:
                    if start_btn_rect.collidepoint(mx, my):
                        game_start = True
                elif game_over:
                    if restart_btn_rect.collidepoint(mx, my):
                        game_over = False
                        score = 0
                        bubbles.clear()
                        bubble_speed = 4

        if not game_start:
            # 按钮hover
            btn_c = btn_hover if start_btn_rect.collidepoint(mx, my) else btn_normal
            pygame.draw.rect(screen, btn_c, start_btn_rect, border_radius=8)
            start_text = font.render("开始游戏", True, (255,255,255))
            screen.blit(start_text, (start_btn_rect.x+15, start_btn_rect.y+5))
        else:
            if not game_over:
                target_x = mx - fish_size / 2
                fish_x += (target_x - fish_x) * smooth_speed
                if fish_x < 0:
                    fish_x = 0
                if fish_x > WIDTH - fish_size:
                    fish_x = WIDTH - fish_size

                # 难度随分数变化，泡泡生成更快
                current_spawn = max(25, bubble_spawn - score * 2)
                if random.randint(0, int(current_spawn)) == 0:
                    bubble_r = random.randint(18, 35)
                    alpha = random.randint(100, 220)
                    bx = random.randint(bubble_r, WIDTH - bubble_r)
                    bubbles.append([bx, -bubble_r, bubble_r, alpha])

                hit = False
                for bubble in bubbles[:]:
                    bubble[1] += bubble_speed
                    if bubble[1] > HEIGHT + bubble[2]:
                        bubbles.remove(bubble)
                        score += 1
                        if score % 10 == 0:
                            bubble_speed += 0.25
                    fish_center_x = fish_x + fish_size / 2
                    fish_center_y = fish_y + fish_size / 2
                    dx = fish_center_x - bubble[0]
                    dy = fish_center_y - bubble[1]
                    dist = (dx**2 + dy**2)**0.5
                    if dist < bubble[2] + fish_size/2:
                        game_over = True
                        hit = True
                        flash = True
                        flash_timer = 15
                if hit:
                    flash = True

            # 小鱼闪烁效果
            if flash and flash_timer > 0:
                flash_timer -= 1
                if flash_timer % 4 < 2:
                    fish_img.set_alpha(80)
                else:
                    fish_img.set_alpha(255)
            else:
                fish_img.set_alpha(255)
            screen.blit(fish_img, (fish_x, fish_y))

            # 画半透明泡泡
            for b in bubbles:
                surf = pygame.Surface((b[2]*2, b[2]*2), pygame.SRCALPHA)
                pygame.draw.circle(surf, (*BUBBLE_COLOR, b[3]), (b[2], b[2]), b[2])
                pygame.draw.circle(surf, (255,255,255,b[3]), (b[2]-b[2]//3, b[2]-b[2]//3), b[2]//4)
                screen.blit(surf, (b[0]-b[2], b[1]-b[2]))

            score_surface = font.render(f"分数: {score}", True, SCORE_COLOR)
            screen.blit(score_surface, (10, 10))

            if game_over:
                tip = font.render("游戏结束！", True, (255, 60, 60))
                screen.blit(tip, (WIDTH // 2 - 80, HEIGHT // 2 - 80))
                final = small_font.render(f"最终得分：{score}", True, SCORE_COLOR)
                screen.blit(final, (WIDTH//2 - 70, HEIGHT//2 - 30))
                btn_c = btn_hover if restart_btn_rect.collidepoint(mx, my) else btn_normal
                pygame.draw.rect(screen, btn_c, restart_btn_rect, border_radius=8)
                restart_text = font.render("重新开始", True, (255,255,255))
                screen.blit(restart_text, (restart_btn_rect.x+5, restart_btn_rect.y+5))

        pygame.display.flip()
        clock.tick(60)
        await asyncio.sleep(0)

    pygame.quit()


asyncio.run(_pygbag_loop())
