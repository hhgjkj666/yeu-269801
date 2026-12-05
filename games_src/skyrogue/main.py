#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
苍穹猎手 · SKY ROGUE
一个鼠标操作的垂直空战 Roguelite。

运行:
    python main.py
依赖:
    pygame 2.6+
"""

from __future__ import annotations

import array
import json
import math
import os
import random
import sys
import time
import warnings
from dataclasses import dataclass, field
from pathlib import Path
import asyncio

warnings.filterwarnings("ignore", message=".*pkg_resources is deprecated.*")

# 优先使用项目自带的 pygame，确保解压后双击 run.bat 即可开玩。
# 网页版（pygbag）：__file__ 在虚拟文件系统里，Path.resolve() 可能拿不到真实路径，
# 原来的写法会得到 None 再拿去拼路径，直接 TypeError。这里兜成当前目录。
try:
    _resolved = Path(__file__).resolve()
    ROOT = _resolved.parent if _resolved is not None else Path(".")
except Exception:
    ROOT = Path(".")
if not str(ROOT):
    ROOT = Path(".")
DEPS = ROOT / ".deps"
# 自带依赖是 Windows / CPython 3.13 的 pygame wheel；其他环境请用 pip 安装。
if DEPS.is_dir() and sys.version_info[:2] == (3, 13) and str(DEPS) not in sys.path:
    sys.path.insert(0, str(DEPS))

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_VIDEO_CENTERED", "1")

try:
    import pygame
except ModuleNotFoundError:
    print("未找到 pygame。请先运行:  python -m pip install pygame==2.6.1")
    input("按 Enter 退出...")
    raise SystemExit(1)


# ─────────────────────────────────────────────────────────────────────────────
# 基础设置
# ─────────────────────────────────────────────────────────────────────────────

W, H = 1280, 720
FPS = 60
TOTAL_WAVES = 8
MISSION_NAME = "苍穹猎手"
MISSION_EN = "SKY ROGUE"
BEST_FILE = ROOT / "best_score.json"

# 色板
BG = (4, 8, 16)
WHITE = (239, 250, 255)
CYAN = (98, 244, 255)
CYAN_SOFT = (134, 236, 250)
CYAN_DARK = (28, 104, 124)
AMBER = (255, 198, 108)
AMBER_SOFT = (255, 222, 164)
PINK = (255, 91, 158)
RED = (255, 91, 103)
RED_DARK = (109, 26, 40)
VIOLET = (181, 140, 255)
GREEN = (113, 245, 173)
MUTED = (137, 170, 188)
MUTED_DARK = (79, 106, 121)
PANEL = (8, 18, 31)
PANEL_LIGHT = (15, 33, 48)
LINE = (44, 93, 115)
BLACK = (0, 0, 0)

RARITY_COLOR = {
    "common": (126, 226, 244),
    "rare": (255, 199, 111),
    "epic": (189, 147, 255),
}
RARITY_LABEL = {"common": "标准", "rare": "稀有", "epic": "史诗"}
RARITY_EN = {"common": "STANDARD", "rare": "RARE", "epic": "EPIC"}

WAVE_SUBTITLE = {
    1: "侦察编队 · 突破云层",
    2: "高速截击机 · 注意规避",
    3: "炮艇编队 · 火力压制",
    4: "重型母舰 ARES · 接近",
    5: "分裂无人机 · 保持距离",
    6: "混编中队 · 空域封锁",
    7: "精英护航队 · 高强度信号",
    8: "最终防线 · 母舰「天罚」",
}


def clamp(value: float, low: float, high: float) -> float:
    return low if value < low else high if value > high else value


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def ease_out_cubic(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return 1.0 - (1.0 - t) ** 3


def ease_out_back(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * (t - 1.0) ** 3 + c1 * (t - 1.0) ** 2


def dim(color, factor: float):
    return (
        int(clamp(color[0] * factor, 0, 255)),
        int(clamp(color[1] * factor, 0, 255)),
        int(clamp(color[2] * factor, 0, 255)),
    )


def with_alpha(color, alpha: int):
    return (color[0], color[1], color[2], int(clamp(alpha, 0, 255)))


def distance(ax: float, ay: float, bx: float, by: float) -> float:
    return math.hypot(ax - bx, ay - by)


def cut_points(rect, cut: int = 12):
    x, y, w, h = rect
    c = min(cut, w // 2, h // 2)
    return [
        (x + c, y),
        (x + w - c, y),
        (x + w, y + c),
        (x + w, y + h - c),
        (x + w - c, y + h),
        (x + c, y + h),
        (x, y + h - c),
        (x, y + c),
    ]


def inflate_rect(rect, amount: int):
    return pygame.Rect(rect.x - amount, rect.y - amount, rect.w + amount * 2, rect.h + amount * 2)


def wrap_text(text: str, font: pygame.font.Font, max_width: int):
    """按字符换行，兼容中英文。"""
    lines = []
    current = ""
    for ch in text:
        if ch == "\n":
            lines.append(current)
            current = ""
            continue
        test = current + ch
        if font.size(test)[0] <= max_width or not current:
            current = test
        else:
            lines.append(current)
            current = ch
    if current:
        lines.append(current)
    return lines


def load_best() -> int:
    try:
        data = json.loads(BEST_FILE.read_text(encoding="utf-8"))
        return max(0, int(data.get("best", 0)))
    except Exception:
        return 0


def save_best(value: int):
    try:
        BEST_FILE.write_text(json.dumps({"best": int(value)}, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


# ─────────────────────────────────────────────────────────────────────────────
# 字体与文本
# ─────────────────────────────────────────────────────────────────────────────

FONT_DIR = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"


def first_existing(paths):
    for path in paths:
        if path is None:
            continue          # 网页版：兜住 None，别丢给 pathlib
        p = Path(path)
        if p.is_file():
            return str(p)
    return None


CN_BOLD_PATH = first_existing([
    FONT_DIR / "msyhbd.ttc",
    FONT_DIR / "msyh.ttc",
    FONT_DIR / "simhei.ttf",
    FONT_DIR / "Dengb.ttf",
])
CN_REG_PATH = first_existing([
    FONT_DIR / "msyh.ttc",
    FONT_DIR / "simhei.ttf",
    FONT_DIR / "Deng.ttf",
    CN_BOLD_PATH,
])
LATIN_BOLD_PATH = first_existing([
    FONT_DIR / "bahnschrift.ttf",
    FONT_DIR / "seguisb.ttf",
    FONT_DIR / "arialbd.ttf",
    CN_BOLD_PATH,
])
LATIN_REG_PATH = first_existing([
    FONT_DIR / "bahnschrift.ttf",
    FONT_DIR / "segoeui.ttf",
    FONT_DIR / "arial.ttf",
    CN_REG_PATH,
])

try:
    pygame.font.init()
except Exception:
    pass

if CN_BOLD_PATH is None:
    CN_BOLD_PATH = pygame.font.match_font(
        "microsoftyahei,msyh,simhei,notosanscjk,notosanssc,wenquanyizenhei,pingfangsc"
    )
if CN_REG_PATH is None:
    CN_REG_PATH = CN_BOLD_PATH
if LATIN_BOLD_PATH is None:
    LATIN_BOLD_PATH = pygame.font.match_font("bahnschrift,segoeuisemibold,arial")
if LATIN_REG_PATH is None:
    LATIN_REG_PATH = pygame.font.match_font("bahnschrift,segoeui,arial")


class Typography:
    def __init__(self):
        self.fonts: dict[tuple, pygame.font.Font] = {}
        self.surfaces: dict[tuple, pygame.Surface] = {}

    def font(self, size: int, bold: bool = False, cn: bool = False) -> pygame.font.Font:
        key = (size, bold, cn)
        cached = self.fonts.get(key)
        if cached is not None:
            return cached
        if cn:
            path = CN_BOLD_PATH if bold else CN_REG_PATH
        else:
            path = LATIN_BOLD_PATH if bold else LATIN_REG_PATH
        try:
            f = pygame.font.Font(path, size)
            if bold and path is None:
                f.set_bold(True)
        except Exception:
            f = pygame.font.Font(None, size)
            f.set_bold(bold)
        self.fonts[key] = f
        return f

    def render(self, text: str, size: int, color, cn: bool = False, bold: bool = False,
               spacing: int = 0) -> pygame.Surface:
        key = (text, size, tuple(color), cn, bold, spacing)
        cached = self.surfaces.get(key)
        if cached is not None:
            return cached
        f = self.font(size, bold, cn)
        if spacing <= 0:
            surf = f.render(text, True, color)
        else:
            glyphs = [f.render(ch, True, color) for ch in text]
            if not glyphs:
                surf = pygame.Surface((1, 1), pygame.SRCALPHA)
            else:
                width = sum(g.get_width() for g in glyphs) + spacing * (len(glyphs) - 1)
                height = max(g.get_height() for g in glyphs)
                surf = pygame.Surface((max(1, width), max(1, height)), pygame.SRCALPHA)
                x = 0
                for g in glyphs:
                    surf.blit(g, (x, 0))
                    x += g.get_width() + spacing
        if len(self.surfaces) > 1400:
            self.surfaces.clear()
        self.surfaces[key] = surf
        return surf

    def draw(self, target: pygame.Surface, text: str, size: int, color, pos,
             anchor: str = "topleft", cn: bool = False, bold: bool = False,
             spacing: int = 0, alpha: int = 255):
        if not text:
            return pygame.Rect(pos[0], pos[1], 0, 0)
        surf = self.render(text, size, color, cn, bold, spacing)
        if alpha < 255:
            surf = surf.copy()
            surf.set_alpha(alpha)
        rect = surf.get_rect()
        setattr(rect, anchor, (int(pos[0]), int(pos[1])))
        target.blit(surf, rect)
        return rect

    def draw_lines(self, target, text: str, size: int, color, pos, max_width: int,
                   line_gap: int = 6, cn: bool = True, anchor: str = "midtop",
                   alpha: int = 255):
        f = self.font(size, False, cn)
        lines = wrap_text(text, f, max_width)
        line_h = f.get_linesize()
        total_h = line_h * len(lines) + line_gap * max(0, len(lines) - 1)
        x, y = pos
        if anchor == "center":
            y -= total_h // 2
        elif anchor == "midtop":
            pass
        for i, line in enumerate(lines):
            self.draw(target, line, size, color, (x, y + i * (line_h + line_gap)),
                      "midtop" if anchor in ("midtop", "center") else "topleft",
                      cn=cn, alpha=alpha)
        return total_h


TYPO = Typography()


# ─────────────────────────────────────────────────────────────────────────────
# 绘图工具
# ─────────────────────────────────────────────────────────────────────────────

def draw_cut_panel(target: pygame.Surface, rect, fill, border=None, cut: int = 12,
                   width: int = 1):
    """半透明切角面板。"""
    x, y, w, h = [int(v) for v in rect]
    if w <= 2 or h <= 2:
        return
    local = pygame.Surface((w, h), pygame.SRCALPHA)
    local_rect = pygame.Rect(0, 0, w, h)
    pts = cut_points(local_rect, cut)
    if len(fill) == 4:
        pygame.draw.polygon(local, fill, pts)
    else:
        pygame.draw.polygon(local, (*fill, 255), pts)
    if border:
        pygame.draw.lines(local, border, True, pts, width)
    target.blit(local, (x, y))


def draw_cut_border(target, rect, color, cut: int = 12, width: int = 1):
    x, y, w, h = [int(v) for v in rect]
    local = pygame.Surface((w, h), pygame.SRCALPHA)
    pts = cut_points(pygame.Rect(0, 0, w, h), cut)
    pygame.draw.lines(local, color, True, pts, width)
    target.blit(local, (x, y))


def draw_line_alpha(target, color, start, end, width=1):
    if len(color) == 4 and color[3] < 255:
        x1 = min(start[0], end[0])
        y1 = min(start[1], end[1])
        w = max(1, abs(start[0] - end[0]) + width)
        h = max(1, abs(start[1] - end[1]) + width)
        local = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.line(local, color, (start[0] - x1, start[1] - y1),
                         (end[0] - x1, end[1] - y1), width)
        target.blit(local, (x1, y1))
    else:
        pygame.draw.line(target, color, start, end, width)


def draw_bar(target, rect, ratio: float, color, bg=(5, 11, 20), border=(48, 91, 109),
             segments: bool = True):
    x, y, w, h = [int(v) for v in rect]
    pygame.draw.rect(target, bg, (x, y, w, h))
    fill_w = max(0, min(w, int(w * clamp(ratio, 0.0, 1.0))))
    if fill_w:
        pygame.draw.rect(target, color, (x, y, fill_w, h))
        if h >= 5:
            pygame.draw.line(target, dim(color, 1.25), (x, y), (x + fill_w, y), 1)
    pygame.draw.rect(target, border, (x, y, w, h), 1)
    if segments and w > 40:
        seg_color = (5, 11, 20)
        step = max(12, w // 16)
        for sx in range(x + step, x + w, step):
            pygame.draw.line(target, seg_color, (sx, y + 1), (sx, y + h - 1), 1)


def draw_ring_arc(target, center, radius, start_angle, end_angle, color, width=2):
    steps = max(4, int(abs(end_angle - start_angle) * radius / 3))
    pts = []
    for i in range(steps + 1):
        a = lerp(start_angle, end_angle, i / steps)
        pts.append((center[0] + math.cos(a) * radius, center[1] + math.sin(a) * radius))
    if len(pts) >= 2:
        pygame.draw.lines(target, color, False, pts, width)


_glow_cache: dict[tuple, pygame.Surface] = {}


def radial_glow(radius: int, color, strength: float = 1.0) -> pygame.Surface:
    """返回加法混合用的小型辉光。"""
    radius = max(2, int(radius))
    key = (radius, tuple(color[:3]), round(strength, 2))
    cached = _glow_cache.get(key)
    if cached is not None:
        return cached
    r = radius
    surf = pygame.Surface((r * 2, r * 2))
    surf.fill((0, 0, 0))
    steps = 34
    for i in range(steps, 0, -1):
        t = i / steps
        f = (1.0 - t) ** 2.2 * strength
        c = (int(color[0] * f), int(color[1] * f), int(color[2] * f))
        pygame.draw.circle(surf, c, (r, r), max(1, int(r * t)))
    _glow_cache[key] = surf
    return surf


_alpha_glow_cache: dict[tuple, pygame.Surface] = {}


def alpha_glow(radius: int, color, peak: int = 190) -> pygame.Surface:
    radius = max(2, int(radius))
    key = (radius, tuple(color[:3]), peak)
    cached = _alpha_glow_cache.get(key)
    if cached is not None:
        return cached
    surf = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    surf.fill((0, 0, 0, 0))
    steps = 30
    for i in range(steps, 0, -1):
        t = i / steps
        a = int(peak * (1.0 - t) ** 2.4)
        pygame.draw.circle(surf, (*color[:3], a), (radius, radius), max(1, int(radius * t)))
    _alpha_glow_cache[key] = surf
    return surf


def additive_blit(target, sprite: pygame.Surface, center):
    target.blit(sprite, (int(center[0] - sprite.get_width() / 2),
                         int(center[1] - sprite.get_height() / 2)),
                special_flags=pygame.BLEND_RGB_ADD)


def make_soft_cloud(width: int, height: int, color, seed: int, blob_count: int = 18,
                    blur: int = 8) -> pygame.Surface:
    rng = random.Random(seed)
    mask = pygame.Surface((width, height), pygame.SRCALPHA)
    mask.fill((0, 0, 0, 0))
    for _ in range(blob_count):
        bw = rng.randint(width // 8, width // 3)
        bh = rng.randint(height // 10, height // 4)
        bx = rng.randint(width // 10, width - bw - width // 10)
        by = rng.randint(height // 3, height - bh - height // 10)
        pygame.draw.ellipse(mask, (255, 255, 255, 255), (bx, by, bw, bh))
    small = pygame.transform.smoothscale(mask, (max(1, width // blur), max(1, height // blur)))
    soft = pygame.transform.smoothscale(small, (width, height))
    # 在四周乘一条柔和的 alpha 衰减，避免贴图边界出现直边。
    edge = pygame.Surface((width, height), pygame.SRCALPHA)
    edge.fill((255, 255, 255, 255))
    fade_x = max(12, width // 10)
    fade_y = max(10, height // 7)
    for x in range(fade_x):
        a = int(255 * (x / fade_x) ** 1.5)
        pygame.draw.line(edge, (255, 255, 255, a), (x, 0), (x, height))
        pygame.draw.line(edge, (255, 255, 255, a), (width - 1 - x, 0), (width - 1 - x, height))
    for y in range(fade_y):
        a = int(255 * (y / fade_y) ** 1.5)
        pygame.draw.line(edge, (255, 255, 255, a), (0, y), (width, y))
        pygame.draw.line(edge, (255, 255, 255, a), (0, height - 1 - y), (width, height - 1 - y))
    soft.blit(edge, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    tinted = soft.copy()
    tinted.fill((*color[:3], 255), special_flags=pygame.BLEND_RGBA_MULT)
    return tinted


def make_sky(width: int, height: int) -> pygame.Surface:
    stops = [
        (0.00, (3, 7, 16)),
        (0.24, (5, 17, 32)),
        (0.50, (10, 34, 52)),
        (0.72, (28, 47, 64)),
        (0.88, (58, 48, 64)),
        (1.00, (73, 51, 59)),
    ]
    surf = pygame.Surface((width, height))
    for y in range(height):
        t = y / max(1, height - 1)
        for i in range(len(stops) - 1):
            a_t, a = stops[i]
            b_t, b = stops[i + 1]
            if a_t <= t <= b_t:
                k = (t - a_t) / max(0.0001, b_t - a_t)
                col = (int(lerp(a[0], b[0], k)), int(lerp(a[1], b[1], k)), int(lerp(a[2], b[2], k)))
                break
        else:
            col = stops[-1][1]
        pygame.draw.line(surf, col, (0, y), (width, y))
    return surf


def make_scanlines(width: int, height: int) -> pygame.Surface:
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    for y in range(0, height, 3):
        pygame.draw.line(surf, (255, 255, 255, 8), (0, y), (width, y), 1)
    return surf


def make_vignette(width: int, height: int) -> pygame.Surface:
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    steps = 90
    for i in range(steps):
        t = i / steps
        alpha = int(110 * (t ** 2.2))
        inset = int(min(width, height) * 0.5 * (1 - t))
        rect = pygame.Rect(inset, inset, width - inset * 2, height - inset * 2)
        if rect.w <= 0 or rect.h <= 0:
            break
        pygame.draw.rect(surf, (0, 0, 0, max(0, alpha // 8)), rect, 2)
    top = 70
    for i in range(top):
        alpha = int(90 * (1 - i / top) ** 1.7)
        pygame.draw.line(surf, (0, 0, 0, alpha), (0, i), (width, i))
        pygame.draw.line(surf, (0, 0, 0, alpha), (0, height - 1 - i), (width, height - 1 - i))
    return surf


# ─────────────────────────────────────────────────────────────────────────────
# 程序化音效
# ─────────────────────────────────────────────────────────────────────────────

class Audio:
    def __init__(self, enabled: bool = True):
        self.enabled = enabled and os.environ.get("SKYROGUE_NO_AUDIO", "0") != "1"
        self.ok = False
        self.sounds = {}
        self.muted = False
        self.last_shoot = 0.0
        self.last_hit = 0.0
        self.ambient_channel = None
        if not self.enabled:
            return
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(frequency=44100, size=-16, channels=1, buffer=512)
            pygame.mixer.set_num_channels(24)
            self.rate = pygame.mixer.get_init()[0]
            self.ok = True
            self._build()
            self.ambient_channel = pygame.mixer.Channel(0)
            pygame.mixer.set_reserved(1)
            if "ambient" in self.sounds:
                self.ambient_channel.play(self.sounds["ambient"], loops=-1)
                self.ambient_channel.set_volume(0.22)
        except Exception:
            self.ok = False

    # ---- synthesis ---------------------------------------------------------
    def _make(self, duration: float, fn, volume: float = 1.0):
        n = max(1, int(self.rate * duration))
        buf = array.array("h")
        for i in range(n):
            t = i / self.rate
            try:
                v = fn(t, i / max(1, n - 1))
            except Exception:
                v = 0.0
            v = clamp(v * volume, -1.0, 1.0)
            buf.append(int(v * 32767))
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def _build(self):
        def env(t, dur, attack=0.006, power=1.8):
            if t < attack:
                return t / attack
            return max(0.0, (1 - (t - attack) / max(0.001, dur - attack)) ** power)

        # 机炮：短促的电流脉冲
        def shoot(t, p):
            dur = 0.065
            f = lerp(920, 410, min(1, t / dur))
            ph = 2 * math.pi * (920 * t + 0.5 * (410 - 920) * t * t / dur)
            v = math.sin(ph) * 0.7 + math.sin(ph * 2.03) * 0.22
            return v * env(t, dur, 0.003, 2.3) * 0.5

        self.sounds["shoot"] = self._make(0.07, shoot, 0.18)

        # 命中
        def hit(t, p):
            d = 0.06
            return (random.uniform(-1, 1) * 0.55 + math.sin(2 * math.pi * 1500 * t) * 0.3) * env(t, d, 0.002, 2.5)

        self.sounds["hit"] = self._make(0.07, hit, 0.12)

        # 爆炸
        def explosion(t, p):
            d = 0.42
            lp = 0.0
            # 用时间相关的确定性噪声，避免闭包状态
            n = math.sin(t * 1723.3) * math.sin(t * 877.1) * 0.5 + math.sin(t * 411.7) * 0.5
            lp = n
            low = math.sin(2 * math.pi * (92 - 50 * p) * t)
            return (lp * 0.7 + low * 0.45) * env(t, d, 0.004, 2.2)

        self.sounds["explosion"] = self._make(0.45, explosion, 0.38)

        def big_explosion(t, p):
            d = 0.95
            n = math.sin(t * 1321.7) * math.sin(t * 613.3) + math.sin(t * 263.1) * 0.6
            low = math.sin(2 * math.pi * (70 - 40 * p) * t)
            return (n * 0.55 + low * 0.6) * env(t, d, 0.01, 1.6)

        self.sounds["big_explosion"] = self._make(1.0, big_explosion, 0.55)

        # 脉冲炸弹
        def bomb(t, p):
            d = 1.05
            f = lerp(170, 30, min(1, t / d))
            ph = 2 * math.pi * (170 * t + 0.5 * (30 - 170) * t * t / d)
            low = math.sin(ph) * 0.8
            shimmer = math.sin(2 * math.pi * 880 * t) * (0.16 * (1 - p))
            noise = math.sin(t * 2411.7) * math.sin(t * 931.3) * 0.22
            return (low + shimmer + noise) * env(t, d, 0.005, 1.5)

        self.sounds["bomb"] = self._make(1.1, bomb, 0.7)

        def pickup(t, p):
            d = 0.22
            f = 660 if t < d * 0.4 else 990
            return math.sin(2 * math.pi * f * t) * env(t, d, 0.004, 1.8)

        self.sounds["pickup"] = self._make(0.24, pickup, 0.22)

        def player_hit(t, p):
            d = 0.32
            f = lerp(190, 55, min(1, t / d))
            saw = 2 * ((t * f) % 1) - 1
            n = math.sin(t * 1777.1) * 0.25
            return (saw * 0.7 + n) * env(t, d, 0.003, 1.9)

        self.sounds["player_hit"] = self._make(0.34, player_hit, 0.4)

        def ui(t, p):
            d = 0.085
            f = lerp(720, 470, p)
            return math.sin(2 * math.pi * f * t) * env(t, d, 0.002, 2.0)

        self.sounds["ui"] = self._make(0.1, ui, 0.2)

        # 强化选择：三音上行
        def upgrade(t, p):
            notes = (523.25, 659.25, 783.99, 1046.5)
            v = 0.0
            for i, f in enumerate(notes):
                start = i * 0.075
                if t >= start:
                    tt = t - start
                    v += math.sin(2 * math.pi * f * tt) * env(tt, 0.42, 0.004, 2.2) * 0.25
            return v

        self.sounds["upgrade"] = self._make(0.75, upgrade, 0.4)

        # 警报
        def alarm(t, p):
            d = 0.55
            pulse = 1 if int(t / 0.16) % 2 == 0 else 0
            f = 164 if pulse else 123
            return math.sin(2 * math.pi * f * t) * env(t, d, 0.005, 1.0) * pulse

        self.sounds["alarm"] = self._make(0.6, alarm, 0.36)

        def victory(t, p):
            notes = (523.25, 659.25, 783.99, 1046.5, 1318.5)
            v = 0.0
            for i, f in enumerate(notes):
                start = i * 0.12
                if t >= start:
                    tt = t - start
                    v += (math.sin(2 * math.pi * f * tt) + 0.3 * math.sin(4 * math.pi * f * tt)) * env(tt, 0.8, 0.01, 1.5) * 0.15
            return v

        self.sounds["victory"] = self._make(1.7, victory, 0.45)

        def defeat(t, p):
            d = 1.2
            f = lerp(220, 55, p)
            return math.sin(2 * math.pi * f * t) * env(t, d, 0.02, 1.5) * 0.6

        self.sounds["defeat"] = self._make(1.2, defeat, 0.4)

        # 低频氛围垫
        def ambient(t, p):
            lfo = 0.6 + 0.4 * math.sin(2 * math.pi * t / 8)
            a = math.sin(2 * math.pi * 55 * t) * 0.36
            b = math.sin(2 * math.pi * 82.5 * t + 0.7) * 0.2
            c = math.sin(2 * math.pi * 110 * t + 1.8) * 0.16
            d = math.sin(2 * math.pi * 164.8 * t + 0.3) * 0.08
            return (a + b + c + d) * lfo

        self.sounds["ambient"] = self._make(8.0, ambient, 0.4)

    # ---- playback ----------------------------------------------------------
    def play(self, name: str, volume: float = 1.0):
        if not self.ok or self.muted:
            return
        now = time.monotonic()
        if name == "shoot":
            if now - self.last_shoot < 0.065:
                return
            self.last_shoot = now
        elif name == "hit":
            if now - self.last_hit < 0.045:
                return
            self.last_hit = now
        snd = self.sounds.get(name)
        if snd is not None:
            snd.set_volume(clamp(volume, 0.0, 1.0))
            snd.play()

    def toggle(self):
        self.muted = not self.muted
        if not self.ok:
            return
        try:
            if self.muted:
                pygame.mixer.pause()
            else:
                pygame.mixer.unpause()
        except Exception:
            pass


# ─────────────────────────────────────────────────────────────────────────────
# 背景
# ─────────────────────────────────────────────────────────────────────────────

class Background:
    def __init__(self):
        self.sky = make_sky(W, H)
        self.scanlines = make_scanlines(W, H)
        self.vignette = make_vignette(W, H)
        self.sun_pos = (1006, 126)
        self.sun_glow = alpha_glow(238, (255, 159, 91), 68)
        self.sun_ray = radial_glow(320, (190, 97, 66), 0.38)
        self.t = 0.0
        rng = random.Random(42)
        self.stars = [
            {
                "x": rng.uniform(0, W),
                "y": rng.uniform(0, H * 0.7),
                "speed": rng.uniform(7, 30),
                "size": rng.choice((1, 1, 1, 2)),
                "phase": rng.uniform(0, math.tau),
                "alpha": rng.uniform(0.25, 0.9),
            }
            for _ in range(90)
        ]
        self.streaks = [
            {
                "x": rng.uniform(0, W),
                "y": rng.uniform(0, H),
                "len": rng.uniform(8, 34),
                "speed": rng.uniform(60, 170),
                "alpha": rng.uniform(0.05, 0.18),
            }
            for _ in range(26)
        ]
        self.clouds = []
        cloud_specs = [
            # (w, h, color, seed, x, y, speed, alpha)
            (620, 250, (255, 202, 174), 7, 640, 110, 8, 42),
            (500, 210, (168, 212, 234), 13, 160, 250, 13, 34),
            (720, 280, (130, 184, 215), 21, 1030, 360, 16, 30),
            (430, 180, (255, 216, 190), 31, 330, 470, 24, 32),
            (560, 230, (153, 204, 229), 40, 760, 610, 29, 26),
            (360, 160, (255, 204, 175), 52, 70, 640, 38, 24),
        ]
        for idx, (cw, ch, col, seed, x, y, speed, alpha) in enumerate(cloud_specs):
            image = make_soft_cloud(cw, ch, col, seed, blob_count=16 + (idx % 3) * 4, blur=7)
            image.set_alpha(alpha)
            self.clouds.append({
                "image": image, "x": x - cw / 2, "y": y,
                "w": cw, "h": ch, "speed": speed, "alpha": alpha,
                "phase": rng.uniform(0, math.tau), "drift": rng.uniform(3, 11),
            })
        self.haze = pygame.Surface((W, 260), pygame.SRCALPHA)
        for i in range(120):
            alpha = int(24 * (1 - abs(i - 60) / 60))
            pygame.draw.line(self.haze, (15, 34, 48, alpha), (0, i * 2), (W, i * 2), 2)

    def update(self, dt: float, speed_factor: float = 1.0):
        self.t += dt
        for star in self.stars:
            star["y"] += star["speed"] * dt * speed_factor
            if star["y"] > H * 0.72:
                star["y"] = -2
                star["x"] = random.uniform(0, W)
        for streak in self.streaks:
            streak["y"] += streak["speed"] * dt * speed_factor
            if streak["y"] - streak["len"] > H:
                streak["y"] = -streak["len"]
                streak["x"] = random.uniform(0, W)
        for cloud in self.clouds:
            cloud["y"] += cloud["speed"] * dt * speed_factor
            cloud["x"] += math.sin(self.t * 0.05 + cloud["phase"]) * cloud["drift"] * dt
            if cloud["y"] > H + 80:
                cloud["y"] = -cloud["h"] - random.uniform(40, 220)
                cloud["x"] = random.uniform(-cloud["w"] * 0.25, W - cloud["w"] * 0.5)

    def draw(self, target: pygame.Surface):
        target.blit(self.sky, (0, 0))
        # 太阳光晕
        sx, sy = self.sun_pos
        additive_blit(target, self.sun_ray, (sx, sy))
        target.blit(self.sun_glow, (sx - self.sun_glow.get_width() // 2,
                                    sy - self.sun_glow.get_height() // 2))
        pygame.draw.circle(target, (255, 198, 146), self.sun_pos, 36)
        pygame.draw.circle(target, (255, 222, 174), (sx - 7, sy - 6), 24)
        # 光带
        band = pygame.Surface((W, 5), pygame.SRCALPHA)
        band.fill((255, 180, 120, 12))
        target.blit(band, (0, sy))
        # 星与速度线
        for star in self.stars:
            a = star["alpha"] * (0.65 + 0.35 * math.sin(self.t * 1.7 + star["phase"]))
            c = int(180 * a)
            if star["size"] == 1:
                target.set_at((int(star["x"]) % W, int(star["y"]) % H), (c + 20, c + 40, c + 55))
            else:
                pygame.draw.circle(target, (c + 20, c + 45, c + 60), (int(star["x"]), int(star["y"])), 2)
        for streak in self.streaks:
            c = int(90 * streak["alpha"])
            pygame.draw.line(target, (c, c + 15, c + 25),
                             (streak["x"], streak["y"]),
                             (streak["x"], streak["y"] - streak["len"]), 1)
        # 云层
        for cloud in self.clouds:
            target.blit(cloud["image"], (int(cloud["x"]), int(cloud["y"])))
        # 地平线雾
        target.blit(self.haze, (0, H - 180))


# ─────────────────────────────────────────────────────────────────────────────
# 程序化飞机贴图
# ─────────────────────────────────────────────────────────────────────────────

def _poly(surf, color, pts, width=0):
    pts = [(int(x), int(y)) for x, y in pts]
    pygame.draw.polygon(surf, color, pts)
    if width:
        pygame.draw.lines(surf, color, True, pts, width)


def make_player_sprite() -> pygame.Surface:
    S = 3
    w, h = 100, 112
    surf = pygame.Surface((w * S, h * S), pygame.SRCALPHA)
    cx, cy = w * S // 2, 53 * S

    def p(points):
        return [(cx + x * S, cy + y * S) for x, y in points]

    # 尾喷口外壳
    _poly(surf, (10, 25, 37), p([(-14, 18), (-8, 18), (-7, 33), (-13, 35)]))
    _poly(surf, (10, 25, 37), p([(14, 18), (8, 18), (7, 33), (13, 35)]))
    # 后掠翼
    wing = p([
        (0, -8), (7, -1), (39, 20), (40, 27), (13, 20), (9, 32), (5, 36),
        (-5, 36), (-9, 32), (-13, 20), (-40, 27), (-39, 20), (-7, -1),
    ])
    pygame.draw.polygon(surf, (11, 31, 47), wing)
    pygame.draw.lines(surf, (32, 95, 118), True, wing, max(1, int(1.2 * S)))
    # 翼面高光
    for sx in (-1, 1):
        pts = p([(sx * 7, 1), (sx * 34, 22), (sx * 17, 21)])
        pygame.draw.lines(surf, (41, 120, 145), True, pts, max(1, int(1.0 * S)))
    # 翼尖灯
    pygame.draw.circle(surf, AMBER, (int(cx - 36 * S), int(cy + 23 * S)), 2 * S)
    pygame.draw.circle(surf, (255, 96, 104), (int(cx + 36 * S), int(cy + 23 * S)), 2 * S)
    # 机身
    body = p([
        (0, -43), (5, -27), (7, -8), (7, 25), (4, 37), (-4, 37), (-7, 25),
        (-7, -8), (-5, -27),
    ])
    pygame.draw.polygon(surf, (23, 57, 76), body)
    pygame.draw.lines(surf, (102, 227, 242), True, body, max(1, int(1.2 * S)))
    # 中央脊线
    pygame.draw.line(surf, (42, 112, 136), (int(cx), int(cy - 30 * S)),
                     (int(cx), int(cy + 32 * S)), max(1, int(1.0 * S)))
    # 座舱
    pygame.draw.ellipse(surf, (8, 38, 52), (int(cx - 7 * S), int(cy - 28 * S), 14 * S, 25 * S))
    pygame.draw.ellipse(surf, (55, 195, 219), (int(cx - 5 * S), int(cy - 24 * S), 10 * S, 19 * S))
    pygame.draw.ellipse(surf, (190, 252, 255), (int(cx - 3 * S), int(cy - 22 * S), 4 * S, 8 * S))
    # 机翼前缘青色细线
    for sx in (-1, 1):
        pygame.draw.line(surf, (116, 236, 250),
                         (int(cx + sx * 7 * S), int(cy - 2 * S)),
                         (int(cx + sx * 30 * S), int(cy + 19 * S)), max(1, S))
    # 小翼与尾鳍
    _poly(surf, (22, 63, 82), p([(-4, 12), (-14, 36), (-8, 37), (-2, 20)]))
    _poly(surf, (22, 63, 82), p([(4, 12), (14, 36), (8, 37), (2, 20)]))
    pygame.draw.line(surf, (52, 139, 163), (int(cx - 10 * S), int(cy + 34 * S)),
                     (int(cx - 5 * S), int(cy + 18 * S)), max(1, S))
    pygame.draw.line(surf, (52, 139, 163), (int(cx + 10 * S), int(cy + 34 * S)),
                     (int(cx + 5 * S), int(cy + 18 * S)), max(1, S))
    # 机头高光
    pygame.draw.line(surf, (205, 250, 255), (int(cx), int(cy - 40 * S)),
                     (int(cx), int(cy - 30 * S)), max(1, S))
    return pygame.transform.smoothscale(surf, (w, h))


def make_shield_sprite() -> pygame.Surface:
    surf = pygame.Surface((120, 120), pygame.SRCALPHA)
    center = (60, 60)
    for r, a, wgt in ((46, 70, 2), (50, 35, 1), (42, 28, 1)):
        for k in range(4):
            start = -math.pi / 2 + k * math.pi / 2 + 0.18
            end = start + math.pi / 2 - 0.36
            steps = 24
            pts = [(center[0] + math.cos(lerp(start, end, i / steps)) * r,
                    center[1] + math.sin(lerp(start, end, i / steps)) * r) for i in range(steps + 1)]
            pygame.draw.lines(surf, (*CYAN, a), False, pts, wgt)
    return surf


def make_drone_sprite() -> pygame.Surface:
    S = 3
    w, h = 48, 46
    surf = pygame.Surface((w * S, h * S), pygame.SRCALPHA)
    cx, cy = w * S // 2, h * S // 2
    def p(points):
        return [(cx + x * S, cy + y * S) for x, y in points]
    body = p([(0, 20), (8, 8), (20, -8), (13, -12), (5, -4), (0, -13),
              (-5, -4), (-13, -12), (-20, -8), (-8, 8)])
    pygame.draw.polygon(surf, (48, 20, 30), body)
    pygame.draw.lines(surf, (255, 111, 94), True, body, max(1, S))
    pygame.draw.line(surf, (255, 169, 110), (int(cx), int(cy - 9 * S)),
                     (int(cx), int(cy + 14 * S)), max(1, S))
    pygame.draw.circle(surf, (255, 90, 75), (int(cx), int(cy - 8 * S)), 4 * S)
    pygame.draw.circle(surf, (255, 221, 166), (int(cx), int(cy - 8 * S)), 2 * S)
    pygame.draw.line(surf, (255, 155, 128), (int(cx - 18 * S), int(cy - 8 * S)),
                     (int(cx - 8 * S), int(cy - 2 * S)), max(1, S))
    pygame.draw.line(surf, (255, 155, 128), (int(cx + 18 * S), int(cy - 8 * S)),
                     (int(cx + 8 * S), int(cy - 2 * S)), max(1, S))
    return pygame.transform.smoothscale(surf, (w, h))


def make_interceptor_sprite() -> pygame.Surface:
    S = 3
    w, h = 42, 56
    surf = pygame.Surface((w * S, h * S), pygame.SRCALPHA)
    cx, cy = w * S // 2, h * S // 2
    def p(points):
        return [(cx + x * S, cy + y * S) for x, y in points]
    body = p([(0, -25), (5, -12), (8, 4), (17, 15), (18, 21), (6, 15),
              (4, 22), (-4, 22), (-6, 15), (-18, 21), (-17, 15), (-8, 4), (-5, -12)])
    pygame.draw.polygon(surf, (55, 20, 34), body)
    pygame.draw.lines(surf, (255, 102, 126), True, body, max(1, S))
    pygame.draw.line(surf, (255, 175, 127), (int(cx), int(cy - 19 * S)),
                     (int(cx), int(cy + 11 * S)), max(1, S))
    pygame.draw.ellipse(surf, (255, 165, 116), (int(cx - 3 * S), int(cy - 15 * S), 6 * S, 10 * S))
    pygame.draw.line(surf, (255, 84, 103), (int(cx - 15 * S), int(cy + 10 * S)),
                     (int(cx - 17 * S), int(cy + 17 * S)), max(1, 2 * S))
    pygame.draw.line(surf, (255, 84, 103), (int(cx + 15 * S), int(cy + 10 * S)),
                     (int(cx + 17 * S), int(cy + 17 * S)), max(1, 2 * S))
    return pygame.transform.smoothscale(surf, (w, h))


def make_gunner_sprite() -> pygame.Surface:
    S = 3
    w, h = 88, 70
    surf = pygame.Surface((w * S, h * S), pygame.SRCALPHA)
    cx, cy = w * S // 2, h * S // 2
    def p(points):
        return [(cx + x * S, cy + y * S) for x, y in points]
    body = p([(0, 30), (10, 18), (34, 22), (43, 8), (37, -14), (14, -19),
              (7, -9), (0, -22), (-7, -9), (-14, -19), (-37, -14), (-43, 8),
              (-34, 22), (-10, 18)])
    pygame.draw.polygon(surf, (43, 28, 34), body)
    pygame.draw.lines(surf, (255, 133, 102), True, body, max(1, S))
    pygame.draw.polygon(surf, (63, 38, 43), p([(0, 24), (8, 8), (5, -12), (-5, -12), (-8, 8)]))
    pygame.draw.line(surf, (255, 188, 127), (int(cx), int(cy - 15 * S)),
                     (int(cx), int(cy + 17 * S)), max(1, int(1.1 * S)))
    # 双炮舱
    for sx in (-1, 1):
        pygame.draw.circle(surf, (24, 19, 26), (int(cx + sx * 28 * S), int(cy + 6 * S)), 8 * S)
        pygame.draw.circle(surf, (255, 121, 86), (int(cx + sx * 28 * S), int(cy + 6 * S)), 3 * S)
        pygame.draw.line(surf, (255, 166, 114),
                         (int(cx + sx * 28 * S), int(cy + 12 * S)),
                         (int(cx + sx * 23 * S), int(cy + 30 * S)), max(1, 2 * S))
    pygame.draw.ellipse(surf, (255, 181, 120), (int(cx - 5 * S), int(cy - 10 * S), 10 * S, 7 * S))
    return pygame.transform.smoothscale(surf, (w, h))


def make_splitter_sprite() -> pygame.Surface:
    S = 3
    w, h = 64, 64
    surf = pygame.Surface((w * S, h * S), pygame.SRCALPHA)
    cx, cy = w * S // 2, h * S // 2
    for k in range(6):
        a = -math.pi / 2 + k * math.tau / 6
        pts = [
            (cx + math.cos(a) * 26 * S, cy + math.sin(a) * 26 * S),
            (cx + math.cos(a + 0.34) * 12 * S, cy + math.sin(a + 0.34) * 12 * S),
            (cx + math.cos(a - 0.34) * 12 * S, cy + math.sin(a - 0.34) * 12 * S),
        ]
        pygame.draw.polygon(surf, (47, 27, 50), pts)
        pygame.draw.lines(surf, (188, 119, 241), True, pts, max(1, S))
    pygame.draw.circle(surf, (32, 20, 38), (int(cx), int(cy)), 16 * S)
    pygame.draw.circle(surf, (216, 116, 250), (int(cx), int(cy)), 10 * S)
    pygame.draw.circle(surf, (255, 217, 255), (int(cx), int(cy)), 4 * S)
    for k in range(3):
        a = k * math.tau / 3
        pygame.draw.line(surf, (255, 113, 202),
                         (int(cx + math.cos(a) * 6 * S), int(cy + math.sin(a) * 6 * S)),
                         (int(cx + math.cos(a) * 24 * S), int(cy + math.sin(a) * 24 * S)), max(1, S))
    return pygame.transform.smoothscale(surf, (w, h))


def make_shard_sprite() -> pygame.Surface:
    S = 4
    w, h = 28, 34
    surf = pygame.Surface((w * S, h * S), pygame.SRCALPHA)
    cx, cy = w * S // 2, h * S // 2
    pts = [(cx, cy - 14 * S), (cx + 11 * S, cy + 6 * S), (cx, cy + 14 * S),
           (cx - 11 * S, cy + 6 * S)]
    pygame.draw.polygon(surf, (54, 28, 61), pts)
    pygame.draw.lines(surf, (218, 126, 248), True, pts, max(1, S))
    pygame.draw.circle(surf, (255, 132, 214), (int(cx), int(cy)), 3 * S)
    return pygame.transform.smoothscale(surf, (w, h))


def make_boss_sprite() -> pygame.Surface:
    S = 2
    w, h = 420, 286
    surf = pygame.Surface((w * S, h * S), pygame.SRCALPHA)
    cx, cy = w * S // 2, h * S // 2

    def p(points):
        return [(cx + x * S, cy + y * S) for x, y in points]

    # 尾翼与后方结构
    _poly(surf, (26, 18, 24), p([
        (-58, -78), (-106, -36), (-154, -12), (-146, 8), (-92, -2), (-48, -30),
        (48, -30), (92, -2), (154, 8), (146, -12), (106, -36), (58, -78),
    ]))
    pygame.draw.lines(surf, (95, 50, 58), True, p([
        (-58, -78), (-106, -36), (-154, -12), (-146, 8), (-92, -2), (-48, -30),
        (48, -30), (92, -2), (154, 8), (146, -12), (106, -36), (58, -78),
    ]), max(1, S))
    # 主翼
    main = p([
        (-34, -8), (-142, 30), (-188, 65), (-174, 82), (-105, 72), (-58, 57),
        (-28, 61), (-18, 104), (0, 134), (18, 104), (28, 61), (58, 57),
        (105, 72), (174, 82), (188, 65), (142, 30), (34, -8),
    ])
    pygame.draw.polygon(surf, (37, 25, 33), main)
    pygame.draw.lines(surf, (159, 67, 73), True, main, max(1, 2 * S))
    # 翼面装甲板
    for sx in (-1, 1):
        panel = p([
            (sx * 42, 2), (sx * 132, 40), (sx * 162, 65), (sx * 112, 61),
            (sx * 64, 49), (sx * 42, 38),
        ])
        pygame.draw.polygon(surf, (52, 31, 39), panel)
        pygame.draw.lines(surf, (206, 85, 88), True, panel, max(1, S))
        # 翼尖灯
        pygame.draw.circle(surf, (255, 72, 88), (int(cx + sx * 164 * S), int(cy + 64 * S)), 6 * S)
        pygame.draw.circle(surf, (255, 209, 159), (int(cx + sx * 164 * S), int(cy + 64 * S)), 2 * S)
        # 警示条
        for k in range(3):
            x0 = sx * (90 + k * 14)
            pygame.draw.line(surf, (211, 143, 82), (int(cx + x0 * S), int(cy + 45 * S)),
                             (int(cx + (x0 + sx * 5) * S), int(cy + 58 * S)), max(1, 2 * S))
    # 中央舰体
    hull = p([
        (0, -108), (26, -82), (44, -38), (44, 26), (68, 58), (48, 96),
        (25, 128), (0, 146), (-25, 128), (-48, 96), (-68, 58), (-44, 26),
        (-44, -38), (-26, -82),
    ])
    pygame.draw.polygon(surf, (24, 21, 29), hull)
    pygame.draw.lines(surf, (184, 82, 83), True, hull, max(1, 2 * S))
    pygame.draw.polygon(surf, (43, 34, 43), p([
        (0, -92), (18, -60), (22, 10), (10, 82), (0, 110), (-10, 82), (-22, 10), (-18, -60),
    ]))
    pygame.draw.lines(surf, (232, 102, 94), True, p([
        (0, -92), (18, -60), (22, 10), (10, 82), (0, 110), (-10, 82), (-22, 10), (-18, -60),
    ]), max(1, S))
    # 核心
    pygame.draw.circle(surf, (64, 24, 32), (int(cx), int(cy + 14 * S)), 28 * S)
    pygame.draw.circle(surf, (224, 64, 72), (int(cx), int(cy + 14 * S)), 18 * S)
    pygame.draw.circle(surf, (255, 151, 102), (int(cx), int(cy + 14 * S)), 10 * S)
    pygame.draw.circle(surf, (255, 244, 207), (int(cx), int(cy + 14 * S)), 4 * S)
    # 炮塔
    for sx in (-1, 1):
        tx, ty = sx * 88, 30
        pygame.draw.circle(surf, (21, 17, 23), (int(cx + tx * S), int(cy + ty * S)), 17 * S)
        pygame.draw.circle(surf, (101, 55, 57), (int(cx + tx * S), int(cy + ty * S)), 13 * S, max(1, 2 * S))
        pygame.draw.rect(surf, (19, 16, 21), (int(cx + (tx - 6) * S), int(cy + (ty + 8) * S),
                                              12 * S, 26 * S))
        pygame.draw.rect(surf, (233, 117, 91), (int(cx + (tx - 3) * S), int(cy + (ty + 8) * S),
                                                6 * S, 22 * S), max(1, S))
    # 舰首纹路
    for i in range(4):
        y = 74 + i * 11
        pygame.draw.line(surf, (113, 51, 57), (int(cx - 22 * S), int(cy + y * S)),
                         (int(cx + 22 * S), int(cy + y * S)), max(1, S))
    # 尾部引擎
    for sx in (-1, 1):
        pygame.draw.rect(surf, (12, 12, 17), (int(cx + sx * 26 * S - 9 * S),
                                               int(cy - 108 * S), 18 * S, 20 * S))
        pygame.draw.circle(surf, (86, 211, 242), (int(cx + sx * 26 * S), int(cy - 91 * S)), 7 * S)
        pygame.draw.circle(surf, (220, 252, 255), (int(cx + sx * 26 * S), int(cy - 91 * S)), 3 * S)
    return pygame.transform.smoothscale(surf, (w, h))


# ─────────────────────────────────────────────────────────────────────────────
# 游戏实体
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class Player:
    x: float = W / 2
    y: float = H * 0.72
    vx: float = 0.0
    vy: float = 0.0
    bank: float = 0.0
    r: float = 7.5
    hp: float = 100.0
    max_hp: float = 100.0
    shield: float = 0.0
    shield_max: float = 0.0
    shield_delay: float = 0.0
    fire_timer: float = 0.0
    fire_interval: float = 0.155
    damage: float = 7.5
    bullet_count: int = 1
    pierce: int = 0
    crit: float = 0.05
    crit_mult: float = 2.0
    bomb_cd: float = 0.0
    bomb_cd_max: float = 9.0
    bomb_damage: float = 70.0
    missile_level: int = 0
    missile_timer: float = 2.0
    missile_interval: float = 2.6
    missile_damage: float = 20.0
    kill_heal: float = 0.0
    drop_bonus: float = 0.0
    pickup_radius: float = 88.0
    pickup_power: float = 0.0
    invuln: float = 0.0
    trail_timer: float = 0.0
    alive: bool = True


@dataclass
class Enemy:
    kind: str
    x: float
    y: float
    hp: float
    max_hp: float
    r: float
    speed: float
    score: int
    base_x: float = 0.0
    target_y: float = 150.0
    t: float = 0.0
    fire_timer: float = 0.0
    fan_timer: float = 2.5
    ring_timer: float = 5.5
    escort_timer: float = 4.0
    angle: float = math.pi / 2
    vx: float = 0.0
    vy: float = 0.0
    phase: float = 0.0
    flash: float = 0.0
    dead: bool = False
    is_boss: bool = False
    name: str = ""
    phase2: bool = False
    trail_timer: float = 0.0


@dataclass
class Bullet:
    x: float
    y: float
    vx: float
    vy: float
    r: float
    damage: float
    color: tuple
    kind: str = "bolt"
    life: float = 4.0
    pierce: int = 0
    homing: bool = False
    target: Enemy | None = None
    speed: float = 0.0
    turn: float = 0.0
    trail_timer: float = 0.0
    dead: bool = False
    hit: set = field(default_factory=set)


@dataclass
class Pickup:
    x: float
    y: float
    kind: str
    t: float = 0.0
    vy: float = 42.0
    dead: bool = False


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    size: float
    color: tuple
    kind: str = "spark"
    drag: float = 1.8
    gravity: float = 0.0
    glow: bool = False


@dataclass
class Ring:
    x: float
    y: float
    r0: float
    r1: float
    dur: float
    color: tuple
    width: int = 2
    life: float = 0.0


@dataclass
class FloatText:
    x: float
    y: float
    text: str
    color: tuple
    dur: float = 1.0
    life: float = 0.0
    size: int = 11
    vy: float = -26.0


@dataclass
class Card:
    data: dict
    level: int


# ─────────────────────────────────────────────────────────────────────────────
# 强化定义
# ─────────────────────────────────────────────────────────────────────────────

UPGRADES = [
    {
        "id": "damage", "name": "火力校准", "en": "CALIBRATED FIREPOWER",
        "rarity": "common", "weight": 10, "max": 6,
        "desc": "机炮伤害 +30%。简单、可靠，把敌机撕成两半。",
        "icon": "damage",
    },
    {
        "id": "rate", "name": "高速机炮", "en": "RAPID CANNON",
        "rarity": "common", "weight": 9, "max": 6,
        "desc": "射速 +18%。扳机不需要休息。",
        "icon": "rate",
    },
    {
        "id": "spread", "name": "三叉火线", "en": "TRIDENT ARRAY",
        "rarity": "rare", "weight": 6, "max": 4,
        "desc": "每轮额外发射 1 枚子弹，弹道呈扇形展开。",
        "icon": "spread",
    },
    {
        "id": "pierce", "name": "穿甲弹芯", "en": "PIERCING CORE",
        "rarity": "rare", "weight": 6, "max": 4,
        "desc": "子弹可额外穿透 1 个目标，伤害 +10%。",
        "icon": "pierce",
    },
    {
        "id": "armor", "name": "复合装甲", "en": "COMPOSITE ARMOR",
        "rarity": "common", "weight": 9, "max": 6,
        "desc": "最大装甲 +30，并立即修复 30 点。",
        "icon": "armor",
    },
    {
        "id": "shield", "name": "能量护盾", "en": "ENERGY BARRIER",
        "rarity": "rare", "weight": 6, "max": 4,
        "desc": "获得 35 点会自动回充的能量护盾。",
        "icon": "shield",
    },
    {
        "id": "repair", "name": "紧急维修", "en": "FIELD REPAIR",
        "rarity": "common", "weight": 8, "max": 99,
        "desc": "立即修复 45% 最大装甲。活下去才有输出。",
        "icon": "repair",
    },
    {
        "id": "missile", "name": "追踪导弹", "en": "SEEKER PODS",
        "rarity": "epic", "weight": 4, "max": 4,
        "desc": "每 2.6 秒发射 2 枚自动追踪导弹，升级可提速。",
        "icon": "missile",
    },
    {
        "id": "bomb", "name": "脉冲扩容", "en": "PULSE OVERDRIVE",
        "rarity": "common", "weight": 8, "max": 4,
        "desc": "脉冲炸弹冷却 -18%，伤害 +40。",
        "icon": "bomb",
    },
    {
        "id": "crit", "name": "暴击核心", "en": "CRITICAL MATRIX",
        "rarity": "rare", "weight": 6, "max": 4,
        "desc": "暴击率 +12%，暴击造成 2 倍伤害。",
        "icon": "crit",
    },
    {
        "id": "nanite", "name": "纳米修复", "en": "NANITE SWARM",
        "rarity": "rare", "weight": 5, "max": 4,
        "desc": "每次击落回复 1.5 装甲，维修包掉落率提升。",
        "icon": "nanite",
    },
    {
        "id": "magnet", "name": "引力回收", "en": "GRAVITY COLLECTOR",
        "rarity": "common", "weight": 7, "max": 3,
        "desc": "拾取范围 +80，维修包效果 +25%。",
        "icon": "magnet",
    },
]


# ─────────────────────────────────────────────────────────────────────────────
# 游戏本体
# ─────────────────────────────────────────────────────────────────────────────

class Game:
    def __init__(self, audio_enabled: bool = True):
        self.canvas = pygame.Surface((W, H)).convert()
        self.world = pygame.Surface((W, H)).convert()
        self.bg = Background()
        self.audio = Audio(audio_enabled)
        self.best = load_best()

        # 贴图
        self.player_sprite = make_player_sprite()
        self.shield_sprite = make_shield_sprite()
        self.sprites = {
            "drone": make_drone_sprite(),
            "interceptor": make_interceptor_sprite(),
            "gunner": make_gunner_sprite(),
            "splitter": make_splitter_sprite(),
            "shard": make_shard_sprite(),
            "boss": make_boss_sprite(),
        }
        self.title_logo = self._make_title_logo()

        # 状态
        self.mode = "title"
        self.t = 0.0
        self.ui_time = 0.0
        self.title_time = 0.0
        self.run_time = 0.0
        self.score = 0
        self.kills = 0
        self.wave = 0
        self.upgrades: dict[str, int] = {}
        self.player: Player | None = None
        self.enemies: list[Enemy] = []
        self.friendly: list[Bullet] = []
        self.hostile: list[Bullet] = []
        self.pickups: list[Pickup] = []
        self.particles: list[Particle] = []
        self.rings: list[Ring] = []
        self.texts: list[FloatText] = []
        self.toasts: list[dict] = []
        self.boss: Enemy | None = None
        self.wave_elapsed = 0.0
        self.wave_duration = 0.0
        self.spawn_timer = 0.0
        self.boss_spawned = False
        self.boss_defeated = False
        self.clear_scheduled = False
        self.clear_timer = -1.0
        self.banner: dict | None = None
        self.flash_alpha = 0.0
        self.flash_color = (255, 255, 255)
        self.shake = 0.0
        self.death_timer = 0.0
        self.death_next_burst = 0.0
        self.new_record = False
        self.end_reason = ""

        # 鼠标与输入
        self.mouse = (W / 2, H / 2)
        self.mouse_inside = True
        self.aim_enabled = True
        self.aim_x = W / 2
        self.aim_y = H * 0.72

        # 强化界面
        self.cards: list[Card] = []
        self.card_rects: list[pygame.Rect] = []
        self.upgrade_anim = 0.0
        self.upgrade_locked = False

        # 按钮
        self.start_rect = pygame.Rect(W // 2 - 126, 480, 252, 62)
        self.sound_rect = pygame.Rect(W - 84, 20, 34, 34)
        self.pause_rect = pygame.Rect(W - 46, 20, 34, 34)
        self.resume_rect = pygame.Rect(W // 2 - 105, 410, 210, 54)
        self.quit_rect = pygame.Rect(W // 2 - 90, 482, 180, 34)
        self.restart_rect = pygame.Rect(W // 2 - 126, 532, 252, 60)
        self.home_rect = pygame.Rect(W // 2 - 80, 604, 160, 30)

        # 给标题页做一张柔和光斑，避免每帧重建
        self.title_aura = alpha_glow(330, (40, 150, 174), 30)
        self._last_hover = None

    # ---- 基础 -------------------------------------------------------------
    def _make_title_logo(self) -> pygame.Surface:
        base = TYPO.render("苍穹猎手", 84, WHITE, cn=True, bold=True, spacing=8)
        pad = 34
        surf = pygame.Surface((base.get_width() + pad * 2, base.get_height() + pad * 2),
                              pygame.SRCALPHA)
        glow = base.copy()
        glow.fill((38, 178, 210, 255), special_flags=pygame.BLEND_RGBA_MULT)
        glow.set_alpha(90)
        for ox, oy in ((-4, 0), (4, 0), (0, -4), (0, 4), (-3, -3), (3, 3), (-3, 3), (3, -3)):
            surf.blit(glow, (pad + ox, pad + oy))
        surf.blit(base, (pad, pad))
        return surf

    def reset_input_aim(self):
        if self.player:
            self.aim_x = self.player.x
            self.aim_y = self.player.y

    def set_mouse(self, pos, inside: bool = True):
        self.mouse = (float(pos[0]), float(pos[1]))
        self.mouse_inside = inside
        if not inside or self.player is None:
            return
        if not self.aim_enabled:
            self.aim_enabled = True
            return
        self.aim_x = clamp(self.mouse[0], 20, W - 20)
        self.aim_y = clamp(self.mouse[1], 48, H - 28)

    def set_aim_enabled(self, enabled: bool):
        self.aim_enabled = enabled
        if enabled and self.player:
            self.aim_x = clamp(self.mouse[0], 20, W - 20)
            self.aim_y = clamp(self.mouse[1], 48, H - 28)

    def is_hover(self, rect: pygame.Rect) -> bool:
        return rect.collidepoint(self.mouse) and self.mouse_inside

    # ---- 按钮与事件 -------------------------------------------------------
    def handle_click(self, pos):
        if not self.mouse_inside:
            return
        pos = (int(pos[0]), int(pos[1]))
        # 音效按钮在标题、战斗和暂停页可用
        if self.mode in ("title", "playing", "paused") and self.sound_rect.collidepoint(pos):
            self.audio.toggle()
            self.audio.play("ui")
            return
        if self.mode == "title":
            if self.start_rect.collidepoint(pos):
                self.audio.play("ui")
                self.start_run()
        elif self.mode == "playing":
            if self.pause_rect.collidepoint(pos):
                self.pause_game()
                return
            if not self.sound_rect.collidepoint(pos):
                self.fire_bomb()
        elif self.mode == "upgrade":
            for rect, card in zip(self.card_rects, self.cards):
                if rect.collidepoint(pos):
                    self.choose_upgrade(card)
                    break
        elif self.mode == "paused":
            if self.resume_rect.collidepoint(pos):
                self.resume_game()
            elif self.quit_rect.collidepoint(pos):
                self.return_to_title()
        elif self.mode in ("gameover", "victory"):
            if self.restart_rect.collidepoint(pos):
                self.audio.play("ui")
                self.start_run()
            elif self.home_rect.collidepoint(pos):
                self.audio.play("ui")
                self.return_to_title()

    def pause_game(self):
        if self.mode != "playing":
            return
        self.mode = "paused"
        self.audio.play("ui")

    def resume_game(self):
        if self.mode != "paused":
            return
        self.mode = "playing"
        self.audio.play("ui")
        self.aim_enabled = False
        self.player.invuln = max(self.player.invuln, 0.4)

    def focus_lost(self):
        if self.mode == "playing":
            self.pause_game()

    # ---- 开局 / 波次 ------------------------------------------------------
    def start_run(self):
        self.mode = "playing"
        self.t = 0.0
        self.run_time = 0.0
        self.score = 0
        self.kills = 0
        self.wave = 0
        self.upgrades = {}
        self.player = Player(x=W / 2, y=H * 0.72)
        self.aim_x = self.player.x
        self.aim_y = self.player.y
        self.aim_enabled = False
        self.enemies = []
        self.friendly = []
        self.hostile = []
        self.pickups = []
        self.particles = []
        self.rings = []
        self.texts = []
        self.toasts = []
        self.boss = None
        self.banner = None
        self.flash_alpha = 0.0
        self.shake = 0.0
        self.cards = []
        self.card_rects = []
        self.clear_scheduled = False
        self.clear_timer = -1.0
        self.start_next_wave()

    def start_next_wave(self):
        self.wave += 1
        if self.wave > TOTAL_WAVES:
            self.end_run(True)
            return
        self.mode = "playing"
        self.wave_elapsed = 0.0
        self.boss_spawned = False
        self.boss_defeated = False
        self.boss = None
        self.clear_scheduled = False
        self.clear_timer = -1.0
        self.enemies = []
        self.hostile = []
        self.friendly = []
        self.pickups = []
        self.spawn_timer = 1.3
        self.wave_duration = 0.0 if self.wave in (4, 8) else 18 + self.wave * 2
        self.banner = {
            "title": f"第 {self.wave} 波",
            "sub": WAVE_SUBTITLE[self.wave],
            "en": f"WAVE {self.wave:02d} / {TOTAL_WAVES:02d}",
            "t": 0.0,
            "dur": 2.7,
            "boss": self.wave in (4, 8),
        }
        if self.player:
            self.player.bomb_cd = 0.0
            self.player.invuln = max(self.player.invuln, 1.0)
            self.player.fire_timer = 0.0
        self.aim_enabled = False
        self.audio.play("alarm" if self.wave in (4, 8) else "ui")
        if self.wave == 1:
            self.toast("移动鼠标 · 自动开火 · 左键脉冲", CYAN, 3.0)

    def finish_wave(self):
        if self.mode != "playing":
            return
        if self.player:
            self.player.hp = min(self.player.max_hp, self.player.hp + 8)
        if self.wave >= TOTAL_WAVES:
            self.end_run(True)
        else:
            self.open_upgrade()

    def open_upgrade(self):
        self.mode = "upgrade"
        self.audio.play("upgrade")
        self.upgrade_anim = 0.0
        self.upgrade_locked = False
        self.cards = self.roll_cards()
        self.card_rects = self.layout_cards()
        self.aim_enabled = False
        self.toasts.clear()

    def layout_cards(self):
        card_w, card_h, gap = 266, 310, 18
        total = card_w * 3 + gap * 2
        x0 = (W - total) // 2
        y = 248
        return [pygame.Rect(x0 + i * (card_w + gap), y, card_w, card_h) for i in range(3)]

    def roll_cards(self) -> list[Card]:
        pool = []
        weights = []
        low_hp = self.player and self.player.hp / self.player.max_hp < 0.4
        for up in UPGRADES:
            level = self.upgrades.get(up["id"], 0)
            if level >= up["max"]:
                continue
            w = float(up["weight"])
            if low_hp and up["id"] in ("repair", "armor", "shield"):
                w *= 2.2
            if up["id"] == "repair" and self.player and self.player.hp >= self.player.max_hp * 0.92:
                w *= 0.35
            pool.append(up)
            weights.append(w)
        selected = []
        used = set()
        for _ in range(3):
            candidates = [(i, u) for i, u in enumerate(pool) if u["id"] not in used]
            if not candidates:
                break
            ws = [weights[i] for i, _ in candidates]
            chosen_i = random.choices(candidates, weights=ws, k=1)[0][0]
            up = pool[chosen_i]
            used.add(up["id"])
            selected.append(Card(up, self.upgrades.get(up["id"], 0)))
        return selected

    def choose_upgrade(self, card: Card):
        if self.upgrade_locked:
            return
        self.upgrade_locked = True
        self.apply_upgrade(card.data["id"])
        self.audio.play("ui")
        self.toast(f"强化已装配 · {card.data['name']}", RARITY_COLOR[card.data["rarity"]])
        self.cards = []
        self.card_rects = []
        self.start_next_wave()

    def apply_upgrade(self, up_id: str):
        p = self.player
        if p is None:
            return
        self.upgrades[up_id] = self.upgrades.get(up_id, 0) + 1
        if up_id == "damage":
            p.damage *= 1.30
        elif up_id == "rate":
            p.fire_interval = max(0.066, p.fire_interval * 0.84)
        elif up_id == "spread":
            p.bullet_count = min(4, p.bullet_count + 1)
        elif up_id == "pierce":
            p.pierce += 1
            p.damage *= 1.10
        elif up_id == "armor":
            p.max_hp += 30
            p.hp = min(p.max_hp, p.hp + 30)
        elif up_id == "shield":
            p.shield_max += 35
            p.shield = p.shield_max
            p.shield_delay = 0
        elif up_id == "repair":
            p.hp = min(p.max_hp, p.hp + p.max_hp * 0.45)
        elif up_id == "missile":
            p.missile_level += 1
            p.missile_interval = max(1.2, 2.6 - 0.3 * (p.missile_level - 1))
            p.missile_damage = 20 + 8 * p.missile_level
            p.missile_timer = min(p.missile_timer, 0.7)
        elif up_id == "bomb":
            p.bomb_cd_max = max(5.0, p.bomb_cd_max * 0.82)
            p.bomb_damage += 40
        elif up_id == "crit":
            p.crit = min(0.75, p.crit + 0.12)
        elif up_id == "nanite":
            p.kill_heal += 1.5
            p.drop_bonus += 0.04
        elif up_id == "magnet":
            p.pickup_radius += 80
            p.pickup_power += 0.25

    # ---- 更新 -------------------------------------------------------------
    def update(self, dt: float):
        dt = clamp(dt, 0.0, 0.05)
        self.t += dt
        self.ui_time += dt
        self.title_time += dt if self.mode == "title" else 0.0
        if self.mode == "upgrade":
            self.upgrade_anim += dt
        self._update_toasts(dt)
        if self.banner:
            self.banner["t"] += dt
            if self.banner["t"] > self.banner["dur"]:
                self.banner = None
        if self.mode == "playing":
            self._update_playing(dt)
        elif self.mode == "dying":
            self._update_dying(dt)
        elif self.mode == "title":
            self.bg.update(dt, 0.55)
            self._update_particles(dt)
            self._update_rings(dt)
        elif self.mode in ("gameover", "victory"):
            self.bg.update(dt, 0.22)
            self._update_particles(dt)
            self._update_rings(dt)
        self.flash_alpha = max(0.0, self.flash_alpha - dt * (520 if self.mode == "playing" else 260))
        self.shake = max(0.0, self.shake - dt * 28)

    def _update_playing(self, dt: float):
        self.run_time += dt
        self.bg.update(dt, 1.0 + min(0.24, self.wave * 0.025))
        self._update_player(dt)
        self._update_wave(dt)
        self._update_enemies(dt)
        self._update_bullets(dt)
        self._update_pickups(dt)
        self._collisions()
        self._update_particles(dt)
        self._update_rings(dt)
        self._update_texts(dt)
        self._cleanup()
        if self.player and self.player.hp <= 0 and self.mode == "playing":
            self._begin_death()

    def _update_dying(self, dt: float):
        self.bg.update(dt, 0.35)
        self.death_timer -= dt
        self.death_next_burst -= dt
        if self.death_next_burst <= 0 and self.player:
            self.death_next_burst = random.uniform(0.12, 0.26)
            px = self.player.x + random.uniform(-30, 30)
            py = self.player.y + random.uniform(-30, 30)
            self._explosion(px, py, random.uniform(18, 38), (255, 146, 84), 12)
        self._update_particles(dt)
        self._update_rings(dt)
        self._update_texts(dt)
        self.hostile.clear()
        if self.death_timer <= 0:
            self.end_run(False)

    def _update_player(self, dt: float):
        p = self.player
        if p is None or not p.alive:
            return
        if self.mouse_inside and self.aim_enabled:
            self.aim_x = clamp(self.mouse[0], 20, W - 20)
            self.aim_y = clamp(self.mouse[1], 48, H - 28)
        old_x, old_y = p.x, p.y
        follow = 1.0 - math.exp(-dt * 21.0)
        p.x += (self.aim_x - p.x) * follow
        p.y += (self.aim_y - p.y) * follow
        p.x = clamp(p.x, 22, W - 22)
        p.y = clamp(p.y, 46, H - 26)
        if dt > 0:
            p.vx = lerp(p.vx, (p.x - old_x) / dt, 0.35)
            p.vy = lerp(p.vy, (p.y - old_y) / dt, 0.35)
        target_bank = clamp(p.vx / 520.0, -1.0, 1.0) * 12.0
        p.bank = lerp(p.bank, target_bank, min(1.0, dt * 10))

        p.invuln = max(0.0, p.invuln - dt)
        p.bomb_cd = max(0.0, p.bomb_cd - dt)
        p.shield_delay = max(0.0, p.shield_delay - dt)
        if p.shield_max > 0 and p.shield_delay <= 0 and p.shield < p.shield_max:
            p.shield = min(p.shield_max, p.shield + 16.0 * dt)

        p.trail_timer -= dt
        if p.trail_timer <= 0:
            p.trail_timer = 0.028
            for sx in (-8, 8):
                self.particles.append(Particle(
                    p.x + sx, p.y + 34, random.uniform(-12, 12), random.uniform(90, 140),
                    random.uniform(0.18, 0.31), 0.31, random.uniform(2.0, 3.6),
                    random.choice(((72, 214, 244), (120, 239, 252), (41, 141, 178))),
                    kind="dot", drag=2.4,
                ))

        p.fire_timer -= dt
        if p.fire_timer <= 0:
            self._fire_player()
            p.fire_timer += p.fire_interval
            if p.fire_timer < 0:
                p.fire_timer = p.fire_interval

        if p.missile_level > 0:
            p.missile_timer -= dt
            if p.missile_timer <= 0:
                self._fire_missiles()
                p.missile_timer = p.missile_interval

    def _fire_player(self):
        p = self.player
        if p is None:
            return
        count = p.bullet_count
        if count <= 1:
            angles = [-math.pi / 2]
        else:
            total = 0.12 * (count - 1) * 2
            angles = [-math.pi / 2 - total / 2 + total * i / (count - 1) for i in range(count)]
        for i, a in enumerate(angles):
            ox = (i - (count - 1) / 2) * 8
            speed = 970
            self.friendly.append(Bullet(
                p.x + ox, p.y - 24, math.cos(a) * speed, math.sin(a) * speed,
                4.0, p.damage, (124, 246, 255), kind="bolt", life=1.6,
            ))
        for _ in range(2):
            self.particles.append(Particle(
                p.x + random.uniform(-4, 4), p.y - 25,
                random.uniform(-40, 40), random.uniform(-150, -60),
                random.uniform(0.05, 0.12), 0.12, random.uniform(1.5, 2.6),
                (180, 251, 255), kind="spark", drag=3,
            ))
        self.audio.play("shoot")

    def _fire_missiles(self):
        p = self.player
        if p is None:
            return
        target = self._nearest_enemy(p.x, p.y)
        for side in (-1, 1):
            angle = -math.pi / 2 + side * 0.6
            if target is not None:
                angle = math.atan2(target.y - p.y, target.x - p.x) + side * 0.28
            speed = 520
            self.friendly.append(Bullet(
                p.x + side * 20, p.y + 2,
                math.cos(angle) * speed, math.sin(angle) * speed,
                6.0, p.missile_damage, (255, 211, 126), kind="missile",
                life=3.4, homing=True, target=target, speed=speed, turn=4.4,
            ))
        self.audio.play("shoot", 0.7)

    def _nearest_enemy(self, x, y):
        best = None
        best_d = 1e9
        for e in self.enemies:
            if e.dead:
                continue
            d = (e.x - x) ** 2 + (e.y - y) ** 2
            if d < best_d:
                best_d = d
                best = e
        return best

    def _update_wave(self, dt: float):
        self.wave_elapsed += dt
        p = self.player
        if self.wave in (4, 8):
            if not self.boss_spawned and self.wave_elapsed >= 1.2:
                self._spawn_boss()
            if self.boss and not self.boss.dead:
                self.boss.escort_timer -= dt
                if self.boss.escort_timer <= 0:
                    self.boss.escort_timer = 6.2
                    alive = sum(1 for e in self.enemies if not e.dead and not e.is_boss)
                    if alive < 5:
                        self._spawn_enemy(random.choice(("drone", "interceptor", "drone")))
        else:
            if self.wave_elapsed < self.wave_duration:
                self.spawn_timer -= dt
                if self.spawn_timer <= 0:
                    alive = sum(1 for e in self.enemies if not e.dead)
                    cap = 7 + self.wave
                    if alive < cap:
                        self._spawn_enemy(self._pick_enemy_type())
                        self.spawn_timer = max(0.45, 1.03 - self.wave * 0.07) * random.uniform(0.72, 1.18)
                    else:
                        self.spawn_timer = 0.3

        if not self.clear_scheduled:
            done_spawning = (
                (self.wave not in (4, 8) and self.wave_elapsed >= self.wave_duration)
                or (self.wave in (4, 8) and self.boss_defeated)
            )
            any_alive = any(not e.dead for e in self.enemies)
            if done_spawning and not any_alive:
                self.clear_scheduled = True
                self.clear_timer = 1.15
                self._clear_hostile_bullets()
        if self.clear_timer > 0:
            self.clear_timer -= dt
            if self.clear_timer <= 0:
                self.finish_wave()

    def _pick_enemy_type(self) -> str:
        w = self.wave
        if w <= 1:
            return "drone"
        if w == 2:
            return random.choices(("drone", "interceptor"), (0.68, 0.32))[0]
        if w == 3:
            return random.choices(("drone", "interceptor", "gunner"), (0.38, 0.32, 0.30))[0]
        if w in (4, 8):
            return random.choices(("drone", "interceptor"), (0.6, 0.4))[0]
        if w <= 6:
            return random.choices(("drone", "interceptor", "gunner", "splitter"),
                                  (0.24, 0.24, 0.25, 0.27))[0]
        return random.choices(("drone", "interceptor", "gunner", "splitter"),
                              (0.12, 0.28, 0.26, 0.34))[0]

    def _spawn_enemy(self, kind: str):
        scale_hp = 1.0 + (self.wave - 1) * 0.15
        scale_spd = 1.0 + (self.wave - 1) * 0.018
        x = random.uniform(78, W - 78)
        stats = {
            "drone": (18, 16, 142, 70),
            "interceptor": (24, 17, 185, 100),
            "gunner": (58, 23, 72, 210),
            "splitter": (48, 25, 80, 180),
            "shard": (9, 10, 170, 30),
        }
        hp, r, speed, score = stats[kind]
        e = Enemy(
            kind=kind, x=x, y=-50, hp=hp * scale_hp, max_hp=hp * scale_hp,
            r=r, speed=speed * scale_spd, score=score,
            base_x=x, target_y=random.uniform(112, 190), phase=random.uniform(0, math.tau),
            fire_timer=random.uniform(1.0, 2.2),
        )
        if kind == "interceptor":
            e.angle = math.pi / 2 + random.uniform(-0.18, 0.18)
        elif kind == "shard":
            e.speed = 170 * scale_spd
            e.y = -30
        self.enemies.append(e)
        # 跃迁闪光
        for _ in range(6):
            self.particles.append(Particle(
                e.x + random.uniform(-15, 15), e.y + random.uniform(-4, 10),
                random.uniform(-20, 20), random.uniform(-40, 10),
                random.uniform(0.1, 0.25), 0.25, random.uniform(1, 2.5),
                (255, 135, 112), kind="dot", drag=2,
            ))

    def _spawn_boss(self):
        self.boss_spawned = True
        self.wave_elapsed = 1.2
        hp = 800 + self.wave * 90
        name = "重型母舰 · ARES" if self.wave == 4 else "最终母舰 · NEMESIS"
        boss = Enemy(
            kind="boss", x=W / 2, y=-190, hp=hp, max_hp=hp, r=94, speed=112,
            score=5200 if self.wave == 4 else 11000, base_x=W / 2, target_y=170,
            is_boss=True, name=name,
        )
        self.boss = boss
        self.enemies.append(boss)
        self.shake = 10
        self.flash(0.25, (255, 105, 88))
        self.audio.play("alarm")
        self.toast("警告：重型母舰进入空域", RED, 2.8)

    def _update_enemies(self, dt: float):
        p = self.player
        for e in self.enemies:
            if e.dead:
                continue
            e.t += dt
            e.flash = max(0.0, e.flash - dt)
            if e.is_boss:
                self._update_boss(e, dt)
                continue
            if e.kind == "drone":
                e.y += e.speed * dt
                e.x = e.base_x + math.sin(e.t * 1.7 + e.phase) * 44
                e.fire_timer -= dt
                if e.fire_timer <= 0 and 25 < e.y < H * 0.72 and p and p.alive:
                    self._enemy_aimed(e.x, e.y + 8, 238, 9, (255, 151, 104))
                    e.fire_timer = random.uniform(2.3, 3.3)
            elif e.kind == "interceptor":
                if e.t > 0.52 and p and p.alive:
                    target = math.atan2(p.y - e.y, p.x - e.x)
                    diff = (target - e.angle + math.pi) % math.tau - math.pi
                    e.angle += clamp(diff, -2.1 * dt, 2.1 * dt)
                    e.speed = min(300, e.speed + 75 * dt)
                e.vx = math.cos(e.angle) * e.speed
                e.vy = math.sin(e.angle) * e.speed
                e.x += e.vx * dt
                e.y += e.vy * dt
                e.trail_timer -= dt
                if e.trail_timer <= 0:
                    e.trail_timer = 0.05
                    self.particles.append(Particle(
                        e.x - e.vx * 0.03, e.y - e.vy * 0.03,
                        random.uniform(-8, 8), random.uniform(-8, 8),
                        0.25, 0.25, random.uniform(1.3, 2.4),
                        (255, 116, 114), kind="dot", drag=1.6,
                    ))
            elif e.kind == "gunner":
                if e.y < e.target_y:
                    e.y += e.speed * dt
                else:
                    e.y = e.target_y + math.sin(e.t * 1.1 + e.phase) * 8
                    e.x = e.base_x + math.sin(e.t * 0.55 + e.phase) * 86
                    e.x = clamp(e.x, 60, W - 60)
                e.fire_timer -= dt
                if e.fire_timer <= 0 and e.y > 50 and p and p.alive:
                    base = math.atan2(p.y - e.y, p.x - e.x)
                    count = 5 if e.hp < e.max_hp * 0.35 else 3
                    for i in range(count):
                        a = base + (i - (count - 1) / 2) * 0.13
                        self._enemy_shot(e.x, e.y + 10, a, 218, 10, (255, 118, 92), r=5)
                    e.fire_timer = 2.45 if count == 3 else 1.8
            elif e.kind == "splitter":
                if e.y < e.target_y:
                    e.y += e.speed * dt
                else:
                    e.y = e.target_y + math.sin(e.t * 0.9 + e.phase) * 16
                    e.x = e.base_x + math.sin(e.t * 0.42 + e.phase) * 66
                e.fire_timer -= dt
                if e.fire_timer <= 0 and p and p.alive:
                    a = math.atan2(p.y - e.y, p.x - e.x)
                    self._enemy_shot(e.x, e.y + 12, a, 174, 12, (255, 118, 222), r=7, kind="orb")
                    e.fire_timer = random.uniform(2.8, 3.8)
            elif e.kind == "shard":
                e.y += e.speed * dt
                e.x += math.sin(e.t * 1.8 + e.phase) * 45 * dt
            if not e.is_boss:
                if e.y > H + 70 or e.x < -130 or e.x > W + 130:
                    e.dead = True

    def _update_boss(self, e: Enemy, dt: float):
        p = self.player
        if e.y < e.target_y:
            e.y += e.speed * dt
            e.x = W / 2
            return
        e.y = e.target_y + math.sin(e.t * 0.8) * 8
        e.x = W / 2 + math.sin(e.t * 0.36) * 328
        if not e.phase2 and e.hp < e.max_hp * 0.5:
            e.phase2 = True
            self.toast("母舰装甲破损 · 攻击模式升级", RED, 2.4)
            self.audio.play("alarm")
            self.shake = 12
            self.flash(0.2, (255, 99, 88))
        if p is None or not p.alive:
            return
        rate = 0.76 if e.phase2 else 1.0
        e.fire_timer -= dt
        if e.fire_timer <= 0:
            e.fire_timer = 1.25 * rate
            base = math.atan2(p.y - e.y, p.x - e.x)
            for sx in (-1, 1):
                for off in (-0.12, 0.12):
                    self._enemy_shot(e.x + sx * 88, e.y + 42, base + off + sx * 0.04,
                                     264, 11, (255, 111, 102), r=5)
        e.fan_timer -= dt
        if e.fan_timer <= 0:
            e.fan_timer = 3.55 * rate
            base = math.pi / 2 + (math.atan2(p.y - e.y, p.x - e.x) - math.pi / 2) * 0.35
            for i in range(9 if not e.phase2 else 12):
                a = base + (i - 4.5) * 0.115
                self._enemy_shot(e.x, e.y + 28, a, 212, 10, (255, 147, 92), r=5)
        e.ring_timer -= dt
        if e.ring_timer <= 0:
            e.ring_timer = 6.5 * rate
            count = 18 if not e.phase2 else 24
            offset = e.t * 0.37
            for i in range(count):
                a = offset + i * math.tau / count
                self._enemy_shot(e.x, e.y + 6, a, 188, 10, (255, 84, 132), r=5)
        e.trail_timer -= dt
        if e.trail_timer <= 0:
            e.trail_timer = 0.08
            for sx in (-1, 1):
                self.particles.append(Particle(
                    e.x + sx * 26, e.y - 90, random.uniform(-12, 12), random.uniform(-52, -18),
                    0.38, 0.38, random.uniform(2, 4), (74, 201, 241), kind="dot", drag=1.4,
                ))

    def _enemy_aimed(self, x, y, speed, damage, color):
        p = self.player
        if p is None:
            return
        a = math.atan2(p.y - y, p.x - x)
        self._enemy_shot(x, y, a, speed, damage, color, r=4.5)

    def _enemy_shot(self, x, y, angle, speed, damage, color, r=5, kind="orb"):
        self.hostile.append(Bullet(
            x, y, math.cos(angle) * speed, math.sin(angle) * speed,
            r, damage, color, kind=kind, life=6.0,
        ))

    def _update_bullets(self, dt: float):
        p = self.player
        # 我方
        for b in self.friendly:
            if b.dead:
                continue
            if b.homing:
                if b.target is None or b.target.dead:
                    b.target = self._nearest_enemy(b.x, b.y)
                if b.target is not None:
                    desired = math.atan2(b.target.y - b.y, b.target.x - b.x)
                    current = math.atan2(b.vy, b.vx)
                    diff = (desired - current + math.pi) % math.tau - math.pi
                    current += clamp(diff, -b.turn * dt, b.turn * dt)
                    b.vx = math.cos(current) * b.speed
                    b.vy = math.sin(current) * b.speed
                b.trail_timer -= dt
                if b.trail_timer <= 0:
                    b.trail_timer = 0.045
                    self.particles.append(Particle(
                        b.x - b.vx * 0.02, b.y - b.vy * 0.02,
                        random.uniform(-10, 10), random.uniform(-10, 10),
                        0.3, 0.3, random.uniform(1.2, 2.2), (255, 166, 95),
                        kind="dot", drag=1.2,
                    ))
            b.x += b.vx * dt
            b.y += b.vy * dt
            b.life -= dt
            if b.life <= 0 or b.y < -60 or b.y > H + 70 or b.x < -80 or b.x > W + 80:
                b.dead = True
        # 敌方
        for b in self.hostile:
            if b.dead:
                continue
            b.x += b.vx * dt
            b.y += b.vy * dt
            b.life -= dt
            if b.life <= 0 or b.y < -80 or b.y > H + 80 or b.x < -100 or b.x > W + 100:
                b.dead = True

    def _update_pickups(self, dt: float):
        p = self.player
        if p is None:
            return
        for item in self.pickups:
            if item.dead:
                continue
            item.t += dt
            d = distance(item.x, item.y, p.x, p.y)
            if d < p.pickup_radius:
                angle = math.atan2(p.y - item.y, p.x - item.x)
                pull = clamp(420 * (1 - d / max(1, p.pickup_radius)) + 120, 100, 600)
                item.x += math.cos(angle) * pull * dt
                item.y += math.sin(angle) * pull * dt
            else:
                item.y += item.vy * dt
            if d < p.r + 15:
                item.dead = True
                self._collect_pickup(item)
            elif item.y > H + 40:
                item.dead = True

    def _collect_pickup(self, item: Pickup):
        p = self.player
        if p is None:
            return
        self.audio.play("pickup")
        if item.kind == "repair":
            amount = 16 * (1 + p.pickup_power)
            p.hp = min(p.max_hp, p.hp + amount)
            self.texts.append(FloatText(item.x, item.y, f"+{int(amount)} HULL", GREEN, 1.2, size=12))
        elif item.kind == "charge":
            p.bomb_cd = max(0.0, p.bomb_cd - 3.2)
            self.texts.append(FloatText(item.x, item.y, "PULSE +", AMBER, 1.2, size=12))
        else:
            self.score += 180
            self.texts.append(FloatText(item.x, item.y, "+180", CYAN, 1.0, size=12))

    def _collisions(self):
        p = self.player
        if p is None:
            return
        # 我方子弹命中
        for b in self.friendly:
            if b.dead:
                continue
            for e in self.enemies:
                if e.dead or id(e) in b.hit:
                    continue
                if distance(b.x, b.y, e.x, e.y) < b.r + e.r:
                    b.hit.add(id(e))
                    crit = random.random() < p.crit
                    dmg = b.damage * (p.crit_mult if crit else 1.0)
                    self._damage_enemy(e, dmg, b.x, b.y, crit=crit, bullet_kind=b.kind)
                    if b.kind == "missile":
                        self._explosion(b.x, b.y, 24, (255, 174, 92), 8)
                        self.audio.play("explosion", 0.4)
                    if b.pierce > 0:
                        b.pierce -= 1
                        continue
                    b.dead = True
                    break
        if not p.alive:
            return
        # 敌弹命中
        if p.invuln <= 0:
            for b in self.hostile:
                if b.dead:
                    continue
                if distance(b.x, b.y, p.x, p.y) < b.r + p.r:
                    b.dead = True
                    self._damage_player(b.damage)
                    if not p.alive:
                        return
                    break
        # 机体碰撞
        if p.invuln <= 0:
            for e in self.enemies:
                if e.dead:
                    continue
                if distance(e.x, e.y, p.x, p.y) < e.r * 0.64 + p.r:
                    if e.is_boss:
                        self._damage_player(28)
                        self._damage_enemy(e, 20, p.x, p.y, crit=False, bullet_kind="collision")
                    else:
                        self._damage_player(18)
                        self._damage_enemy(e, 35, p.x, p.y, crit=False, bullet_kind="collision")
                    if not p.alive:
                        return
                    break

    def _damage_enemy(self, e: Enemy, amount: float, x: float, y: float,
                      crit: bool = False, bullet_kind: str = "bolt"):
        if e.dead:
            return
        e.hp -= amount
        e.flash = 0.08
        col = (255, 223, 154) if crit else (255, 173, 121)
        count = 7 if crit else 3
        for _ in range(count):
            self.particles.append(Particle(
                x + random.uniform(-4, 4), y + random.uniform(-4, 4),
                random.uniform(-130, 130), random.uniform(-130, 90),
                random.uniform(0.1, 0.25), 0.25, random.uniform(1.2, 2.5),
                col, kind="spark", drag=2.8,
            ))
        if crit and random.random() < 0.32:
            self.texts.append(FloatText(x + random.uniform(-6, 6), y - 12, "暴击",
                                        AMBER, 0.65, size=11, vy=-44))
        self.audio.play("hit")
        if e.is_boss and not e.phase2 and e.hp < e.max_hp * 0.5:
            e.phase2 = True
            self.audio.play("alarm")
        if e.hp <= 0:
            self._kill_enemy(e)

    def _kill_enemy(self, e: Enemy):
        if e.dead:
            return
        e.dead = True
        p = self.player
        if e.is_boss:
            self._kill_boss(e)
            return
        self.score += e.score
        self.kills += 1
        if p and p.kill_heal > 0:
            p.hp = min(p.max_hp, p.hp + p.kill_heal)
        if e.kind == "splitter":
            for side in (-1, 1):
                shard = Enemy(
                    kind="shard", x=e.x + side * 15, y=e.y + 6,
                    hp=9 * (1 + (self.wave - 1) * 0.15), max_hp=9 * (1 + (self.wave - 1) * 0.15),
                    r=10, speed=180, score=30, base_x=e.x + side * 15,
                    target_y=H, phase=random.uniform(0, math.tau),
                )
                self.enemies.append(shard)
        self._explosion(e.x, e.y, 32 if e.r < 20 else 44, (255, 135, 78), 18 if e.r >= 20 else 12)
        self._drop_pickup(e)
        self.audio.play("explosion", 0.8 if e.r >= 20 else 0.5)
        self.shake = max(self.shake, 3.0 if e.r < 20 else 5.5)

    def _kill_boss(self, e: Enemy):
        self.score += e.score
        self.kills += 1
        self.boss_defeated = True
        self.boss = None
        self.hostile.clear()
        for _ in range(9):
            bx = e.x + random.uniform(-150, 150)
            by = e.y + random.uniform(-80, 90)
            self._explosion(bx, by, random.uniform(35, 65), (255, 125, 77), random.randint(18, 30))
        self.rings.append(Ring(e.x, e.y, 20, 520, 1.2, (255, 174, 116), 4))
        self.rings.append(Ring(e.x, e.y, 10, 680, 1.6, (255, 230, 181), 2))
        for i in range(3):
            self.pickups.append(Pickup(e.x + random.uniform(-80, 80), e.y + random.uniform(-20, 50),
                                       ("repair", "charge", "core")[i]))
        self.flash(0.75, (255, 238, 204))
        self.shake = 26
        self.audio.play("big_explosion")
        self.texts.append(FloatText(e.x, e.y - 20, "母舰击沉", AMBER, 1.8, size=22, vy=-22))
        self.toast("母舰击沉 · 空域正在净空", AMBER, 2.4)

    def _damage_player(self, amount: float):
        p = self.player
        if p is None or not p.alive or p.invuln > 0 or self.mode != "playing":
            return
        remaining = amount
        if p.shield > 0:
            absorbed = min(p.shield, remaining)
            p.shield -= absorbed
            remaining -= absorbed
            self._explosion(p.x, p.y, 18, (95, 228, 246), 8)
            self.audio.play("hit", 0.8)
        if remaining > 0:
            p.hp -= remaining
            self._explosion(p.x, p.y, 30, (255, 111, 91), 14)
            self.audio.play("player_hit")
        p.invuln = 1.15
        p.shield_delay = 4.0
        self.flash(0.32, (255, 79, 82))
        self.shake = max(self.shake, 11)
        if p.hp <= 0:
            p.hp = 0
            p.alive = False

    def _begin_death(self):
        if self.mode != "playing":
            return
        self.mode = "dying"
        self.death_timer = 1.75
        self.death_next_burst = 0.0
        self.hostile.clear()
        self.flash(0.75, (255, 124, 98))
        self.shake = 24
        self.audio.play("big_explosion")
        if self.player:
            self._explosion(self.player.x, self.player.y, 78, (255, 158, 92), 42)
            self.rings.append(Ring(self.player.x, self.player.y, 12, 260, 0.8, (255, 189, 131), 3))

    def end_run(self, victory: bool):
        if self.mode in ("gameover", "victory"):
            return
        self.mode = "victory" if victory else "gameover"
        self.end_reason = "victory" if victory else "defeat"
        self.new_record = self.score > self.best
        if self.new_record:
            self.best = self.score
            save_best(self.best)
        self.audio.play("victory" if victory else "defeat")
        self.boss = None
        self.hostile.clear()
        self.cards = []
        self.card_rects = []
        self.toasts.clear()
        self.aim_enabled = False

    def return_to_title(self):
        self.mode = "title"
        self.player = None
        self.enemies = []
        self.friendly = []
        self.hostile = []
        self.pickups = []
        self.particles = []
        self.rings = []
        self.texts = []
        self.boss = None
        self.cards = []
        self.card_rects = []
        self.banner = None
        self.mode = "title"

    # ---- 特效 -------------------------------------------------------------
    def flash(self, alpha: float, color):
        self.flash_alpha = max(self.flash_alpha, alpha * 255)
        self.flash_color = color

    def _explosion(self, x: float, y: float, radius: float, color, count: int = 18):
        count = min(48, count)
        for _ in range(count):
            angle = random.uniform(0, math.tau)
            speed = random.uniform(radius * 1.2, radius * 4.3)
            life = random.uniform(0.24, 0.72)
            self.particles.append(Particle(
                x, y, math.cos(angle) * speed, math.sin(angle) * speed,
                life, life, random.uniform(1.4, 4.2),
                random.choice((color, (255, 211, 133), (255, 101, 91), (255, 170, 92))),
                kind="spark", drag=1.8, gravity=55,
            ))
        for _ in range(max(2, count // 5)):
            life = random.uniform(0.4, 0.9)
            self.particles.append(Particle(
                x + random.uniform(-8, 8), y + random.uniform(-8, 8),
                random.uniform(-20, 20), random.uniform(-24, 18),
                life, life, random.uniform(10, 22), (42, 35, 37),
                kind="smoke", drag=1.0,
            ))
        self.rings.append(Ring(x, y, radius * 0.2, radius * 1.3, random.uniform(0.3, 0.5),

                               (255, 186, 123), 2))
        self.shake = max(self.shake, min(10, radius * 0.08))

    def _spawn_hit(self, x, y, color=(255, 221, 166), count=6):
        for _ in range(count):
            a = random.uniform(0, math.tau)
            s = random.uniform(30, 160)
            self.particles.append(Particle(
                x, y, math.cos(a) * s, math.sin(a) * s,
                random.uniform(0.12, 0.3), 0.3, random.uniform(1, 2.2),
                color, kind="spark", drag=2.5,
            ))

    def _update_particles(self, dt: float):
        for p in self.particles:
            p.life -= dt
            if p.life <= 0:
                continue
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.vy += p.gravity * dt
            damp = max(0.0, 1.0 - p.drag * dt)
            p.vx *= damp
            p.vy *= damp
        self.particles[:] = [p for p in self.particles if p.life > 0]
        if len(self.particles) > 700:
            del self.particles[:len(self.particles) - 700]

    def _update_rings(self, dt: float):
        for r in self.rings:
            r.life += dt
        self.rings[:] = [r for r in self.rings if r.life < r.dur]

    def _update_texts(self, dt: float):
        for t in self.texts:
            t.life += dt
            t.y += t.vy * dt
        self.texts[:] = [t for t in self.texts if t.life < t.dur]

    def _update_toasts(self, dt: float):
        for toast in self.toasts:
            toast["life"] += dt
        self.toasts[:] = [t for t in self.toasts if t["life"] < t["dur"]]

    def toast(self, text: str, color=CYAN, duration: float = 2.2):
        self.toasts.append({"text": text, "color": color, "life": 0.0, "dur": duration})
        if len(self.toasts) > 3:
            del self.toasts[0]

    def _clear_hostile_bullets(self):
        for b in self.hostile:
            if not b.dead:
                self.particles.append(Particle(
                    b.x, b.y, random.uniform(-20, 20), random.uniform(-20, 20),
                    0.2, 0.2, 2, b.color, kind="dot", drag=2,
                ))
        self.hostile.clear()

    def _cleanup(self):
        self.enemies[:] = [e for e in self.enemies if not e.dead]
        self.friendly[:] = [b for b in self.friendly if not b.dead]
        self.hostile[:] = [b for b in self.hostile if not b.dead]
        self.pickups[:] = [p for p in self.pickups if not p.dead]
        self.texts[:] = [t for t in self.texts if t.life < t.dur]

    def _drop_pickup(self, e: Enemy):
        p = self.player
        if p is None:
            return
        chance = 0.10 + p.drop_bonus
        if e.kind == "gunner":
            chance += 0.08
        if e.kind == "splitter":
            chance += 0.12
        if random.random() > chance:
            return
        if p.hp / p.max_hp < 0.55:
            kind = random.choices(("repair", "charge", "core"), (0.62, 0.27, 0.11))[0]
        else:
            kind = random.choices(("repair", "charge", "core"), (0.40, 0.40, 0.20))[0]
        self.pickups.append(Pickup(e.x, e.y, kind))

    def fire_bomb(self):
        p = self.player
        if p is None or p.bomb_cd > 0 or self.mode != "playing":
            return
        p.bomb_cd = p.bomb_cd_max
        p.invuln = max(p.invuln, 0.9)
        self.audio.play("bomb")
        self.flash(0.55, (230, 252, 255))
        self.shake = 17
        self.rings.append(Ring(p.x, p.y, 16, 860, 0.95, (159, 247, 255), 4))
        self.rings.append(Ring(p.x, p.y, 8, 700, 0.7, (255, 234, 161), 2))
        self.rings.append(Ring(p.x, p.y, 30, 1050, 1.2, (80, 191, 227), 1))
        for _ in range(44):
            a = random.uniform(0, math.tau)
            s = random.uniform(250, 900)
            self.particles.append(Particle(
                p.x, p.y, math.cos(a) * s, math.sin(a) * s,
                random.uniform(0.4, 0.9), 0.9, random.uniform(1.5, 3.5),
                random.choice(((131, 244, 255), (239, 253, 255), (255, 211, 132))),
                kind="spark", drag=2.0,
            ))
        for b in self.hostile:
            b.dead = True
        self.hostile.clear()
        for e in self.enemies:
            if not e.dead:
                self._damage_enemy(e, p.bomb_damage if not e.is_boss else p.bomb_damage * 1.6,
                                   e.x, e.y, crit=False)
        self.toast("脉冲炸弹释放", CYAN, 1.2)

    # ---- 渲染 -------------------------------------------------------------
    def render(self) -> pygame.Surface:
        self._draw_world()
        # 世界抖动
        self.canvas.fill((2, 5, 10))
        if self.shake > 0.3:
            sx = random.uniform(-self.shake, self.shake) * 0.36
            sy = random.uniform(-self.shake, self.shake) * 0.36
        else:
            sx = sy = 0
        self.canvas.blit(self.world, (int(sx), int(sy)))
        if self.flash_alpha > 0:
            flash = pygame.Surface((W, H), pygame.SRCALPHA)
            flash.fill((*self.flash_color[:3], int(min(255, self.flash_alpha))))
            self.canvas.blit(flash, (0, 0))
        # 环境暗角
        self.canvas.blit(self.bg.vignette, (0, 0))
        if self.mode in ("playing", "paused", "dying"):
            self._draw_hud()
        if self.mode == "title":
            self._draw_title()
        elif self.mode == "upgrade":
            self._draw_upgrade()
        elif self.mode == "paused":
            self._draw_pause()
        elif self.mode in ("gameover", "victory"):
            self._draw_end()
        if self.banner and self.mode in ("playing", "dying"):
            self._draw_banner()
        if self.mode in ("playing", "dying"):
            self._draw_toasts()
        if self.mode in ("title", "playing", "paused"):
            self._draw_sound_button()
        self.canvas.blit(self.bg.scanlines, (0, 0))
        self._draw_frame_corners()
        self._draw_cursor()
        return self.canvas

    def _draw_world(self):
        world = self.world
        self.bg.draw(world)
        if self.mode == "title":
            return
        # 爆炸烟尘放在单位下层，避免遮住战机
        self._draw_particles(smoke_only=True)
        # 拾取物
        for item in self.pickups:
            self._draw_pickup(item)
        # 敌人
        for e in self.enemies:
            if not e.dead:
                self._draw_enemy(e)
        # 我方子弹
        for b in self.friendly:
            if not b.dead:
                self._draw_bullet(b, True)
        # 玩家
        if self.player and self.player.alive:
            self._draw_player(self.player)
        # 粒子
        self._draw_particles(smoke_only=False)
        # 敌方子弹放在上层，保证可读性
        for b in self.hostile:
            if not b.dead:
                self._draw_bullet(b, False)
        # 冲击波与浮字
        self._draw_rings()
        self._draw_texts()

    def _draw_player(self, p: Player):
        # 护盾
        if p.shield_max > 0 and p.shield > 0:
            sh = self.shield_sprite.copy()
            ratio = p.shield / p.shield_max
            sh.set_alpha(int(50 + 100 * ratio))
            self.world.blit(sh, (int(p.x - 60), int(p.y - 60)))
        # 尾焰
        flick = 0.6 + 0.4 * math.sin(self.t * 40 + p.x)
        for sx in (-8, 8):
            flame_len = 15 + 9 * flick + random.uniform(-2, 2)
            pts = [(p.x + sx - 4, p.y + 31), (p.x + sx, p.y + 31 + flame_len),
                   (p.x + sx + 4, p.y + 31)]
            pygame.draw.polygon(self.world, (70, 215, 243), pts)
            pygame.draw.polygon(self.world, (216, 252, 255),
                                [(p.x + sx - 2, p.y + 31), (p.x + sx, p.y + 31 + flame_len * 0.6),
                                 (p.x + sx + 2, p.y + 31)])
            additive_blit(self.world, radial_glow(22, (48, 163, 221), 0.7), (p.x + sx, p.y + 38))
        # 受击闪烁
        if p.invuln > 0 and int(p.invuln * 24) % 2 == 0:
            return
        angle = -p.bank
        sprite = pygame.transform.rotozoom(self.player_sprite, angle, 1.0)
        rect = sprite.get_rect(center=(int(p.x), int(p.y)))
        self.world.blit(sprite, rect)
        # 命中点
        pygame.draw.circle(self.world, (230, 253, 255), (int(p.x), int(p.y)), 3)
        pygame.draw.circle(self.world, (21, 101, 128), (int(p.x), int(p.y)), 5, 1)

    def _draw_enemy(self, e: Enemy):
        sprite = self.sprites[e.kind]
        if e.kind == "interceptor":
            angle = -math.degrees(e.angle) - 90
            sprite = pygame.transform.rotozoom(sprite, angle, 1.0)
        elif e.kind == "splitter":
            sprite = pygame.transform.rotozoom(sprite, math.degrees(e.t * 0.7) % 360, 1.0)
        rect = sprite.get_rect(center=(int(e.x), int(e.y)))
        self.world.blit(sprite, rect)
        if e.flash > 0:
            additive_blit(self.world, radial_glow(int(e.r * 1.7), (255, 255, 240), 0.8),
                          (e.x, e.y))
        if e.is_boss:
            # 核心红光与尾焰
            pulse = 0.55 + 0.45 * math.sin(e.t * 5)
            additive_blit(self.world, radial_glow(45, (255, 83, 80), 1.2 * pulse), (e.x, e.y + 14))
            for sx in (-1, 1):
                additive_blit(self.world, radial_glow(24, (80, 210, 244), 0.8),
                              (e.x + sx * 26, e.y - 92))
        else:
            if e.kind == "interceptor":
                ex = e.x - math.cos(e.angle) * e.r
                ey = e.y - math.sin(e.angle) * e.r
                glow_col = (255, 97, 105)
                glow_rad = 16
            elif e.kind == "splitter":
                ex, ey = e.x, e.y + 4
                glow_col = (198, 100, 245)
                glow_rad = 24
            elif e.kind == "shard":
                ex, ey = e.x, e.y - 6
                glow_col = (217, 115, 245)
                glow_rad = 12
            else:
                ex, ey = e.x, e.y - e.r * 0.62
                glow_col = (255, 113, 83)
                glow_rad = int(e.r * 0.9)
            additive_blit(self.world, radial_glow(glow_rad, glow_col, 0.45), (ex, ey))
            if e.kind != "shard" and e.hp < e.max_hp:
                self._draw_enemy_hp(e)

    def _draw_enemy_hp(self, e: Enemy):
        width = 36 if e.r < 25 else 52
        x = int(e.x - width / 2)
        y = int(e.y - e.r - 12)
        pygame.draw.rect(self.world, (10, 8, 13), (x, y, width, 3))
        ratio = clamp(e.hp / e.max_hp, 0, 1)
        col = (255, 124, 106) if ratio > 0.35 else (255, 84, 93)
        pygame.draw.rect(self.world, col, (x, y, int(width * ratio), 3))

    def _draw_bullet(self, b: Bullet, friendly: bool):
        if friendly:
            if b.kind == "missile":
                ang = math.atan2(b.vy, b.vx)
                ca, sa = math.cos(ang), math.sin(ang)
                tip = (b.x + ca * 10, b.y + sa * 10)
                left = (b.x - ca * 7 - sa * 4, b.y - sa * 7 + ca * 4)
                right = (b.x - ca * 7 + sa * 4, b.y - sa * 7 - ca * 4)
                pygame.draw.polygon(self.world, (255, 216, 139), (tip, left, right))
                pygame.draw.line(self.world, (255, 247, 209), tip, (b.x - ca * 3, b.y - sa * 3), 1)
                additive_blit(self.world, radial_glow(20, (255, 172, 86), 0.8), (b.x, b.y))
                additive_blit(self.world, radial_glow(11, (255, 248, 211), 0.9),
                              (b.x - ca * 8, b.y - sa * 8))
            else:
                ca, sa = math.cos(math.atan2(b.vy, b.vx)), math.sin(math.atan2(b.vy, b.vx))
                additive_blit(self.world, radial_glow(13, (71, 202, 243), 0.7), (b.x, b.y))
                pygame.draw.line(self.world, (63, 203, 235),
                                 (b.x - ca * 10, b.y - sa * 10), (b.x + ca * 5, b.y + sa * 5), 4)
                pygame.draw.line(self.world, (229, 253, 255),
                                 (b.x - ca * 7, b.y - sa * 7), (b.x + ca * 4, b.y + sa * 4), 1)
        else:
            additive_blit(self.world, radial_glow(int(b.r * 4.0), b.color, 0.7), (b.x, b.y))
            pygame.draw.circle(self.world, dim(b.color, 0.7), (int(b.x), int(b.y)), int(b.r + 2))
            pygame.draw.circle(self.world, b.color, (int(b.x), int(b.y)), int(b.r))
            pygame.draw.circle(self.world, (255, 247, 224), (int(b.x), int(b.y)),
                               max(1, int(b.r * 0.4)))

    def _draw_pickup(self, item: Pickup):
        bob = math.sin(item.t * 4 + item.x) * 4
        x, y = item.x, item.y + bob
        colors = {"repair": GREEN, "charge": AMBER, "core": CYAN}
        col = colors.get(item.kind, CYAN)
        additive_blit(self.world, radial_glow(22, col, 0.7), (x, y))
        pts = []
        for i in range(6):
            a = item.t * 1.4 + i * math.tau / 6
            pts.append((x + math.cos(a) * 11, y + math.sin(a) * 11))
        pygame.draw.polygon(self.world, dim(col, 0.32), pts)
        pygame.draw.lines(self.world, col, True, pts, 1)
        if item.kind == "repair":
            pygame.draw.rect(self.world, col, (x - 2, y - 7, 4, 14))
            pygame.draw.rect(self.world, col, (x - 7, y - 2, 14, 4))
        elif item.kind == "charge":
            pygame.draw.polygon(self.world, col, [(x, y - 7), (x + 6, y), (x, y + 7), (x - 6, y)])
        else:
            pygame.draw.circle(self.world, col, (int(x), int(y)), 4)
            pygame.draw.circle(self.world, (230, 252, 255), (int(x), int(y)), 2)

    def _draw_particles(self, smoke_only: bool = False):
        for p in self.particles:
            if (p.kind == "smoke") != smoke_only:
                continue
            ratio = clamp(p.life / p.max_life, 0, 1)
            if p.kind == "smoke":
                radius = max(1, int(p.size * (1.4 - ratio * 0.4)))
                c = dim(p.color, 0.35 + 0.25 * ratio)
                pygame.draw.circle(self.world, c, (int(p.x), int(p.y)), radius)
            elif p.kind == "spark":
                c = dim(p.color, 0.35 + 0.75 * ratio)
                ex = p.x - p.vx * 0.018
                ey = p.y - p.vy * 0.018
                pygame.draw.line(self.world, c, (p.x, p.y), (ex, ey), 1 if p.size < 2 else 2)
            else:
                c = dim(p.color, 0.25 + 0.8 * ratio)
                r = max(1, int(p.size * ratio))
                pygame.draw.circle(self.world, c, (int(p.x), int(p.y)), r)

    def _draw_rings(self):
        for r in self.rings:
            t = clamp(r.life / r.dur, 0, 1)
            radius = int(lerp(r.r0, r.r1, ease_out_cubic(t)))
            alpha = int(1.0 - t)
            col = dim(r.color, 0.25 + 0.75 * alpha)
            if radius > 1:
                pygame.draw.circle(self.world, col, (int(r.x), int(r.y)), radius, max(1, r.width))

    def _draw_texts(self):
        for ft in self.texts:
            a = 1.0 - ft.life / ft.dur
            TYPO.draw(self.world, ft.text, ft.size, dim(ft.color, 0.5 + a * 0.5),
                      (ft.x, ft.y), "center", cn=True, bold=True, alpha=int(255 * clamp(a * 1.5, 0, 1)))

    # ---- HUD --------------------------------------------------------------
    def _draw_hud(self):
        p = self.player
        if p is None:
            return
        c = self.canvas
        # 分数
        TYPO.draw(c, "SCORE", 9, (137, 190, 208), (32, 22), "topleft", spacing=2)
        TYPO.draw(c, f"{self.score:07d}", 31, WHITE, (32, 36), "topleft", bold=True)
        TYPO.draw(c, f"BEST {self.best:07d}", 9, (111, 151, 170), (33, 74), "topleft", spacing=1)
        # 波次
        chip = pygame.Rect(W // 2 - 70, 18, 140, 38)
        draw_cut_panel(c, chip, (8, 19, 31, 208), (79, 169, 195), cut=9)
        TYPO.draw(c, "WAVE", 8, (138, 205, 223), (chip.x + 15, chip.centery), "midleft", spacing=2)
        TYPO.draw(c, f"{self.wave:02d}", 20, WHITE, (chip.right - 40, chip.centery), "midright", bold=True)
        TYPO.draw(c, f"/{TOTAL_WAVES:02d}", 9, (104, 146, 161), (chip.right - 12, chip.centery), "midright")
        # 暂停（音效按钮在叠加层之后统一绘制）
        if self.mode == "playing":
            self._draw_icon_button(self.pause_rect, "pause")
        # 装甲面板
        base_y = H - 46
        hull_panel = pygame.Rect(24, H - 96, 326, 66)
        draw_cut_panel(c, hull_panel, (5, 13, 22, 224), (47, 94, 110), cut=9)
        if p.shield_max > 0:
            TYPO.draw(c, "SHIELD", 7, (107, 184, 207), (38, base_y - 30), "topleft", spacing=1)
            draw_bar(c, (94, base_y - 29, 218, 5),
                     p.shield / max(1, p.shield_max), (71, 213, 242), segments=False)
            TYPO.draw(c, f"{int(p.shield):03d}", 8, (174, 236, 247),
                      (320, base_y - 31), "topright")
        TYPO.draw(c, "HULL", 7, (148, 196, 211), (38, base_y), "topleft", spacing=1)
        hp_ratio = p.hp / max(1, p.max_hp)
        hp_col = (255, 153, 95) if hp_ratio > 0.3 else (255, 86, 93)
        draw_bar(c, (94, base_y + 1, 218, 7), hp_ratio, hp_col)
        TYPO.draw(c, f"{int(p.hp):03d}", 9, (225, 243, 247), (320, base_y - 1), "topright")
        # 炸弹面板
        panel = pygame.Rect(W - 206, H - 96, 182, 66)
        draw_cut_panel(c, panel, (5, 13, 22, 224), (82, 66, 43), cut=9)
        cx, cy = W - 78, H - 60
        ratio = 1.0 if p.bomb_cd <= 0 else 1.0 - p.bomb_cd / p.bomb_cd_max
        pygame.draw.circle(c, (17, 28, 36), (cx, cy), 23)
        pygame.draw.circle(c, (64, 99, 108), (cx, cy), 22, 1)
        if ratio > 0:
            draw_ring_arc(c, (cx, cy), 22, -math.pi / 2, -math.pi / 2 + ratio * math.tau,
                          AMBER if p.bomb_cd <= 0 else (85, 177, 199), 2)
        icon_col = AMBER if p.bomb_cd <= 0 else (104, 137, 145)
        if p.bomb_cd <= 0:
            for k in range(8):
                a = k * math.tau / 8
                pygame.draw.line(c, icon_col,
                                 (cx + math.cos(a) * 8, cy + math.sin(a) * 8),
                                 (cx + math.cos(a) * 14, cy + math.sin(a) * 14), 2)
            pygame.draw.circle(c, (255, 238, 190), (cx, cy), 4)
        else:
            pygame.draw.circle(c, icon_col, (cx, cy), 5, 1)
        TYPO.draw(c, "PULSE", 7, (157, 188, 198), (W - 182, cy - 12), "topleft", spacing=1)
        bomb_text = "就绪" if p.bomb_cd <= 0 else f"{p.bomb_cd:04.1f}s"
        TYPO.draw(c, bomb_text, 9, AMBER if p.bomb_cd <= 0 else (151, 177, 187),
                  (W - 182, cy + 2), "topleft", cn=True)
        TYPO.draw(c, "左键", 7, (107, 135, 144), (W - 182, cy + 16), "topleft", cn=True)
        # BOSS 血条
        if self.boss and not self.boss.dead:
            b = self.boss
            rect = pygame.Rect(W // 2 - 310, 64, 620, 34)
            draw_cut_panel(c, rect, (18, 8, 15, 210), (120, 48, 59), cut=7)
            TYPO.draw(c, b.name, 8, (255, 183, 185), (rect.x + 13, rect.y + 7),
                      "topleft", cn=True, spacing=1)
            pct = int(100 * clamp(b.hp / b.max_hp, 0, 1))
            TYPO.draw(c, f"{pct:03d}%", 8, (255, 141, 143), (rect.right - 13, rect.y + 7),
                      "topright")
            draw_bar(c, (rect.x + 13, rect.y + 21, rect.w - 26, 5),
                     b.hp / b.max_hp, (255, 83, 105), bg=(30, 10, 16), border=(100, 46, 52),
                     segments=False)
        # 低血量提示
        if self.mode == "playing" and hp_ratio < 0.3:
            pulse = 0.4 + 0.6 * abs(math.sin(self.t * 4.5))
            border = pygame.Surface((W, H), pygame.SRCALPHA)
            pygame.draw.rect(border, (255, 49, 70, int(45 * pulse)), (0, 0, W, H), 7)
            c.blit(border, (0, 0))
            TYPO.draw(c, "HULL CRITICAL", 11, dim((255, 95, 103), 0.7 + 0.3 * pulse),
                      (W / 2, H - 94), "center", bold=True, spacing=3)
        # 游戏内简短提示
        if self.wave == 1 and self.run_time < 7.0:
            alpha = int(255 * clamp((7.0 - self.run_time) / 1.5, 0, 1))
            TYPO.draw(c, "移动鼠标操控 · 自动开火 · 左键释放脉冲炸弹", 10,
                      (152, 204, 219), (W / 2, H - 116), "center", cn=True, alpha=alpha)

    def _draw_icon_button(self, rect: pygame.Rect, kind: str, muted: bool = False):
        hover = self.is_hover(rect)
        draw_cut_panel(self.canvas, rect, (7, 16, 27, 190),
                       (101, 194, 218) if hover else (53, 110, 128), cut=6)
        cx, cy = rect.center
        color = CYAN if hover else (148, 193, 207)
        if kind == "pause":
            pygame.draw.rect(self.canvas, color, (cx - 5, cy - 7, 3, 14))
            pygame.draw.rect(self.canvas, color, (cx + 2, cy - 7, 3, 14))
        else:
            pygame.draw.polygon(self.canvas, color, [
                (cx - 7, cy - 4), (cx - 3, cy - 4), (cx + 2, cy - 8),
                (cx + 2, cy + 8), (cx - 3, cy + 4), (cx - 7, cy + 4),
            ])
            if muted:
                pygame.draw.line(self.canvas, (255, 100, 113),
                                 (cx - 8, cy - 8), (cx + 8, cy + 8), 2)
            else:
                draw_ring_arc(self.canvas, (cx, cy), 8, -0.9, 0.9, color, 1)
                draw_ring_arc(self.canvas, (cx, cy), 11, -0.8, 0.8, color, 1)

    def _draw_sound_button(self):
        self._draw_icon_button(self.sound_rect, "sound", self.audio.muted)

    # ---- 标题、升级、暂停、结算 -------------------------------------------
    def _draw_title(self):
        c = self.canvas
        # 中央光晕
        c.blit(self.title_aura, (W // 2 - self.title_aura.get_width() // 2,
                                 196 - self.title_aura.get_height() // 2))
        # 准星装饰
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        for radius, alpha in ((194, 26), (252, 15), (310, 8)):
            pygame.draw.circle(overlay, (87, 215, 239, alpha), (W // 2, 208), radius, 1)
        for k in range(4):
            a = k * math.pi / 2 + 0.25
            x1 = W // 2 + math.cos(a) * 186
            y1 = 208 + math.sin(a) * 186
            x2 = W // 2 + math.cos(a) * 208
            y2 = 208 + math.sin(a) * 208
            pygame.draw.line(overlay, (97, 222, 242, 50), (x1, y1), (x2, y2), 1)
        pygame.draw.line(overlay, (70, 165, 193, 40), (180, 88), (1100, 88), 1)
        pygame.draw.line(overlay, (70, 165, 193, 28), (180, 632), (1100, 632), 1)
        c.blit(overlay, (0, 0))

        # 顶栏
        TYPO.draw(c, "NOVA CARRIER / 2049", 8, (102, 151, 171), (32, 26), "topleft", spacing=2)
        TYPO.draw(c, "MOUSE CONTROL ONLY", 8, (102, 151, 171), (W - 128, 26), "topright", spacing=2)

        # 标题
        TYPO.draw(c, "SKY ROGUE // 空战强化行动", 10, (139, 218, 235), (W / 2, 96),
                  "center", cn=True, spacing=3)
        logo = self.title_logo
        c.blit(logo, (W // 2 - logo.get_width() // 2, 128))
        TYPO.draw(c, "S K Y   R O G U E", 13, AMBER, (W / 2, 284), "center", bold=True, spacing=5)
        TYPO.draw(c, "穿越 8 波封锁空域。每波结束三选一强化，", 12, (171, 207, 221), (W / 2, 314),
                  "center", cn=True)
        TYPO.draw(c, "拼出这一局独一无二的战机。", 12, (171, 207, 221), (W / 2, 338),
                  "center", cn=True)

        # 操作说明条
        strip = pygame.Rect(W // 2 - 360, 368, 720, 72)
        draw_cut_panel(c, strip, (7, 17, 29, 185), (54, 116, 136), cut=14)
        columns = [
            ("mouse", "移动鼠标", "操控战机"),
            ("auto", "自动开火", "专注走位"),
            ("click", "点击左键", "脉冲炸弹"),
        ]
        for i, (icon, title, sub) in enumerate(columns):
            x = strip.x + i * strip.w / 3 + strip.w / 6
            icon_x = x - (66 if icon == "auto" else 58)
            self._draw_control_icon((icon_x, strip.centery), icon)
            TYPO.draw(c, title, 11, (222, 245, 250), (x - 22, strip.centery - 10),
                      "midleft", cn=True, bold=True)
            TYPO.draw(c, sub, 9, (126, 172, 188), (x - 22, strip.centery + 8),
                      "midleft", cn=True)

        # 开始按钮
        hover = self.is_hover(self.start_rect)
        self._draw_primary_button(self.start_rect, "开始出击", "LAUNCH MISSION", hover)

        best_text = f"历史最佳  {self.best:07d}"
        TYPO.draw(c, best_text, 9, (130, 169, 185), (W / 2, 562), "center", cn=True, spacing=1)
        TYPO.draw(c, "鼠标即航向", 8, (89, 131, 149), (W / 2, 582), "center", cn=True, spacing=2)

        # 左下/右下角信息
        TYPO.draw(c, "EST. 2049 / CARRIER «NOVA»", 7, (82, 124, 142), (32, H - 28),
                  "topleft", spacing=2)
        TYPO.draw(c, "8 WAVES / 2 DREADNOUGHTS / NO RETREAT", 7, (82, 124, 142),
                  (W - 32, H - 28), "topright", spacing=2)

    def _draw_control_icon(self, pos, kind: str):
        c = self.canvas
        x, y = pos
        if kind == "mouse":
            pygame.draw.rect(c, (101, 205, 226), (x, y - 11, 16, 22), 1, border_radius=8)
            pygame.draw.line(c, CYAN, (x + 8, y - 6), (x + 8, y + 1), 2)
        elif kind == "auto":
            pygame.draw.rect(c, (255, 194, 108), (x, y - 9, 30, 18), 1)
            TYPO.draw(c, "AUTO", 7, AMBER, (x + 15, y), "center", spacing=1)
        else:
            pygame.draw.rect(c, (101, 205, 226), (x + 1, y - 11, 15, 22), 1, border_radius=8)
            pygame.draw.polygon(c, (62, 166, 192), [(x + 2, y - 10), (x + 8, y - 10),
                                                    (x + 8, y - 1), (x + 2, y - 1)])
            pygame.draw.line(c, CYAN, (x + 8, y - 8), (x + 8, y - 1), 1)

    def _draw_primary_button(self, rect: pygame.Rect, label: str, sub: str, hover: bool):
        fill = (77, 224, 242) if hover else (56, 192, 216)
        border = (194, 252, 255) if hover else (118, 235, 250)
        if hover:
            glow = pygame.Surface((rect.w + 32, rect.h + 32), pygame.SRCALPHA)
            pts = cut_points(pygame.Rect(0, 0, rect.w + 32, rect.h + 32), 22)
            pygame.draw.lines(glow, (*CYAN, 50), True, pts, 2)
            self.canvas.blit(glow, (rect.x - 16, rect.y - 16))
        draw_cut_panel(self.canvas, rect, (*fill, 255), border, cut=16, width=2)
        # 斜切光带
        sheen = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        pygame.draw.polygon(sheen, (255, 255, 255, 34),
                            [(0, 0), (rect.w * 0.38, 0), (rect.w * 0.22, rect.h), (0, rect.h)])
        self.canvas.blit(sheen, (rect.x, rect.y))
        TYPO.draw(self.canvas, label, 18, (5, 23, 32), (rect.centerx, rect.centery - 8),
                  "center", cn=True, bold=True, spacing=5)
        TYPO.draw(self.canvas, sub, 7, (17, 55, 67), (rect.centerx, rect.centery + 16),
                  "center", spacing=3)
        # 右侧箭头
        ax = rect.right - 25
        ay = rect.centery
        pygame.draw.lines(self.canvas, (19, 66, 77), False,
                          [(ax - 4, ay - 5), (ax + 2, ay), (ax - 4, ay + 5)], 2)

    def _draw_upgrade(self):
        c = self.canvas
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        overlay.fill((3, 8, 15, 218))
        c.blit(overlay, (0, 0))
        # 中央冷光
        glow = alpha_glow(430, (28, 103, 126), 20)
        c.blit(glow, (W // 2 - 430, H // 2 - 430))
        TYPO.draw(c, f"WAVE {self.wave:02d} CLEARED", 10, CYAN, (W / 2, 90), "center", spacing=3)
        TYPO.draw(c, "选择一项强化", 38, WHITE, (W / 2, 116), "midtop", cn=True, bold=True, spacing=8)
        TYPO.draw(c, "本局有效 · 强化可叠加 · 整备 +8 HULL", 10, (137, 183, 199), (W / 2, 174),
                  "center", cn=True)

        for i, (rect, card) in enumerate(zip(self.card_rects, self.cards)):
            offset = (1 - ease_out_back(clamp((self.upgrade_anim - i * 0.075) / 0.45, 0, 1))) * 26
            self._draw_card(pygame.Rect(rect.x, rect.y + int(offset), rect.w, rect.h), card, i)

        TYPO.draw(c, "下一个空域已侦测到敌机信号", 9, (98, 139, 157), (W / 2 - 70, 616),
                  "center", cn=True, spacing=1)
        pygame.draw.line(c, (48, 97, 113), (W / 2 + 54, 620), (W / 2 + 96, 620), 1)
        TYPO.draw(c, "点击卡片继续", 9, (143, 183, 197), (W / 2 + 146, 616), "center", cn=True)

    def _draw_card(self, rect: pygame.Rect, card: Card, index: int):
        c = self.canvas
        up = card.data
        rar = up["rarity"]
        color = RARITY_COLOR[rar]
        hover = self.is_hover(rect)
        if self.upgrade_locked:
            hover = False
        draw_rect = pygame.Rect(rect)
        if hover:
            draw_rect.y -= 6
        # 外发光
        if hover:
            glow = pygame.Surface((draw_rect.w + 26, draw_rect.h + 26), pygame.SRCALPHA)
            pts = cut_points(pygame.Rect(0, 0, draw_rect.w + 26, draw_rect.h + 26), 20)
            pygame.draw.lines(glow, (*color, 80), True, pts, 2)
            c.blit(glow, (draw_rect.x - 13, draw_rect.y - 13))
        draw_cut_panel(c, draw_rect, (10, 22, 35, 245),
                       color if hover else dim(color, 0.58), cut=17, width=2 if hover else 1)
        # 顶部角标
        TYPO.draw(c, RARITY_LABEL[rar], 8, color, (draw_rect.x + 20, draw_rect.y + 16),
                  "topleft", cn=True, bold=True, spacing=2)
        TYPO.draw(c, RARITY_EN[rar], 7, dim(color, 0.58),
                  (draw_rect.right - 20, draw_rect.y + 16), "topright", spacing=2)
        # 等级
        level = self.upgrades.get(up["id"], 0)
        if level > 0:
            TYPO.draw(c, f"Lv.{level + 1}", 8, (171, 201, 211),
                      (draw_rect.right - 20, draw_rect.y + 32), "topright")
        else:
            TYPO.draw(c, "NEW", 7, color, (draw_rect.right - 20, draw_rect.y + 32), "topright",
                      spacing=2)
        # 图标框
        icon_rect = pygame.Rect(draw_rect.x + 20, draw_rect.y + 56, 52, 52)
        draw_cut_panel(c, icon_rect, (*dim(color, 0.10), 220), dim(color, 0.55), cut=8)
        self._draw_upgrade_icon(up["icon"], icon_rect.center, 28, color)
        # 名称
        TYPO.draw(c, up["name"], 21, (238, 251, 255), (draw_rect.x + 20, draw_rect.y + 122),
                  "topleft", cn=True, bold=True, spacing=1)
        TYPO.draw(c, up["en"], 7, dim(color, 0.65), (draw_rect.x + 20, draw_rect.y + 153),
                  "topleft", spacing=1)
        # 描述
        TYPO.draw_lines(c, up["desc"], 11, (148, 185, 199),
                        (draw_rect.x + 20, draw_rect.y + 174), draw_rect.w - 40,
                        line_gap=4, cn=True, anchor="topleft")
        # 底部
        pygame.draw.line(c, (45, 82, 97), (draw_rect.x + 20, draw_rect.bottom - 48),
                         (draw_rect.right - 20, draw_rect.bottom - 48), 1)
        TYPO.draw(c, "点击选择", 8, (132, 171, 184) if not hover else (220, 247, 252),
                  (draw_rect.x + 20, draw_rect.bottom - 31), "topleft", cn=True, spacing=1)
        arrow_col = color if hover else (115, 155, 168)
        ax = draw_rect.right - 27
        ay = draw_rect.bottom - 26
        pygame.draw.lines(c, arrow_col, False,
                          [(ax - 5, ay - 5), (ax + 1, ay), (ax - 5, ay + 5)], 2)

    def _draw_upgrade_icon(self, icon: str, center, size: int, color):
        cx, cy = center
        s = size / 2
        c = self.canvas
        if icon == "damage":
            pygame.draw.circle(c, color, (int(cx), int(cy)), int(s * 0.75), 2)
            pygame.draw.circle(c, color, (int(cx), int(cy)), int(s * 0.22), 1)
            for a in (0, math.pi / 2, math.pi, math.pi * 1.5):
                pygame.draw.line(c, color, (cx + math.cos(a) * s * 0.58, cy + math.sin(a) * s * 0.58),
                                 (cx + math.cos(a) * s, cy + math.sin(a) * s), 2)
        elif icon == "rate":
            pygame.draw.polygon(c, color, [(cx + 2, cy - s), (cx - s * 0.55, cy + s * 0.08),
                                           (cx - s * 0.02, cy + s * 0.08), (cx - s * 0.18, cy + s),
                                           (cx + s * 0.62, cy - s * 0.2), (cx + s * 0.08, cy - s * 0.2)])
        elif icon == "spread":
            for dx, ang in ((-0.55, -0.48), (0, 0), (0.55, 0.48)):
                x1 = cx + dx * s
                y = cy + s * 0.8
                pygame.draw.line(c, color, (x1, y), (x1 + math.sin(ang) * s * 1.1, cy - s * 0.8), 2)
                pygame.draw.polygon(c, color, [(x1 + math.sin(ang) * s * 1.1 - 3, cy - s * 0.8 + 2),
                                               (x1 + math.sin(ang) * s * 1.1, cy - s * 0.8),
                                               (x1 + math.sin(ang) * s * 1.1 + 3, cy - s * 0.8 + 2)])
        elif icon == "pierce":
            pygame.draw.line(c, color, (cx - s, cy), (cx + s, cy), 2)
            for off in (-0.35, 0.05, 0.45):
                pygame.draw.lines(c, color, False, [(cx + off * s - 8, cy - 7),
                                                    (cx + off * s, cy),
                                                    (cx + off * s - 8, cy + 7)], 2)
        elif icon == "armor":
            pts = [(cx, cy - s), (cx + s * 0.78, cy - s * 0.45),
                   (cx + s * 0.58, cy + s * 0.5), (cx, cy + s),
                   (cx - s * 0.58, cy + s * 0.5), (cx - s * 0.78, cy - s * 0.45)]
            pygame.draw.polygon(c, color, pts, 2)
            pygame.draw.circle(c, color, (int(cx), int(cy + 1)), int(s * 0.2), 1)
        elif icon == "shield":
            pts = [(cx, cy - s), (cx + s * 0.8, cy - s * 0.55),
                   (cx + s * 0.65, cy + s * 0.25), (cx, cy + s),
                   (cx - s * 0.65, cy + s * 0.25), (cx - s * 0.8, cy - s * 0.55)]
            pygame.draw.polygon(c, color, pts, 2)
            pygame.draw.arc(c, color, (cx - s * 0.5, cy - s * 0.5, s, s), 0.2, math.pi - 0.2, 2)
        elif icon == "repair":
            pygame.draw.circle(c, color, (int(cx - s * 0.3), int(cy - s * 0.25)), int(s * 0.55), 2)
            pygame.draw.line(c, color, (cx, cy - s * 0.02), (cx + s * 0.7, cy + s * 0.68), 4)
            pygame.draw.circle(c, color, (int(cx + s * 0.78), int(cy + s * 0.78)), 3)
        elif icon == "missile":
            pygame.draw.polygon(c, color, [(cx, cy - s), (cx + s * 0.38, cy + s * 0.3),
                                           (cx, cy + s * 0.15), (cx - s * 0.38, cy + s * 0.3)], 2)
            pygame.draw.line(c, color, (cx, cy - s * 0.55), (cx, cy + s * 0.35), 1)
            pygame.draw.line(c, color, (cx - s * 0.4, cy + s * 0.55), (cx - s * 0.15, cy + s), 2)
            pygame.draw.line(c, color, (cx + s * 0.4, cy + s * 0.55), (cx + s * 0.15, cy + s), 2)
        elif icon == "bomb":
            pygame.draw.circle(c, color, (int(cx), int(cy)), int(s * 0.45), 2)
            for k in range(8):
                a = k * math.tau / 8
                pygame.draw.line(c, color, (cx + math.cos(a) * s * 0.68, cy + math.sin(a) * s * 0.68),
                                 (cx + math.cos(a) * s, cy + math.sin(a) * s), 2)
        elif icon == "crit":
            pts = []
            for k in range(10):
                a = -math.pi / 2 + k * math.pi / 5
                rr = s if k % 2 == 0 else s * 0.42
                pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
            pygame.draw.polygon(c, color, pts, 2)
        elif icon == "nanite":
            pts = [(cx + math.cos(math.pi / 3 * k - math.pi / 2) * s * 0.85,
                    cy + math.sin(math.pi / 3 * k - math.pi / 2) * s * 0.85) for k in range(6)]
            pygame.draw.polygon(c, color, pts, 2)
            pygame.draw.line(c, color, (cx - s * 0.32, cy), (cx + s * 0.32, cy), 2)
            pygame.draw.line(c, color, (cx, cy - s * 0.32), (cx, cy + s * 0.32), 2)
        elif icon == "magnet":
            pygame.draw.arc(c, color, (cx - s * 0.7, cy - s, s * 1.4, s * 1.9),
                            math.pi, math.tau, 3)
            pygame.draw.line(c, color, (cx - s * 0.7, cy), (cx - s * 0.7, cy + s * 0.6), 3)
            pygame.draw.line(c, color, (cx + s * 0.7, cy), (cx + s * 0.7, cy + s * 0.6), 3)
            pygame.draw.line(c, color, (cx - s * 0.7, cy + s * 0.6), (cx - s * 0.7, cy + s), 3)
            pygame.draw.line(c, color, (cx + s * 0.7, cy + s * 0.6), (cx + s * 0.7, cy + s), 3)

    def _draw_pause(self):
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        overlay.fill((3, 8, 14, 190))
        self.canvas.blit(overlay, (0, 0))
        panel = pygame.Rect(W // 2 - 240, 190, 480, 350)
        draw_cut_panel(self.canvas, panel, (8, 18, 30, 246), (79, 184, 210), cut=20, width=1)
        TYPO.draw(self.canvas, "TACTICAL PAUSE", 9, CYAN, (W / 2, 222), "center", spacing=4)
        TYPO.draw(self.canvas, "战斗暂停", 32, WHITE, (W / 2, 240), "midtop", cn=True, bold=True, spacing=6)
        TYPO.draw(self.canvas, "空域状态已冻结", 10, (136, 177, 192), (W / 2, 318),
                  "center", cn=True)
        self._draw_primary_button(self.resume_rect, "返回战场", "RESUME", self.is_hover(self.resume_rect))
        self._draw_text_button(self.quit_rect, "放弃本次行动", self.is_hover(self.quit_rect))

    def _draw_text_button(self, rect: pygame.Rect, text: str, hover: bool):
        color = CYAN if hover else (139, 176, 190)
        TYPO.draw(self.canvas, text, 10, color, rect.center, "center", cn=True, spacing=1)
        if hover:
            pygame.draw.line(self.canvas, color, (rect.centerx - 38, rect.bottom - 4),
                             (rect.centerx + 38, rect.bottom - 4), 1)

    def _draw_end(self):
        victory = self.mode == "victory"
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        overlay.fill((3, 8, 14, 218))
        self.canvas.blit(overlay, (0, 0))
        panel = pygame.Rect(W // 2 - 280, 82, 560, 560)
        border = AMBER if victory else (190, 84, 94)
        draw_cut_panel(self.canvas, panel, (8, 17, 28, 250), border, cut=22, width=1)
        TYPO.draw(self.canvas, "MISSION COMPLETE" if victory else "MISSION FAILED", 9,
                  AMBER if victory else RED, (W / 2, 112), "center", spacing=4)
        TYPO.draw(self.canvas, "空域肃清" if victory else "战机坠毁", 36, WHITE,
                  (W / 2, 128), "midtop", cn=True, bold=True, spacing=8)
        desc = "你活着穿过了最后一道防线。" if victory else "信号消失在云层之上。"
        TYPO.draw(self.canvas, desc, 11, (148, 186, 200), (W / 2, 194), "center", cn=True)

        TYPO.draw(self.canvas, "FINAL SCORE", 8, (121, 166, 183), (W / 2, 232), "center", spacing=3)
        TYPO.draw(self.canvas, f"{self.score:07d}", 48, WHITE, (W / 2, 246), "midtop", bold=True)
        if self.new_record:
            badge = pygame.Rect(W // 2 - 57, 306, 114, 20)
            draw_cut_panel(self.canvas, badge, (44, 32, 14, 230), AMBER, cut=5)
            TYPO.draw(self.canvas, "NEW RECORD", 7, AMBER, badge.center, "center", spacing=2)

        stats_rect = pygame.Rect(W // 2 - 220, 342, 440, 78)
        draw_cut_panel(self.canvas, stats_rect, (6, 14, 23, 220), (47, 92, 107), cut=8)
        stats = [
            ("抵达波次", f"{min(self.wave, TOTAL_WAVES):02d} / {TOTAL_WAVES:02d}"),
            ("击落敌机", f"{self.kills:03d}"),
            ("存活时间", self._format_time(self.run_time)),
        ]
        for i, (label, value) in enumerate(stats):
            x = stats_rect.x + i * stats_rect.w / 3 + stats_rect.w / 6
            TYPO.draw(self.canvas, label, 9, (123, 165, 180), (x, stats_rect.y + 18),
                      "center", cn=True)
            TYPO.draw(self.canvas, value, 18, (225, 246, 251), (x, stats_rect.y + 39),
                      "center", bold=True)
            if i > 0:
                pygame.draw.line(self.canvas, (43, 79, 92),
                                 (stats_rect.x + i * stats_rect.w / 3, stats_rect.y + 14),
                                 (stats_rect.x + i * stats_rect.w / 3, stats_rect.bottom - 14), 1)

        TYPO.draw(self.canvas, f"历史最佳  {self.best:07d}", 9, (128, 168, 183),
                  (W / 2, 452), "center", cn=True)
        self._draw_primary_button(self.restart_rect, "再次出击", "REDEPLOY",
                                  self.is_hover(self.restart_rect))
        self._draw_text_button(self.home_rect, "返回标题", self.is_hover(self.home_rect))

    def _draw_banner(self):
        b = self.banner
        if not b:
            return
        t = b["t"]
        dur = b["dur"]
        enter = ease_out_cubic(clamp(t / 0.28, 0, 1))
        fade = clamp((dur - t) / 0.45, 0, 1)
        if fade <= 0:
            return
        alpha = int(255 * fade)
        y = 202 + (1 - enter) * 18
        color = RED if b["boss"] else CYAN
        panel = pygame.Rect(W // 2 - 250, int(y), 500, 96)
        draw_cut_panel(self.canvas, panel, (7, 16, 27, int(180 * fade)),
                       (*color, int(130 * fade)), cut=15)
        TYPO.draw(self.canvas, b["en"], 9, dim(color, 0.85), (W / 2, panel.y + 14),
                  "center", alpha=alpha, spacing=3)
        TYPO.draw(self.canvas, b["title"], 31, WHITE, (W / 2, panel.y + 30),
                  "midtop", cn=True, bold=True, spacing=5, alpha=alpha)
        TYPO.draw(self.canvas, b["sub"], 10, (158, 200, 213), (W // 2, panel.y + 76),
                  "center", cn=True, alpha=alpha)
        left = panel.x + 52
        right = panel.right - 52
        line_y = panel.bottom - 9
        pygame.draw.line(self.canvas, dim(color, 0.45),
                         (left, line_y), (W // 2 - 90, line_y), 1)
        pygame.draw.line(self.canvas, dim(color, 0.45),
                         (W // 2 + 90, line_y), (right, line_y), 1)

    def _draw_toasts(self):
        y = H - 152
        for toast in reversed(self.toasts[-3:]):
            life = toast["life"]
            dur = toast["dur"]
            a = clamp(life / 0.22, 0, 1) * clamp((dur - life) / 0.35, 0, 1)
            if a <= 0:
                y -= 32
                continue
            text = toast["text"]
            font = TYPO.font(10, False, True)
            width = font.size(text)[0] + 34
            rect = pygame.Rect(W // 2 - width // 2, int(y), width, 26)
            draw_cut_panel(self.canvas, rect, (7, 19, 29, int(210 * a)),
                           (*toast["color"], int(110 * a)), cut=6)
            TYPO.draw(self.canvas, text, 10, toast["color"], rect.center, "center",
                      cn=True, alpha=int(255 * a))
            y -= 32

    def _draw_frame_corners(self):
        c = self.canvas
        col = (85, 197, 220)
        for x, y, sx, sy in ((10, 10, 1, 1), (W - 10, 10, -1, 1),
                             (10, H - 10, 1, -1), (W - 10, H - 10, -1, -1)):
            pygame.draw.line(c, col, (x, y), (x + sx * 22, y), 1)
            pygame.draw.line(c, col, (x, y), (x, y + sy * 22), 1)

    def _draw_cursor(self):
        if not self.mouse_inside:
            return
        x, y = self.mouse
        hover = False
        if self.mode == "title":
            hover = self.is_hover(self.start_rect) or self.is_hover(self.sound_rect)
        elif self.mode == "playing":
            hover = self.is_hover(self.pause_rect) or self.is_hover(self.sound_rect)
        elif self.mode == "upgrade":
            hover = any(r.collidepoint(self.mouse) for r in self.card_rects)
        elif self.mode == "paused":
            hover = (self.is_hover(self.resume_rect) or self.is_hover(self.quit_rect)
                     or self.is_hover(self.sound_rect))
        elif self.mode in ("gameover", "victory"):
            hover = self.is_hover(self.restart_rect) or self.is_hover(self.home_rect)
        col = AMBER if hover else CYAN
        additive_blit(self.canvas, radial_glow(20, col, 0.5), (x, y))
        pygame.draw.circle(self.canvas, col, (int(x), int(y)), 10, 1)
        pygame.draw.circle(self.canvas, (230, 253, 255), (int(x), int(y)), 2)
        pygame.draw.line(self.canvas, col, (x, y - 16), (x, y - 9), 1)
        pygame.draw.line(self.canvas, col, (x, y + 9), (x, y + 16), 1)
        pygame.draw.line(self.canvas, col, (x - 16, y), (x - 9, y), 1)
        pygame.draw.line(self.canvas, col, (x + 9, y), (x + 16, y), 1)

    @staticmethod
    def _format_time(seconds: float) -> str:
        seconds = int(max(0, seconds))
        return f"{seconds // 60}:{seconds % 60:02d}"


# ─────────────────────────────────────────────────────────────────────────────
# 窗口与主循环
# ─────────────────────────────────────────────────────────────────────────────

def compute_view(window_size):
    ww, wh = window_size
    scale = min(ww / W, wh / H)
    dw, dh = int(W * scale), int(H * scale)
    return pygame.Rect((ww - dw) // 2, (wh - dh) // 2, dw, dh)


def window_to_game(pos, view_rect):
    if not view_rect.collidepoint(pos):
        return None
    x = (pos[0] - view_rect.x) / max(1, view_rect.w) * W
    y = (pos[1] - view_rect.y) / max(1, view_rect.h) * H
    return (clamp(x, 0, W), clamp(y, 0, H))


def make_window_icon():
    icon = pygame.Surface((64, 64), pygame.SRCALPHA)
    pygame.draw.polygon(icon, (16, 44, 61), [(32, 4), (39, 27), (58, 46), (38, 40),
                                             (32, 58), (26, 40), (6, 46), (25, 27)])
    pygame.draw.lines(icon, CYAN, True, [(32, 4), (39, 27), (58, 46), (38, 40),
                                         (32, 58), (26, 40), (6, 46), (25, 27)], 2)
    pygame.draw.circle(icon, AMBER, (32, 27), 3)
    return icon


async def main():
    pygame.mixer.pre_init(44100, -16, 1, 512)
    pygame.init()
    screen = pygame.display.set_mode((1152, 648), pygame.RESIZABLE)
    pygame.display.set_caption(f"{MISSION_NAME} · {MISSION_EN}")
    try:
        pygame.display.set_icon(make_window_icon())
    except Exception:
        pass
    pygame.mouse.set_visible(False)
    clock = pygame.time.Clock()
    game = Game(audio_enabled=True)
    view_rect = compute_view(screen.get_size())
    running = True
    mouse_pos = pygame.mouse.get_pos()
    mapped = window_to_game(mouse_pos, view_rect)
    if mapped:
        game.set_mouse(mapped, True)
    else:
        game.mouse_inside = False

    while running:
        dt = clock.tick(FPS) / 1000.0
        await asyncio.sleep(0)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.VIDEORESIZE:
                size = (max(640, event.w), max(360, event.h))
                screen = pygame.display.set_mode(size, pygame.RESIZABLE)
                view_rect = compute_view(screen.get_size())
                mapped = window_to_game(pygame.mouse.get_pos(), view_rect)
                if mapped:
                    game.set_mouse(mapped, True)
                else:
                    game.mouse_inside = False
            elif event.type == pygame.MOUSEMOTION:
                view_rect = compute_view(screen.get_size())
                mapped = window_to_game(event.pos, view_rect)
                if mapped:
                    game.set_mouse(mapped, True)
                else:
                    game.mouse_inside = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                view_rect = compute_view(screen.get_size())
                mapped = window_to_game(event.pos, view_rect)
                if mapped:
                    game.set_mouse(mapped, True)
                    game.handle_click(mapped)
            elif event.type == pygame.WINDOWFOCUSLOST:
                game.focus_lost()

        game.update(dt)
        canvas = game.render()
        screen.fill((3, 6, 11))
        if view_rect.size == (W, H):
            screen.blit(canvas, view_rect.topleft)
        else:
            scaled = pygame.transform.smoothscale(canvas, view_rect.size)
            screen.blit(scaled, view_rect.topleft)
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    asyncio.run(main())
