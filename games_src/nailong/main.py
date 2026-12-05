# -*- coding: utf-8 -*-
"""奶龙粉粉键盘 · 单文件版（pygame）

直接运行：python nailong_keyboard.py
依赖：pip install pygame

功能：
  1. 粉色键帽，62 颗按键每颗都贴着一只不一样的小奶龙
     （奶龙由本文件里的绘图代码实时画出，不需要任何图片素材）
  2. 按下（物理键盘 / 鼠标点击）时键帽会发光、下沉，并冒出爱心和星星
  3. 直接读物理键盘状态，窗口失焦时按真键盘，屏幕键盘照样同步亮
  4. 能打中文：默认走系统输入法；按 F1 可切内置拼音（词库已内嵌）
  5. 文本区支持换行、退格、Ctrl+V 粘贴

快捷键：F1 输入法 · F2 音效 · Esc 清空 · Ctrl+V 粘贴 · Ctrl+Q 退出
"""
import array
import base64
try:
    import ctypes
except Exception:      # 网页版（wasm）没有真正的 ctypes.windll
    ctypes = None
import json
import math
import os
import random
import sys
import zlib

import asyncio
import pygame

FONT_DIR = "/usr/share/fonts" if sys.platform == "emscripten" else "C:\\Windows\\Fonts"


def mix(c1, c2, t):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


# ================================================================ 一、键盘布局
class KeyDef:
    __slots__ = ("label", "vk", "char", "shift_char", "width", "kind")

    def __init__(self, label, vk, char="", shift_char="", width=1.0, kind="normal"):
        self.label = label
        self.vk = vk
        self.char = char
        self.shift_char = shift_char
        self.width = width
        self.kind = kind


# Windows 虚拟键码
VK = {
    "esc": 0x1B, "back": 0x08, "tab": 0x09, "enter": 0x0D,
    "caps": 0x14, "lshift": 0xA0, "rshift": 0xA1,
    "lctrl": 0xA2, "rctrl": 0xA3, "lalt": 0xA4, "ralt": 0xA5,
    "lwin": 0x5B, "menu": 0x5D, "space": 0x20,
    "`": 0xC0, "-": 0xBD, "=": 0xBB,
    "[": 0xDB, "]": 0xDD, "\\": 0xDC,
    ";": 0xBA, "'": 0xDE, ",": 0xBC, ".": 0xBE, "/": 0xBF,
}
for _c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    VK[_c.lower()] = ord(_c)
for _c in "0123456789":
    VK[_c] = ord(_c)


def _k(label, key, char="", shift_char="", width=1.0, kind="normal"):
    return KeyDef(label, VK[key] if key else 0, char, shift_char, width, kind)


ROW0 = [
    _k("Esc", "esc", width=1.25, kind="mod"),
    _k("`", "`", "`", "~"),
    _k("1", "1", "1", "!"), _k("2", "2", "2", "@"), _k("3", "3", "3", "#"),
    _k("4", "4", "4", "$"), _k("5", "5", "5", "%"), _k("6", "6", "6", "^"),
    _k("7", "7", "7", "&"), _k("8", "8", "8", "*"), _k("9", "9", "9", "("),
    _k("0", "0", "0", ")"),
    _k("-", "-", "-", "_"), _k("=", "=", "=", "+"),
    _k("退格", "back", width=1.75, kind="mod"),
]

ROW1 = [
    _k("Tab", "tab", width=1.5, kind="mod"),
    _k("Q", "q", "q", "Q"), _k("W", "w", "w", "W"), _k("E", "e", "e", "E"),
    _k("R", "r", "r", "R"), _k("T", "t", "t", "T"), _k("Y", "y", "y", "Y"),
    _k("U", "u", "u", "U"), _k("I", "i", "i", "I"), _k("O", "o", "o", "O"),
    _k("P", "p", "p", "P"),
    _k("[", "[", "[", "{"), _k("]", "]", "]", "}"),
    _k("\\", "\\", "\\", "|", width=1.5),
]

ROW2 = [
    _k("Caps", "caps", width=1.75, kind="mod"),
    _k("A", "a", "a", "A"), _k("S", "s", "s", "S"), _k("D", "d", "d", "D"),
    _k("F", "f", "f", "F"), _k("G", "g", "g", "G"), _k("H", "h", "h", "H"),
    _k("J", "j", "j", "J"), _k("K", "k", "k", "K"), _k("L", "l", "l", "L"),
    _k(";", ";", ";", ":"), _k("'", "'", "'", "\""),
    _k("Enter", "enter", width=2.25, kind="accent"),
]

ROW3 = [
    _k("Shift", "lshift", width=2.25, kind="mod"),
    _k("Z", "z", "z", "Z"), _k("X", "x", "x", "X"), _k("C", "c", "c", "C"),
    _k("V", "v", "v", "V"), _k("B", "b", "b", "B"), _k("N", "n", "n", "N"),
    _k("M", "m", "m", "M"),
    _k(",", ",", ",", "<"), _k(".", ".", ".", ">"), _k("/", "/", "/", "?"),
    _k("Shift", "rshift", width=2.75, kind="mod"),
]

ROW4 = [
    _k("Ctrl", "lctrl", width=1.5, kind="mod"),
    _k("Win", "lwin", width=1.25, kind="mod"),
    _k("Alt", "lalt", width=1.25, kind="mod"),
    _k("空格", "space", " ", " ", width=6.0, kind="space"),
    _k("Alt", "ralt", width=1.25, kind="mod"),
    _k("Fn", None, width=1.25, kind="mod"),
    _k("Menu", "menu", width=1.0, kind="mod"),
    _k("Ctrl", "rctrl", width=1.5, kind="mod"),
]

ROWS = [ROW0, ROW1, ROW2, ROW3, ROW4]
KEYS = [k for row in ROWS for k in row]
KEY_COUNT = len(KEYS)          # 62，每颗键都会分到一只不一样的小奶龙

# ================================================================ 二、奶龙贴纸（代码绘制）
S = 3                     # 超采样倍率，保证缩到 44px 时边缘依旧顺滑
CANVAS = 300              # 逻辑画布尺寸
OUT_SIZE = 128            # 输出图片尺寸

BODY_EYE = (62, 46, 50)
PINK = (255, 132, 170)
DEEP_PINK = (240, 92, 140)

PALETTES = [
    dict(body=(255, 213, 79),  belly=(255, 244, 190), horn=(246, 166, 56), wing=(255, 233, 150)),
    dict(body=(255, 225, 130), belly=(255, 250, 214), horn=(242, 172, 88), wing=(255, 240, 176)),
    dict(body=(255, 201, 122), belly=(255, 238, 210), horn=(237, 150, 75), wing=(255, 221, 168)),
    dict(body=(255, 232, 152), belly=(255, 251, 226), horn=(235, 160, 82), wing=(255, 243, 190)),
    dict(body=(255, 208, 88),  belly=(255, 241, 188), horn=(240, 156, 62), wing=(255, 229, 142)),
]
ACCENTS = [
    (255, 138, 178), (140, 219, 190), (196, 170, 240),
    (140, 190, 245), (255, 155, 135), (250, 205, 90),
]


