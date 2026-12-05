"""
花之结界 (关卡选择版)
和风庭院塔防
操作:
  1/2/3 切换花种, 点击花圃种植, 点击花朵升级
  Q 樱花风暴, E 时光结界, M 静音/取消静音
"""
import pygame, math, random, sys
from pygame.math import Vector2
import asyncio

# 网页版：整份源码里不能出现 numpy——pygbag 构建时看到 import 就会去装 wheel，
# 装完 SDL 视频驱动会被重置，后面 set_mode 必然报错。音效统一走无 numpy 的静音分支。
np = None
HAS_NUMPY = False

# ---------------- 初始化与音频生成 ----------------
# 网页版：只初始化显示和字体。全量 pygame.init() 会顺带把音频也初始化，
# 浏览器里这会把 SDL 视频驱动抢掉，紧跟着的 set_mode 就报 "video driver ... no displays"。
pygame.display.init()
pygame.font.init()
WIDTH, HEIGHT = 1280, 720
screen = pygame.display.set_mode((WIDTH, HEIGHT))
try:
    pygame.mixer.init(44100, -16, 1, 512)
except Exception:
    pass
pygame.display.set_caption("花之结界 (关卡选择版)")
clock = pygame.time.Clock()
TAU = math.tau

SAMPLE_RATE = 44100
SOUNDS = {}
BGM_CHANNEL = None
IS_MUTED = False


def generate_sound(wave_type, freq_start, freq_end, duration, volume=0.5, noise=False):
    if not HAS_NUMPY: return None
    n_samples = int(SAMPLE_RATE * duration)
    t = np.linspace(0, duration, n_samples, False)
    freqs = np.linspace(freq_start, freq_end, n_samples)
    phase = np.cumsum(freqs / SAMPLE_RATE) * TAU
    wave = np.sin(phase) if wave_type == 'sine' else np.sign(np.sin(phase))
    if noise: wave += np.random.uniform(-1, 1, n_samples) * 0.5
    envelope = np.ones(n_samples)
    fade_in = int(n_samples * 0.05);
    fade_out = int(n_samples * 0.3)
    if fade_in > 0: envelope[:fade_in] = np.linspace(0, 1, fade_in)
    if fade_out > 0: envelope[-fade_out:] = np.linspace(1, 0, fade_out)
    wave = wave * envelope * volume
    sound_data = (wave * 32767).astype(np.int16)
    return pygame.mixer.Sound(buffer=sound_data)


def init_audio():
    global SOUNDS
    if not HAS_NUMPY or not pygame.mixer.get_init(): return
    SOUNDS['shoot'] = generate_sound('sine', 880, 440, 0.08, 0.15)
    SOUNDS['plant'] = generate_sound('sine', 1046, 1046, 0.2, 0.4)
    SOUNDS['upgrade'] = generate_sound('sine', 1200, 1600, 0.15, 0.3)
    SOUNDS['kill'] = generate_sound('square', 300, 100, 0.15, 0.15, noise=True)
    SOUNDS['skill_q'] = generate_sound('square', 400, 150, 0.6, 0.2, noise=True)
    SOUNDS['skill_e'] = generate_sound('sine', 800, 300, 0.8, 0.3)
    SOUNDS['click'] = generate_sound('square', 600, 600, 0.05, 0.1)
    SOUNDS['win'] = generate_sound('sine', 523, 1046, 0.6, 0.4)
    SOUNDS['lose'] = generate_sound('square', 200, 50, 0.8, 0.3)

    bgm_len = 4.0
    n_samples = int(SAMPLE_RATE * bgm_len)
    t = np.linspace(0, bgm_len, n_samples, False)
    notes = [261.63, 293.66, 329.63, 392.00, 440.00]
    bgm_wave = np.zeros(n_samples)
    for i, freq in enumerate(notes):
        start = int(i * n_samples / len(notes));
        end = start + int(n_samples / len(notes))
        tt = t[start:end] - t[start]
        env = np.exp(-5 * tt) * 0.2
        bgm_wave[start:end] += np.sin(TAU * freq * tt) * env
        bgm_wave[start:end] += np.sin(TAU * (freq / 2) * tt) * env * 0.5
    bgm_data = (bgm_wave * 32767).astype(np.int16)
    SOUNDS['bgm'] = pygame.mixer.Sound(buffer=bgm_data)
    SOUNDS['bgm'].set_volume(0.3)


def play_sound(name):
    if IS_MUTED or name not in SOUNDS: return
    if name == 'bgm':
        global BGM_CHANNEL
        if BGM_CHANNEL and BGM_CHANNEL.get_busy(): return
        BGM_CHANNEL = SOUNDS['bgm'].play(-1)
    else:
        SOUNDS[name].play()


def stop_bgm():
    global BGM_CHANNEL
    if BGM_CHANNEL: BGM_CHANNEL.stop()


# ---------------- 调色板 ----------------
PINK = (255, 168, 200);
PINK_D = (222, 108, 148);
PINK_L = (255, 222, 236)
GREEN = (118, 172, 98);
GREEN_D = (78, 128, 68);
SAND = (244, 230, 200)
SAND_D = (212, 194, 156);
BROWN = (128, 88, 60);
BROWN_D = (92, 62, 42)
RED = (218, 72, 62);
RED_D = (168, 48, 44);
INK = (62, 52, 52)
GOLD = (250, 198, 74);
GOLD_D = (192, 138, 42);
PURPLE = (172, 132, 222)
BLUE = (110, 180, 205);
WHITE = (255, 252, 246)

# ---------------- 字体与光晕 ----------------
_FONT = {}


def font(size, bold=False):
    key = (size, bold)
    if key in _FONT: return _FONT[key]
    names = ["microsoftyahei", "msyh", "simhei", "notosanscjksc", "pingfangsc"]
    path = None
    for n in names:
        try:
            p = pygame.font.match_font(n, bold=bold)
            if p: path = p; break
        except:
            pass
    try:
        f = pygame.font.Font(path, size) if path else pygame.font.Font(None, size)
    except:
        f = pygame.font.Font(None, size)
    _FONT[key] = f
    return f


_GLOW = {}


