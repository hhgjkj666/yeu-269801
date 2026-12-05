import pygame
import random
import math
import os
import asyncio

# 网页版（pygbag）：只初始化显示和字体。全量 pygame.init() 会顺带初始化音频，
# 浏览器里会把 SDL 视频驱动抢掉，紧接着的 set_mode 就报 "video driver ... no displays"。
pygame.display.init()
pygame.font.init()

SCREEN_WIDTH = 800
SCREEN_HEIGHT = 600
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("小兔接胡萝卜")
clock = pygame.time.Clock()
FPS = 60


def get_chinese_font(size):
    # 优先尝试直接加载系统字体文件路径
    font_candidates = [
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\simsun.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"
    ]
    for p in font_candidates:
        if os.path.exists(p):
            try:
                return pygame.font.Font(p, size)
            except:
                pass
    # 路径不行，再试按名字查找
    name_list = ["Microsoft YaHei", "SimHei", "SimSun", "PingFang SC"]
    for fname in name_list:
        try:
            return pygame.font.SysFont(fname, size)
        except:
            pass
    # 最后兜底：只能英文，这里改成英文文字避免方框
    print("警告：没有找到可用中文字体！文字会变成英文")
    return pygame.font.Font(None, size)


def safe_load_img(path, w=None, h=None):
    try:
        img = pygame.image.load(path)
        if path.lower().endswith(".png"):
            img = img.convert_alpha()
        else:
            img = img.convert()
        if w and h:
            img = pygame.transform.scale(img, (w, h))
        return img
    except Exception as e:
        print("加载失败：", path, e)
        return None


bg_img = safe_load_img("images/farm_bg.jpg", SCREEN_WIDTH, SCREEN_HEIGHT)
if bg_img:
    bg_img = bg_img.convert()
    solid_bg = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    solid_bg.fill((120, 190, 80))
    solid_bg.blit(bg_img, (0, 0))
    bg_img = solid_bg

rabbit_ori = safe_load_img("images/rabbit.png", 90, 90)
carrot_good_img = safe_load_img("images/carrot_good.png", 55, 55)
carrot_bad_img = safe_load_img("images/carrot_bad.png", 55, 55)

font_big = get_chinese_font(60)
font_normal = get_chinese_font(42)
font_float = get_chinese_font(36)
font_small = get_chinese_font(30)


class Particle:
    def __init__(self, x, y, color):
        self.x = x
        self.y = y
        self.vx = random.randint(-4, 4)
        self.vy = random.randint(-4, 4)
        self.life = 18
        self.color = color

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.life -= 1

    def draw(self, scr):
        if self.life > 0:
            pygame.draw.circle(scr, self.color, (int(self.x), int(self.y)), 4)


class FloatText:
    def __init__(self, x, y, text, color):
        self.x = x
        self.y = y
        self.text = text
        self.color = color
        self.vy = -2.5
        self.life = 25

    def update(self):
        self.y += self.vy
        self.life -= 1

    def draw(self, scr):
        if self.life > 0:
            alpha = int(self.life / 25 * 255)
            surf = font_float.render(self.text, True, self.color)
            surf.set_alpha(alpha)
            scr.blit(surf, (self.x, self.y))


particles = []
float_texts = []


def draw_text_with_outline(text, font, x, y, color):
    text_surf = font.render(text, True, color)
    screen.blit(font.render(text, True, (0, 0, 0)), (x - 1, y - 1))
    screen.blit(font.render(text, True, (0, 0, 0)), (x + 1, y - 1))
    screen.blit(font.render(text, True, (0, 0, 0)), (x - 1, y + 1))
    screen.blit(font.render(text, True, (0, 0, 0)), (x + 1, y + 1))
    screen.blit(text_surf, (x, y))


def create_carrot():
    base_speed = 4
    sx = random.randint(40, SCREEN_WIDTH - 40)
    sy = -60
    if random.random() < 0.72:
        return {"x": sx, "y": sy, "bad": False, "vy": base_speed}
    else:
        return {"x": sx, "y": sy, "bad": True, "vy": base_speed}


def reset_game():
    global rx, ry, target_x, target_y, carrot_list, score, life, bad_count
    global game_over, spawn_timer, spawn_interval, hurt_timer, good_timer
    global particles, float_texts

    rx = SCREEN_WIDTH // 2
    ry = SCREEN_HEIGHT - 90
    target_x = None
    target_y = None
    score = 0
    life = 3
    bad_count = 0
    game_over = False
    spawn_timer = 0
    spawn_interval = 55
    hurt_timer = 0
    good_timer = 0
    particles.clear()
    float_texts.clear()
    carrot_list = []
    for _ in range(4):
        carrot_list.append(create_carrot())


rx = SCREEN_WIDTH // 2
ry = SCREEN_HEIGHT - 90
speed = 6
target_x = None
target_y = None
carrot_list = []
score = 0
life = 3
bad_count = 0
game_over = False
spawn_timer = 0
spawn_interval = 55
hurt_timer = 0
good_timer = 0
hurt_shake_range = 7

game_state = "start"
reset_game()

running = True

