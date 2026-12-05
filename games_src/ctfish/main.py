import pygame
import random
import sys
import os
import asyncio

pygame.init()
WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("大鱼吃小鱼")
clock = pygame.time.Clock()

WIN_SCORE = 10000
BIG_COUNT = 5
INVINCIBLE_TIME = 90
EAT_GAP = 6

def make_font(size):
    paths = ["C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simsun.ttc"]
    for p in paths:
        try:
            if os.path.exists(p):
                return pygame.font.Font(p, size)
        except Exception:
            pass
    return pygame.font.Font(None, size)

font = make_font(34)
small_font = make_font(26)

heart_img = pygame.image.load("aixin.png").convert_alpha()
heart_img = pygame.transform.scale(heart_img, (28, 28))

SEA_COLOR = (10, 30, 60)
PLAYER_COLOR = (255, 220, 60)
SMALL_COLOR = (80, 220, 255)
SAFE_COLOR = (120, 230, 140)
DANGER_COLOR = (255, 70, 70)

button_rect = pygame.Rect(WIDTH // 2 - 90, HEIGHT // 2 + 60, 180, 50)

def draw_fish(x, y, r, color, direction):
    body_w = int(r * 2)
    body_h = int(r * 1.4)
    pygame.draw.ellipse(screen, color, (x - r, y - body_h // 2, body_w, body_h))
    if direction == 1:
        tail = [(x - r, y), (x - r * 1.8, y - r * 0.6), (x - r * 1.8, y + r * 0.6)]
        eye_x = x + r * 0.5
    else:
        tail = [(x + r, y), (x + r * 1.8, y - r * 0.6), (x + r * 1.8, y + r * 0.6)]
        eye_x = x - r * 0.5
    pygame.draw.polygon(screen, color, tail)
    pygame.draw.circle(screen, (255, 255, 255), (int(eye_x), int(y - r * 0.2)), max(3, int(r * 0.18)))
    pygame.draw.circle(screen, (0, 0, 0), (int(eye_x + direction * r * 0.06), int(y - r * 0.2)), max(1, int(r * 0.09)))

class Fish:
    def __init__(self, radius, player_radius=22):
        self.radius = radius
        self.x = random.randint(60, WIDTH - 60)
        self.y = random.randint(60, HEIGHT - 60)
        self.dx = random.choice([-1, 1])
        self.dy = random.uniform(-0.5, 0.5)
        if self.radius <= 18:
            self.speed = random.uniform(2.2, 3.2)
        elif self.radius <= 28:
            self.speed = random.uniform(1.6, 2.4)
        else:
            self.speed = random.uniform(1.1, 1.8)

    def update(self):
        self.x += self.dx * self.speed
        self.y += self.dy
        if self.x - self.radius < 0 or self.x + self.radius > WIDTH:
            self.dx *= -1
        if self.y - self.radius < 0 or self.y + self.radius > HEIGHT:
            self.dy *= -1

    def draw(self, can_eat):
        direction = 1 if self.dx > 0 else -1
        if self.radius <= 18:
            color = SMALL_COLOR
        else:
            color = SAFE_COLOR if can_eat else DANGER_COLOR
        draw_fish(int(self.x), int(self.y), self.radius, color, direction)

def make_fish(player_radius):
    roll = random.random()
    if roll < 0.5:
        radius = random.randint(10, 18)
    elif roll < 0.8:
        radius = random.randint(19, min(28, player_radius + 8))
    else:
        radius = random.randint(30, min(50, player_radius + 18))
    return Fish(radius, player_radius)

def reset_game():
    state = {
        "player_x": WIDTH // 2,
        "player_y": HEIGHT // 2,
        "player_radius": 22,
        "score": 0,
        "life": 3,
        "invincible": False,
        "invincible_timer": 0,
        "fish": [],
        "game_over": False,
        "win": False,
    }
    for _ in range(7):
        state["fish"].append(Fish(random.randint(10, 18)))
    for _ in range(BIG_COUNT):
        state["fish"].append(make_fish(22))
    return state

state = reset_game()


async def _pygbag_loop():
    global state
    while True:
        clock.tick(60)
        await asyncio.sleep(0)
        mx, my = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.MOUSEBUTTONDOWN:
                if state["game_over"] and button_rect.collidepoint(mx, my):
                    state = reset_game()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r and state["game_over"]:
                    state = reset_game()

        if not state["game_over"]:
            dx = mx - state["player_x"]
            dy = my - state["player_y"]
            dist = (dx ** 2 + dy ** 2) ** 0.5
            if dist > 5:
                state["player_x"] += dx / dist * 6
                state["player_y"] += dy / dist * 6

            if state["invincible"]:
                state["invincible_timer"] -= 1
                if state["invincible_timer"] <= 0:
                    state["invincible"] = False

            for fish in state["fish"][:]:
                fish.update()
                d = ((state["player_x"] - fish.x) ** 2 + (state["player_y"] - fish.y) ** 2) ** 0.5
                if d < state["player_radius"] + fish.radius:
                    if state["player_radius"] >= fish.radius + EAT_GAP:
                        state["fish"].remove(fish)
                        if fish.radius <= 18:
                            state["score"] += 10
                        elif fish.radius <= 28:
                            state["score"] += 20
                        else:
                            state["score"] += 50
                        state["player_radius"] = min(80, state["player_radius"] + 1)
                        state["fish"].append(make_fish(state["player_radius"]))
                    elif not state["invincible"]:
                        state["life"] -= 1
                        state["invincible"] = True
                        state["invincible_timer"] = INVINCIBLE_TIME
                        if state["life"] <= 0:
                            state["game_over"] = True

            if state["score"] >= WIN_SCORE:
                state["win"] = True
                state["game_over"] = True

        screen.fill(SEA_COLOR)

        for fish in state["fish"]:
            fish.draw(state["player_radius"] >= fish.radius + EAT_GAP)

        if not state["game_over"]:
            pdir = 1 if mx >= state["player_x"] else -1
            if not state["invincible"] or state["invincible_timer"] % 10 < 5:
                draw_fish(int(state["player_x"]), int(state["player_y"]), int(state["player_radius"]), PLAYER_COLOR, pdir)

        score_text = font.render("分数：%d" % state["score"], True, (255, 255, 255))
        screen.blit(score_text, (10, 10))

        for i in range(state["life"]):
            screen.blit(heart_img, (10 + i * 32, 55))

        if state["game_over"]:
            overlay = pygame.Surface((WIDTH, HEIGHT))
            overlay.set_alpha(160)
            overlay.fill((0, 0, 0))
            screen.blit(overlay, (0, 0))

            if state["win"]:
                title_text = font.render("恭喜你，成为这片海域最为强大的存在", True, (255, 220, 90))
                screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 60)))
            else:
                over_text = font.render("游戏结束", True, (255, 80, 80))
                screen.blit(over_text, over_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 60)))

            final_text = small_font.render("最终分数：%d" % state["score"], True, (255, 255, 255))
            screen.blit(final_text, final_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 10)))

            hover = button_rect.collidepoint(mx, my)
            btn_color = (255, 140, 90) if hover else (255, 90, 70)
            pygame.draw.rect(screen, btn_color, button_rect, border_radius=10)
            btn_text = small_font.render("再玩一次", True, (255, 255, 255))
            screen.blit(btn_text, btn_text.get_rect(center=button_rect.center))

        pygame.display.flip()


asyncio.run(_pygbag_loop())