def glow(surf, pos, radius, color, alpha=1.0):
    key = (int(radius) // 2, color)
    if key not in _GLOW:
        r = max(3, key[0] * 2)
        s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        for i in range(10, 0, -1):
            a = int(38 * i / 10);
            rr = int(r * i / 10)
            if rr > 0: pygame.draw.circle(s, (*color, a), (r, r), rr)
        _GLOW[key] = s
    s = _GLOW[key]
    surf.blit(s, (pos[0] - s.get_width() // 2, pos[1] - s.get_height() // 2))


# ---------------- 路径 ----------------
PATH = [Vector2(-40, 230), Vector2(280, 230), Vector2(280, 450), Vector2(560, 450),
        Vector2(560, 190), Vector2(840, 190), Vector2(840, 550), Vector2(1140, 550),
        Vector2(1320, 550)]
SEGS = [];
_acc = 0.0
for i in range(len(PATH) - 1):
    a, b = PATH[i], PATH[i + 1];
    L = (b - a).length()
    SEGS.append((a, b, L, _acc));
    _acc += L
TOTAL_PATH = _acc


def path_pos(s):
    if s <= 0: return Vector2(PATH[0])
    for a, b, L, acc in SEGS:
        if s <= acc + L:
            t = (s - acc) / L;
            return a + (b - a) * t
    return Vector2(PATH[-1])


SAMPLE = [path_pos(t) for t in range(0, int(TOTAL_PATH) + 1, 22)]


def dist_to_path(x, y): return min((Vector2(x, y) - q).length_squared() for q in SAMPLE) ** 0.5


SLOTS = [Vector2(140, 130), Vector2(150, 350), Vector2(420, 330), Vector2(420, 570),
         Vector2(700, 320), Vector2(700, 570), Vector2(960, 300), Vector2(960, 450),
         Vector2(680, 90), Vector2(1030, 660)]
SLOT_R = 30

TOWER_TYPES = {
    "sakura": dict(name="樱", color=PINK, cost=50, dmg=12, rate=0.55, rng=150, kind="petal"),
    "fuji": dict(name="藤", color=PURPLE, cost=75, dmg=8, rate=0.85, rng=135, kind="slow"),
    "kiku": dict(name="菊", color=GOLD, cost=95, dmg=24, rate=1.25, rng=165, kind="splash"),
}
TOWER_ORDER = ["sakura", "fuji", "kiku"]

# ---------------- 关卡配置 ----------------
LEVELS = [
    dict(name="一、 落樱初绽", waves=5, gold=350, lives=20, diff=0.8, desc="微风拂面，小试身手", color=PINK_L),
    dict(name="二、 竹林幽径", waves=8, gold=300, lives=15, diff=1.2, desc="天狗出没，小心应对", color=(190, 220, 180)),
    dict(name="三、 迷雾湖畔", waves=10, gold=250, lives=12, diff=1.6, desc="河童重甲，策略至上", color=(180, 210, 230)),
    dict(name="四、 百鬼夜行", waves=12, gold=200, lives=10, diff=2.0, desc="妖气纵横，生死一瞬", color=(220, 180, 220)),
    dict(name="五、 花之结界", waves=15, gold=180, lives=8, diff=2.5, desc="终极试炼，守护樱庭", color=(240, 200, 150)),
    dict(name="无 尽 模 式", waves=-1, gold=300, lives=15, diff=1.0, desc="波次无限，挑战极限", color=GOLD)
]


# ---------------- 预渲染背景 ----------------
def build_background():
    bg = pygame.Surface((WIDTH, HEIGHT))
    bg.fill((168, 205, 145))
    for _ in range(120):
        x, y = random.randint(0, WIDTH), random.randint(0, HEIGHT)
        if dist_to_path(x, y) < 70: continue
        r = random.randint(30, 80)
        c = random.choice([(158, 195, 135), (178, 215, 155), (150, 188, 128)])
        pygame.draw.circle(bg, c, (x, y), r)
    for a, b, L, acc in SEGS: pygame.draw.line(bg, (188, 170, 140), a, b, 92)
    for p in PATH: pygame.draw.circle(bg, (188, 170, 140), (int(p.x), int(p.y)), 46)
    for a, b, L, acc in SEGS: pygame.draw.line(bg, SAND, a, b, 76)
    for p in PATH: pygame.draw.circle(bg, SAND, (int(p.x), int(p.y)), 38)
    for _ in range(800):
        d = random.uniform(0, TOTAL_PATH);
        p = path_pos(d)
        off = Vector2(random.uniform(-32, 32), random.uniform(-32, 32))
        if off.length() < 34:
            c = random.choice([(226, 210, 176), (252, 240, 214), (218, 200, 166)])
            pygame.draw.circle(bg, c, (int(p.x + off.x), int(p.y + off.y)), random.randint(1, 2))
    # 池塘
    pond = pygame.Rect(1040, 600, 230, 120)
    pygame.draw.ellipse(bg, (170, 196, 160), pond.inflate(20, 14))
    pygame.draw.ellipse(bg, (108, 168, 196), pond)
    pygame.draw.ellipse(bg, (138, 194, 218), pond.inflate(-40, -24))
    for i in range(4):
        lx, ly = pond.x + 50 + i * 45, pond.y + 46 + (i % 2) * 26
        pygame.draw.circle(bg, (96, 162, 96), (lx, ly), 16)
        pygame.draw.circle(bg, (120, 186, 116), (lx, ly), 16, 2)
        for ang in range(0, 360, 45):
            ex = lx + math.cos(math.radians(ang)) * 16;
            ey = ly + math.sin(math.radians(ang)) * 16
            pygame.draw.line(bg, (72, 124, 70), (lx, ly), (ex, ey), 1)
    for tx, ty, sc in [(90, 500, 1.15), (1180, 170, 1.25), (350, 660, 0.85),
                       (600, 80, 1.0), (1120, 380, 0.8), (900, 660, 0.95)]:
        draw_tree(bg, tx, ty, sc)
    draw_torii(bg, 40, 330, 1.0)
    draw_teahouse(bg, 1120, 470)
    return bg


def draw_tree(surf, x, y, sc):
    pygame.draw.polygon(surf, BROWN_D,
                        [(x - 12 * sc, y + 54 * sc), (x + 12 * sc, y + 54 * sc), (x + 8 * sc, y - 34 * sc),
                         (x - 8 * sc, y - 34 * sc)])
    pygame.draw.polygon(surf, BROWN, [(x - 9 * sc, y + 52 * sc), (x + 9 * sc, y + 52 * sc), (x + 6 * sc, y - 32 * sc),
                                      (x - 6 * sc, y - 32 * sc)])
    pygame.draw.line(surf, BROWN, (x, y - 12 * sc), (x - 32 * sc, y - 42 * sc), max(2, int(4 * sc)))
    pygame.draw.line(surf, BROWN, (x, y - 16 * sc), (x + 34 * sc, y - 50 * sc), max(2, int(4 * sc)))
    cx, cy = x, y - 50 * sc
    blobs = []
    for _ in range(16):
        a = random.uniform(0, TAU);
        d = random.uniform(0, 42) * sc
        blobs.append((cx + math.cos(a) * d, cy + math.sin(a) * d * 0.8, random.uniform(20, 32) * sc))
    for bx, by, r in blobs: pygame.draw.circle(surf, PINK_D, (int(bx), int(by)), int(r))
    for bx, by, r in blobs: pygame.draw.circle(surf, PINK, (int(bx), int(by - r * 0.2)), int(r * 0.85))
    for bx, by, r in blobs: pygame.draw.circle(surf, PINK_L, (int(bx - r * 0.2), int(by - r * 0.4)), int(r * 0.5))
    for _ in range(12):
        a = random.uniform(0, TAU);
        d = random.uniform(0, 38) * sc
        pygame.draw.circle(surf, WHITE, (int(cx + math.cos(a) * d), int(cy + math.sin(a) * d * 0.8)), int(3 * sc))


def draw_torii(surf, x, y, sc):
    pygame.draw.ellipse(surf, (110, 150, 96), (x - 60 * sc, y + 80 * sc, 120 * sc, 20 * sc))
    for px in (x - 40 * sc, x + 28 * sc):
        pygame.draw.rect(surf, RED_D, (px - 4 * sc, y - 6 * sc, 15 * sc, 88 * sc))
        pygame.draw.rect(surf, RED, (px, y - 4 * sc, 11 * sc, 84 * sc))
    pygame.draw.rect(surf, RED_D, (x - 54 * sc, y + 8 * sc, 108 * sc, 11 * sc))
    pygame.draw.rect(surf, RED, (x - 52 * sc, y + 10 * sc, 104 * sc, 6 * sc))
    top = [(x - 66 * sc, y - 8 * sc), (x - 58 * sc, y - 18 * sc), (x + 58 * sc, y - 18 * sc), (x + 66 * sc, y - 8 * sc),
           (x + 54 * sc, y - 8 * sc), (x - 54 * sc, y - 8 * sc)]
    pygame.draw.polygon(surf, RED_D, [(p[0], p[1] + 4 * sc) for p in top])
    pygame.draw.polygon(surf, RED, top)


def draw_teahouse(surf, x, y):
    pygame.draw.rect(surf, (176, 156, 124), (x - 12, y + 72, 116, 14))
    pygame.draw.rect(surf, (242, 228, 194), (x, y + 12, 92, 66))
    pygame.draw.rect(surf, (214, 196, 162), (x, y + 12, 92, 66), 3)
    pygame.draw.rect(surf, BROWN, (x + 36, y + 38, 20, 40))
    pygame.draw.rect(surf, BROWN_D, (x + 36, y + 38, 20, 40), 2)
    for wx in (x + 12, x + 64):
        pygame.draw.rect(surf, (176, 212, 220), (wx, y + 30, 16, 16))
        pygame.draw.rect(surf, BROWN, (wx, y + 30, 16, 16), 2)
    roof = [(x - 18, y + 14), (x + 110, y + 14), (x + 80, y - 32), (x + 12, y - 32)]
    pygame.draw.polygon(surf, (76, 60, 52), roof)
    pygame.draw.polygon(surf, (52, 42, 36), roof, 3)
    lx, ly = x - 6, y + 24
    pygame.draw.line(surf, BROWN_D, (lx, ly - 18), (lx, ly), 2)
    pygame.draw.ellipse(surf, (236, 124, 84), (lx - 10, ly, 20, 24))
    pygame.draw.ellipse(surf, (252, 206, 126), (lx - 5, ly + 6, 10, 12))


# ---------------- 基础实体 ----------------
class Petal:
    __slots__ = ("x", "y", "vx", "vy", "rot", "vr", "size", "color", "sway", "ss")

    def __init__(self, anywhere=True): self.reset(anywhere)

    def reset(self, anywhere=True):
        self.x = random.uniform(-120, WIDTH + 40);
        self.y = random.uniform(-140, 0) if not anywhere else random.uniform(-140, HEIGHT)
        self.vx = random.uniform(16, 52);
        self.vy = random.uniform(24, 62)
        self.rot = random.uniform(0, TAU);
        self.vr = random.uniform(-2.2, 2.2)
        self.size = random.uniform(6, 11);
        self.color = random.choice([PINK, PINK_L, (252, 178, 206), WHITE])
        self.sway = random.uniform(0, TAU);
        self.ss = random.uniform(1.4, 2.8)

    def update(self, dt):
        self.sway += self.ss * dt
        self.x += (self.vx + math.sin(self.sway) * 26) * dt;
        self.y += self.vy * dt;
        self.rot += self.vr * dt
        if self.y > HEIGHT + 30 or self.x > WIDTH + 60: self.reset(False)

    def draw(self, surf):
        w = self.size;
        h = w * 0.62
        cx = self.x + math.sin(self.sway) * 3;
        cy = self.y
        pygame.draw.ellipse(surf, self.color, (int(cx - w / 2), int(cy - h / 2), int(w), int(h)))
        pygame.draw.ellipse(surf, (255, 255, 255, 120), (int(cx - w / 4), int(cy - h / 4), int(w / 2), int(h / 2)))


ENEMY_TYPES = {
    "oni": dict(hp=32, speed=58, r=16, color=RED, name="鬼火", gold=8, leak=1),
    "kappa": dict(hp=85, speed=38, r=22, color=BLUE, name="河童", gold=15, leak=2),
    "tengu": dict(hp=50, speed=82, r=18, color=PURPLE, name="天狗", gold=12, leak=1),
}


class Enemy:
    def __init__(self, kind, hp_mult, spd_mult=1.0):
        cfg = ENEMY_TYPES[kind]
        self.kind = kind;
        self.max_hp = cfg["hp"] * hp_mult;
        self.hp = self.max_hp
        self.speed = cfg["speed"] * spd_mult;
        self.r = cfg["r"];
        self.color = cfg["color"]
        self.gold = cfg["gold"];
        self.leak = cfg["leak"];
        self.s = 0.0;
        self.pos = path_pos(0)
        self.slow = 0.0;
        self.hit_flash = 0.0;
        self.dead = False;
        self.leaked = False;
        self.bob = random.uniform(0, TAU)

    def update(self, dt):
        self.slow = max(0.0, self.slow - dt);
        self.hit_flash = max(0.0, self.hit_flash - dt * 5);
        self.bob += dt * 6
        sp = self.speed * (0.35 if self.slow > 0 else 1.0);
        self.s += sp * dt;
        self.pos = path_pos(self.s)
        if self.s >= TOTAL_PATH: self.leaked = True; self.dead = True

    def draw(self, surf):
        col = self.color
        if self.hit_flash > 0:
            f = min(1.0, self.hit_flash);
            col = (int(col[0] + (255 - col[0]) * f), int(col[1] + (255 - col[1]) * f), int(col[2] + (255 - col[2]) * f))
        x, y = self.pos.x, self.pos.y + math.sin(self.bob) * 2
        pygame.draw.ellipse(surf, (40, 30, 30, 80), (x - self.r, y + self.r * 0.6, self.r * 2, self.r * 0.8))
        glow(surf, (x, y), 30, self.color, 0.8)
        if self.kind == "oni":
            pts = [(x + math.cos(self.bob + i * TAU / 8) * self.r * (1.0 + 0.2 * math.sin(i * 3 + self.bob * 3)),
                    y + math.sin(self.bob + i * TAU / 8) * self.r * (1.0 + 0.2 * math.sin(i * 3 + self.bob * 3))) for i
                   in range(8)]
            pygame.draw.polygon(surf, col, pts);
            pygame.draw.polygon(surf, WHITE, pts, 2)
            pygame.draw.circle(surf, (255, 240, 200), (int(x), int(y)), 6)
        elif self.kind == "kappa":
            pygame.draw.circle(surf, col, (int(x), int(y)), self.r);
            pygame.draw.circle(surf, WHITE, (int(x), int(y)), self.r, 2)
            pygame.draw.ellipse(surf, (200, 230, 255), (x - 10, y - self.r - 6, 20, 8));
            pygame.draw.ellipse(surf, WHITE, (x - 10, y - self.r - 6, 20, 8), 2)
            pygame.draw.circle(surf, INK, (int(x - 5), int(y - 2)), 3);
            pygame.draw.circle(surf, INK, (int(x + 5), int(y - 2)), 3)
        elif self.kind == "tengu":
            pygame.draw.polygon(surf, col, [(x - self.r, y - 2), (x - self.r - 16, y - 10), (x - self.r - 4, y + 10)])
            pygame.draw.polygon(surf, col, [(x + self.r, y - 2), (x + self.r + 16, y - 10), (x + self.r + 4, y + 10)])
            pygame.draw.circle(surf, col, (int(x), int(y)), self.r);
            pygame.draw.circle(surf, WHITE, (int(x), int(y)), self.r, 2)
            pygame.draw.polygon(surf, RED, [(x, y), (x, y + 8), (x + 12, y + 4)]);
            pygame.draw.polygon(surf, WHITE, [(x, y), (x, y + 8), (x + 12, y + 4)], 1)
        if self.hp < self.max_hp:
            w = self.r * 2;
            ratio = max(0.0, self.hp / self.max_hp)
            pygame.draw.rect(surf, (60, 40, 40), (int(x - w / 2), int(y - self.r - 16), int(w), 5))
            pygame.draw.rect(surf, (240, 90, 90), (int(x - w / 2), int(y - self.r - 16), int(w * ratio), 5))
        if self.slow > 0: pygame.draw.circle(surf, (150, 220, 250), (int(x), int(y)), self.r + 6, 2)


class Tower:
    def __init__(self, slot_pos, kind):
        self.pos = Vector2(slot_pos);
        self.kind = kind;
        cfg = TOWER_TYPES[kind]
        self.name = cfg["name"];
        self.color = cfg["color"];
        self.level = 1
        self.cd = 0.0;
        self.t = random.uniform(0, TAU);
        self.recoil = 0.0;
        self.apply_stats()

    def apply_stats(self):
        cfg = TOWER_TYPES[self.kind];
        lv = self.level - 1
        self.dmg = cfg["dmg"] * (1.42 ** lv);
        self.rate = cfg["rate"] * (0.88 ** lv)
        self.rng = cfg["rng"] + 14 * lv;
        self.proj_kind = cfg["kind"]

    def upgrade_cost(self):
        return int(TOWER_TYPES[self.kind]["cost"] * (0.85 + 0.75 * self.level))

    def upgrade(self):
        if self.level < 3: self.level += 1; self.apply_stats(); return True
        return False

    def update(self, dt, enemies, game):
        self.t += dt * 1.6;
        self.recoil = max(0.0, self.recoil - dt * 5);
        self.cd -= dt
        if self.cd > 0: return
        target = None;
        best_s = -1
        for e in enemies:
            if e.dead: continue
            if (e.pos - self.pos).length_squared() <= self.rng * self.rng:
                if e.s > best_s: best_s = e.s; target = e
        if target:
            self.cd = self.rate;
            self.recoil = 1.0
            ang = math.atan2(target.pos.y - self.pos.y, target.pos.x - self.pos.x)
            game.bullets.append(
                Bullet(self.pos + Vector2(math.cos(ang), math.sin(ang)) * 18, target, self.dmg, self.proj_kind,
                       self.color, splash=52 if self.proj_kind == "splash" else 0))
            play_sound('shoot')

    def draw(self, surf, hovering=False):
        x, y = self.pos.x, self.pos.y
        pygame.draw.ellipse(surf, (156, 128, 96), (x - 28, y + 8, 56, 22));
        pygame.draw.ellipse(surf, (130, 102, 74), (x - 28, y + 8, 56, 22), 2)
        sway = math.sin(self.t * 0.9) * 3
        pygame.draw.line(surf, (98, 148, 78), (x, y + 12), (x + sway, y - 16 - self.recoil * 4), 5)
        pygame.draw.ellipse(surf, (108, 158, 88), (x - 15, y - 2, 14, 8));
        pygame.draw.ellipse(surf, (108, 158, 88), (x + 1, y + 4, 16, 9))
        cx, cy = x + sway, y - 22 - self.recoil * 4;
        glow(surf, (cx, cy), 46, self.color, 0.8)
        for i in range(6):
            a = self.t * 0.5 + i * TAU / 6
            px, py = cx + math.cos(a) * 13, cy + math.sin(a) * 13
            pygame.draw.circle(surf, self.color, (int(px), int(py)), 10);
            pygame.draw.circle(surf, WHITE, (int(px), int(py)), 10, 1)
        pygame.draw.circle(surf, (255, 246, 210), (int(cx), int(cy)), 9);
        pygame.draw.circle(surf, GOLD_D, (int(cx), int(cy)), 9, 2)
        for i in range(self.level - 1): pygame.draw.circle(surf, GOLD, (int(x - 10 + i * 12), int(y + 22)), 3)
        if hovering: pygame.draw.circle(surf, (*self.color, 120), (int(x), int(y)), int(self.rng), 2)


class Bullet:
    def __init__(self, pos, target, dmg, kind, color, splash=0):
        self.pos = Vector2(pos);
        self.target = target;
        self.dmg = dmg;
        self.kind = kind;
        self.color = color
        self.splash = splash;
        self.speed = 460 if kind != "splash" else 340;
        self.dead = False;
        self.life = 2.2;
        self.trail = []

    def update(self, dt, enemies, game):
        self.life -= dt
        if self.life <= 0: self.dead = True; return
        self.trail.append(Vector2(self.pos))
        if len(self.trail) > 5: self.trail.pop(0)
        if self.target is not None and not self.target.dead:
            d = self.target.pos - self.pos;
            dist = d.length()
            if dist < 14: self.hit(game); return
            self.pos += d.normalize() * self.speed * dt
        else:
            self.target = None; self.dead = True

    def hit(self, game):
        self.dead = True;
        t = self.target
        if t is not None and not t.dead:
            t.hp -= self.dmg;
            t.hit_flash = 1.0
            if self.kind == "slow": t.slow = max(t.slow, 2.2)
            if t.hp <= 0: t.dead = True; game.kill_enemy(t)
        if self.kind == "splash" and self.splash > 0:
            for e in game.enemies:
                if e.dead or e is t: continue
                if (e.pos - self.pos).length() <= self.splash:
                    e.hp -= self.dmg * 0.55;
                    e.hit_flash = 1.0
                    if e.hp <= 0 and not e.dead: e.dead = True; game.kill_enemy(e)
            game.rings.append(Ring(self.pos, self.splash, self.color))
        game.sparks.extend(Particle(self.pos, self.color) for _ in range(6))

    def draw(self, surf):
        for i, p in enumerate(self.trail):
            a = (i + 1) / (len(self.trail) + 1);
            pygame.draw.circle(surf, self.color, (int(p.x), int(p.y)), max(1, int(4 * a)))
        glow(surf, self.pos, 16, self.color, 0.9)
        pygame.draw.circle(surf, WHITE, (int(self.pos.x), int(self.pos.y)), 5);
        pygame.draw.circle(surf, self.color, (int(self.pos.x), int(self.pos.y)), 3)


class Particle:
    __slots__ = ("pos", "vel", "life", "max_life", "color", "size")

    def __init__(self, pos, color):
        self.pos = Vector2(pos);
        a = random.uniform(0, TAU);
        s = random.uniform(40, 180)
        self.vel = Vector2(math.cos(a) * s, math.sin(a) * s);
        self.life = random.uniform(0.3, 0.7)
        self.max_life = self.life;
        self.color = color;
        self.size = random.uniform(2, 6)

    def update(self, dt):
        self.life -= dt;
        self.vel *= 0.93;
        self.pos += self.vel * dt

    def draw(self, surf):
        t = max(0.0, self.life / self.max_life)
        if t <= 0: return
        pygame.draw.circle(surf, self.color, (int(self.pos.x), int(self.pos.y)), max(1, int(self.size * t)))


class Ring:
    __slots__ = ("pos", "r", "max_r", "color", "life", "max_life")

    def __init__(self, pos, max_r, color):
        self.pos = Vector2(pos);
        self.r = 6;
        self.max_r = max_r;
        self.color = color;
        self.life = 0.4;
        self.max_life = 0.4

    def update(self, dt): self.life -= dt; self.r += (self.max_r - self.r) * min(1.0, dt * 12)

    def draw(self, surf):
        t = max(0.0, self.life / self.max_life)
        if t <= 0: return
        pygame.draw.circle(surf, tuple(int(v * t) for v in self.color), (int(self.pos.x), int(self.pos.y)), int(self.r),
                           3)


class FloatText:
    __slots__ = ("pos", "text", "color", "life", "max_life")

    def __init__(self, pos, text, color):
        self.pos = Vector2(pos);
        self.text = text;
        self.color = color;
        self.life = 1.0;
        self.max_life = 1.0

    def update(self, dt): self.life -= dt; self.pos.y -= 42 * dt

    def draw(self, surf):
        t = max(0.0, self.life / self.max_life)
        if t <= 0: return
        s = font(18, True).render(self.text, True, self.color);
        s.set_alpha(int(255 * min(1.0, t * 1.6)))
        surf.blit(s, (self.pos.x - s.get_width() / 2, self.pos.y))


# ---------------- 游戏主类 ----------------
class Game:
    def __init__(self):
        self.bg = build_background()
        self.petals = [Petal() for _ in range(70)]
        self.scene = pygame.Surface((WIDTH, HEIGHT))
        self.state = "menu"  # menu, select_level, playing, over, victory
        self.t = 0.0
        self.level_idx = 0
        self.level_data = LEVELS[0]
        self.reset()

    def reset(self):
        self.towers = [];
        self.enemies = [];
        self.bullets = []
        self.sparks = [];
        self.rings = [];
        self.texts = []
        self.gold = 300;
        self.lives = 20;
        self.wave = 0;
        self.score = 0
        self.spawn_queue = [];
        self.spawn_cd = 0.0;
        self.wave_break = 2.5
        self.selected = "sakura";
        self.hover_slot = None;
        self.hover_tower = None
        self.skill_q_cd = 0.0;
        self.skill_e_cd = 0.0;
        self.skill_q_max = 18.0;
        self.skill_e_max = 22.0
        self.shake = 0.0;
        self.msg = "";
        self.msg_t = 0.0;
        self.time = 0.0;
        self.flash = 0.0

    def start_level(self, idx):
        self.level_idx = idx
        self.level_data = LEVELS[idx]
        self.reset()
        self.gold = self.level_data["gold"]
        self.lives = self.level_data["lives"]
        self.state = "playing"
        play_sound('bgm')
        self.begin_wave()

    def begin_wave(self):
        self.wave += 1
        max_waves = self.level_data["waves"]
        if max_waves != -1 and self.wave > max_waves:
            self.state = "victory"
            play_sound('win')
            stop_bgm()
            return

        diff = self.level_data["diff"]
        hp_mult = (1.0 + (self.wave - 1) * 0.34) * diff
        spd_mult = 1.0 + (self.wave - 1) * 0.045
        n = 5 + self.wave * 2

        q = []
        for i in range(n):
            r = random.random()
            if self.level_idx == 0:
                k = "oni"
            elif self.level_idx == 1:
                k = "tengu" if r < 0.3 else "oni"
            elif self.level_idx == 2:
                k = "kappa" if r < 0.3 else ("tengu" if r < 0.6 else "oni")
            else:
                k = "kappa" if r < 0.25 else ("tengu" if r < 0.55 else "oni")
            q.append((k, hp_mult, spd_mult))

        self.spawn_queue = q
        self.spawn_cd = 0.3
        self.set_msg(f"第 {self.wave} / {max_waves if max_waves != -1 else '∞'} 波", 1.8)
        self.gold += 50

    def set_msg(self, text, dur=1.5):
        self.msg = text;
        self.msg_t = dur

    def kill_enemy(self, e):
        self.gold += e.gold;
        self.score += e.gold * 10
        self.texts.append(FloatText(e.pos, f"+{e.gold}", GOLD))
        for _ in range(10): self.sparks.append(Particle(e.pos, e.color))
        play_sound('kill')

    def handle_event(self, ev):
        global IS_MUTED
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_m:
                IS_MUTED = not IS_MUTED
                if IS_MUTED:
                    pygame.mixer.pause()
                else:
                    pygame.mixer.unpause()

            if self.state == "menu":
                if ev.key in (pygame.K_RETURN, pygame.K_SPACE):
                    self.start_level(0)
                elif ev.key == pygame.K_l:
                    self.state = "select_level"; play_sound('click')
                return
            if self.state == "select_level":
                if ev.key == pygame.K_ESCAPE: self.state = "menu"; play_sound('click')
                # 数字键快速选择
                if pygame.K_1 <= ev.key <= pygame.K_6:
                    self.start_level(ev.key - pygame.K_1)
                return
            if self.state in ("over", "victory"):
                if ev.key in (pygame.K_r, pygame.K_RETURN, pygame.K_SPACE):
                    self.state = "menu";
                    stop_bgm();
                    play_sound('click')
                return
            if self.state != "playing": return

            if ev.key in (pygame.K_1, pygame.K_KP1):
                self.selected = TOWER_ORDER[0]; play_sound('click')
            elif ev.key in (pygame.K_2, pygame.K_KP2):
                self.selected = TOWER_ORDER[1]; play_sound('click')
            elif ev.key in (pygame.K_3, pygame.K_KP3):
                self.selected = TOWER_ORDER[2]; play_sound('click')
            elif ev.key in (pygame.K_q, pygame.K_e):
                if ev.key == pygame.K_q:
                    self.cast_q()
                else:
                    self.cast_e()

        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            mp = Vector2(ev.pos)
            if self.state == "menu":
                # 检测点击按钮
                btn_play = pygame.Rect(WIDTH // 2 - 100, 420, 200, 50)
                btn_select = pygame.Rect(WIDTH // 2 - 100, 490, 200, 50)
                if btn_play.collidepoint(mp):
                    self.start_level(0)
                elif btn_select.collidepoint(mp):
                    self.state = "select_level"; play_sound('click')
                return
            if self.state == "select_level":
                # 返回按钮
                if pygame.Rect(20, 20, 100, 40).collidepoint(mp): self.state = "menu"; play_sound('click'); return
                # 关卡卡片
                for i in range(6):
                    row = i // 3;
                    col = i % 3
                    card = pygame.Rect(WIDTH // 2 - 460 + col * 310, 220 + row * 220, 280, 180)
                    if card.collidepoint(mp):
                        self.start_level(i)
                        return
                return
            if self.state in ("over", "victory"): self.state = "menu"; stop_bgm(); play_sound('click'); return
            if self.state != "playing": return

            for i, r in enumerate(self.tower_buttons()):
                if r.collidepoint(mp): self.selected = TOWER_ORDER[i]; play_sound('click'); return
            for r in self.skill_buttons():
                if r["rect"].collidepoint(mp):
                    if r["key"] == "q":
                        self.cast_q()
                    else:
                        self.cast_e()
                    return
            for slot in SLOTS:
                if (slot - mp).length() <= SLOT_R: self.click_slot(slot); return

    def tower_buttons(self):
        w, h = 108, 78;
        x0 = 24;
        y0 = HEIGHT - h - 18
        return [pygame.Rect(x0 + i * (w + 14), y0, w, h) for i in range(3)]

    def skill_buttons(self):
        w, h = 108, 78;
        y0 = HEIGHT - h - 18;
        x0 = WIDTH - 24 - (2 * w + 14)
        return [dict(key="q", rect=pygame.Rect(x0, y0, w, h), name="樱花风暴", cd=self.skill_q_cd, mx=self.skill_q_max,
                     color=PINK),
                dict(key="e", rect=pygame.Rect(x0 + w + 14, y0, w, h), name="时光结界", cd=self.skill_e_cd,
                     mx=self.skill_e_max, color=BLUE)]

    def click_slot(self, slot):
        for tw in self.towers:
            if (tw.pos - slot).length() < 4:
                if tw.level < 3:
                    c = tw.upgrade_cost()
                    if self.gold >= c:
                        self.gold -= c;
                        tw.upgrade();
                        self.texts.append(FloatText(tw.pos, f"升级 Lv{tw.level}", GOLD))
                        for _ in range(12): self.sparks.append(Particle(tw.pos, tw.color))
                        play_sound('upgrade')
                    else:
                        self.texts.append(FloatText(tw.pos, "金币不足", (220, 90, 90)))
                else:
                    self.texts.append(FloatText(tw.pos, "已满级", (200, 200, 200)))
                return
        cfg = TOWER_TYPES[self.selected]
        if self.gold < cfg["cost"]: self.texts.append(FloatText(slot, "金币不足", (220, 90, 90))); return
        self.gold -= cfg["cost"];
        self.towers.append(Tower(slot, self.selected))
        for _ in range(14): self.sparks.append(Particle(slot, cfg["color"]))
        self.texts.append(FloatText(slot, f"-{cfg['cost']}", GOLD))
        play_sound('plant')

    def cast_q(self):
        if self.skill_q_cd > 0: return
        self.skill_q_cd = self.skill_q_max;
        self.shake = 18;
        self.flash = 0.6;
        self.set_msg("樱花风暴！", 1.2);
        play_sound('skill_q')
        for e in self.enemies:
            if e.dead: continue
            e.hp -= 55;
            e.hit_flash = 1.0
            if e.hp <= 0: e.dead = True; self.kill_enemy(e)
        for _ in range(120):
            p = Vector2(random.uniform(0, WIDTH), random.uniform(0, HEIGHT))
            self.sparks.append(Particle(p, random.choice([PINK, PINK_L, WHITE])))
        self.rings.append(Ring(Vector2(WIDTH / 2, HEIGHT / 2), 720, PINK))

    def cast_e(self):
        if self.skill_e_cd > 0: return
        self.skill_e_cd = self.skill_e_max;
        self.flash = 0.4;
        self.set_msg("时光结界！", 1.2);
        play_sound('skill_e')
        for e in self.enemies: e.slow = max(e.slow, 5.0)
        self.rings.append(Ring(Vector2(WIDTH / 2, HEIGHT / 2), 800, BLUE))

    def update(self, dt):
        self.t += dt;
        self.flash = max(0.0, self.flash - dt * 1.5)
        for p in self.petals: p.update(dt)
        if self.state != "playing":
            for s in self.sparks: s.update(dt)
            self.sparks = [s for s in self.sparks if s.life > 0]
            return

        self.time += dt;
        self.msg_t = max(0.0, self.msg_t - dt);
        self.shake = max(0.0, self.shake - dt * 40)
        self.skill_q_cd = max(0.0, self.skill_q_cd - dt);
        self.skill_e_cd = max(0.0, self.skill_e_cd - dt)

        mp = Vector2(pygame.mouse.get_pos())
        self.hover_slot = None;
        self.hover_tower = None
        for slot in SLOTS:
            if (slot - mp).length() <= SLOT_R: self.hover_slot = slot; break
        for tw in self.towers:
            if (tw.pos - mp).length() <= 34: self.hover_tower = tw; break

        if self.spawn_queue:
            self.spawn_cd -= dt
            if self.spawn_cd <= 0:
                self.spawn_cd = max(0.22, 0.62 - self.wave * 0.02)
                k, hp_m, spd_m = self.spawn_queue.pop(0)
                self.enemies.append(Enemy(k, hp_m, spd_m))
        else:
            alive = [e for e in self.enemies if not e.dead]
            if not alive:
                self.wave_break -= dt
                if self.wave_break <= 0:
                    self.wave_break = 3.0
                    self.begin_wave()

        for e in self.enemies:
            e.update(dt)
            if e.leaked:
                self.lives -= e.leak;
                self.shake = 12
                self.texts.append(FloatText(Vector2(WIDTH - 120, 120), f"-{e.leak} ♥", (230, 80, 80)))
                if self.lives <= 0:
                    self.lives = 0;
                    self.state = "over";
                    stop_bgm();
                    play_sound('lose')
        self.enemies = [e for e in self.enemies if not e.dead]
        for tw in self.towers: tw.update(dt, self.enemies, self)
        for b in self.bullets: b.update(dt, self.enemies, self)
        self.bullets = [b for b in self.bullets if not b.dead]

        for s in self.sparks: s.update(dt)
        self.sparks = [s for s in self.sparks if s.life > 0]
        for r in self.rings: r.update(dt)
        self.rings = [r for r in self.rings if r.life > 0]
        for tx in self.texts: tx.update(dt)
        self.texts = [tx for tx in self.texts if tx.life > 0]

    def draw(self):
        s = self.scene;
        s.blit(self.bg, (0, 0))

        if self.state == "playing":
            for slot in SLOTS:
                occupied = any((tw.pos - slot).length() < 4 for tw in self.towers)
                if occupied: continue
                hov = self.hover_slot is not None and (self.hover_slot - slot).length() < 4
                r = SLOT_R + (3 if hov else 0)
                pygame.draw.circle(s, (206, 186, 148), (int(slot.x), int(slot.y)), r)
                pygame.draw.circle(s, (238, 222, 186), (int(slot.x), int(slot.y)), r - 3)
                pygame.draw.circle(s, (176, 156, 120), (int(slot.x), int(slot.y)), r, 2)
                pygame.draw.circle(s, (150, 128, 96), (int(slot.x), int(slot.y)), 4)
                if hov:
                    cfg = TOWER_TYPES[self.selected]
                    if self.gold >= cfg["cost"]:
                        p = pygame.Surface((80, 80), pygame.SRCALPHA)
                        for i in range(6):
                            a = self.t * 2 + i * TAU / 6
                            px, py = 40 + math.cos(a) * 14, 40 + math.sin(a) * 14
                            pygame.draw.circle(p, (*cfg["color"], 180), (int(px), int(py)), 11)
                        pygame.draw.circle(p, (255, 246, 210, 200), (40, 40), 9)
                        s.blit(p, (slot.x - 40, slot.y - 50))
                    else:
                        pygame.draw.circle(s, (220, 80, 80), (int(slot.x), int(slot.y)), r, 3)

            for tw in self.towers: tw.draw(s, hovering=(self.hover_tower is tw))
            for e in self.enemies: e.draw(s)
            for b in self.bullets: b.draw(s)
            for r in self.rings: r.draw(s)
            for p in self.sparks: p.draw(s)
            for tx in self.texts: tx.draw(s)

        for p in self.petals: p.draw(s)

        ox = oy = 0
        if self.shake > 0: ox = random.uniform(-self.shake, self.shake); oy = random.uniform(-self.shake, self.shake)
        screen.fill((30, 24, 22));
        screen.blit(s, (ox, oy))

        if self.flash > 0:
            ov = pygame.Surface((WIDTH, HEIGHT));
            ov.fill((255, 255, 255));
            ov.set_alpha(int(self.flash * 180));
            screen.blit(ov, (0, 0))

        if self.state == "playing":
            self.draw_hud()
        elif self.state == "menu":
            self.draw_menu()
        elif self.state == "select_level":
            self.draw_select_level()
        elif self.state == "over":
            self.draw_over()
        elif self.state == "victory":
            self.draw_victory()

    def draw_hud(self):
        f = font(22, True);
        fs = font(16)
        pygame.draw.circle(screen, (230, 90, 90), (34, 32), 15);
        pygame.draw.circle(screen, WHITE, (34, 32), 15, 2)
        heart = font(18, True).render(str(self.lives), True, WHITE);
        screen.blit(heart, (34 - heart.get_width() / 2, 32 - heart.get_height() / 2))
        pygame.draw.circle(screen, GOLD, (110, 32), 15);
        pygame.draw.circle(screen, GOLD_D, (110, 32), 15, 2)
        fs2 = font(15, True).render("金", True, (120, 84, 20));
        screen.blit(fs2, (110 - fs2.get_width() / 2, 32 - fs2.get_height() / 2))
        gtxt = f.render(str(self.gold), True, GOLD);
        screen.blit(gtxt, (132, 20))

        max_waves = self.level_data["waves"]
        wave_str = f"{self.wave} / {max_waves}" if max_waves != -1 else f"{self.wave}"
        wt = f.render(f"第 {wave_str} 波", True, INK);
        screen.blit(wt, (WIDTH // 2 - wt.get_width() / 2, 18))
        lvl_name = font(16).render(self.level_data["name"], True, (120, 100, 90));
        screen.blit(lvl_name, (WIDTH // 2 - lvl_name.get_width() / 2, 48))

        rects = self.tower_buttons();
        mp = Vector2(pygame.mouse.get_pos())
        for i, r in enumerate(rects):
            key = TOWER_ORDER[i];
            cfg = TOWER_TYPES[key]
            sel = (self.selected == key);
            hov = r.collidepoint(mp)
            bgc = (252, 248, 236) if not sel else (255, 252, 240)
            pygame.draw.rect(screen, bgc, r, border_radius=12)
            border = cfg["color"] if not sel else GOLD_D
            pygame.draw.rect(screen, border, r, 3 if not sel else 4, border_radius=12)
            if hov and not sel: pygame.draw.rect(screen, cfg["color"], r.inflate(-8, -8), 1, border_radius=8)
            cx, cy = r.centerx, r.y + 26;
            glow(screen, (cx, cy), 26, cfg["color"], 0.6)
            for k in range(6):
                a = self.t * 0.8 + k * TAU / 6
                pygame.draw.circle(screen, cfg["color"], (int(cx + math.cos(a) * 10), int(cy + math.sin(a) * 10)), 7)
            pygame.draw.circle(screen, (255, 246, 210), (cx, cy), 6)
            nt = font(20, True).render(cfg["name"], True, INK);
            screen.blit(nt, (r.centerx - nt.get_width() / 2, r.y + 44))
            price_col = GOLD_D if self.gold >= cfg["cost"] else (200, 60, 60)
            ct = font(15, True).render(f"{cfg['cost']} 金", True, price_col);
            screen.blit(ct, (r.centerx - ct.get_width() / 2, r.y + 62))
            kt = font(13).render(f"[{i + 1}]", True, (150, 130, 110));
            screen.blit(kt, (r.x + 6, r.y + 4))

        for sb in self.skill_buttons():
            r = sb["rect"];
            cd = sb["cd"];
            ready = cd <= 0;
            hov = r.collidepoint(mp)
            pygame.draw.rect(screen, (252, 248, 236), r, border_radius=12)
            pygame.draw.rect(screen, sb["color"] if ready else (170, 160, 150), r, 3, border_radius=12)
            if hov and ready: pygame.draw.rect(screen, sb["color"], r.inflate(-8, -8), 1, border_radius=8)
            cx, cy = r.centerx, r.y + 26;
            glow(screen, (cx, cy), 24, sb["color"], 0.6)
            if sb["key"] == "q":
                for k in range(5):
                    a = self.t * 1.6 + k * TAU / 5
                    pygame.draw.circle(screen, sb["color"], (int(cx + math.cos(a) * 12), int(cy + math.sin(a) * 12)), 7)
            else:
                pygame.draw.circle(screen, sb["color"], (cx, cy), 15, 3);
                pygame.draw.circle(screen, (255, 255, 255), (cx, cy), 5)
            nt = font(16, True).render(sb["name"], True, INK if ready else (140, 130, 120));
            screen.blit(nt, (r.centerx - nt.get_width() / 2, r.y + 46))
            if ready:
                kt = font(14, True).render(f"[{sb['key'].upper()}] 就绪", True, (90, 140, 90));
                screen.blit(kt, (r.centerx - kt.get_width() / 2, r.y + 64))
            else:
                ratio = cd / sb["mx"]
                pygame.draw.rect(screen, (210, 200, 190), (r.x + 10, r.bottom - 16, r.w - 20, 6), border_radius=3)
                pygame.draw.rect(screen, sb["color"], (r.x + 10, r.bottom - 16, int((r.w - 20) * ratio), 6),
                                 border_radius=3)
                kt = font(13, True).render(f"{cd:.1f}s", True, (140, 130, 120));
                screen.blit(kt, (r.centerx - kt.get_width() / 2, r.y + 64))

        if self.msg_t > 0:
            a = min(1.0, self.msg_t * 2);
            mf = font(42, True);
            mt = mf.render(self.msg, True, (255, 250, 240))
            sh = pygame.Surface(mt.get_size(), pygame.SRCALPHA);
            sh.blit(mt, (0, 0));
            sh.set_alpha(int(255 * a))
            screen.blit(sh, (WIDTH // 2 - mt.get_width() / 2, 96))

        if self.hover_tower is not None:
            tw = self.hover_tower;
            info = [f"{tw.name}  Lv.{tw.level}", f"伤害 {tw.dmg:.0f}", f"射程 {int(tw.rng)}",
                    f"攻速 {1 / tw.rate:.1f}/s"]
            if tw.level < 3: info.append(f"升级 {tw.upgrade_cost()} 金")
            fnt = font(16, True);
            w = max(fnt.size(s)[0] for s in info) + 20;
            h = len(info) * 20 + 12
            bx = min(WIDTH - w - 10, tw.pos.x + 30);
            by = max(10, tw.pos.y - h - 30)
            box = pygame.Surface((w, h), pygame.SRCALPHA);
            pygame.draw.rect(box, (40, 34, 30, 230), box.get_rect(), border_radius=8)
            pygame.draw.rect(box, tw.color, box.get_rect(), 2, border_radius=8)
            for i, s in enumerate(info): box.blit(fnt.render(s, True, GOLD if i == 0 else (240, 234, 220)),
                                                  (10, 6 + i * 20))
            screen.blit(box, (bx, by))

    def draw_menu(self):
        ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA);
        ov.fill((240, 230, 200, 90));
        screen.blit(ov, (0, 0))
        f1 = font(86, True);
        title = f1.render("", True, (200, 70, 100))
        glow(screen, (WIDTH // 2, 200), 220, PINK, 0.6);
        screen.blit(title, (WIDTH // 2 - title.get_width() / 2, 150))
        f2 = font(30);
        sub = f2.render("花 之 结 界", True, (110, 80, 70));
        screen.blit(sub, (WIDTH // 2 - sub.get_width() / 2, 320))
        for i in range(6):
            a = self.t * 0.6 + i * TAU / 6;
            px = WIDTH // 2 + math.cos(a) * 130;
            py = 340 + math.sin(a) * 46
            pygame.draw.circle(screen, PINK, (int(px), int(py)), 18);
            pygame.draw.circle(screen, WHITE, (int(px), int(py)), 18, 2);
            pygame.draw.circle(screen, GOLD, (int(px), int(py)), 8)

        # 菜单按钮
        mp = Vector2(pygame.mouse.get_pos())
        btn_play = pygame.Rect(WIDTH // 2 - 120, 420, 240, 56)
        btn_select = pygame.Rect(WIDTH // 2 - 120, 490, 240, 56)

        hov1 = btn_play.collidepoint(mp);
        hov2 = btn_select.collidepoint(mp)

        c1 = GOLD if hov1 else (230, 200, 150)
        pygame.draw.rect(screen, (252, 248, 236), btn_play, border_radius=14)
        pygame.draw.rect(screen, c1, btn_play, 4, border_radius=14)
        t1 = font(26, True).render("开 始 游 戏", True, (160, 50, 80));
        screen.blit(t1, (btn_play.centerx - t1.get_width() / 2, btn_play.centery - t1.get_height() / 2))

        c2 = GOLD if hov2 else (230, 200, 150)
        pygame.draw.rect(screen, (252, 248, 236), btn_select, border_radius=14)
        pygame.draw.rect(screen, c2, btn_select, 4, border_radius=14)
        t2 = font(26, True).render("选 择 关 卡", True, (160, 50, 80));
        screen.blit(t2, (btn_select.centerx - t2.get_width() / 2, btn_select.centery - t2.get_height() / 2))

    def draw_select_level(self):
        ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA);
        ov.fill((240, 230, 200, 200));
        screen.blit(ov, (0, 0))
        t = font(50, True).render("选 择 关 卡", True, (180, 60, 90));
        screen.blit(t, (WIDTH // 2 - t.get_width() / 2, 60))

        # 返回按钮
        mp = Vector2(pygame.mouse.get_pos())
        btn_back = pygame.Rect(20, 20, 100, 40)
        pygame.draw.rect(screen, (230, 220, 200), btn_back, border_radius=8)
        pygame.draw.rect(screen, (180, 160, 140), btn_back, 2, border_radius=8)
        bt = font(18, True).render("返回", True, INK);
        screen.blit(bt, (btn_back.centerx - bt.get_width() / 2, btn_back.centery - bt.get_height() / 2))

        for i, lv in enumerate(LEVELS):
            row = i // 3;
            col = i % 3
            rect = pygame.Rect(WIDTH // 2 - 460 + col * 310, 220 + row * 220, 280, 180)
            hov = rect.collidepoint(mp)
            if hov:
                pygame.draw.rect(screen, (255, 255, 255), rect, border_radius=16)
                pygame.draw.rect(screen, lv["color"], rect, 4, border_radius=16)
            else:
                pygame.draw.rect(screen, (250, 244, 228), rect, border_radius=16)
                pygame.draw.rect(screen, (200, 180, 160), rect, 2, border_radius=16)

            # 关卡名
            nt = font(22, True).render(lv["name"], True, (100, 70, 60))
            screen.blit(nt, (rect.centerx - nt.get_width() / 2, rect.y + 20))

            # 难度星
            stars = int(lv["diff"] * 2) if lv["diff"] < 2.5 else 5
            for s in range(5):
                sx, sy = rect.centerx - 40 + s * 20, rect.y + 60
                color = GOLD if s < stars else (200, 200, 200)
                pygame.draw.circle(screen, color, (sx, sy), 6)
                pygame.draw.circle(screen, WHITE, (sx, sy), 6, 1)

            # 描述
            desc = font(16).render(lv["desc"], True, (120, 100, 90))
            screen.blit(desc, (rect.centerx - desc.get_width() / 2, rect.y + 90))

            # 波次和初始属性
            info = f"{lv['waves'] if lv['waves'] != -1 else '∞'} 波  |  {lv['lives']} 生命"
            it = font(15, True).render(info, True, (180, 80, 80))
            screen.blit(it, (rect.centerx - it.get_width() / 2, rect.y + 130))

            # 快捷键
            kt = font(14, True).render(f"[{i + 1}]", True, (150, 130, 110))
            screen.blit(kt, (rect.x + 10, rect.y + 10))

    def draw_over(self):
        ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA);
        ov.fill((30, 10, 14, 190));
        screen.blit(ov, (0, 0))
        f = font(72, True);
        s = f.render("庭 院 失 守", True, (240, 120, 130))
        glow(screen, (WIDTH // 2, 200), 200, RED, 0.5);
        screen.blit(s, (WIDTH // 2 - s.get_width() / 2, 160))
        f2 = font(30, True);
        a = f2.render(f"坚守到第 {self.wave} 波", True, GOLD);
        screen.blit(a, (WIDTH // 2 - a.get_width() / 2, 290))
        b = font(24).render(f"最终分数  {self.score}", True, (240, 230, 210));
        screen.blit(b, (WIDTH // 2 - b.get_width() / 2, 344))
        if int(self.t * 2) % 2 == 0:
            c = font(26, True).render("按 R / 空格 返回主菜单", True, (240, 230, 210));
            screen.blit(c, (WIDTH // 2 - c.get_width() / 2, HEIGHT - 130))

    def draw_victory(self):
        ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA);
        ov.fill((10, 30, 20, 190));
        screen.blit(ov, (0, 0))
        f = font(72, True);
        s = f.render("结 界 守 护", True, (130, 240, 160))
        glow(screen, (WIDTH // 2, 200), 200, GREEN, 0.5);
        screen.blit(s, (WIDTH // 2 - s.get_width() / 2, 160))
        f2 = font(30, True);
        a = f2.render(f"成功通关 {self.level_data['name']}！", True, GOLD);
        screen.blit(a, (WIDTH // 2 - a.get_width() / 2, 290))
        b = font(24).render(f"最终分数  {self.score}", True, (240, 230, 210));
        screen.blit(b, (WIDTH // 2 - b.get_width() / 2, 344))

        # 下一关按钮
        mp = Vector2(pygame.mouse.get_pos())
        if self.level_idx + 1 < len(LEVELS) and LEVELS[self.level_idx + 1]["waves"] != -1:
            btn_next = pygame.Rect(WIDTH // 2 - 100, 420, 200, 50)
            hov = btn_next.collidepoint(mp)
            pygame.draw.rect(screen, (250, 240, 220) if not hov else (255, 255, 255), btn_next, border_radius=12)
            pygame.draw.rect(screen, GREEN if not hov else (100, 200, 120), btn_next, 3, border_radius=12)
            nt = font(22, True).render("进入下一关", True, (60, 120, 80));
            screen.blit(nt, (btn_next.centerx - nt.get_width() / 2, btn_next.centery - nt.get_height() / 2))

            if pygame.mouse.get_pressed()[0] and hov:
                self.start_level(self.level_idx + 1)

        if int(self.t * 2) % 2 == 0:
            c = font(22, True).render("按 R / 空格 返回主菜单", True, (240, 230, 210));
            screen.blit(c, (WIDTH // 2 - c.get_width() / 2, HEIGHT - 130))


# ---------------- 主循环 ----------------
async def main():
    init_audio()
    game = Game()
    running = True
    while running:
        dt = min(clock.tick(60) / 1000.0, 0.05)
        await asyncio.sleep(0)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            else:
                game.handle_event(ev)
        game.update(dt)
        game.draw()
        pygame.display.flip()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    asyncio.run(main())
