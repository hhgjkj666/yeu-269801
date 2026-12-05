"""四键节拍 —— 下落式音游。

核心机制：四条轨道上的音符按 BPM 时间轴落下，在判定线附近按下对应键判定，
按时间差分成 Perfect / Good / Miss，连击越高倍率越高，最后按准确率结算。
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
pygame.display.set_caption("四键节拍")
clock = pygame.time.Clock()

LANES = 4
LANE_W = 96
BOARD_W = LANES * LANE_W
BOARD_X = (WIDTH - BOARD_W) // 2
JUDGE_Y = HEIGHT - 118
LANE_KEYS = [pygame.K_d, pygame.K_f, pygame.K_j, pygame.K_k]
LANE_NAMES = ["D", "F", "J", "K"]
LANE_COLORS = [(110, 200, 250), (250, 208, 110), (150, 232, 160), (238, 128, 200)]

BG = (13, 12, 24)
LANE_BG = (22, 21, 40)
LANE_ALT = (26, 25, 46)
TEXT = (234, 238, 250)
MUTED = (134, 140, 170)
ACCENT = (180, 160, 250)
PERFECT = (250, 220, 130)
GOOD = (140, 226, 176)
MISS = (240, 110, 120)

BPM = 132
BEAT = 60.0 / BPM
SPEED = 430.0
PERFECT_WINDOW = 0.055
GOOD_WINDOW = 0.115
SONG_LEN = 62.0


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
F_SMALL = load_font(16)
F_HIT = load_font(30)


class Note:
    __slots__ = ("time", "lane", "judged", "result")

    def __init__(self, time, lane):
        self.time = time
        self.lane = lane
        self.judged = False
        self.result = None


class Rhythm:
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
        self.notes = self.make_chart()
        self.started = 0.0
        self.total = len(self.notes)
        self.perfect = 0
        self.good = 0
        self.miss = 0
        self.score = 0
        self.combo = 0
        self.max_combo = 0
        self.state = "ready"
        self.keys_down = [False] * LANES
        self.flash = [0.0] * LANES
        self.judge_text = None
        self.judge_timer = 0.0
        self.judge_color = TEXT
        self.particles = []
        self.pulse = 0.0

    def make_chart(self):
        notes = []
        t = BEAT * 2
        lane = random.randrange(LANES)
        while t < SONG_LEN:
            lane = (lane + random.choice([1, 2, 3])) % LANES
            notes.append(Note(t, lane))
            if random.random() < 0.16:
                other = (lane + random.choice([1, 2])) % LANES
                notes.append(Note(t, other))
            if random.random() < 0.1:
                notes.append(Note(t + BEAT / 2, (lane + 2) % LANES))
            t += BEAT * random.choice([1, 1, 1, 2])
        return notes

    def accuracy(self):
        judged = self.perfect + self.good + self.miss
        if judged == 0:
            return 100.0
        return (self.perfect + self.good * 0.62) / judged * 100

    def hit(self, lane):
        now = self.started
        best_note = None
        best_delta = 1e9
        for note in self.notes:
            if note.judged or note.lane != lane:
                continue
            delta = abs(note.time - now)
            if delta < best_delta:
                best_delta = delta
                best_note = note
        if best_note is None or best_delta > GOOD_WINDOW:
            return
        best_note.judged = True
        if best_delta <= PERFECT_WINDOW:
            best_note.result = "perfect"
            self.perfect += 1
            self.combo += 1
            gain = 100 + min(100, self.combo * 2)
            self.score += gain
            self.judge("完美", PERFECT)
        else:
            best_note.result = "good"
            self.good += 1
            self.combo += 1
            self.score += 50 + min(50, self.combo)
            self.judge("不错", GOOD)
        self.max_combo = max(self.max_combo, self.combo)
        self.spawn_burst(lane)

    def judge(self, text, color):
        self.judge_text = text
        self.judge_timer = 0.5
        self.judge_color = color

    def spawn_burst(self, lane):
        cx = BOARD_X + lane * LANE_W + LANE_W / 2
        for _ in range(9):
            angle = random.uniform(-math.pi, 0)
            speed = random.uniform(60, 220)
            self.particles.append(
                [cx, JUDGE_Y, math.cos(angle) * speed, math.sin(angle) * speed, 0.45, LANE_COLORS[lane]]
            )

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.state in ("ready", "over", "clear"):
                    best = self.best
                    self.reset()
                    self.best = best
                    self.state = "play"
                return
            if self.state != "play":
                return
            if event.key in LANE_KEYS:
                lane = LANE_KEYS.index(event.key)
                self.keys_down[lane] = True
                self.flash[lane] = 1.0
                self.hit(lane)
        elif event.type == pygame.KEYUP:
            if event.key in LANE_KEYS:
                self.keys_down[LANE_KEYS.index(event.key)] = False

    def update(self, dt):
        for i in range(LANES):
            self.flash[i] = max(0.0, self.flash[i] - dt * 5.0)
        self.judge_timer = max(0.0, self.judge_timer - dt)
        self.pulse = max(0.0, self.pulse - dt * 3.0)
        for p in self.particles[:]:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += 500 * dt
            p[4] -= dt
            if p[4] <= 0:
                self.particles.remove(p)
        if self.state != "play":
            return
        self.started += dt
        beat_pos = (self.started % BEAT) / BEAT
        if beat_pos < 0.12:
            self.pulse = 1.0
        for note in self.notes:
            if note.judged:
                continue
            if self.started > note.time + GOOD_WINDOW:
                note.judged = True
                note.result = "miss"
                self.miss += 1
                self.combo = 0
                self.judge("漏了", MISS)
        remaining = [n for n in self.notes if not n.judged]
        if self.started > SONG_LEN + 1.5 and not remaining:
            self.state = "clear"
            self.score += int(self.accuracy() * 6)
            self.best = max(self.best, self.score)
            self.save_best()
        elif self.started > SONG_LEN + 2 and remaining:
            for note in remaining:
                note.judged = True
                self.miss += 1
            self.state = "clear"
            self.best = max(self.best, self.score)
            self.save_best()

    def note_pos(self, note):
        y = JUDGE_Y - (note.time - self.started) * SPEED
        return y

    def draw(self, surf):
        surf.fill(BG)
        for lane in range(LANES):
            rect = pygame.Rect(BOARD_X + lane * LANE_W, 84, LANE_W, HEIGHT - 84)
            pygame.draw.rect(surf, LANE_ALT if lane % 2 else LANE_BG, rect)
            pygame.draw.line(surf, (34, 33, 58), (rect.left, 0), (rect.left, HEIGHT), 1)
        pygame.draw.line(surf, (34, 33, 58), (BOARD_X + BOARD_W, 0), (BOARD_X + BOARD_W, HEIGHT), 1)
        if self.pulse > 0:
            glow = pygame.Surface((BOARD_W, 84), pygame.SRCALPHA)
            glow.fill((150, 130, 240, int(26 * self.pulse)))
            surf.blit(glow, (BOARD_X, 0))

        surf.blit(F_TITLE.render("四键节拍", True, ACCENT), (40, 26))
        surf.blit(F_SMALL.render("D F J K 四个键 · 音符落到线上时按下", True, MUTED), (40, 62))

        stats = [
            ("分数", str(self.score)),
            ("连击", str(self.combo)),
            ("准确", f"{self.accuracy():.0f}%"),
            ("最高", str(self.best)),
        ]
        x = WIDTH - 40
        for name, value in reversed(stats):
            val = F_MID.render(value, True, TEXT)
            x -= val.get_width()
            surf.blit(val, (x, 24))
            lab = F_SMALL.render(name, True, MUTED)
            x -= lab.get_width() + 6
            surf.blit(lab, (x, 30))
            x -= 22

        for note in self.notes:
            if note.judged:
                continue
            y = self.note_pos(note)
            if y < 60 or y > HEIGHT + 20:
                continue
            cx = BOARD_X + note.lane * LANE_W + LANE_W / 2
            color = LANE_COLORS[note.lane]
            body = pygame.Rect(0, 0, LANE_W - 22, 16)
            body.center = (int(cx), int(y))
            pygame.draw.rect(surf, color, body, border_radius=8)
            pygame.draw.rect(surf, (250, 250, 255), body, 1, border_radius=8)
            pygame.draw.circle(surf, color, (int(cx), int(y + 10)), 5)

        # 判定线
        pygame.draw.line(surf, (120, 110, 180), (BOARD_X, JUDGE_Y), (BOARD_X + BOARD_W, JUDGE_Y), 2)
        pygame.draw.line(
            surf, (200, 186, 255), (BOARD_X, JUDGE_Y), (BOARD_X + BOARD_W, JUDGE_Y), 1
        )
        for lane in range(LANES):
            cx = int(BOARD_X + lane * LANE_W + LANE_W / 2)
            if self.flash[lane] > 0:
                radius = int(30 + 26 * self.flash[lane])
                layer = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
                pygame.draw.circle(
                    layer, (*LANE_COLORS[lane], int(120 * self.flash[lane])), (radius, radius), radius
                )
                surf.blit(layer, (cx - radius, JUDGE_Y - radius))

        for p in self.particles:
            alpha = max(0.0, min(1.0, p[4] / 0.45))
            color = tuple(int(c * alpha) for c in p[5])
            pygame.draw.circle(surf, color, (int(p[0]), int(p[1])), 3)

        if self.judge_timer > 0 and self.judge_text:
            img = F_HIT.render(self.judge_text, True, self.judge_color)
            img.set_alpha(int(255 * min(1.0, self.judge_timer / 0.3)))
            surf.blit(img, img.get_rect(center=(WIDTH // 2, JUDGE_Y - 96)))

        for lane in range(LANES):
            key_rect = pygame.Rect(BOARD_X + lane * LANE_W + 16, HEIGHT - 84, LANE_W - 32, 52)
            active = self.keys_down[lane]
            base = LANE_COLORS[lane] if active else (34, 34, 56)
            pygame.draw.rect(surf, base, key_rect, border_radius=10)
            pygame.draw.rect(
                surf, LANE_COLORS[lane], key_rect, 2 if active else 1, border_radius=10
            )
            color = (20, 18, 34) if active else MUTED
            img = F_MID.render(LANE_NAMES[lane], True, color)
            surf.blit(img, img.get_rect(center=key_rect.center))

        if self.state == "ready":
            self.overlay(surf, "四键节拍", "跟着节奏，把音符按在线上", "按回车开始")
        elif self.state == "clear":
            self.overlay(
                surf,
                "演奏结束",
                f"{self.score} 分 · 准确率 {self.accuracy():.0f}% · 最长连击 {self.max_combo}",
                "按回车再来一次",
            )

    def overlay(self, surf, title, subtitle, note):
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((8, 8, 20, 92))
        surf.blit(veil, (0, 0))
        card = pygame.Rect(WIDTH // 2 - 250, 200, 500, 176)
        pygame.draw.rect(surf, (22, 20, 40), card, border_radius=16)
        pygame.draw.rect(surf, (78, 68, 128), card, 1, border_radius=16)
        for text, font, color, y in (
            (title, F_BIG, TEXT, 238),
            (subtitle, F_MID, ACCENT, 298),
            (note, F_SMALL, MUTED, 344),
        ):
            img = font.render(text, True, color)
            surf.blit(img, img.get_rect(center=(card.centerx, y)))


game = Rhythm()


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
