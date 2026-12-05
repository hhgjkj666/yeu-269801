"""记忆花园 —— 翻牌配对。

核心机制：24 张牌（12 对）逐张翻开比对，配对成功留在场上并累加连对加成，
错配则短暂展示后翻回；步数越少、连对越长分越高。全部配对即通关。
网页版：主循环为 async，每帧 await asyncio.sleep(0)。
"""

import asyncio
import math
import os
import random

import pygame

pygame.display.init()
pygame.font.init()

WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("记忆花园")
clock = pygame.time.Clock()

COLS, ROWS = 6, 4
CARD_W, CARD_H = 104, 116
GAP_X, GAP_Y = 18, 16
GRID_W = COLS * CARD_W + (COLS - 1) * GAP_X
GRID_H = ROWS * CARD_H + (ROWS - 1) * GAP_Y
ORIGIN_X = (WIDTH - GRID_W) // 2
ORIGIN_Y = 146

BG = (16, 28, 24)
CARD_BACK = (34, 62, 50)
CARD_BACK_EDGE = (56, 96, 76)
CARD_FACE = (246, 243, 230)
CARD_EDGE = (200, 196, 178)
GOLD = (250, 208, 110)
TEXT = (232, 240, 232)
MUTED = (140, 164, 148)
ACCENT = (126, 224, 168)

ICONS = [
    ("flower", (233, 116, 140)),
    ("leaf", (104, 196, 130)),
    ("star", (248, 200, 92)),
    ("drop", (110, 186, 240)),
    ("moon", (188, 158, 240)),
    ("sun", (250, 168, 84)),
    ("heart", (238, 122, 150)),
    ("cloud", (170, 198, 220)),
    ("berry", (196, 104, 200)),
    ("butterfly", (250, 180, 210)),
    ("acorn", (196, 150, 96)),
    ("crystal", (120, 226, 220)),
]


def load_font(size):
    for path in ("font/game.ttf", os.path.join("font", "game.ttf")):
        if os.path.exists(path):
            try:
                return pygame.font.Font(path, size)
            except Exception:
                pass
    for path in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"):
        if os.path.exists(path):
            try:
                return pygame.font.Font(path, size)
            except Exception:
                pass
    return pygame.font.Font(None, size)


F_TITLE = load_font(28)
F_BIG = load_font(44)
F_MID = load_font(22)
F_SMALL = load_font(17)


