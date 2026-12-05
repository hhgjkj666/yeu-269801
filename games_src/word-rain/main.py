"""单词雨 —— 打字练习。

核心机制：英文单词从天上落下来，键盘敲对前缀会高亮，敲完整词就把它打散；
单词落地扣一条命，三条命用完结束。连打不失误有连击加成，速度随时间加快。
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
pygame.display.set_caption("单词雨")
clock = pygame.time.Clock()

BG = (10, 14, 28)
TEXT = (230, 238, 250)
MUTED = (130, 144, 172)
ACCENT = (120, 210, 255)
GOOD = (126, 232, 168)
WARN = (250, 148, 96)
DANGER = (240, 92, 100)
GOLD = (250, 208, 108)

FLOOR_Y = HEIGHT - 96

WORDS = [
    ("apple", "苹果"), ("river", "河流"), ("cloud", "云"), ("stone", "石头"),
    ("light", "光"), ("dream", "梦"), ("green", "绿色"), ("tiger", "老虎"),
    ("music", "音乐"), ("ocean", "海洋"), ("pencil", "铅笔"), ("garden", "花园"),
    ("rocket", "火箭"), ("candle", "蜡烛"), ("window", "窗户"), ("silver", "银色"),
    ("forest", "森林"), ("planet", "行星"), ("bridge", "桥"), ("orange", "橙子"),
    ("purple", "紫色"), ("flower", "花"), ("summer", "夏天"), ("winter", "冬天"),
    ("dragon", "龙"), ("castle", "城堡"), ("camera", "相机"), ("bottle", "瓶子"),
    ("morning", "早晨"), ("thunder", "雷声"), ("library", "图书馆"), ("teacher", "老师"),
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


F_WORD = load_font(26)
F_WORD_SMALL = load_font(20)
F_TITLE = load_font(28)
F_BIG = load_font(44)
F_MID = load_font(22)
F_SMALL = load_font(16)


class FallingWord:
    __slots__ = ("text", "meaning", "x", "y", "speed", "matched")

    def __init__(self, text, meaning, x, y, speed):
        self.text = text
        self.meaning = meaning
        self.x = float(x)
        self.y = float(y)
        self.speed = speed
        self.matched = 0


class WordRain:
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
        self.words = []
        self.typed = ""
        self.score = 0
        self.lives = 3
        self.combo = 0
        self.best_combo = 0
        self.typed_chars = 0
        self.correct_chars = 0
        self.elapsed = 0.0
        self.state = "ready"
        self.spawn_timer = 0.8
        self.drip = []
        self.bursts = []
        self.shake = 0.0
        for i in range(60):
            self.drip.append([random.uniform(0, WIDTH), random.uniform(0, HEIGHT), random.uniform(120, 320)])

    def speed_scale(self):
        return 1.0 + min(1.6, self.elapsed * 0.035)

    def spawn(self):
        text, meaning = random.choice(WORDS)
        width = F_WORD.size(text)[0]
        x = random.uniform(60, WIDTH - 60 - width)
        self.words.append(FallingWord(text, meaning, x, -20, random.uniform(38, 62)))

    def type_char(self, ch):
        if self.state != "play" or not ch.isalpha():
            return
        candidate = self.typed + ch.lower()
        matches = [w for w in self.words if w.text.startswith(candidate)]
        if not matches:
            self.combo = 0
            self.typed = ""
            self.shake = 0.1
            return
        self.typed = candidate
        self.typed_chars += 1
        for w in self.words:
            w.matched = len(candidate) if w.text.startswith(candidate) else 0
        done = next((w for w in matches if w.text == candidate), None)
        if done:
            self.complete(done)

    def complete(self, word):
        self.correct_chars += len(word.text)
        self.words.remove(word)
        self.combo += 1
        self.best_combo = max(self.best_combo, self.combo)
        gain = 20 + (self.combo - 1) * 8 + len(word.text) * 2
        self.score += gain
        self.bursts.append([word.x + 40, word.y + 10, 0.6, ACCENT])
        self.bursts.append([word.x + 40, word.y + 10, 0.6, GOOD])
        self.typed = ""
        for w in self.words:
            w.matched = 0

    def handle(self, event):
        if event.type != pygame.KEYDOWN:
            return
        if event.key in (pygame.K_RETURN, pygame.K_SPACE):
            if self.state in ("ready", "over"):
                best = self.best
                self.reset()
                self.best = best
                self.state = "play"
            return
        if self.state != "play":
            return
        if event.key == pygame.K_BACKSPACE:
            self.typed = ""
            for w in self.words:
                w.matched = 0
            return
        if event.unicode and event.unicode.isalpha():
            self.type_char(event.unicode)

    def update(self, dt):
        self.shake = max(0.0, self.shake - dt)
        for d in self.drip:
            d[1] += d[2] * dt
            if d[1] > HEIGHT:
                d[1] = -10
                d[0] = random.uniform(0, WIDTH)
        for b in self.bursts[:]:
            b[2] -= dt
            if b[2] <= 0:
                self.bursts.remove(b)
        if self.state != "play":
            return
        self.elapsed += dt
        self.spawn_timer -= dt
        if self.spawn_timer <= 0:
            self.spawn()
            self.spawn_timer = max(0.55, 1.35 - self.elapsed * 0.02)

        for word in self.words[:]:
            word.y += word.speed * self.speed_scale() * dt
            if word.y >= FLOOR_Y:
                self.words.remove(word)
                self.lives -= 1
                self.combo = 0
                self.shake = 0.3
                self.typed = ""
                for w in self.words:
                    w.matched = 0
                if self.lives <= 0:
                    self.state = "over"
                    self.best = max(self.best, self.score)
                    self.save_best()
                    return

    def draw_word(self, surf, word):
        y = int(word.y)
        if word.matched:
            head = word.text[: word.matched]
            tail = word.text[word.matched:]
            head_img = F_WORD.render(head, True, GOOD)
            surf.blit(head_img, (word.x, y))
            tail_img = F_WORD_SMALL.render(tail, True, MUTED)
            surf.blit(tail_img, (word.x + head_img.get_width(), y + 5))
        else:
            img = F_WORD.render(word.text, True, TEXT)
            surf.blit(img, (word.x, y))
        meaning = F_SMALL.render(word.meaning, True, (110, 132, 164))
        surf.blit(meaning, (word.x, y + 28))

    def draw(self, surf):
        offset = (random.uniform(-3, 3), random.uniform(-3, 3)) if self.shake else (0, 0)
        surf.fill(BG)
        for d in self.drip:
            pygame.draw.line(
                surf, (22, 34, 58), (d[0], d[1]), (d[0] - 3, d[1] + 14), 1
            )
        pygame.draw.line(surf, (60, 78, 110), (0, FLOOR_Y + offset[1]), (WIDTH, FLOOR_Y + offset[1]), 2)

        surf.blit(F_TITLE.render("单词雨", True, ACCENT), (40, 26))
        surf.blit(F_SMALL.render("直接敲键盘 · 打完整词就消掉 · 落地扣命", True, MUTED), (40, 62))

        wpm = 0
        if self.elapsed > 1:
            wpm = int(self.correct_chars / 5 / (self.elapsed / 60))
        stats = [("分数", str(self.score)), ("连击", f"x{max(1, self.combo)}"), ("WPM", str(wpm)), ("生命", str(max(0, self.lives)))]
        x = WIDTH - 40
        for name, value in reversed(stats):
            val = F_MID.render(value, True, TEXT if name != "生命" else DANGER)
            x -= val.get_width()
            surf.blit(val, (x, 24))
            lab = F_SMALL.render(name, True, MUTED)
            x -= lab.get_width() + 6
            surf.blit(lab, (x, 30))
            x -= 22

        for word in self.words:
            self.draw_word(surf, word)

        for b in self.bursts:
            ratio = b[2] / 0.6
            pygame.draw.circle(
                surf, b[3], (int(b[0]), int(b[1])), int(14 + 40 * (1 - ratio)), max(1, int(3 * ratio))
            )

        box = pygame.Rect(WIDTH // 2 - 200, FLOOR_Y + 18, 400, 54)
        pygame.draw.rect(surf, (20, 26, 44), box, border_radius=12)
        pygame.draw.rect(surf, (66, 86, 124) if self.state == "play" else (44, 52, 74), box, 1, border_radius=12)
        shown = self.typed if self.typed else "开始敲吧"
        color = GOOD if self.typed else (86, 100, 130)
        img = F_WORD.render(shown, True, color)
        surf.blit(img, img.get_rect(center=(box.centerx, box.centery - 6)))
        hint = F_SMALL.render("退格键清空输入", True, MUTED)
        surf.blit(hint, hint.get_rect(center=(box.centerx, box.bottom + 16)))

        if self.state == "ready":
            self.overlay(surf, "单词雨", "把下落的单词一个个敲掉", "按回车开始")
        elif self.state == "over":
            self.overlay(
                surf, "雨停了", f"{self.score} 分 · 最长连击 x{self.best_combo} · {wpm} WPM", "按回车重新开始"
            )

    def overlay(self, surf, title, subtitle, note):
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((8, 12, 24, 92))
        surf.blit(veil, (0, 0))
        card = pygame.Rect(WIDTH // 2 - 235, 208, 470, 168)
        pygame.draw.rect(surf, (20, 26, 44), card, border_radius=16)
        pygame.draw.rect(surf, (66, 86, 124), card, 1, border_radius=16)
        for text, font, color, y in (
            (title, F_BIG, TEXT, 242),
            (subtitle, F_MID, ACCENT, 300),
            (note, F_SMALL, MUTED, 340),
        ):
            img = font.render(text, True, color)
            surf.blit(img, img.get_rect(center=(card.centerx, y)))


game = WordRain()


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