class Pen:
    """在超采样画布上用逻辑坐标画画。"""

    def __init__(self, surf):
        self.s = surf

    def _r(self, rect):
        return [int(v * S) for v in rect]

    def ellipse(self, color, rect, width=0):
        pygame.draw.ellipse(self.s, color, self._r(rect), int(width * S))

    def circle(self, color, center, radius, width=0):
        pygame.draw.circle(self.s, color, (int(center[0] * S), int(center[1] * S)),
                           int(radius * S), int(width * S))

    def polygon(self, color, points):
        pygame.draw.polygon(self.s, color, [(int(x * S), int(y * S)) for x, y in points])

    def arc(self, color, rect, a0, a1, width=4):
        pygame.draw.arc(self.s, color, self._r(rect), a0, a1, max(1, int(width * S)))

    def line(self, color, p0, p1, width=3):
        pygame.draw.line(self.s, color, (p0[0] * S, p0[1] * S), (p1[0] * S, p1[1] * S),
                         max(1, int(width * S)))

    def heart(self, cx, cy, size, color):
        pts = []
        for i in range(40):
            t = math.pi * 2 * i / 40
            x = 16 * math.sin(t) ** 3
            y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
            pts.append((cx + x * size / 32, cy + y * size / 32))
        self.polygon(color, pts)

    def star(self, cx, cy, radius, color, points=5, inner=0.42, rot=-math.pi / 2):
        pts = []
        for i in range(points * 2):
            r = radius if i % 2 == 0 else radius * inner
            a = rot + math.pi * i / points
            pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
        self.polygon(color, pts)

    def sparkle(self, cx, cy, r, color):
        pts = [(cx, cy - r), (cx + r * 0.22, cy - r * 0.22), (cx + r, cy),
               (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
               (cx - r * 0.22, cy + r * 0.22), (cx - r, cy),
               (cx - r * 0.22, cy - r * 0.22)]
        self.polygon(color, pts)

    def soft(self, color, alpha, rect):
        """半透明色块（先画到临时层再整体叠加）。"""
        w, h = int(rect[2] * S), int(rect[3] * S)
        if w <= 0 or h <= 0:
            return
        layer = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.ellipse(layer, (*color, alpha), (0, 0, w, h))
        self.s.blit(layer, (int(rect[0] * S), int(rect[1] * S)))


def draw_eyes(p, expr, pal):
    """按表情画眼睛。"""
    eye_l, eye_r = (112, 110), (188, 110)
    w, h = 34, 42
    dark = BODY_EYE
    lash = mix(pal["body"], (150, 90, 40), 0.55)

    def open_eye(cx, cy, scale=1.0):
        p.ellipse(dark, (cx - w * scale / 2, cy - h * scale / 2, w * scale, h * scale))
        p.circle((255, 255, 255), (cx - 8 * scale, cy - 12 * scale), 10 * scale)
        p.circle((255, 255, 255), (cx + 8 * scale, cy + 10 * scale), 4.2 * scale)

    def happy_eye(cx, cy):
        p.arc(dark, (cx - 19, cy - 4, 38, 30), math.pi * 0.08, math.pi * 0.92, 7)

    def wink_eye(cx, cy):
        p.arc(dark, (cx - 18, cy - 2, 36, 26), math.pi * 0.1, math.pi * 0.9, 6)

    def sleepy_eye(cx, cy):
        p.ellipse(dark, (cx - w / 2, cy - 14, w, 30))
        p.ellipse(pal["body"], (cx - w / 2 - 2, cy - 22, w + 4, 26))
        p.line(lash, (cx - 17, cy - 3), (cx + 17, cy - 3), 4)

    if expr == 0:
        open_eye(*eye_l); open_eye(*eye_r)
    elif expr == 1:
        happy_eye(*eye_l); happy_eye(*eye_r)
    elif expr == 2:
        open_eye(*eye_l); wink_eye(*eye_r)
    elif expr == 3:
        sleepy_eye(*eye_l); sleepy_eye(*eye_r)
    elif expr == 4:
        open_eye(*eye_l, 1.12); open_eye(*eye_r, 1.12)
    elif expr == 5:
        open_eye(*eye_l, 0.95); open_eye(*eye_r, 0.95)
        p.line(lash, (94, 78), (128, 70), 5)
        p.line(lash, (172, 70), (206, 78), 5)
    else:  # 爱心眼
        p.heart(eye_l[0], eye_l[1], 30, DEEP_PINK)
        p.heart(eye_r[0], eye_r[1], 30, DEEP_PINK)
        p.sparkle(eye_l[0] - 7, eye_l[1] - 8, 6, (255, 255, 255))
        p.sparkle(eye_r[0] - 7, eye_r[1] - 8, 6, (255, 255, 255))


def draw_mouth(p, expr, pal):
    dark = (128, 62, 68)
    tongue = (255, 146, 160)
    if expr in (0, 1, 6):
        p.ellipse(dark, (128, 148, 44, 32))
        p.ellipse(tongue, (138, 164, 24, 16))
        if expr == 1:
            p.ellipse((255, 255, 255), (133, 151, 12, 9))
    elif expr == 2:
        p.ellipse(dark, (130, 150, 40, 28))
        p.polygon((255, 255, 255), [(136, 152), (150, 152), (140, 166)])
    elif expr == 3:
        p.ellipse(dark, (141, 154, 18, 20))
    elif expr == 4:
        p.ellipse((110, 58, 64), (136, 150, 28, 32))
        p.ellipse(tongue, (143, 168, 14, 10))
    elif expr == 5:
        p.arc(dark, (130, 146, 18, 18), 0.1, math.pi * 0.9, 4)
        p.arc(dark, (152, 146, 18, 18), 0.1, math.pi * 0.9, 4)
    p.circle(mix(pal["body"], (160, 100, 50), 0.35), (137, 140), 3.4)
    p.circle(mix(pal["body"], (160, 100, 50), 0.35), (163, 140), 3.4)


def draw_accessory(p, acc, pal, accent):
    if acc == 0:      # 蝴蝶结
        p.heart(76, 52, 30, accent)
        p.heart(104, 48, 30, mix(accent, (255, 255, 255), 0.25))
        p.circle(mix(accent, (255, 255, 255), 0.45), (90, 51), 9)
        p.circle(accent, (90, 51), 5)
    elif acc == 1:    # 小皇冠
        p.polygon((255, 206, 84), [(104, 40), (112, 14), (130, 30), (150, 8),
                                   (170, 30), (188, 14), (196, 40)])
        p.ellipse((255, 206, 84), (101, 30, 98, 18))
        for x in (112, 150, 188):
            p.circle((255, 255, 255), (x, 20 if x != 150 else 14), 3.4)
    elif acc == 2:    # 小花
        for a in range(5):
            ang = math.pi * 2 * a / 5 - math.pi / 2
            p.circle(mix(accent, (255, 255, 255), 0.15),
                     (214 + math.cos(ang) * 15, 78 + math.sin(ang) * 15), 10)
        p.circle((255, 226, 120), (214, 78), 8)
    elif acc == 3:    # 圆框眼镜
        glass = pygame.Surface((300 * S, 300 * S), pygame.SRCALPHA)
        gp = Pen(glass)
        gp.ellipse((150, 205, 255, 110), (84, 82, 64, 58), 0)
        pygame.draw.ellipse(glass, (150, 205, 255, 90), (84 * S, 82 * S, 64 * S, 58 * S))
        pygame.draw.ellipse(glass, (150, 205, 255, 90), (160 * S, 82 * S, 64 * S, 58 * S))
        p.s.blit(glass, (0, 0))
        p.ellipse((86, 120, 150), (82, 80, 68, 62), 4)
        p.ellipse((86, 120, 150), (158, 80, 68, 62), 4)
        p.line((86, 120, 150), (150, 104), (158, 104), 4)
        p.line((86, 120, 150), (52, 104), (82, 104), 4)
        p.line((86, 120, 150), (226, 104), (250, 100), 4)
        p.circle((255, 255, 255), (108, 98), 5)
        p.circle((255, 255, 255), (184, 98), 5)
    elif acc == 4:    # 耳机
        p.arc(accent, (46, 22, 208, 190), math.pi * 0.05, math.pi * 0.95, 12)
        p.ellipse(accent, (36, 92, 34, 62))
        p.ellipse(accent, (230, 92, 34, 62))
        p.ellipse(mix(accent, (255, 255, 255), 0.35), (42, 100, 22, 44))
        p.ellipse(mix(accent, (255, 255, 255), 0.35), (236, 100, 22, 44))
    elif acc == 5:    # 派对帽
        p.polygon(accent, [(92, 52), (132, 2), (172, 52)])
        p.ellipse(accent, (88, 44, 88, 16))
        for (x, y, c) in [(120, 30, (255, 255, 255)), (142, 18, (255, 230, 140)),
                          (108, 44, (150, 220, 255)), (154, 40, (255, 255, 255))]:
            p.circle(c, (x, y), 4)
        p.circle((255, 235, 150), (132, 4), 7)
    elif acc == 6:    # 小围兜
        p.polygon(mix(accent, (150, 70, 60), 0.25), [(92, 192), (208, 192), (150, 262)])
        p.polygon(mix(accent, (255, 255, 255), 0.18), [(97, 196), (203, 196), (150, 256)])
        p.ellipse(mix(accent, (255, 255, 255), 0.42), (94, 186, 112, 18))
        p.heart(150, 224, 30, (255, 255, 255))
        p.circle((255, 246, 250), (116, 232), 3)
        p.circle((255, 246, 250), (186, 232), 3)
    elif acc == 7:    # 星星贴纸
        p.star(214, 144, 19, (255, 232, 130))
        p.star(214, 144, 11, (255, 248, 200))
    elif acc == 8:    # 爱心贴纸
        p.heart(214, 146, 36, accent)
        p.sparkle(224, 132, 6, (255, 255, 255))
    elif acc == 9:    # 鸭舌帽
        p.ellipse(mix(accent, (255, 255, 255), 0.1), (64, 26, 176, 78))
        p.polygon(mix(accent, (255, 255, 255), 0.1), [(64, 62), (240, 62), (240, 74), (64, 74)])
        p.ellipse(mix(accent, (0, 0, 0), 0.12), (44, 62, 96, 18))
        p.circle(mix(accent, (255, 255, 255), 0.55), (150, 30), 8)


def draw_dragon(idx):
    rng = random.Random(90210 + idx * 7717)
    expr = COMBOS[idx][0]
    acc = COMBOS[idx][1]
    pal = PALETTES[idx % len(PALETTES)]
    accent = ACCENTS[(idx * 3 + acc) % len(ACCENTS)]
    body, belly, horn = pal["body"], pal["belly"], pal["horn"]
    outline = mix(body, (176, 108, 40), 0.52)
    light = mix(body, (255, 255, 255), 0.3)

    surf = pygame.Surface((CANVAS * S, CANVAS * S), pygame.SRCALPHA)
    p = Pen(surf)

    # 尾巴
    for (x, y, r) in [(210, 236, 15), (232, 222, 12), (248, 202, 9)]:
        p.circle(outline, (x, y), r + 2.2)
        p.circle(mix(body, (255, 255, 255), 0.06), (x, y), r)
    p.polygon(outline, [(244, 200), (258, 178), (266, 198), (252, 212)])
    p.polygon(horn, [(245, 199), (258, 182), (263, 198), (252, 208)])

    # 小翅膀
    p.polygon(outline, [(92, 196), (66, 168), (74, 202), (96, 214)])
    p.polygon(pal["wing"], [(92, 198), (72, 176), (78, 202), (94, 210)])
    p.polygon(outline, [(208, 196), (234, 168), (226, 202), (204, 214)])
    p.polygon(pal["wing"], [(208, 198), (228, 176), (222, 202), (206, 210)])

    # 脚
    for fx in (104, 162):
        p.ellipse(outline, (fx - 3, 242, 40, 32))
        p.ellipse(mix(body, horn, 0.18), (fx, 244, 34, 28))
        p.ellipse(mix(body, (255, 255, 255), 0.35), (fx + 7, 250, 18, 12))

    # 身体 + 肚皮
    p.ellipse(outline, (90, 170, 120, 104))
    p.ellipse(body, (93, 172, 114, 100))
    p.ellipse(belly, (116, 196, 68, 68))

    # 手臂（表情 1 挥手）
    if expr == 1:
        p.ellipse(outline, (80, 178, 34, 46))
        p.ellipse(body, (82, 180, 30, 42))
        p.circle(outline, (96, 172), 15)
        p.circle(body, (96, 172), 13)
        p.ellipse(outline, (184, 196, 34, 42))
        p.ellipse(body, (186, 198, 30, 38))
    else:
        p.ellipse(outline, (80, 192, 34, 44))
        p.ellipse(body, (82, 194, 30, 40))
        p.ellipse(outline, (184, 192, 34, 44))
        p.ellipse(body, (186, 194, 30, 40))

    # 角
    p.polygon(outline, [(98, 58), (110, 10), (134, 48)])
    p.polygon(horn, [(102, 54), (111, 16), (130, 48)])
    p.circle((255, 240, 190), (111, 17), 5)
    p.polygon(outline, [(202, 58), (190, 10), (166, 48)])
    p.polygon(horn, [(198, 54), (189, 16), (170, 48)])
    p.circle((255, 240, 190), (189, 17), 5)

    # 大头
    p.ellipse(outline, (51, 33, 198, 170))
    p.ellipse(body, (54, 36, 192, 164))
    p.soft((255, 255, 255), 55, (82, 46, 88, 42))         # 额头高光
    p.soft(mix(body, (255, 150, 120), 0.5), 120, (76, 140, 38, 24))   # 腮红
    p.soft(mix(body, (255, 150, 120), 0.5), 120, (186, 140, 38, 24))
    p.ellipse(mix(belly, body, 0.25), (116, 130, 68, 46))  # 小嘴套

    draw_mouth(p, expr, pal)
    draw_eyes(p, expr, pal)

    # 头顶呆毛
    p.arc(outline, (144, 12, 18, 34), math.pi * 0.9, math.pi * 2.1, 4)

    draw_accessory(p, acc, pal, accent)

    # 闪光
    for (sx, sy, sr) in [(58, 84, 9), (244, 62, 7), (248, 132, 5)]:
        p.sparkle(sx, sy, sr, (255, 255, 255))
        p.sparkle(sx, sy, sr * 0.45, (255, 236, 170))

    # 轻微旋转，增加“贴纸感”
    angle = TILTS[idx % len(TILTS)]
    rotated = pygame.transform.rotozoom(surf, angle, 1.0)
    w, h = rotated.get_size()
    crop = pygame.Surface((CANVAS * S, CANVAS * S), pygame.SRCALPHA)
    crop.blit(rotated, ((CANVAS * S - w) // 2, (CANVAS * S - h) // 2))
    return pygame.transform.smoothscale(crop, (OUT_SIZE, OUT_SIZE))


def build_combos():
    combos = [(e, a) for e in range(7) for a in range(10)]
    random.Random(20261122).shuffle(combos)
    return combos


TILTS = [-6, 0, 5, -3, 4, 0, -5, 3]
COMBOS = build_combos()


def build_dragon_images(progress=None):
    """画出 62 只各不相同的小奶龙，返回 128x128 的 Surface 列表。"""
    images = []
    for i in range(KEY_COUNT):
        images.append(draw_dragon(i))
        if progress is not None and (i % 4 == 3 or i == KEY_COUNT - 1):
            progress(i + 1, KEY_COUNT, images)
    return images


def draw_loading(done, total, images=None):
    """首次启动要画 62 只奶龙，大约 1 秒，先给个进度条。"""
    screen = pygame.display.get_surface()
    if screen is None:
        return
    screen.fill((255, 226, 239))
    font = load_font(20)
    small = load_font(13)
    center_y = HEIGHT // 2
    if images:
        Dragon = pygame.transform.smoothscale(images[-1], (112, 112))
        screen.blit(Dragon, ((WIDTH - 112) // 2, center_y - 172))
    title = font.render("正在画小奶龙…", True, (198, 58, 112))
    screen.blit(title, ((WIDTH - title.get_width()) // 2, center_y - 34))
    bar_w, bar_h = 360, 12
    x = (WIDTH - bar_w) // 2
    y = center_y + 8
    pygame.draw.rect(screen, (255, 255, 255), (x, y, bar_w, bar_h), border_radius=6)
    pygame.draw.rect(screen, (255, 138, 180), (x, y, int(bar_w * done / total), bar_h),
                     border_radius=6)
    pygame.draw.rect(screen, (255, 170, 203), (x, y, bar_w, bar_h), width=2, border_radius=6)
    tip = small.render(f"{done} / {total} 只", True, (190, 120, 150))
    screen.blit(tip, ((WIDTH - tip.get_width()) // 2, y + 26))
    pygame.display.flip()


# ================================================================ 三、内置拼音词库
# 单字表 + 常用词表，都是 UTF-8 JSON 经 zlib 压缩后 base64 内嵌，启动时解压。
_PINYIN_CHARS = (
    "eNpde1fW80aS5V703CuY3UgqtUpdKlW1qqp7WnPmHDrQgRb03nsSBD0JEOBmECZ3MYnM73+ZF51fZDBNZMSNeyPz+z/f/fjn7//2"
    "3f/6DvsDvhvo25SwMJ+Cyg0eU2ENoX3+7t++++cv2mgw4ccFC1V2kuDO5A+o7/JnipOkNPrf/5Imoh9j+ykmHnkHcMvc6UJQIW8b"
    "uiVp8se/omFCvw/xLjyWMKiAu8L2OvQrVJnSoittfo6GgfKcExNsGGISwKoqtmvouew8xLsWzfTLbz9LI54UMLYCfwpDE4wrtkew"
    "qom0BdmqNPr1X79FNrbLvh2+l3hehl4V8xNy75iMQe8WrefPv0TreZlQ3kL2zpkLjRZ49qh3xUKG4wVp8x+/KPe4UM6Tu4LiBR4n"
    "yIxh5LI9YduRJv/9kxrm6YZ+EVZ17G+hd4XAJu8K1QsUd9Lm799Hy4HsnHptKPeo98Z6jBp1NLvot6GYlzb/E21deip8lsTpzYkz"
    "Hw+h36FSDkYjMU1FJr+oYXpjeDdE7S5GcnhHtK+iWxELG+1HZKOmov6b1zEa18PnAt91sS3g+UPJEZw30kavxs5hIYeTLHZbcH6i"
    "sw4/Lrg3MSxKkz//FJlYBahk8XwJ/QY0Bzh+cvHBVxeqkf9+0MPkh3L9nN3j4EO5LJUP4fsqpnGs7KNh1JljtolXj+I7Lj3kmHxd"
    "he9O6D9p8VQ230fjFJp8HHD+BMUSZC2qe+hVodbCtRvF4N/UoUOlIGJd8kbU6olan3YLOlgiU8TJXRr9RY1TnEAzBlYTrDoMHU5u"
    "wDryLClyUSz/5y+RDcYdLFXw6oM9lfZil0Bzjqk2V/vS5k+/aBcmXlS/of0B4wluS0zHMNzBYkz1aNF/ivxD3RQELQge0HfAbVDH"
    "E/UBBBdod9U40XL6Du33oV+C50CawHuEjQLmb/Knkcn3elt+DYwuFiZcnOBkBsMTlR2wG7iPAv7nn1R8baGSwvFbDDZQW+ChILp1"
    "0Y6D2tYff1bB8/RCv4yXNVdbkN/QoYr9Ex+fYuNFcarnopIJQQz7PfKroTuBTxubLzxtsRX5+TedXGDH4XWFzADNFdWPZA5Df0jN"
    "Kl4WykifvLT43NDM0jTgIINFD62b8MqwimJMIwssfCg/8Ljj05ZjLYqX8bZh6yNKe5XK2sgp076K4wnes9jIinoMDgPs1LiyUm78"
    "WlJXTO7hM862hKYc9Y7iXYKyLeoHlTw/qUTNkrvkex57Dj+SfLzC+SLaBsVeClu+vG3k4PURsR4nT2GQx/UWrBnlHzDs6DWp0y85"
    "YGSh9CH3g+1AdCri3KeCLToblYjK3bHQW8DjjKky23b4ymG7FgYDKETu/ofKILYDmgfgpPCe42wRqynuZThb4NsyGkad7GsUPrsw"
    "70P5TtmHmNxEpoT3M8fuahjt69MJminR2mIuIzoNKuexZvBkh4NclB3fq1Cbb6HsYCwO8xXm93iRwe9zsiSsXjSQMun18OBB+Ymx"
    "ATaPcHTD54BWcbkPBXZfDnLSeBqxfRadIiyabJnUTENhjLd0dPpRBonEDM0P1LbkXmDdh7QBxZawxlCtKBO1ZvlJN6D6A5pJXIxx"
    "NOLbCl8XLtkq9NWSV5ircRDQoY6VgxhWoWVBzcJzTZkoN3szeC4hMCLjrMTUNE9Nvj7gfIqgLBqlkRftD7RSot6Q0MSGRK2m/C7y"
    "rkglxHQQflIYv4vFB9YL8TJEsQ6XdWTxe3RGsULoFiD1AafOsYtY3Pjq4PjAn+iof43WIDIFyPeokqadCdkNlNI4KNHSCwNTmSiw"
    "zLYomeVZggolyM/AWslvadCh61Ha/PtPugKkQ8+nc47cByxMTM1hMEKnB5Voqv+IkhiLdvgMwHjAyYBTDMoLyK3gsebHIHLJv9Qx"
    "Hl9C1rtxGoyqqPT542PsLRpLUanpKqFO0a2zeQL/xJUFf0o02WN7zLcp9bLKtyrzso6I1+D4hpgsnDE4y9LUorWHxVm0L+V/HCz4"
    "1uTSiQYVnN3xPsRpANckdYYKeX5Ss2H9g4dZ6OawceVjHII4tTIiWWUrQst/V2Xd7UPuCPMizHfYL1L2DkdZC0a0LEcmf9MQVoTK"
    "kq5Vet/RblDCgaHL+Wg1P3x9L5JreCbxsODJAosNjDXJkZHoqmRRC24fsXWHZyJ0zdD/gC0LVJxGl/AZBcXv6iBC1w09j+05XQfw"
    "KYZeHLJJOCdlFKgqoWDizrcHOrKij6CzDt/x8JmERUb4FVX8opnyeaiswNjB40r+FM06ZZ+i/4RBdFZ/VaVvPcG+rHs7kU9j9YnV"
    "jTjUhdem2VpjstpUBuwCdrr4Cqi0oWkL3kcx8bHg65KlQidXFJYsjkn0+3QI+BPHm0G5m4hHzvlvFTqtMeU2eFhCfhK6dahc4WRy"
    "Vm4/q1Yc7Yo6PnUCvi7Q7GM1jaMyXgMsWViKuMwPasmXafg+QrGL1gHNNeQWVPKg2AczInp/UbFePtKqCoYZFdCsx8dAyEXPLjRr"
    "KBxR5OvTC728yFT5Uw09AxyfritaxvG6UIGs4m8ugc9l94z9Gwz7nL2BxO+HC+PGFx5FA63ionUFT57YHXJV6lVxFiM7hs+KSj5t"
    "9BlyvM6pJ3lJLp0p8RblrKgFGNcZqoJUTNNQlkxwTvGb6NzgfBC9uwhSkNFcT0Wpc6LNXRhW+BqELwMbVWytyB1jeSttflRl/9DE"
    "mxkGK0gXoNQge4ZxD9MTKI1VRnyv2MMTcyXRevIxi8s19dei2A5fRXxGx/VPNZOMq15A27iI1SGwoFLBewJOY8hoVhQdxauJ+Tlm"
    "H/Dxw1cJqm9OTiSDCl3ra+s/q/iZi0yZc8fQtels4zTOQRoyOXaMKCm+Ykxm5ix8D+nVhOeVLnGxrEFCstG4WvPfvkY60KooCVX4"
    "bpGXFdYIPmNOfEIvYhk/fllB+gyGwZ0dXDPaHOwxZxOidokC5F+6Gn12MGiF7y4dHiwZWKpI5hGm8zCIoO7nLwYha6ckRFO+ycq+"
    "pXobB2lODPg2UyGibCprMflQL8DGEqYbfp2FNaBEU8TjypHaZginI5+6nImh48vAF7FK9MNFlGR/jTxJPRv7azwWYVoL3Q28GiRh"
    "dZVGo6E8qbx9i4NxoEYHsm0cXdDtU3tOkx1VckpSRGH2OIpOWvTP4DfEOS5eH0rkoDjl5PaLO2iaWsXkhXpPSJb5NBGTV/iaQK0o"
    "lhHD+OsXPleK2JZH6ovnTNQOkF7g1eVCi3ojVQvUxtI9GEgYnUClx+VC+MkLawUXD29dZaO8iPcaFB9YrLC7A3MP65F4Jan/gNhS"
    "sR5l43VxVuSJHVk+HuSdxXnFQT58Rh76Tz0QGGscJKGfxUsO8pL7XSD7pLxkr66iWF9GSSiNoNoWnSl/+uhWUFbO3gH6aZVDioeV"
    "FryakVejRoHzCZ60RPsOp3zomTqtFZ+7Q34ceg8c3iGeofoZ2rnQv4hNEPlIiSo8Tygo4bEMyxcZc5wasLVw2KV+TgGjrjxJA58G"
    "Hx/se2JggZtGuwqxQEwiOfR3NZAwijB6ic429Dd8q3Oyi+cezySZiFLtB2XD0x0UWjDPcLIAsSIOjhxk+TrARBT7P3+F/mMBxh6M"
    "E+RHYdADe4d1j68TNE9aOUSoJgUylnKi14CKPK8anxNRbc3GaRot++9qZ7kXdW0ORpiXs77k3JwKqHmGfFbVsW9UtVygrC/6fZj4"
    "cIjhOoePjtguRVlxCuXHsmTlDfK74ascviuiHaNDGXypaOrqZCMTCd8FKWGb2Dvz3eT7DE5ZsTnB+q52pmJ/mIL5iK8HMlt4HoEZ"
    "CGvDlzc9TgqMFBN7d6E3xMICTxmSEuoYJ6+N8Skmx5rwaoFRH1E/DjPJPvtQzFCvB/0Z5DbkXdTuNb3OZSBepmNGbFvwuoSBDKE1"
    "OwNcpJSR3r3kikcJzgeqyegpw2DL5osrRVjn1Kl9M4LrBi838h78WpIM/bqkbk9sRfjww7eR7mDcqGVA2sFRipYxsXjTSuqAi1bn"
    "KpBacU42pRoCd4hZySc74asG/gO9hHK2NpJiqR7Ir0X7zLZUB7IqfWCQ5/xFszxVZ2YlcCRdcGCRg4sj6iZk5vQeUPOo+ykqkeYb"
    "qjtU7+PDg8mOs3VR3EitifG9Erzq5OZXzDdErAzxh9g69HAwlRMxybQj0fOHjkmMeWC3yJUeeIdeiZ9bUZRMrUHniD78jz7efg7K"
    "Waqf8PmE8gXPr/Atsd8EZ65Lll534wPvMe3GWJLysh8+s3hfh14LVKX9UQXuYY77CUsczbo0k4VmiEaWbxWqRdn2h0L+Q4UzW76l"
    "4NCi6w5WefRMsNaSjn3NpVoCbTg1oChn62BzQ+c29cp4DmjofUk1hTUXsidgt3mVEMs0pMd8PWLySKo384P2YxQ75TYHL3rLolDk"
    "YC2GBw42mIsrkFDbPyWokqSVGT7bPGtDTwbyVCROwjBVEdGzyY/KKXxtcXvGV5HWJZLCJS/r0/JLiOkSmYdGOnzPwenyrYydAkve"
    "450ofVMl8itx+y5IT5cS2C5A/cSJMTgD6V5qGLpOqJFMmJc5aMJF4nuNhqUwGJN54E6EgH9X5xaR3VwTNinMnySC8cwiO47FPJby"
    "umyrKHkMobrG65n9K3VPnB2B3aHzQmznaknKJuPCPCU6c8jKJOvSJMarJSTW1Ogrmy8Wn63AqEQrh9Ym5j5QzYavNh8lE6yqPFHR"
    "1qDsPmK+zwY0tpI98v0qWTBV7nqyLwdke+DmRetIUYJPqWljLE3tCSqB+A+9cMyZUG6JZRPrd7CzWMpC3QbDh+NHNdZUoDQzomWL"
    "lofPDa0v5L6g4lH/TZarOIISFksy93z08GjRYIbPiZDCN9HFQV81xBTf70LJhGqMch3RMzD/5klHPA9wbeqWoprJgU8y/Ew46HFz"
    "i/uZqMvydRTLtaI1EbKbS5Cl2q3h8CiMB21HPJtDeU5eXfMjtau8H3oZOrw4c8CUhIGqMPY0NOjYVs0TRUdyPcwdyPVhORSWDRKv"
    "zBZ3r6Q4dgSl0WzujhbD0Ivh40T1LtiT8P2kuszerO75aObr78NnjcZNvslzckKZwMe0WNZhPFJSXDc5pXK5c6zCSV9Kd1hk0WlK"
    "9Q77g9r+V3EzUqKX4uQTMndK56UtFLJ4esFciXodIlFPIVaQQ+leo4qa8UO0LzhYg+HB3MarjJ09SXLhRZriVz24CDqim6b9G80p"
    "DFOif+G4KTqy2q5UvVep7O1Fay1aD0o1MXHHTBVzW9GMQSwKv7+qxsNmD5UWLLNimxCuR+M4tHs42ISvyCc/ftFYrxQ+e1BIc3xL"
    "VpyrJ1k2YZOkdF+DS7ToQgKOE6r1IStJ0ZLnsmLuIVeBcrSef6jki43oOmazzMdc+GlxIgn2BybyOBdK3qnDHlXYMaUyodyI3lvq"
    "P0Vxy71qGNQV1YvO+nSBY5pWbf484L3gfp+dPl4KvIqw4C86hcszzM2gvIFjBvNjzs8hveS6JzJLdUCqUeT2IN2BYpmdKU4dbPbx"
    "kBFDUyS2qgek+20tEUuyvcZJUnTuWCpzJYX3Hj6i2PtRc8FBFQ5t2l3h+OT0Aj5N6soMNiW11lCggmqJ1hx8D3NHLM3AvGMgQ0Gi"
    "mKtsFM5XkliIyw/5NufPSH4lpNpevMTGUR5UxKtb5o4PkinHEzQtia6EvLzY1egVU5VQXQjUsFwR03ak23sffsrNHfmVEsWW7i8o"
    "ddehQYxjMnHbUDvjrSPiNtdbPL9rhax062RBwxU8VphIYeMcBuvwVRfDNm2LGr91r7FKyRWti+QVobbG6ZTNBhZLIqGvBPRIuYCM"
    "FZo9KO/5duNjWc4ORpr8SLv8rupgayGyc7E5oxPF1O/qEJcJMBbh64L9LAcnPA0gZcHiAq2G5iuqEO9FvQeLutw2m0far/l6pkYX"
    "BgXV6lUZ/Rjh+BW6bc7Z1GpArcyFHirK95evUmX7uA/ALoidibMbHmK0DeC4F5O0ijq9VbcDyw6bLVpZWC6TZHjNGz5dekw1x4ps"
    "anExrfJ1x/E2mm/Yb2HVhl0dunuldnV+9wI4JWA65NcBkivoFOBuidROTxUNIwZTMIo4y+G5Tv0xeTcwc/Q2YJPQXtVdqzXEXLAN"
    "rLaxadI2JYFbqmiR6+imgWKPXjl093QOYJqk3QiTeewcuZgWg46qQIpfP6qUsPEywXyPp5KJrKFggNukhOph6CPML8LPIPrcHsja"
    "Sdk0dq+cHHIz9Q07FZrNDMrfwU3BzEZrCMs0Tja4jtN5pXm4mu94pUkDGw7265SMY2XM1hVXeVFLaaNovoYTvpbYP8JpiOMqBzX+"
    "OJQe4WCk1q1iRnVaKFdAswhBmxxJM5L82YWfi4I3jdQOFJssWZ67hJHJn6z8legHUNuohFE9zVqcr1d4NiV94kpfzG2o7kRlwoMo"
    "G3SbJyvpQpKkc+o5LKypU6CRDbUY5wJFeNRNnCfnOWFOHnwTlgvRiaFZE5s32EnV/ItWbOagsWQjz8EMmhnuTyBXgGGSK77m8tE4"
    "tFiLWRvfCRqOqDaFXZPeC8j50C6oewAlrj5tvD3AvsBhI7aZ0JXk5AmtCjpLJdKUJuiloflAybkrG+hc8ZPGUwDVMdV2X5Gvmw83"
    "Gn3ITGDrgZM09e9QmEDeo0NFIWU02eJDUiPHj9Dsk5eG5yF8jeFZgMpTXUOqMEthq8z3Cy2aou1B0aLVSJSTouQqYa2aXOkLr3Lk"
    "DbDUpqxEgRh031BagLnVKlbFWaMD5R0HydCd88riVJdSS/Y/nLwrihqZHOvwMWhfx2NDtA4i/oGn1EdxEXurtoIKsYpPfou8Pl57"
    "IuZRechDlx9HnkVL/ruKsI4tai7mquycQi+N/StXJ3hbsnVWbTntHYntlYOofURxKNp7fsZpEsfChSaeuiDT+ZxvgfugRANzvdCd"
    "oiQyeZcuY2FtVUHSibhxsbSCQx3jFbxLjZVmow6xBdn9bzxPScIxZ1+0+cBjED7P0Gzj3OdsT1hRT/erX0RyjutWPD9gl9l3oJbi"
    "zouSbdGK0OFPX+Qjvw6fcvtDzCQgvefqDNIejs0waGn1papkkQtJsTjQx6P8ETITesXx0qPGVl3JKZQJWvr67YcvMT5Z4zgjGk3w"
    "t+JSh01ezLpi1sFBTUW5sonFIX+h3BSLQ1gtRMUK/X10JMkIdH7VxTcdviqcMGnngWlB2ROXGl4qYvHS7lDg3l6Qe4R6RqQz+Ljw"
    "eCo6HZx/uKRPWrvsdYLiDfeWeAZY6MFlid5S5G1YZ3VPT4VVsyNnpGaLA5/jeTjakOyC10Rro9mSAi+rQ7IwTJfUG8FhhO2SqDtc"
    "KWB/+SVF1MJXGNzFVOrPMS0N0a6I2pkHOSg2VMdCNTSzL34UoDyO7sCnI/4cJJRgtk85S1VyXRNjdJ3SeyPqcclEcHqAdZUqFaEb"
    "iPoGpMPXGZpSjfvw9KIGaWMVykwrbXW7Ri1HFuYbrZZUuYI5p31OWEusWbT0tVxX1S1Ab43NAvh7/FhiX0NJfT0fVyN9Z6pYQ1ru"
    "AN4vNA3uSV33wseEk2lsRXv/Qxec/hrSRfZ9igehVwfbwbGPOVn3o/7BjxqTc0WRyfB1yuU+Dirgb3gWp0Kf6xN9WaD5ZBFz0d0Q"
    "Zksk4zv3IcVxftQ8XXSynJnhOQdOm+9x7KzBfnLgSB2lkk6t5R2DzBGNNZY3uHjo23SMu6I2VuRN1X1HSqApDCTteMFAhsVG7pKm"
    "F75uv25a1M3+SDQyon0TVlb0M1QuYuHIxzz2dSNTxeGwFT6vIuHR7CEuQ3xIgupR5SL6Wu2om5SPHb6rtIqRN+Npk4KhKBvoJ7Hv"
    "K9TWEZbd4uDAkwJ5LZgfqbwh803mGJueeiOg4WS95ckEau/oSUbcCl1JPuPcNmBlK86ptp/Y02fMqbSkPXCtY3VF5xccR1yJas0/"
    "VRDmXvAuw8eCTxUNWbo/PGoL8yRqvroeUofeU0Xwq3+6h3gf3AOUDPAeWHBD98C5jGjaegNK9+egshOjDTTzeGrB0YKTDxkfWydd"
    "uVUIOFd24jSYSMUvSz3eW3jv8tZB56aiXzes7JYwnmz1yfSkyqJ9hlpjKFxFXL0G+BLrPsqMPaUx3xSdCRh92i5FrIX5hnKE8nqS"
    "zi2RNsnJhM86vzpiMqPCQBhTxSJV7a4OIW2IeoUGH27koTzhvM1dk/svJcOUP6WB1HG1rVjGwVjBpirmK3WhpG+Cm3jY0u4GzRJI"
    "pjA/gPX+ukpSrnu7MO3gcIv5aYTqThruWQoKUO1pcqSyMJNmJx113U9HTuwg05SQRtsYuk1Np5WUiOG5A40FyFgbJ8g9QWkpDkvI"
    "vpQ414dg37B5oN2RRgchJU2xR+8Szq9kGGpN+nlDHbIZWAa0TWLsKIoShKuY3GMhq6FMHZSZxtGV8mccLYTVgofNJxdSDe58lH+j"
    "EBH1DuRyEnGwH8PCDi2bO22s1Ghm6oGUZlvI0It+XrhjWWJ5Dgcy8xawemkOrknvlWMNCl44bXHsA24Xaj55Y6Ganf+j3xd9KqFb"
    "BUOmfENIYnxoiNENCjGottUdh1rQrg3VPFaGdGnQ+sNpqSYd0ahQ19QhqBBk4tJwz9k+VGySbPsxCT953NQwnlCCVdH5ns+fDA77"
    "IindaPDsBeMBXj2cx/UjGnXygzLGYviwcVWBIA9Zi+dTfg5gllfwqmF6h2lTXJpSklJ7i6YMww3mLMgu1EMuzehjObBn2DJRZm4p"
    "RVaGfZlFK3xvVBBG41SnOgbZfkC1Qs1I8f72xZjd6IVAYUuXo+jHpA1mltAsYymnuIpaatYDx4CcqYiC0k+VEsQ6UOqGwZEKV2jK"
    "5H1DUBDnkmpkfrWX1+g80ZQ0LIP3ArjP0J9BoicuHR27WgoWpGLDoqxyNYq/6dSi/AVveWik9MMllQVPWySWeOvjzBKNKi4lWaxy"
    "OgaJor6h0n2sLj6PIHPWmpJ7hnSW3k8cjCWHitJNv26qYnlC2wEUV3hOYnOC9wnEDrhIqj5etOjxFTZpSfXFNAODCV7yeHmLQ4rK"
    "MdVGUT5bxrl4xGqGDQesPSybIhGDl8uxmOrjKJtUVbReKHdU7WBhjI8mVO+i1oHDXvFxdfliZWi4gN2FzTnXfXQa6JdUb1oJ8sFQ"
    "zIZ8fYE7EpU1JxawTHL5zAlXoabShFnuzaFSg+pN1LawmHMnoOJe1cNoM8kDJl8sT6BZhniB0idSWvD3LyJnv7g442ER3TvXcpSu"
    "k2fBfseFp4plxdBXKb7ewJe1/c2PLU4S7K9FMKKJoauhGmicAAmClyae5hBrs+vCpE3JHd9HmvBGAyWOGL9AIwnDpQiysjTxLMfz"
    "JGYymu+qimnSWKrEPIy3YLZhUMJVTwQNGuo+hQK7QweLI3LWtDdF9y1mKzLPXNzicqeogmafCbRNMa9gcs3dBsU/KD1RkgikuK52"
    "r1eF9gf9O7TWwrMUFVEx0tqI2FjED9zy6DKCzIfidxzOKLNQDFP3iTzRe9D1iJdtRDGHFtYS3AhwryJb1yqZTO0rSSqbzuF4D6U+"
    "jNO08LkxVI7Tsg4WLyniYFLnZxkmBZhvOQhwqSSA3m7PwXYaBnOUyrq5E+kCPh5iNxF15Vp92+OW0U1iaoVrj3p1cYjTdgHzuojd"
    "FNnW2XjIUcej+FEkajTcQubCrz3NrqLSUbdPyv/BnGcdmJsgdxfMRGwSXeLG4/DcaxKhWHsW42t5fNRqhP4DzR2WYtB5cC4q5r/9"
    "l2ptXXiSElaDbjadZBKssG/hucrJveoyKo20eKPkEDkDKwnRMUUjAU0fNnHRPytoU7B1WPIkJnpb2lwhl+dmTwyu/DTYqSo3q+U4"
    "eRG/iUoZ1764jOR6YTHG8Y5e38SPSjQb9x4e2upnGjUtj9wE1hei6pPbVh1Zm96S7Udj/67DMXXHUY0ySUjnxO7I3SW05cAlNi3V"
    "BdDXtRM0pvjeYe/NPZuGFtdroizBOEKdX/9LPVDLQGBiyyDvwx2p+hpwWsBpIjZXPYxKoU+H8xYXdtQ7c8nnkYVOjSYL2itMUS6L"
    "WbC4Qn4L703oGWLjS4fCQVb0nHo8oLn/DnYJse1ipc6ZPIx8eu+o3RG74VczRanKGjkeScYo6czO1zVJt369FHUzXLTQKGAnSfK/"
    "yTtkHHZKykp5fNONQvCQwHYZb1UuzsVSCociH9eqYaGCv7QWsRgbH55vxbQG7xH3G/zxOXXS7xz0/cwKJ1Vo1bAyEdMJzdTd/dd1"
    "ksO1Aa+yaC4pmcBxmY42ZixUr99+1hUUY7IiVsJXE8plrFaxdMXhFeNjmO9VVVDwdVxg/YXLBPWa4bMirA66Mh2fMKzpboYiEBJ2"
    "pg4WV+AfuLZHqTpfZU6vaaxgR8drpc+5NrQkIS1DqylmDawNoTwSS3W9o2z45sCiLA1E4oVSAN9nfHyJzl6klPLUlTNTjdoZQVla"
    "RgbGWPLLyPh9UXGvH0Mf4OixfeSPwcep5BgQSJwxRSz/dVYqqo5YnOJeCr0aJmb8aUN9jrcZvDzF07UqMAJqvrk1R69BLZO3eXpO"
    "Kb0Q62hnX33oBQYXSu/hbkDiLC4FyLx4mkKzpRNIN5BfMEwIOcG8hMU7zhxK5EWhjauCDivdOfJFfQGDMb1j7Pc4c4Vpn29tTOo4"
    "V/F57EHa4uuTzwUa9aiwg6fPBYMLCf3eQrH8KjbKQro6/xGtG+2nmJB1/UHdjw4QfWYtkSzhbQteXiodUTqK5h5GBaoYilxHHqot"
    "sdCEdRJqGWi1uNfB6xvWZ572FeIpiCleaSLz3hUyR3ox8crjUk50o/ZTvb5WU7Vl9JQ4YYeeA8U9GwWxPYr0WL+vVczxOQLnw1OD"
    "U2fYn2Fnwn6ArssFBSbfbn+Oom1LjoX9PD16+JlAPAWzJs0Hilx/a+Y8qPKmzYt7G37sRKLH+RIdMiJfUpmjOlBrtCy8WujfxPQo"
    "rKqYWVA0Qm+t6b5Kjo7FuTMdeuT0hBFg1cT6UhdIFRgyBrOn0KuxWUSp+88rUb2HnkvqgfuP3x6DX8hzOCjSqyflkAjy/KyLcpKD"
    "uyIRKuYTORzVhUSMco7OWX4lhKyVFwOfEdj+Q10JyHVUR3jf0GuPkhdfa9DYw2QICjB+1HSpmMNaEXsvXPlwT+O7IYswXTrQ/naB"
    "pmWFz/6eHxsa5NiXIl7dBGjEsE58G2JXQroFRoJqFjlbUQhA5d4/NBjcenJaNmyMDcQlSY4LHQ/LBUxNv55yKKuJA08Dq3WqbyR0"
    "8yhG9zI9NZwrVtVYYGksv8KaDPg8NVaQG8PR55Z+cq3k7xicN14WaI5ELM2Gh90TLG1JxL9eZSvMX7eF8YFDEvbRx/rWIb5hy8dq"
    "HC4lMgKxqCh2pHtfSSGTKzlH8yFqlUio5C0cn8FRF/GKUbx9cPbQLkHnDtUHOA2Yv7BlgxUpQQ1k+xW3GhC/Q8EV5QRUG3Tw0b7i"
    "rqMLnwoPewOzOXQfkLpivU21OS0vtHFIN0K/OpjpB6ZmODvhYgjXLkxS/OzTuk8DJTu/LhNjcbBNHARimmD7zccbx55w2+BjqJSg"
    "xrJtn9J3fn3oOJEFWFRfaLmUXet7rt91x+6+FC0H/blolpUPFYMulkWjiHdDyM0efI4nIqFtxeCZUdGnfjizo1xZ2ZDYonod99u3"
    "x3F9eKfwVuNUDWqDMNjTKsBPkhc91blTHcAsnifQ7WN/J9w3dC3h+qoe6+LfbeJrS0ZTJjN2V5xRvETL7QTJKmOZ8IzJ0ITCAKxE"
    "9MwwV9chq7xc3XOqzLdklI2ZFSzafClSLsH1m1JRiuGPOHGGunqyoR8/Xd+YHYiTanppCSf5/fsk+b1IxSTdJ3svoUc4R7ipe361"
    "nNoSujWpyrk+ofkc1D3kH1/HOB3ybUzyMHsBpktUr5L3pvdR1JPfHjip1LviuCZaG7zb/HzhqQFOVgWMUk1eA3OOWNxhncZNFicT"
    "Lvbo1dVvAxSufeLoJaE1oZot/DQ3XnCTPptwLa9PSi1F3zDrTqdk4PUqegYdg/DVB2vD4x5UpDejtf9Z29feeh+KDZQgeWDH/qJ9"
    "Ci/KM7lWaPShvYeGzBiT01s2Uoo5K4Qz95jbiHYdPLm3vIglxKjBvaEYvvSfWEQ2iTWaDsbjnCroG391DE6ct45qQihF4HVI/aHA"
    "n3TL7jkVtUX4HH15UMnTB8eKUHegnuZtX7pRN6R+1Ku/16VogXMVTzeczuAW0OQO5SRtMvqVvtpuLy+WDejVw9cW6zb25GFchJ/T"
    "WfkXNQ0/1jCX9MbGQomTR7H1YHUKgxxYN+VahdnOProAf6m/EVCQxp0KNaWme1J7pR8QRNPtNnLXsHNkXLMxwGFbd71Vc2yj+5y6"
    "7ndErKNIh35OaqlLl696Jkt3b8WfBW3bZHQpfYZRj9tlShgaSdRfBeT0k7zo360oQ3XoL6EzBdWr+FV9YEX3qtoTrSPU61DzQaXK"
    "X6OP5P9XZ1CNJv/t/zOBWhksdaK6+1cZ4irLsTVufdjLyEiIklRw6m9h1FCdh9ZNilAvdAlXDxEiP+s9H++4f373f/8fp7DAEQ=="
)
_PINYIN_WORDS = (
    "eNpVfelSIlvQ7buc3+cJ7qvcuD9QUMsB26GO4o0bgQMyKILtAAqKA4jtAKi0Mii8DLuqeIu7d+XKLL4If3TQDFV7585cuXJl1v/9"
    "J2bNRv75X//7n1EnPuo8/fN//v1na245OjtrL9Orr6r0Y17dWF6KRM1LTup41H8xL62H8NKof25e+vcf1djFP2pdvGnLmrfMe7zk"
    "k/p6M68sRazYsu1/1futU06b1/TPzVsh85r+OdX4NK8tRGL+J1WuOerXzCszoa25UJReO1ZvZ/4n9cVu0cWqr9rop0y3EKG78oYX"
    "uKu1uUh0ie60Hx91U/oi3dNL8w///XYshBvuew/b/g1Houv+748LjfFd0bw0b0U3regsfXHJuz00L4atmRC9psot57xrXovpm8Zr"
    "X+9uP4drioX4wxfOzZd5ccXWL+HqE49YavNZWjT9UefvET69ackt9UrmtSl7bc6ii846xSavxhqtWuJF5TrmtVV94xbtU6/ntI6x"
    "GnM2/UR1MPq+pJ+wwrQIbqU23j7RK+QcJlXzG7/v2wWuwK1n/cu3FkO0u3+/nKsaLceKjcVQhz3/922+w4cd59rfn4WQhUtX33FV"
    "P6C7Xpsjq8jEnXJTLBEbM05msTHafvCF7uAISzatd3d2I2KRgeZHnZ7Z33rL/MPfjyj+U5Vu8Np6YOXj+KU3TPpvDEXnLf8q3JtT"
    "988nDGHO9m3TOU+qw3O68RjZ0vf2qOOv3lQk2PPDwqjnG/+i3ObRvsq908rr9+HEnbtnh/RtsrYq8anPnHlx0wpFt2h13aOWKj/6"
    "F61fDEVx7FT1j2qkx4VHMoZohL5CW4O3+0O3vWnJ4Sab8X+ezpBT+BwX2nqdRr2DUf/TP77X3tdfPi2z0zhs7mll1KvThUZnF2xY"
    "sbObUPv+u8Mha8rC+enfe7f+Bc3bkTAvyP6HavirNGdPYZO653qZ6OiH9Kmie/9wP/q0btFZ2OL4bh8m6F/THHb+tOK0+7ihOXiT"
    "wqeKX9B9y3rqOze2+i/5t1fyK7xS2rNgpabnbFiySvZgyZt2xP9J/9XXB/2TfLTpRmsql6Evdml19KWs4Vrcysf44ZzeP0WrqN/n"
    "pV7oAyqbYRNkA8kf6uvHcYWteo0q2++yHaPvPX0b9XyHsGYvk3t00nG4xyl7Xe46q78Q53bRwqEdJw9xXzEbbvT1YXxxRyuud5Uj"
    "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"
    "UcOBY4XpO+XPtO7GLf6//w/hxQO9"
)


def _inflate(blob):
    try:
        raw = zlib.decompress(base64.b64decode(blob.encode("ascii")))
        return json.loads(raw.decode("utf-8"))
    except Exception:
        return {}


# ================================================================ 四、主程序
WIDTH, HEIGHT = 1180, 720
UNIT, GAP, KEY_H, ROW_GAP = 68, 7, 60, 8
KB_LEFT = (WIDTH - int(15.0 * UNIT)) // 2
KB_TOP = 324
FPS = 60

# —— 配色：草莓牛奶粉 ——
BG_TOP = (255, 226, 239)
BG_BOTTOM = (244, 170, 202)
INK = (92, 42, 64)
INK_SOFT = (176, 116, 141)
PINK_DEEP = (232, 78, 132)
PINK_LINE = (255, 159, 197)
CREAM = (255, 250, 253)
KEY_TOP = (255, 247, 252)
KEY_BOTTOM = (255, 216, 232)
KEY_TOP_DOWN = (255, 228, 242)
KEY_BOTTOM_DOWN = (255, 158, 200)


def load_font(size, bold=False):
    names = ["msyhbd.ttc", "msyh.ttc"] if bold else ["msyh.ttc", "msyhbd.ttc"]
    for name in names + ["simhei.ttf", "simsun.ttc", "PingFang.ttc"]:
        path = os.path.join(FONT_DIR, name)
        if os.path.exists(path):
            try:
                return pygame.font.Font(path, size)
            except Exception:
                pass
    for name in ("microsoftyahei", "pingfangsc", "notosanscjksc", "wenquanyimicrohei"):
        try:
            found = pygame.font.match_font(name)
            if found:
                return pygame.font.Font(found, size)
        except Exception:
            pass
    return pygame.font.Font(None, size)


# ---------------------------------------------------------------- 输入法词库
def load_pinyin_table():
    """内置单字表：pinyin -> 候选字（已按字频排序）。"""
    return _inflate(_PINYIN_CHARS)


def load_pinyin_words():
    """内置词表：nihao -> ["你好", ...]。"""
    return _inflate(_PINYIN_WORDS)


# ---------------------------------------------------------------- 剪贴板
def read_clipboard():
    """读剪贴板。Windows 下走 Win32 Unicode API，中文最稳。"""
    if sys.platform == "win32":
        try:
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            user32.GetClipboardData.restype = ctypes.c_void_p
            kernel32.GlobalLock.restype = ctypes.c_void_p
            kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
            kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
            if not user32.OpenClipboard(None):
                return ""
            try:
                handle = user32.GetClipboardData(13)  # CF_UNICODETEXT
                if not handle:
                    return ""
                ptr = kernel32.GlobalLock(handle)
                if not ptr:
                    return ""
                try:
                    return ctypes.wstring_at(ptr) or ""
                finally:
                    kernel32.GlobalUnlock(handle)
            finally:
                user32.CloseClipboard()
        except Exception:
            pass
    try:
        import tkinter
        root = tkinter.Tk()
        root.withdraw()
        try:
            return root.clipboard_get() or ""
        finally:
            root.destroy()
    except Exception:
        pass
    try:
        import pygame.scrap as scrap
        scrap.init()
        data = scrap.get(pygame.SCRAP_TEXT)
        if data:
            return data.decode("utf-8", "ignore").replace("\x00", "")
    except Exception:
        pass
    return ""


# ---------------------------------------------------------------- 物理键盘
VK_TO_PYGAME = {}
for _c in "abcdefghijklmnopqrstuvwxyz":
    VK_TO_PYGAME[ord(_c.upper())] = getattr(pygame, "K_" + _c)
for _c in "0123456789":
    VK_TO_PYGAME[ord(_c)] = getattr(pygame, "K_" + _c)
VK_TO_PYGAME.update({
    0x1B: pygame.K_ESCAPE, 0x08: pygame.K_BACKSPACE, 0x09: pygame.K_TAB,
    0x0D: pygame.K_RETURN, 0x14: pygame.K_CAPSLOCK, 0x20: pygame.K_SPACE,
    0xA0: pygame.K_LSHIFT, 0xA1: pygame.K_RSHIFT, 0xA2: pygame.K_LCTRL,
    0xA3: pygame.K_RCTRL, 0xA4: pygame.K_LALT, 0xA5: pygame.K_RALT,
    0x5B: pygame.K_LSUPER, 0x5D: pygame.K_MENU,
    0xC0: pygame.K_BACKQUOTE, 0xBD: pygame.K_MINUS, 0xBB: pygame.K_EQUALS,
    0xDB: pygame.K_LEFTBRACKET, 0xDD: pygame.K_RIGHTBRACKET, 0xDC: pygame.K_BACKSLASH,
    0xBA: pygame.K_SEMICOLON, 0xDE: pygame.K_QUOTE, 0xBC: pygame.K_COMMA,
    0xBE: pygame.K_PERIOD, 0xBF: pygame.K_SLASH,
})


class PhysicalKeyboard:
    """Windows 下用 GetAsyncKeyState 做全局同步；其他系统退回 pygame 状态。"""

    def __init__(self):
        self.user32 = None
        if sys.platform == "win32":
            try:
                self.user32 = ctypes.windll.user32
                self.user32.GetAsyncKeyState.restype = ctypes.c_short
            except Exception:
                self.user32 = None
        self._states = {}

    def poll(self):
        states = {}
        if self.user32 is not None:
            for vk in set(VK_TO_PYGAME):
                states[vk] = bool(self.user32.GetAsyncKeyState(vk) & 0x8000)
        else:
            pressed = pygame.key.get_pressed()
            for vk, pk in VK_TO_PYGAME.items():
                states[vk] = bool(pressed[pk])
        self._states = states
        return states

    def down(self, vk):
        return self._states.get(vk, False) if vk else False


# ---------------------------------------------------------------- 音效
def make_click(freq, dur=0.055, vol=0.22):
    rate = 44100
    n = int(rate * dur)
    buf = array.array("h")
    for i in range(n):
        t = i / rate
        env = math.exp(-t * 55)
        s = math.sin(2 * math.pi * freq * t) * 0.7 + math.sin(2 * math.pi * freq * 2.4 * t) * 0.2
        buf.append(int(32767 * vol * env * s))
    return pygame.mixer.Sound(buffer=buf.tobytes())


# ---------------------------------------------------------------- 键帽
class KeySprite:
    def __init__(self, kd, index, rect):
        self.kd = kd
        self.index = index
        self.rect = rect
        self.glow = 0.0
        self.press = 0.0
        self.hover = False

    @property
    def vk(self):
        return self.kd.vk


def make_key_bg(w, h, pressed):
    ss = 2
    surf = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
    top = KEY_TOP_DOWN if pressed else KEY_TOP
    bottom = KEY_BOTTOM_DOWN if pressed else KEY_BOTTOM
    for y in range(h * ss):
        t = y / max(1, h * ss - 1)
        pygame.draw.line(surf, mix(top, bottom, t), (0, y), (w * ss - 1, y))
    mask = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, w * ss, h * ss), border_radius=13 * ss)
    surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    border = (255, 167, 201) if not pressed else (255, 118, 170)
    pygame.draw.rect(surf, border, (0, 0, w * ss - 1, h * ss - 1),
                     width=2 * ss, border_radius=13 * ss)
    return pygame.transform.smoothscale(surf, (w, h))


def make_shadow(w, h):
    ss = 2
    surf = pygame.Surface(((w + 8) * ss, (h + 12) * ss), pygame.SRCALPHA)
    pygame.draw.rect(surf, (150, 55, 100, 55), (2 * ss, 5 * ss, w * ss, h * ss),
                     border_radius=16 * ss)
    return pygame.transform.smoothscale(surf, (w + 8, h + 12))


def make_glow(radius=140):
    """给「加法混合」用的光晕：黑底 + 灰度，黑边叠上去不会变脏。"""
    surf = pygame.Surface((radius * 2, radius * 2))
    surf.fill((0, 0, 0))
    for r in range(radius, 0, -1):
        v = int(255 * (1 - r / radius) ** 2.6)
        pygame.draw.circle(surf, (v, v, v), (radius, radius), r)
    return surf


def make_glow_alpha(radius=140):
    """给「半透明叠加」用的光晕：白心 + 透明边缘，可以染成粉色。"""
    surf = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    for r in range(radius, 0, -1):
        a = int(210 * (1 - r / radius) ** 2.2)
        pygame.draw.circle(surf, (255, 255, 255, a), (radius, radius), r)
    return surf


def make_heart_sprite(size, color, alpha=255, ss=3):
    w = int(size * 1.2)
    h = int(size * 1.15)
    surf = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
    pts = []
    for i in range(48):
        t = math.pi * 2 * i / 48
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((w * ss / 2 + x * size * ss / 34, h * ss / 2 + y * size * ss / 34 + 2))
    pygame.draw.polygon(surf, (*color, alpha), pts)
    return pygame.transform.smoothscale(surf, (w, h))


def make_star_sprite(size, color, alpha=255, ss=3):
    surf = pygame.Surface((size * 2 * ss, size * 2 * ss), pygame.SRCALPHA)
    pts = []
    for i in range(8):
        r = size * ss if i % 2 == 0 else size * ss * 0.28
        a = -math.pi / 2 + math.pi * i / 4
        pts.append((size * ss + math.cos(a) * r, size * ss + math.sin(a) * r))
    pygame.draw.polygon(surf, (*color, alpha), pts)
    return pygame.transform.smoothscale(surf, (size * 2, size * 2))


# ---------------------------------------------------------------- 文本输入
class TypingBox:
    MAX_LINES = 4

    def __init__(self, app):
        self.app = app
        self.font = load_font(24)
        self.line_h = 32
        self.text = ""
        self.composition = ""
        self.pinyin = ""
        self.candidates = []
        self.mode = "ime"          # ime = 系统输入法；pinyin = 内置拼音
        self.placeholder = "在这里敲字吧～ 奶龙会陪着你\n小提示：F1 可以切换「系统输入法 / 内置拼音」"
        self._lines = [""]
        self._dirty = True
        self._relayout_text = None
        self._width_cache = {}
        self.caret_clock = 0.0

    # ---- 基础操作
    def mark(self):
        self._dirty = True
        self.app.dirty = True

    def char_w(self, ch):
        if ch not in self._width_cache:
            self._width_cache[ch] = self.font.size(ch)[0]
        return self._width_cache[ch]

    def insert(self, s):
        if not s:
            return
        self.text += s
        self.mark()

    def backspace(self):
        if self.text:
            self.text = self.text[:-1]
            self.mark()

    def clear(self):
        self.text = ""
        self.composition = ""
        self.pinyin = ""
        self.candidates = []
        self.mark()

    def toggle_mode(self):
        self.mode = "pinyin" if self.mode == "ime" else "ime"
        self.pinyin = ""
        self.candidates = []
        self.composition = ""
        try:
            if self.mode == "pinyin":
                # 内置拼音自己处理按键，先关掉系统输入法，免得候选框抢字
                pygame.key.stop_text_input()
            else:
                pygame.key.start_text_input()
                pygame.key.set_text_input_rect(pygame.Rect(64, 130, 1040, 100))
        except Exception:
            pass
        self.mark()

    # ---- 拼音
    def update_candidates(self):
        if not self.pinyin:
            self.candidates = []
            self.mark()
            return
        cands = list(self.app.pinyin_words.get(self.pinyin, []))
        for ch in self.app.pinyin_table.get(self.pinyin, ""):
            if ch not in cands:
                cands.append(ch)
        self.candidates = cands[:9]
        self.mark()

    def commit_candidate(self, idx):
        if 0 <= idx < len(self.candidates):
            self.insert(self.candidates[idx])
        self.pinyin = ""
        self.candidates = []
        self.mark()

    def commit_pinyin_raw(self):
        if self.pinyin:
            self.insert(self.pinyin)
        self.pinyin = ""
        self.candidates = []
        self.mark()

    # ---- 字符入口（键盘 TEXTINPUT 与鼠标点键共用）
    def type_char(self, ch):
        if not ch or ch in ("\r", "\x00"):
            return
        if self.mode == "pinyin" and ch.isascii() and ch.isalpha():
            self.pinyin += ch.lower()
            self.update_candidates()
            return
        self.insert(ch)

    # ---- 事件
    def handle_keydown(self, event):
        """返回 True 表示该事件已被消耗（同时要吞掉对应的 TEXTINPUT）。"""
        key = event.key
        if key == pygame.K_BACKSPACE:
            if self.mode == "pinyin" and self.pinyin:
                self.pinyin = self.pinyin[:-1]
                self.update_candidates()
            elif self.composition:
                pass
            else:
                self.backspace()
            return True
        if key == pygame.K_RETURN:
            if self.pinyin:
                self.commit_pinyin_raw()
            elif self.composition:
                pass
            else:
                self.insert("\n")
            return True
        if key == pygame.K_TAB:
            if not self.composition:
                self.insert("    ")
            return True
        if key == pygame.K_SPACE:
            if self.mode == "pinyin" and self.pinyin:
                if self.candidates:
                    self.commit_candidate(0)
                else:
                    self.commit_pinyin_raw()
                return True
            if self.composition:
                return True
            self.insert(" ")
            return True
        if pygame.K_1 <= key <= pygame.K_9 and self.mode == "pinyin" and self.pinyin:
            idx = key - pygame.K_1
            if idx < len(self.candidates):
                self.commit_candidate(idx)
            return True
        return False

    def handle_textinput(self, text):
        # 输入法提交后，composition 要立刻清掉，否则会残留在光标后面
        self.composition = ""
        self.type_char(text)

    # ---- 排版
    def relayout(self, max_width):
        if not self._dirty and self._relayout_text == self.text:
            return
        lines, cur, w = [], "", 0
        for ch in self.text:
            if ch == "\n":
                lines.append(cur)
                cur, w = "", 0
                continue
            cw = self.char_w(ch)
            if w + cw > max_width and cur:
                lines.append(cur)
                cur, w = ch, cw
            else:
                cur += ch
                w += cw
        lines.append(cur)
        self._lines = lines[-self.MAX_LINES:]
        self._dirty = False
        self._relayout_text = self.text

    def caret_pos(self, x0, y0, line_h):
        line = self._lines[-1] if self._lines else ""
        offset = self.font.size(line)[0]
        y = y0 + (len(self._lines) - 1) * line_h
        return x0 + offset + 1, y


# ---------------------------------------------------------------- 主程序
class PinkKeyboardApp:
    def __init__(self):
        pygame.mixer.pre_init(44100, -16, 1, 512)
        pygame.init()
        pygame.display.set_caption("奶龙粉粉键盘 · Nailong Pink Keyboard")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.dragons = build_dragon_images(draw_loading)
        try:
            pygame.display.set_icon(pygame.transform.smoothscale(self.dragons[0], (32, 32)))
        except Exception:
            pass

        self.clock = pygame.time.Clock()
        self.font_title = load_font(30, bold=True)
        self.font_sub = load_font(14)
        self.font_key = load_font(11)
        self.font_key_small = load_font(10)
        self.font_key_big = load_font(15)
        self.font_pill = load_font(13)
        self.font_hint = load_font(13)
        self.font_panel = load_font(15, bold=True)
        self.ui_heart = make_heart_sprite(11, (238, 92, 148), 255)
        self.font_placeholder = load_font(16)
        self.font_cand = load_font(18)
        self.font_cand_num = load_font(10)
        self.icon_header = pygame.transform.smoothscale(self.dragons[0], (58, 58))

        self.pinyin_table = load_pinyin_table()
        self.pinyin_words = load_pinyin_words()
        self.box = TypingBox(self)
        self.phys = PhysicalKeyboard()
        self.glow_sprite = make_glow()
        self.glow_alpha = make_glow_alpha()
        self.bg = self.build_background()
        self.panel_bg = self.build_panel()
        self.heart_sprites = {}
        for size in (9, 10, 12, 16, 18):
            for color, alpha in [((255, 255, 255), 180), ((255, 122, 172), 235),
                                 ((255, 190, 214), 210), ((255, 236, 150), 235)]:
                self.heart_sprites[(color, size)] = make_heart_sprite(size, color, alpha)
        self.star_sprites = {}
        for size in (7, 9):
            for color, alpha in [((255, 255, 255), 240), ((255, 236, 150), 245)]:
                self.star_sprites[(color, size)] = make_star_sprite(size, color, alpha)
        self.sparks = []
        self.bg_hearts = [
            {"x": random.uniform(0, WIDTH), "y": random.uniform(0, HEIGHT),
             "s": random.choice([10, 16, 18]), "v": random.uniform(8, 24),
             "a": random.uniform(0, 6.28)}
            for _ in range(14)
        ]
        self.keys = self.build_keys()
        self.mouse_key = None
        self.shift_latch = False
        self.caps_latch = False
        self.hover_key = None
        self.hand_cursor = False
        self.mode_pill_rect = pygame.Rect(0, 0, 0, 0)
        self.sound_pill_rect = pygame.Rect(0, 0, 0, 0)
        self.show_sound = True
        self.sound_click = self.sound_pop = None
        self.init_sounds()
        self.time = 0.0
        self.dirty = True
        self.swallow_char = ""
        self.focused = True

        pygame.key.start_text_input()
        pygame.key.set_text_input_rect(pygame.Rect(64, 130, 1040, 100))

    # ---- 初始化
    def init_sounds(self):
        try:
            self.sound_click = make_click(880, 0.05, 0.18)
            self.sound_pop = make_click(560, 0.07, 0.14)
        except Exception:
            self.sound_click = self.sound_pop = None

    def build_background(self):
        surf = pygame.Surface((WIDTH, HEIGHT)).convert()
        for y in range(HEIGHT):
            t = y / HEIGHT
            pygame.draw.line(surf, mix(BG_TOP, BG_BOTTOM, t ** 1.15), (0, y), (WIDTH, y))
        layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        for (x, y, r, a) in [
            (110, 90, 190, 46), (1050, 120, 230, 38), (240, 690, 210, 40),
            (980, 700, 200, 46), (600, 40, 160, 30), (760, 430, 260, 22),
        ]:
            pygame.draw.circle(layer, (255, 255, 255, a), (x, y), r)
        surf.blit(layer, (0, 0))
        # 细小的星点
        rng = random.Random(7)
        for _ in range(70):
            x, y = rng.randrange(WIDTH), rng.randrange(HEIGHT)
            r = rng.choice([1, 1, 1, 2])
            pygame.draw.circle(surf, (255, 255, 255), (x, y), r)
        return surf.convert()

    def build_panel(self):
        rect = pygame.Rect(52, 82, WIDTH - 104, 190)
        surf = pygame.Surface((rect.w + 18, rect.h + 22), pygame.SRCALPHA)
        pygame.draw.rect(surf, (166, 70, 112, 55), (9, 10, rect.w, rect.h), border_radius=22)
        panel = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        for y in range(rect.h):
            t = y / rect.h
            pygame.draw.line(panel, mix((255, 253, 254), (255, 240, 247), t),
                             (0, y), (rect.w - 1, y))
        mask = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, rect.w, rect.h), border_radius=22)
        panel.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        pygame.draw.rect(panel, (255, 178, 208), (0, 0, rect.w - 1, rect.h - 1),
                         width=3, border_radius=22)
        pygame.draw.rect(panel, (255, 255, 255), (10, 8, rect.w - 20, 3), border_radius=2)
        surf.blit(panel, (3, 4))
        return surf

    def build_keys(self):
        keys = []
        idx = 0
        for row_i, row in enumerate(ROWS):
            x = KB_LEFT
            y = KB_TOP + row_i * (KEY_H + ROW_GAP)
            for kd in row:
                w = int(kd.width * UNIT) - GAP
                rect = pygame.Rect(int(x), y, w, KEY_H)
                key = KeySprite(kd, idx, rect)
                key.bg_normal = make_key_bg(w, KEY_H, False)
                key.bg_down = make_key_bg(w, KEY_H, True)
                key.shadow = make_shadow(w, KEY_H)
                size = 50 if kd.kind == "space" else 40
                img = self.dragons[idx]
                key.dragon = pygame.transform.smoothscale(img, (size, size))
                key.dragon_bright = key.dragon.copy()
                key.dragon_bright.fill((60, 40, 40), special_flags=pygame.BLEND_RGB_ADD)
                if kd.kind == "space":
                    key.label = self.font_key_big.render(kd.label, True, (196, 108, 145))
                    key.label_pos = (rect.w // 2 - 88, rect.h - 23)
                    key.tip = load_font(12).render("按一下 · 奶龙就开心一下", True, (206, 142, 168))
                    key.tip_pos = (rect.w // 2 + 15, rect.h - 22)
                else:
                    label = kd.label
                    if len(label) > 3:
                        key.label = self.font_key_small.render(label, True, (188, 100, 137))
                    else:
                        key.label = self.font_key.render(label, True, (188, 100, 137))
                    key.label_pos = (rect.w // 2, rect.h - 14)
                key.dragon_pos = (rect.w // 2 - size // 2, 0 if kd.kind != "space" else 2)
                if kd.kind == "space":
                    key.dragon_pos = (20, 4)
                keys.append(key)
                idx += 1
                x += int(kd.width * UNIT)
        return keys

    # ---- 声音 / 特效
    def play_sound(self, kind="click"):
        if not self.show_sound or not self.focused:
            return
        snd = self.sound_click if kind == "click" else self.sound_pop
        if snd:
            try:
                snd.play()
            except Exception:
                pass

    def spawn_sparks(self, key):
        cx = key.rect.centerx
        cy = key.rect.top
        for _ in range(random.randint(3, 5)):
            kind = random.choice(["heart", "star"])
            self.sparks.append({
                "x": cx + random.uniform(-key.rect.w * 0.3, key.rect.w * 0.3),
                "y": cy + random.uniform(-4, 10),
                "vx": random.uniform(-26, 26),
                "vy": random.uniform(-92, -46),
                "life": random.uniform(0.55, 1.0),
                "max": 1.0,
                "kind": kind,
                "size": random.choice([9, 10, 12, 16, 18] if kind == "heart" else [7, 9, 9]),
                "spin": random.uniform(-40, 40),
                "angle": random.uniform(0, 360),
            })

    def fire(self, key):
        """一次“按下”的视觉/音效反馈。"""
        key.glow = 1.0
        self.spawn_sparks(key)
        self.play_sound("click" if random.random() < 0.7 else "pop")

    # ---- 鼠标点键
    def key_at(self, pos):
        for key in self.keys:
            if key.rect.collidepoint(pos):
                return key
        return None

    def click_key(self, key):
        kd = key.kd
        self.fire(key)
        if kd.vk in (0xA0, 0xA1):
            self.shift_latch = not self.shift_latch
            return
        if kd.vk == 0x14:
            self.caps_latch = not self.caps_latch
            return
        shift = self.phys.down(0xA0) or self.phys.down(0xA1) or self.shift_latch
        caps = self.phys.down(0x14) or self.caps_latch
        if kd.kind in ("normal", "space"):
            ch = kd.char
            if kd.char.isalpha():
                upper = shift ^ caps
                ch = kd.shift_char if upper else kd.char
            elif shift and kd.shift_char:
                ch = kd.shift_char
            if self.box.mode == "pinyin" and ch.isascii() and ch.isalpha():
                self.box.type_char(ch)
            else:
                self.box.insert(ch)
        elif kd.vk == 0x08:
            self.box.backspace()
        elif kd.vk == 0x0D:
            self.box.insert("\n")
        elif kd.vk == 0x09:
            self.box.insert("    ")
        elif kd.vk == 0x14:
            pass

    # ---- 主循环
    async def run(self, screenshot=None, frames=None):
        if screenshot:
            self.box.text = "你好呀，我是奶龙～\n今天也要开开心心地敲代码哦！"
            self.box.mark()
            for i in (4, 17, 33, 48, 57):
                self.keys[i].glow = 1.0
                self.keys[i].press = 1.0
            self.time = 1.2
            self.draw()
            pygame.image.save(self.screen, screenshot)
            print("已保存预览图:", screenshot)
            pygame.quit()
            return

        running = True
        frame_count = 0
        while running:
            frame_count += 1
            if frames and frame_count > frames:
                break
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            await asyncio.sleep(0)
            self.time += dt
            self.focused = pygame.key.get_focused()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    self.on_keydown(event)
                elif event.type == pygame.TEXTINPUT:
                    if self.box.mode == "pinyin":
                        self.swallow_char = ""
                    elif self.swallow_char and event.text == self.swallow_char:
                        self.swallow_char = ""
                    else:
                        self.swallow_char = ""
                        self.box.handle_textinput(event.text)
                elif event.type == pygame.TEXTEDITING:
                    self.box.composition = event.text if self.box.mode == "ime" else ""
                    self.box.mark()
                elif event.type == pygame.MOUSEMOTION:
                    self.hover_key = self.key_at(event.pos)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if self.mode_pill_rect.collidepoint(event.pos):
                        self.box.toggle_mode()
                        continue
                    if self.sound_pill_rect.collidepoint(event.pos):
                        self.show_sound = not self.show_sound
                        continue
                    key = self.key_at(event.pos)
                    if key:
                        self.mouse_key = key
                        self.click_key(key)
                elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                    self.mouse_key = None

            self.swallow_char = ""
            self.update(dt)
            self.draw()
            pygame.display.flip()

        pygame.quit()

    def on_keydown(self, event):
        if event.key == pygame.K_F1:
            self.box.toggle_mode()
            self.play_sound("pop")
            return
        if event.key == pygame.K_F2:
            self.show_sound = not self.show_sound
            return
        if event.key == pygame.K_ESCAPE:
            self.box.clear()
            return
        mods = getattr(event, "mod", 0)
        if event.key == pygame.K_v and (mods & pygame.KMOD_CTRL):
            text = read_clipboard()
            if text:
                self.box.insert(text)
            return
        if event.key == pygame.K_q and (mods & pygame.KMOD_CTRL):
            pygame.event.post(pygame.event.Event(pygame.QUIT))
            return
        if (self.box.mode == "pinyin" and pygame.K_a <= event.key <= pygame.K_z
                and not (mods & (pygame.KMOD_CTRL | pygame.KMOD_ALT | pygame.KMOD_GUI))):
            ch = chr(event.key)
            self.box.type_char(ch)
            self.swallow_char = ch
            return
        consumed = self.box.handle_keydown(event)
        if consumed and self.box.mode == "pinyin":
            if event.key == pygame.K_SPACE:
                self.swallow_char = " "
            elif pygame.K_1 <= event.key <= pygame.K_9:
                self.swallow_char = chr(ord("1") + event.key - pygame.K_1)

    def update(self, dt):
        self.phys.poll()
        if self.mouse_key is not None and not pygame.mouse.get_pressed()[0]:
            self.mouse_key = None
        self.hover_key = self.key_at(pygame.mouse.get_pos()) if self.focused else None
        want_hand = (self.hover_key is not None or self.mode_pill_rect.collidepoint(pygame.mouse.get_pos())
                     or self.sound_pill_rect.collidepoint(pygame.mouse.get_pos()))
        if want_hand != self.hand_cursor:
            self.hand_cursor = want_hand
            try:
                pygame.mouse.set_cursor(
                    pygame.SYSTEM_CURSOR_HAND if want_hand else pygame.SYSTEM_CURSOR_ARROW)
            except Exception:
                pass
        for key in self.keys:
            down = self.phys.down(key.vk)
            if self.mouse_key is key:
                down = True
            was = getattr(key, "was_down", False)
            if down and not was:
                self.fire(key)
            key.was_down = down
            target = 1.0 if down else 0.0
            if target > key.glow:
                key.glow = min(1.0, key.glow + dt * 12)
            else:
                key.glow = max(0.0, key.glow - dt * 3.4)
            key.press += (target - key.press) * min(1.0, dt * 22)

        for p in self.sparks[:]:
            p["life"] -= dt
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            p["vy"] += 42 * dt
            p["angle"] += p["spin"] * dt
            if p["life"] <= 0:
                self.sparks.remove(p)

        for h in self.bg_hearts:
            h["y"] -= h["v"] * dt
            h["a"] += dt * 1.4
            if h["y"] < -30:
                h["y"] = HEIGHT + random.uniform(10, 80)
                h["x"] = random.uniform(0, WIDTH)

        self.box.caret_clock += dt

    # ---- 绘制
    def draw(self):
        self.screen.blit(self.bg, (0, 0))
        self.draw_bg_hearts()
        self.draw_header()
        self.draw_panel()
        self.draw_candidate_bar()
        self.draw_keyboard()
        self.draw_sparks()
        self.draw_footer()

    def draw_bg_hearts(self):
        for h in self.bg_hearts:
            sprite = self.heart_sprites.get(((255, 255, 255), h["s"]))
            if not sprite:
                continue
            surf = sprite.copy()
            surf.set_alpha(int(70 + 30 * math.sin(h["a"])))
            self.screen.blit(surf, (int(h["x"]), int(h["y"])))

    def draw_header(self):
        self.screen.blit(self.icon_header, (52, 8))
        title = self.font_title.render("奶龙粉粉键盘", True, (198, 58, 112))
        self.screen.blit(title, (118, 10))
        sub = self.font_sub.render("每一颗键帽下，都藏着一只不一样的小奶龙 · 按下去会发光", True, (176, 100, 132))
        self.screen.blit(sub, (119, 46))

        # 右侧状态
        mode_text = "系统输入法" if self.box.mode == "ime" else "内置拼音"
        x = WIDTH - 58
        pills = [("音效 " + ("开" if self.show_sound else "关"), self.show_sound),
                 (mode_text, True)]
        for text, active in pills:
            surf = self.font_pill.render(text, True, (166, 62, 104) if active else (190, 150, 168))
            w = surf.get_width() + 30
            x -= w
            pill = pygame.Surface((w, 30), pygame.SRCALPHA)
            fill = (255, 255, 255) if active else (255, 226, 238)
            pygame.draw.rect(pill, fill, (0, 0, w, 30), border_radius=15)
            pygame.draw.rect(pill, (255, 175, 206), (0, 0, w - 1, 29), width=2, border_radius=15)
            self.screen.blit(pill, (x, 24))
            self.screen.blit(surf, (x + 15, 32))
            if text.startswith("音效"):
                self.sound_pill_rect = pygame.Rect(x, 24, w, 30)
            else:
                self.mode_pill_rect = pygame.Rect(x, 24, w, 30)
            x -= 10

    def draw_panel(self):
        self.screen.blit(self.panel_bg, (49, 78))
        rect = pygame.Rect(52, 82, WIDTH - 104, 190)
        head = self.font_panel.render("奶龙留言板", True, (216, 112, 152))
        self.screen.blit(self.ui_heart, (rect.x + 26, rect.y + 16))
        self.screen.blit(head, (rect.x + 46, rect.y + 14))
        for i, c in enumerate([(255, 172, 202), (255, 200, 220), (255, 224, 236)]):
            pygame.draw.circle(self.screen, c, (rect.right - 28 - i * 16, rect.y + 24), 5)

        self.box.relayout(rect.w - 56)
        x0, y0 = rect.x + 28, rect.y + 52
        self.screen.set_clip(pygame.Rect(rect.x + 12, rect.y + 40, rect.w - 24, rect.h - 48))
        if not self.box.text and not self.box.composition and not self.box.pinyin:
            for i, line in enumerate(self.box.placeholder.split("\n")):
                surf = self.font_placeholder.render(line, True, (212, 158, 182))
                self.screen.blit(surf, (x0, y0 + 6 + i * 26))
        else:
            for i, line in enumerate(self.box._lines):
                surf = self.box.font.render(line, True, INK)
                self.screen.blit(surf, (x0, y0 + i * self.box.line_h))
            last_y = y0 + (len(self.box._lines) - 1) * self.box.line_h
            caret_x, _ = self.box.caret_pos(x0, y0, self.box.line_h)

            show_comp = self.box.composition
            extra = show_comp
            if extra:
                surf = self.font_placeholder.render(extra, True, (214, 92, 142))
                self.screen.blit(surf, (caret_x + 2, last_y + 3))
                pygame.draw.line(self.screen, (214, 92, 142),
                                 (caret_x + 2, last_y + 24),
                                 (caret_x + 4 + surf.get_width(), last_y + 24), 2)
            if (self.box.caret_clock % 1.1) < 0.62 or extra:
                pygame.draw.rect(self.screen, (238, 92, 148), (caret_x, last_y + 2, 2, 27))
        self.screen.set_clip(None)

    def draw_candidate_bar(self):
        if not (self.box.mode == "pinyin" and self.box.pinyin):
            return
        rect = pygame.Rect(52, 280, WIDTH - 104, 32)
        bar = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        pygame.draw.rect(bar, (255, 252, 254), (0, 0, rect.w, rect.h), border_radius=17)
        pygame.draw.rect(bar, (255, 172, 203), (0, 0, rect.w - 1, rect.h - 1), width=2, border_radius=17)
        self.screen.blit(bar, (rect.x, rect.y))
        x = rect.x + 18
        py = self.font_pill.render(self.box.pinyin, True, (232, 92, 148))
        self.screen.blit(py, (x, rect.y + 10))
        x += py.get_width() + 18
        if not self.box.candidates:
            tip = self.font_pill.render("没有这个拼音 · 回车原样输入", True, (180, 130, 152))
            self.screen.blit(tip, (x, rect.y + 10))
            return
        for i, ch in enumerate(self.box.candidates):
            surf = self.font_cand.render(ch, True, (112, 56, 82))
            w = surf.get_width() + 28
            if x + w > rect.right - 190:
                break
            item = pygame.Surface((w, 26), pygame.SRCALPHA)
            if i == 0:
                pygame.draw.rect(item, (255, 206, 226), (0, 0, w, 26), border_radius=13)
            self.screen.blit(item, (x, rect.y + 4))
            self.screen.blit(surf, (x + 19, rect.y + 5))
            num = self.font_cand_num.render(str(i + 1), True, (214, 120, 156) if i == 0 else (196, 160, 176))
            self.screen.blit(num, (x + 6, rect.y + 9))
            x += w + 6
        tip = self.font_pill.render("数字选字 · 空格选第一个", True, (198, 146, 168))
        if x < rect.right - tip.get_width() - 26:
            self.screen.blit(tip, (rect.right - tip.get_width() - 18, rect.y + 10))

    def draw_keyboard(self):
        # 光晕先画，避免盖住相邻键帽
        for key in self.keys:
            if key.glow > 0.02:
                i = key.glow
                gw = int(key.rect.w * 1.9 + 90)
                gh = int(key.rect.h * 3.1)
                # 粉色光雾（半透明叠加，让键帽周围泛粉）
                halo = pygame.transform.smoothscale(self.glow_alpha, (gw, gh))
                halo.fill((255, 104, 176), special_flags=pygame.BLEND_RGB_MULT)
                halo.set_alpha(int(205 * i))
                self.screen.blit(halo, (key.rect.centerx - gw // 2,
                                        key.rect.centery - gh // 2 - 2))
                # 白色亮芯（加法叠加，让键帽附近发白发亮）
                cw, ch = max(40, int(gw * 0.45)), max(40, int(gh * 0.55))
                core = pygame.transform.smoothscale(self.glow_sprite, (cw, ch))
                core.fill((int(215 * i), int(150 * i), int(180 * i)),
                          special_flags=pygame.BLEND_RGB_MULT)
                self.screen.blit(core, (key.rect.centerx - cw // 2,
                                        key.rect.centery - ch // 2 - 2),
                                 special_flags=pygame.BLEND_RGB_ADD)

        for key in self.keys:
            down = key.press
            offset = int(round(3 * down))
            x = key.rect.x - 4
            y = key.rect.y - 3 + offset
            shadow = key.shadow.copy()
            shadow.set_alpha(int(255 - 90 * down))
            self.screen.blit(shadow, (x, y + 2))
            bg = key.bg_down if down > 0.5 else key.bg_normal
            if key.glow > 0.16:
                rim = pygame.Surface((key.rect.w + 18, key.rect.h + 18), pygame.SRCALPHA)
                a = int(190 * key.glow)
                pygame.draw.rect(rim, (255, 120, 180, a // 2),
                                 (0, 0, key.rect.w + 18, key.rect.h + 18), width=6, border_radius=18)
                pygame.draw.rect(rim, (255, 255, 255, min(255, int(a * 1.3))),
                                 (4, 4, key.rect.w + 10, key.rect.h + 10), width=3, border_radius=15)
                self.screen.blit(rim, (key.rect.x - 9, key.rect.y + offset - 9))
            self.screen.blit(bg, (key.rect.x, key.rect.y + offset))
            if key.glow > 0.05 or key is self.hover_key:
                shine = pygame.Surface((key.rect.w, key.rect.h), pygame.SRCALPHA)
                alpha = int(120 * key.glow) if key.glow > 0.05 else 55
                pygame.draw.rect(shine, (255, 255, 255, alpha),
                                 (0, 0, key.rect.w, key.rect.h), border_radius=13)
                self.screen.blit(shine, (key.rect.x, key.rect.y + offset))
            dx, dy = key.dragon_pos
            self.screen.blit(key.dragon, (key.rect.x + dx, key.rect.y + dy + offset))
            if key.glow > 0.15:
                bright = key.dragon_bright.copy()
                bright.set_alpha(int(210 * key.glow))
                self.screen.blit(bright, (key.rect.x + dx, key.rect.y + dy + offset))
            label = key.label
            lx = key.rect.x + key.label_pos[0] - label.get_width() // 2
            ly = key.rect.y + key.label_pos[1] + offset
            self.screen.blit(label, (lx, ly))
            if getattr(key, "tip", None):
                self.screen.blit(key.tip, (key.rect.x + key.tip_pos[0] - key.tip.get_width() // 2,
                                           key.rect.y + key.tip_pos[1] + offset))

    def draw_sparks(self):
        for p in self.sparks:
            alpha = max(0, min(1.0, p["life"] / 0.6))
            if p["kind"] == "heart":
                spr = self.heart_sprites.get(((255, 122, 172), p["size"]))
            else:
                spr = self.star_sprites.get(((255, 255, 255), p["size"]))
            if not spr:
                spr = self.heart_sprites[((255, 122, 172), 12)]
            surf = pygame.transform.rotate(spr, p["angle"])
            surf.set_alpha(int(255 * alpha))
            self.screen.blit(surf, (int(p["x"] - surf.get_width() / 2),
                                    int(p["y"] - surf.get_height() / 2)))

    def draw_footer(self):
        text = "F1 切换输入法 · F2 音效 · Ctrl+V 粘贴 · Esc 清空 · 鼠标点键也能打 · 物理键盘实时同步"
        surf = self.font_hint.render(text, True, (146, 72, 104))
        self.screen.blit(surf, ((WIDTH - surf.get_width()) // 2, 676))
        if self.box.mode == "ime":
            tip = "中文：切到微软拼音等系统输入法，候选框会跟着光标走"
        else:
            tip = "内置拼音：敲 ni 选「你」，敲 nihao 选「你好」；F1 切回系统输入法"
        s2 = self.font_hint.render(tip, True, (183, 124, 150))
        self.screen.blit(s2, ((WIDTH - s2.get_width()) // 2, 697))


def enable_windows_dpi_awareness():
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


async def main():
    os.environ.setdefault("SDL_IME_SHOW_UI", "1")
    enable_windows_dpi_awareness()
    screenshot = None
    if "--screenshot" in sys.argv:
        idx = sys.argv.index("--screenshot")
        screenshot = sys.argv[idx + 1] if len(sys.argv) > idx + 1 else "preview.png"
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        os.environ["SDL_AUDIODRIVER"] = "dummy"
    frames = None
    if "--frames" in sys.argv:
        i = sys.argv.index("--frames")
        frames = int(sys.argv[i + 1])
    app = PinkKeyboardApp()
    await app.run(screenshot, frames)


if __name__ == "__main__":
    asyncio.run(main())