async def _pygbag_loop():
    global _, bad_count, game_over, game_state, good_timer, hurt_timer, life, p, running, rx, ry, score, spawn_timer, target_x, target_y
    while running:
        clock.tick(FPS)
        await asyncio.sleep(0)
        keys = pygame.key.get_pressed()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE and game_state == "start":
                    reset_game()
                    game_state = "play"
                if event.key == pygame.K_r and game_state == "play" and game_over:
                    reset_game()
                    game_state = "play"

            if event.type == pygame.MOUSEBUTTONDOWN and game_state == "play" and not game_over:
                if event.button == 1:
                    target_x, target_y = event.pos

        if game_state == "start":
            screen.fill((120, 190, 80))
            if bg_img is not None:
                screen.blit(bg_img, (0, 0))
            draw_text_with_outline("小兔接胡萝卜", font_big, 220, 180, (255, 255, 255))
            draw_text_with_outline("方向键 / 鼠标点击移动小兔子", font_normal, 140, 280, (255, 255, 255))
            draw_text_with_outline("吃到好胡萝卜加分，坏胡萝卜扣生命", font_normal, 120, 340, (255, 255, 255))
            draw_text_with_outline("按 空格 开始游戏", font_normal, 240, 430, (255, 255, 255))

        elif game_state == "play":
            if not game_over:
                if keys[pygame.K_LEFT]:
                    rx -= speed
                    target_x = None
                if keys[pygame.K_RIGHT]:
                    rx += speed
                    target_x = None
                if keys[pygame.K_UP]:
                    ry -= speed
                    target_x = None
                if keys[pygame.K_DOWN]:
                    ry += speed
                    target_x = None

                if target_x is not None and target_y is not None:
                    dx = target_x - rx
                    dy = target_y - ry
                    dist = math.hypot(dx, dy)
                    if dist > 6:
                        rx += dx / dist * speed
                        ry += dy / dist * speed
                    else:
                        target_x = None
                        target_y = None

                rx = max(45, min(SCREEN_WIDTH - 45, rx))
                ry = max(45, min(SCREEN_HEIGHT - 45, ry))

                for carrot in carrot_list[:]:
                    carrot["y"] += carrot["vy"]
                    d = math.hypot(carrot["x"] - rx, carrot["y"] - ry)
                    if d < 55:
                        carrot_list.remove(carrot)
                        if carrot["bad"]:
                            score -= 5
                            life -= 1
                            bad_count += 1
                            hurt_timer = 14
                            for _ in range(6):
                                particles.append(Particle(rx, ry, (255, 30, 30)))
                            float_texts.append(FloatText(rx, ry - 20, "-5", (255, 40, 40)))
                            if life <= 0:
                                game_over = True
                        else:
                            score += 10
                            good_timer = 12
                            for _ in range(8):
                                particles.append(Particle(rx, ry, (255, 210, 0)))
                            float_texts.append(FloatText(rx, ry - 20, "+10", (255, 220, 0)))
                    elif carrot["y"] > SCREEN_HEIGHT + 60:
                        carrot_list.remove(carrot)

                spawn_timer += 1
                if spawn_timer >= spawn_interval:
                    carrot_list.append(create_carrot())
                    spawn_timer = 0

            for p in particles[:]:
                p.update()
                if p.life <= 0:
                    particles.remove(p)
            for ft in float_texts[:]:
                ft.update()
                if ft.life <= 0:
                    float_texts.remove(ft)

            if hurt_timer > 0:
                hurt_timer -= 1
            if good_timer > 0:
                good_timer -= 1

            screen.fill((120, 190, 80))
            if bg_img is not None:
                screen.blit(bg_img, (0, 0))

            for carrot in carrot_list:
                if carrot["bad"]:
                    if carrot_bad_img:
                        r = carrot_bad_img.get_rect(center=(carrot["x"], carrot["y"]))
                        screen.blit(carrot_bad_img, r)
                else:
                    if carrot_good_img:
                        r = carrot_good_img.get_rect(center=(carrot["x"], carrot["y"]))
                        screen.blit(carrot_good_img, r)

            for p in particles:
                p.draw(screen)
            for ft in float_texts:
                ft.draw(screen)

            if rabbit_ori is not None:
                shake_x, shake_y = 0, 0
                if hurt_timer > 0:
                    shake_x = random.randint(-hurt_shake_range, hurt_shake_range)
                    shake_y = random.randint(-hurt_shake_range, hurt_shake_range)
                rabbit_draw_x = rx + shake_x
                rabbit_draw_y = ry + shake_y
                if hurt_timer > 0:
                    draw_rabbit = rabbit_ori.copy()
                    draw_rabbit.fill((255, 50, 50), special_flags=pygame.BLEND_MULT)
                elif good_timer > 0:
                    draw_rabbit = rabbit_ori.copy()
                    draw_rabbit.fill((255, 220, 80), special_flags=pygame.BLEND_MULT)
                else:
                    draw_rabbit = rabbit_ori
                rect = draw_rabbit.get_rect(center=(rabbit_draw_x, rabbit_draw_y))
                screen.blit(draw_rabbit, rect)

            draw_text_with_outline(f"Score: {score}", font_normal, 10, 10, (255, 255, 255))
            draw_text_with_outline(f"Life: {life}", font_normal, 10, 55, (255, 255, 255))
            draw_text_with_outline(f"Bad: {bad_count}", font_small, 10, 100, (255, 255, 255))

            if game_over:
                draw_text_with_outline("游戏结束", font_big, 260, 200, (255, 255, 255))
                draw_text_with_outline(f"最终得分：{score}", font_normal, 230, 280, (255, 255, 255))
                draw_text_with_outline("按 R 重新开始", font_normal, 240, 360, (255, 255, 255))

        pygame.display.flip()

    pygame.quit()


asyncio.run(_pygbag_loop())