def draw_icon(surf, kind, cx, cy, r, color):
    if kind == "flower":
        for i in range(5):
            angle = i * math.tau / 5
            pygame.draw.circle(
                surf, color, (int(cx + math.cos(angle) * r * 0.5), int(cy + math.sin(angle) * r * 0.5)), int(r * 0.42)
            )
        pygame.draw.circle(surf, GOLD, (int(cx), int(cy)), int(r * 0.26))
    elif kind == "leaf":
        pygame.draw.ellipse(surf, color, (cx - r * 0.55, cy - r * 0.8, r * 1.1, r * 1.6))
        pygame.draw.line(surf, CARD_FACE, (cx, cy - r * 0.7), (cx, cy + r * 0.7), 2)
    elif kind == "star":
        pts = []
        for i in range(10):
            angle = -math.pi / 2 + i * math.pi / 5
            radius = r if i % 2 == 0 else r * 0.44
            pts.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
        pygame.draw.polygon(surf, color, pts)
    elif kind == "drop":
        pygame.draw.circle(surf, color, (int(cx), int(cy + r * 0.25)), int(r * 0.62))
        pygame.draw.polygon(
            surf, color, [(cx, cy - r), (cx - r * 0.55, cy + r * 0.3), (cx + r * 0.55, cy + r * 0.3)]
        )
    elif kind == "moon":
        pygame.draw.circle(surf, color, (int(cx), int(cy)), int(r * 0.85))
        pygame.draw.circle(surf, CARD_FACE, (int(cx + r * 0.42), int(cy - r * 0.28)), int(r * 0.7))
    elif kind == "sun":
        pygame.draw.circle(surf, color, (int(cx), int(cy)), int(r * 0.5))
        for i in range(8):
            angle = i * math.tau / 8
            pygame.draw.line(
                surf,
                color,
                (cx + math.cos(angle) * r * 0.66, cy + math.sin(angle) * r * 0.66),
                (cx + math.cos(angle) * r * 0.95, cy + math.sin(angle) * r * 0.95),
                3,
            )
    elif kind == "heart":
        pygame.draw.circle(surf, color, (int(cx - r * 0.32), int(cy - r * 0.2)), int(r * 0.44))
        pygame.draw.circle(surf, color, (int(cx + r * 0.32), int(cy - r * 0.2)), int(r * 0.44))
        pygame.draw.polygon(surf, color, [(cx - r * 0.74, cy), (cx + r * 0.74, cy), (cx, cy + r * 0.86)])
    elif kind == "cloud":
        for dx, dy, rr in ((-0.4, 0.1, 0.44), (0.0, -0.2, 0.55), (0.45, 0.08, 0.4)):
            pygame.draw.circle(surf, color, (int(cx + dx * r), int(cy + dy * r)), int(rr * r))
    elif kind == "berry":
        pygame.draw.circle(surf, color, (int(cx), int(cy)), int(r * 0.8))
        pygame.draw.circle(surf, (255, 255, 255), (int(cx - r * 0.28), int(cy - r * 0.3)), max(2, int(r * 0.16)))
        pygame.draw.line(surf, (104, 160, 110), (cx, cy - r * 0.8), (cx + r * 0.3, cy - r * 1.15), 3)
    elif kind == "butterfly":
        pygame.draw.ellipse(surf, color, (cx - r * 0.9, cy - r * 0.7, r * 0.8, r * 1.1))
        pygame.draw.ellipse(surf, color, (cx + r * 0.1, cy - r * 0.7, r * 0.8, r * 1.1))
        pygame.draw.line(surf, (110, 90, 110), (cx, cy - r * 0.8), (cx, cy + r * 0.55), 3)
    elif kind == "acorn":
        pygame.draw.ellipse(surf, color, (cx - r * 0.55, cy - r * 0.2, r * 1.1, r * 1.2))
        pygame.draw.rect(surf, (140, 110, 74), (cx - r * 0.6, cy - r * 0.62, r * 1.2, r * 0.42), border_radius=4)
        pygame.draw.line(surf, (140, 110, 74), (cx, cy - r * 0.62), (cx, cy - r * 1.0), 3)
    else:  # crystal
        pygame.draw.polygon(
            surf,
            color,
            [(cx, cy - r * 0.95), (cx + r * 0.7, cy - r * 0.1), (cx, cy + r * 0.95), (cx - r * 0.7, cy - r * 0.1)],
        )
        pygame.draw.line(surf, CARD_FACE, (cx, cy - r * 0.95), (cx, cy + r * 0.95), 2)


class Card:
    __slots__ = ("kind", "color", "rect", "matched", "flip", "mistake")

    def __init__(self, kind, color, rect):
        self.kind, self.color, self.rect = kind, color, rect
        self.matched = False
        self.flip = 0.0
        self.mistake = 0.0


