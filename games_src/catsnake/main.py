import pygame
import math
import random
import asyncio

pygame.init()
SCREEN_W, SCREEN_H = 900, 600
screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
pygame.display.set_caption("Pixel Cat Snake")
clock = pygame.time.Clock()
FPS = 60

PIXEL = 5
CELL = 14

BLACK = (10, 10, 10)
PINK = (245, 160, 175)
GOLD = (220, 170, 70)
ORANGE = (255, 130, 80)
BG_COLOR = (240, 240, 245)

# 更小、更紧凑的像素猫头
cat_head = [
    "  KK  KK  ",
    "  KP  PK  ",
    " KKKKKKKK ",
    "KGGGGGGGGK",
    "KGGOOOOGGK",
    "KGGKPKGGGK",
    "KGGGGGGGGK",
    " KGGGGGGK ",
    "  KGGGGK  ",
]

color_map = {
    "K": BLACK,
    "P": PINK,
    "G": BLACK,
    "O": GOLD,
}


def draw_pixel(surf, x, y, color):
    pygame.draw.rect(surf, color, (int(x), int(y), PIXEL, PIXEL))


def draw_cat_head(surf, cx, cy):
    for row_idx, row in enumerate(cat_head):
        for col_idx, ch in enumerate(row):
            color = color_map.get(ch)
            if color:
                px = cx - (len(row) * PIXEL) // 2 + col_idx * PIXEL
                py = cy - (len(cat_head) * PIXEL) // 2 + row_idx * PIXEL
                draw_pixel(surf, px, py, color)


def draw_segment(surf, cx, cy):
    """一节一节的黑色像素身体"""
    size = CELL
    pygame.draw.rect(surf, BLACK, (cx - size // 2, cy - size // 2, size, size))
    pygame.draw.rect(surf, PINK, (cx - size // 2 + 2, cy - size // 2 + 2, 4, 4))
    pygame.draw.rect(surf, PINK, (cx + size // 2 - 6, cy + size // 2 - 6, 4, 4))


class Fish:
    def __init__(self):
        self.x = random.randint(60, SCREEN_W - 60)
        self.y = random.randint(60, SCREEN_H - 60)

    def draw(self, surf):
        body_w = 28
        body_h = 10
        x1 = self.x - body_w // 2
        y1 = self.y - body_h // 2
        pygame.draw.ellipse(surf, ORANGE, (x1, y1, body_w, body_h))
        pygame.draw.polygon(surf, ORANGE, [
            (x1 + body_w, y1),
            (x1 + body_w + 10, y1 + body_h // 2),
            (x1 + body_w, y1 + body_h),
        ])
        pygame.draw.circle(surf, BLACK, (x1 + 6, y1 + 3), 2)
        pygame.draw.circle(surf, BLACK, (x1 + body_w - 6, y1 + 3), 2)


class CatSnake:
    def __init__(self):
        self.head_x = SCREEN_W // 2
        self.head_y = SCREEN_H // 2
        self.body = []
        self.body.append([self.head_x, self.head_y])
        self.length = 3
        self.speed = 3.0   # ✅ 速度放慢，更好控制

    def update(self, mx, my):
        dx = mx - self.head_x
        dy = my - self.head_y
        dist = math.hypot(dx, dy)

        if dist > 1:
            self.head_x += dx / dist * self.speed
            self.head_y += dy / dist * self.speed

        self.head_x = max(30, min(SCREEN_W - 30, self.head_x))
        self.head_y = max(30, min(SCREEN_H - 30, self.head_y))

        self.body.insert(0, [self.head_x, self.head_y])
        while len(self.body) > self.length:
            self.body.pop()

    def draw(self, surf):
        for i, pos in enumerate(self.body):
            if i == 0:
                draw_cat_head(surf, pos[0], pos[1])
            else:
                draw_segment(surf, pos[0], pos[1])

    def check_self_collide(self):
        head = self.body[0]
        # ✅ 从第8节后才检测，碰撞半径放大，不容易误触
        for seg in self.body[8:]:
            if math.hypot(head[0] - seg[0], head[1] - seg[1]) < 8:
                return True
        return False

    def try_eat(self, fish):
        if math.hypot(self.head_x - fish.x, self.head_y - fish.y) < 22:
            self.length += 1
            return True
        return False


def make_font(size):
    names = ["simhei", "microsoftyahei", "simsun", "arial"]
    for name in names:
        try:
            return pygame.font.SysFont(name, size)
        except Exception:
            continue
    return pygame.font.Font(None, size)


font = make_font(28)

snake = CatSnake()
fishes = [Fish() for _ in range(6)]
score = 0
game_over = False

running = True

async def _pygbag_loop():
    global fishes, game_over, running, score, snake
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.MOUSEBUTTONDOWN and game_over:
                snake = CatSnake()
                fishes = [Fish() for _ in range(6)]
                score = 0
                game_over = False

        mouse_x, mouse_y = pygame.mouse.get_pos()
        screen.fill(BG_COLOR)

        if not game_over:
            snake.update(mouse_x, mouse_y)

            for fish in fishes:
                if snake.try_eat(fish):
                    score += 1
                    fish.x = random.randint(60, SCREEN_W - 60)
                    fish.y = random.randint(60, SCREEN_H - 60)

            if snake.check_self_collide():
                game_over = True

            snake.draw(screen)
            for fish in fishes:
                fish.draw(screen)

            text_surf = font.render(f"Score: {score}", True, BLACK)
            screen.blit(text_surf, (10, 10))
        else:
            over_text = font.render("Game Over! Click to Restart", True, (180, 20, 20))
            rect = over_text.get_rect(center=(SCREEN_W // 2, SCREEN_H // 2))
            screen.blit(over_text, rect)

        pygame.display.flip()
        clock.tick(FPS)
        await asyncio.sleep(0)

    pygame.quit()


asyncio.run(_pygbag_loop())