class Memory:
    def __init__(self):
        self.best = self.read_best()
        self.reset()

    def read_best(self):
        try:
            with open("best.txt", "r", encoding="utf-8") as fh:
                return int(fh.read().strip() or 0)
        except Exception:
            return 0

    def save_best(self):
        try:
            with open("best.txt", "w", encoding="utf-8") as fh:
                fh.write(str(self.best))
        except Exception:
            pass

    def reset(self):
        deck = []
        for kind, color in ICONS:
            deck.append((kind, color))
            deck.append((kind, color))
        random.shuffle(deck)
        self.cards = []
        for i, (kind, color) in enumerate(deck):
            r, c = divmod(i, COLS)
            rect = pygame.Rect(
                ORIGIN_X + c * (CARD_W + GAP_X),
                ORIGIN_Y + r * (CARD_H + GAP_Y),
                CARD_W,
                CARD_H,
            )
            self.cards.append(Card(kind, color, rect))
        self.picked = []
        self.lock = 0.0
        self.moves = 0
        self.score = 0
        self.combo = 0
        self.best_combo = 0
        self.elapsed = 0.0
        self.state = "ready"
        self.pops = []
        self.confetti = []

    def flip(self, card):
        if card.matched or card in self.picked or len(self.picked) >= 2 or self.lock > 0:
            return
        self.picked.append(card)
        self.moves += 1
        if len(self.picked) == 2:
            a, b = self.picked
            if a.kind == b.kind:
                a.matched = b.matched = True
                self.combo += 1
                self.best_combo = max(self.best_combo, self.combo)
                self.score += 100 + (self.combo - 1) * 30
                self.picked = []
                self.spawn_pop(a)
                self.spawn_pop(b)
                if all(c.matched for c in self.cards):
                    self.state = "win"
                    self.best = max(self.best, self.score)
                    self.save_best()
                    self.celebrate()
            else:
                self.combo = 0
                self.lock = 0.62
                a.mistake = b.mistake = 1.0

    def spawn_pop(self, card):
        for _ in range(12):
            self.pops.append(
                [
                    card.rect.centerx,
                    card.rect.centery,
                    random.uniform(-90, 90),
                    random.uniform(-140, -20),
                    0.6,
                    card.color,
                ]
            )

    def celebrate(self):
        for i in range(90):
            self.confetti.append(
                [
                    random.uniform(0, WIDTH),
                    random.uniform(-140, 0),
                    random.uniform(-40, 40),
                    random.uniform(70, 190),
                    random.uniform(2.5, 5.5),
                    random.choice([GOLD, ACCENT, (240, 150, 180), (130, 190, 250)]),
                    random.uniform(0, math.tau),
                ]
            )

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if self.state in ("ready", "win"):
                if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_r):
                    best = self.best
                    self.reset()
                    self.best = best
                    self.state = "play"
            elif event.key == pygame.K_r:
                best = self.best
                self.reset()
                self.best = best
                self.state = "play"
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.state == "ready":
                self.state = "play"
            if self.state != "play":
                return
            pos = event.pos
            for card in self.cards:
                if card.rect.collidepoint(pos):
                    self.flip(card)
                    break

    def update(self, dt):
        for card in self.cards:
            target = 1.0 if (card.matched or card in self.picked) else 0.0
            speed = 5.2 if target > card.flip else 7.0
            card.flip += (target - card.flip) * min(1.0, speed * dt)
            card.mistake = max(0.0, card.mistake - dt * 1.6)
        if self.lock > 0:
            self.lock -= dt
            if self.lock <= 0:
                self.picked = []
        for p in self.pops[:]:
            p[2] *= 0.97
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += 380 * dt
            p[4] -= dt
            if p[4] <= 0:
                self.pops.remove(p)
        for c in self.confetti[:]:
            c[0] += math.sin(c[6]) * 40 * dt
            c[1] += c[3] * dt
            c[6] += dt * 2
            if c[1] > HEIGHT + 20:
                self.confetti.remove(c)
        if self.state == "play":
            self.elapsed += dt

    def draw_card(self, surf, card):
        flip = card.flip
        width = max(2, int(CARD_W * abs(math.cos(flip * math.pi / 2)) + 2))
        face_up = flip > 0.5
        cx = card.rect.centerx
        rect = pygame.Rect(cx - width // 2, card.rect.y, width, CARD_H)
        if face_up:
            tint = CARD_FACE
            if card.mistake > 0:
                tint = (
                    min(255, int(CARD_FACE[0])),
                    int(CARD_FACE[1] - 40 * card.mistake),
                    int(CARD_FACE[2] - 40 * card.mistake),
                )
            pygame.draw.rect(surf, tint, rect, border_radius=8)
            edge = GOLD if card.matched else CARD_EDGE
            pygame.draw.rect(surf, edge, rect, 2 if card.matched else 1, border_radius=8)
            if width > 40:
                draw_icon(surf, card.kind, cx, card.rect.centery, min(width, CARD_H) * 0.28, card.color)
        else:
            pygame.draw.rect(surf, CARD_BACK, rect, border_radius=8)
            pygame.draw.rect(surf, CARD_BACK_EDGE, rect, 1, border_radius=8)
            if width > 26:
                step = 14
                for x in range(rect.left + 8, rect.right - 8, step):
                    pygame.draw.line(surf, (44, 78, 62), (x, rect.top + 8), (x, rect.bottom - 8), 1)
                leaf_r = min(13, width // 4)
                pygame.draw.ellipse(
                    surf, (58, 102, 80), (cx - leaf_r, card.rect.centery - leaf_r, leaf_r * 2, leaf_r * 2)
                )
                pygame.draw.ellipse(
                    surf, (86, 138, 108), (cx - leaf_r, card.rect.centery - leaf_r, leaf_r * 2, leaf_r * 2), 1
                )

    def draw_hud(self, surf):
        surf.blit(F_TITLE.render("记忆花园", True, ACCENT), (40, 30))
        surf.blit(F_SMALL.render("12 对卡牌 · 连对越长分越高", True, MUTED), (40, 66))

        stats = [
            ("分数", str(self.score)),
            ("步数", str(self.moves)),
            ("连对", f"x{max(1, self.combo)}"),
            ("用时", f"{int(self.elapsed)}s"),
            ("最高", str(self.best)),
        ]
        x = WIDTH - 40
        for name, value in reversed(stats):
            val = F_MID.render(value, True, TEXT)
            x -= val.get_width()
            surf.blit(val, (x, 28))
            lab = F_SMALL.render(name, True, MUTED)
            x -= lab.get_width() + 6
            surf.blit(lab, (x, 34))
            x -= 24

    def draw(self, surf):
        surf.fill(BG)
        for i in range(0, HEIGHT, 46):
            pygame.draw.line(surf, (22, 38, 32), (0, i), (WIDTH, i))
        pygame.draw.circle(surf, (24, 44, 36), (WIDTH - 90, HEIGHT - 60), 160)
        pygame.draw.circle(surf, (20, 38, 32), (72, HEIGHT - 30), 110)

        self.draw_hud(surf)
        for card in self.cards:
            self.draw_card(surf, card)

        for p in self.pops:
            alpha = max(0.0, min(1.0, p[4] / 0.6))
            color = tuple(int(c * alpha) for c in p[5])
            pygame.draw.circle(surf, color, (int(p[0]), int(p[1])), 3)
        for c in self.confetti:
            w, h = int(c[4]), int(c[4] * 0.6)
            pygame.draw.rect(surf, c[5], (int(c[0]), int(c[1]), w, h))

        if self.state == "ready":
            self.overlay(surf, "记忆花园", "翻开两张相同的花牌", "按回车或点一下开始")
        elif self.state == "win":
            self.overlay(
                surf,
                "全部配对完成",
                f"{self.moves} 步 · {self.score} 分 · 最长连对 x{self.best_combo}",
                "按回车再来一局",
            )

    def overlay(self, surf, title, subtitle, note):
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((8, 18, 14, 92))
        surf.blit(veil, (0, 0))
        card = pygame.Rect(WIDTH // 2 - 210, 214, 420, 162)
        pygame.draw.rect(surf, (22, 34, 28), card, border_radius=16)
        pygame.draw.rect(surf, (70, 104, 88), card, 1, border_radius=16)
        for text, font, color, y in (
            (title, F_BIG, TEXT, 250),
            (subtitle, F_MID, ACCENT, 306),
            (note, F_SMALL, MUTED, 344),
        ):
            img = font.render(text, True, color)
            surf.blit(img, img.get_rect(center=(card.centerx, y)))


game = Memory()


async def main():
    running = True
    while running:
        dt = min(clock.tick(60) / 1000.0, 0.05)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            else:
                game.handle(event)
        game.update(dt)
        game.draw(screen)
        pygame.display.flip()
        await asyncio.sleep(0)


asyncio.run(main())
