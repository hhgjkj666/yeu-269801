# -*- coding: utf-8 -*-
"""
精灵大冒险 · pygame 小游戏
============================
玩法：
  [主菜单]  开始游戏 / 换装商店 / 退出
  [游戏]    鼠标移动控制小精灵，按住左键发射魔法弹打怪
            怪物：史莱姆(慢/肉)、蝙蝠(快/脆)、石魔(很肉/值钱)
            击杀掉金币，捡到的金币永久保存，可在商店消费
            被怪物碰到会掉血，血量归零则游戏结束
  [商店]    用金币购买皮肤和各种装扮（巫师帽/圣光环/彩虹翅膀/萤火光环/星斗篷）
            装备即时生效，金币与购买记录保存到 sprite_save.json

按键：Esc 返回主菜单（金币保留） · 游戏内按住左键连发

音效全部由代码实时合成，无需任何素材文件；无声卡时自动静音运行。
运行： python sprite_adventure.py  （需先 pip install pygame）
"""

import json
import math
import os
import random
import sys

import pygame
import asyncio

# ----------------------------------------------------------------------------
# 常量
# ----------------------------------------------------------------------------
WIDTH, HEIGHT = 960, 640
FPS = 60
SAVE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sprite_save.json")

EASE = 0.08              # 精灵跟随鼠标的缓动
PLAYER_R = 26
PLAYER_HP = 100
BOLT_SPEED = 10.5
BOLT_CD = 0.16           # 连发间隔（秒）
COIN_ATTRACT = 150       # 金币磁吸半径
COIN_PICK = 34           # 金币拾取半径

# 商店物品目录
ITEMS = [
    # 皮肤
    {"id": "skin_forest", "name": "森林精灵", "type": "skin", "price": 0,  "hue": 120},
    {"id": "skin_flame",  "name": "烈焰精灵", "type": "skin", "price": 15, "hue": 15},
    {"id": "skin_ocean",  "name": "海洋精灵", "type": "skin", "price": 15, "hue": 200},
    {"id": "skin_star",   "name": "星辰精灵", "type": "skin", "price": 25, "hue": 55},
    {"id": "skin_night",  "name": "暗夜精灵", "type": "skin", "price": 25, "hue": 275},
    # 装扮
    {"id": "acc_hat",     "name": "巫师帽",   "type": "acc", "price": 20, "icon": "hat"},
    {"id": "acc_cape",    "name": "星纹斗篷", "type": "acc", "price": 20, "icon": "cape"},
    {"id": "acc_aura",    "name": "萤火光环", "type": "acc", "price": 30, "icon": "aura"},
    {"id": "acc_wings",   "name": "彩虹翅膀", "type": "acc", "price": 35, "icon": "wings"},
    {"id": "acc_halo",    "name": "圣光环",   "type": "acc", "price": 50, "icon": "halo"},
]

# 怪物图鉴：血量/速度/伤害/掉钱/半径
MOB_TYPES = {
    "slime": {"hp": 3, "spd": 1.15, "dmg": 10, "coins": 2, "r": 22},
    "bat":   {"hp": 2, "spd": 2.6,  "dmg": 6,  "coins": 1, "r": 16},
    "golem": {"hp": 8, "spd": 0.65, "dmg": 18, "coins": 4, "r": 30},
}


# ----------------------------------------------------------------------------
# 工具
# ----------------------------------------------------------------------------
def hsv(h, s, v):
    h = h % 360.0
    c = v * s
    x = c * (1 - abs((h / 60.0) % 2 - 1))
    m = v - c
    seg = int(h // 60) % 6
    rgb = [(c, 0, x), (x, 0, c), (0, x, c), (0, c, x), (x, c, 0), (c, x, 0)][seg]
    return tuple(int((ch + m) * 255) for ch in rgb)


def load_save():
    default = {"coins": 50, "owned": ["skin_forest"], "skin": "skin_forest",
               "accs": [], "best": 0}
    try:
        with open(SAVE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        for k, v in default.items():
            data.setdefault(k, v)
        return data
    except (OSError, ValueError):
        return default


def write_save(save):
    try:
        with open(SAVE_PATH, "w", encoding="utf-8") as f:
            json.dump(save, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


def item_by_id(iid):
    for it in ITEMS:
        if it["id"] == iid:
            return it
    return ITEMS[0]


# ----------------------------------------------------------------------------
# 音效合成（16位单声道 PCM，直接喂给 pygame.mixer）
# ----------------------------------------------------------------------------
def _to_sound(samples, mixer):
    arr = bytearray()
    for s in samples:
        v = int(max(-1.0, min(1.0, s)) * 32000)
        arr += (v & 0xFFFF).to_bytes(2, "little")
    return pygame.mixer.Sound(buffer=bytes(arr))


def _seg(rate, f0, f1, dur, vol, noise=0.0, decay=6.0, square=False):
    """一段扫频音：频率 f0→f1，指数衰减，可选混入噪声/方波。"""
    n = max(1, int(rate * dur))
    out, phase = [], 0.0
    for i in range(n):
        tt = i / n
        f = f0 + (f1 - f0) * tt
        phase += 2 * math.pi * f / rate
        s = math.sin(phase)
        if square:
            s = 0.7 if s >= 0 else -0.7
        if noise:
            s = s * (1 - noise) + (random.random() * 2 - 1) * noise
        env = math.exp(-decay * tt) if decay else 1.0
        out.append(s * env * vol)
    return out


def _concat(*segs):
    out = []
    for s in segs:
        out.extend(s)
    return out


class Sounds:
    """全部音效程序化合成；没声卡时静音降级。"""

    def __init__(self):
        self.ok = False
        self.muted = False
        if not pygame.mixer.get_init():
            try:
                pygame.mixer.pre_init(frequency=22050, size=-16, channels=1, buffer=512)
                pygame.mixer.init()
            except pygame.error:
                print("[提示] 未检测到可用音频设备，游戏将静音运行。")
                return
        try:
            rate = pygame.mixer.get_init()[0]
            self.click = _to_sound(_seg(rate, 600, 900, 0.06, 0.4, decay=8), pygame.mixer)
            self.shoot = _to_sound(_seg(rate, 950, 320, 0.11, 0.32, noise=0.25, decay=7), pygame.mixer)
            self.hit = _to_sound(_seg(rate, 300, 120, 0.07, 0.5, noise=0.6, decay=10), pygame.mixer)
            self.coin = _to_sound(_concat(
                _seg(rate, 880, 880, 0.05, 0.35, decay=4),
                _seg(rate, 1318, 1318, 0.12, 0.35, decay=5)), pygame.mixer)
            self.hurt = _to_sound(_seg(rate, 170, 70, 0.25, 0.55, square=True, decay=5), pygame.mixer)
            self.buy = _to_sound(_concat(
                _seg(rate, 523, 523, 0.08, 0.35, decay=3),
                _seg(rate, 659, 659, 0.08, 0.35, decay=3),
                _seg(rate, 784, 784, 0.14, 0.35, decay=4)), pygame.mixer)
            self.deny = _to_sound(_seg(rate, 220, 160, 0.15, 0.4, square=True, decay=5), pygame.mixer)
            self.equip = _to_sound(_seg(rate, 700, 1050, 0.09, 0.35, decay=5), pygame.mixer)
            # 轻柔的风声环境音（循环）
            n = int(rate * 4.0)
            amb, low = [], 0.0
            for _ in range(n):
                low = low * 0.97 + (random.random() * 2 - 1) * 0.03
                amb.append(low * 2.2)
            self.ambience = _to_sound([s * 0.5 for s in amb], pygame.mixer)
            self.ambience.play(loops=-1)
            self.ok = True
        except pygame.error:
            print("[提示] 音效初始化失败，游戏将静音运行。")

    def play(self, snd):
        if self.ok and not self.muted and snd:
            snd.play()

    def toggle_mute(self):
        if not self.ok:
            return False
        self.muted = not self.muted
        if self.muted:
            pygame.mixer.stop()
        else:
            self.ambience.play(loops=-1)
        return self.muted


# ----------------------------------------------------------------------------
# 实体
# ----------------------------------------------------------------------------
class Player:
    def __init__(self, x, y, hue):
        self.x, self.y = float(x), float(y)
        self.hue = hue
        self.hp = PLAYER_HP
        self.invuln = 0.0
        self.speed = 0.0
        self.facing = 1
        self.wing = 0.0

    def update(self, target, dt):
        old = (self.x, self.y)
        self.x += (target[0] - self.x) * EASE * dt
        self.y += (target[1] - self.y) * EASE * dt
        moved = math.hypot(self.x - old[0], self.y - old[1])
        self.speed += (moved - self.speed) * 0.15
        if abs(target[0] - self.x) > 4:
            self.facing = 1 if target[0] > self.x else -1
        self.wing += (0.18 + self.speed * 0.02) * dt
        if self.invuln > 0:
            self.invuln -= dt / (1000.0 / FPS)


class Monster:
    def __init__(self, kind, x, y):
        cfg = MOB_TYPES[kind]
        self.kind = kind
        self.x, self.y = float(x), float(y)
        self.hp = self.max_hp = cfg["hp"]
        self.spd = cfg["spd"] * random.uniform(0.85, 1.15)
        self.dmg = cfg["dmg"]
        self.coins = cfg["coins"]
        self.r = cfg["r"]
        self.phase = random.uniform(0, math.tau)
        self.flash = 0.0

    def update(self, player, dt):
        dx, dy = player.x - self.x, player.y - self.y
        d = math.hypot(dx, dy) + 1e-6
        # 朝玩家移动 + 侧向摆动
        wob = math.sin(self.phase) * (0.5 if self.kind != "golem" else 0.15)
        self.x += (dx / d * self.spd - dy / d * wob) * dt
        self.y += (dy / d * self.spd + dx / d * wob) * dt
        self.phase += 0.08 * dt
        if self.flash > 0:
            self.flash -= dt


class Bolt:
    def __init__(self, x, y, ang):
        self.x, self.y = float(x), float(y)
        self.ang = ang
        self.vx = math.cos(ang) * BOLT_SPEED
        self.vy = math.sin(ang) * BOLT_SPEED
        self.life = 70
        self.spin = 0.0

    def update(self, dt, monsters):
        # 追踪弹：飞行中转向最近的怪物（在搜索范围内）
        best, bd = None, 420
        for m in monsters:
            d = math.hypot(m.x - self.x, m.y - self.y)
            if d < bd:
                bd, best = d, m
        if best is not None:
            ta = math.atan2(best.y - self.y, best.x - self.x)
            da = (ta - self.ang + math.pi) % math.tau - math.pi
            turn = max(-0.16 * dt, min(0.16 * dt, da))
            self.ang += turn
            self.vx = math.cos(self.ang) * BOLT_SPEED
            self.vy = math.sin(self.ang) * BOLT_SPEED
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.spin += 0.35 * dt
        self.life -= dt
        return self.life > 0 and -20 < self.x < WIDTH + 20 and -20 < self.y < HEIGHT + 20


class Coin:
    def __init__(self, x, y):
        ang = random.uniform(0, math.tau)
        self.x, self.y = float(x), float(y)
        self.vx = math.cos(ang) * random.uniform(1.5, 3.5)
        self.vy = math.sin(ang) * random.uniform(1.5, 3.5)
        self.phase = random.uniform(0, math.tau)

    def update(self, player, dt):
        self.phase += 0.15 * dt
        dx, dy = player.x - self.x, player.y - self.y
        d = math.hypot(dx, dy) + 1e-6
        if d < COIN_ATTRACT:                      # 靠近后磁吸飞向精灵
            pull = 0.35 * dt
            self.vx += dx / d * pull * 2.2
            self.vy += dy / d * pull * 2.2
        else:                                     # 散开后减速停下
            self.vx *= 0.94
            self.vy *= 0.94
        self.x += self.vx * dt
        self.y += self.vy * dt
        return d < COIN_PICK


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max", "size", "color", "grav")

    def __init__(self, x, y, color, speed=2.5, size=4, life=30, grav=0.0):
        ang = random.uniform(0, math.tau)
        v = random.uniform(0.3, 1.0) * speed
        self.x, self.y = x, y
        self.vx, self.vy = math.cos(ang) * v, math.sin(ang) * v
        self.life = self.max = life
        self.size = size
        self.color = color
        self.grav = grav

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += self.grav * dt
        self.vx *= 0.96
        self.vy *= 0.96
        self.life -= dt
        return self.life > 0

    def draw(self, surf):
        a = max(0, int(255 * self.life / self.max))
        r = max(1, int(self.size * self.life / self.max))
        s = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.color, a), (r + 1, r + 1), r)
        surf.blit(s, (self.x - r - 1, self.y - r - 1))


class FloatText:
    def __init__(self, x, y, text, color=(255, 230, 120)):
        self.x, self.y, self.text, self.color = x, y, text, color
        self.life = 45

    def update(self, dt):
        self.y -= 0.9 * dt
        self.life -= dt
        return self.life > 0

    def draw(self, surf, font):
        a = max(0, min(255, int(255 * self.life / 45)))
        s = pygame.Surface((120, 28), pygame.SRCALPHA)
        s.blit(font.render(self.text, True, self.color), (0, 0))
        s.set_alpha(a)
        surf.blit(s, (self.x - 30, self.y - 14))


# ----------------------------------------------------------------------------
# 精灵绘制（游戏内 / 商店预览共用）
# ----------------------------------------------------------------------------
def draw_sprite(surf, x, y, hue, t, scale=1.0, facing=1, accs=(), blink=False):
    """程序化小精灵：翅膀/头/尖耳朵/眨眼 + 各种装扮。accs 为装扮 id 集合。"""
    if blink:
        return
    body_c = hsv(hue, 0.72, 1.0)
    light_c = hsv(hue, 0.45, 1.0)
    dark_c = hsv(hue, 0.75, 0.5)
    wing_c = (200, 230, 255, 130)
    S = scale
    flap = math.sin(t * 10)

    # 局部画布
    cv = pygame.Surface((170, 170), pygame.SRCALPHA)
    cx, cy = 85, 84

    # 光晕
    for r, a in [(66, 36), (42, 46)]:
        pygame.draw.circle(cv, (*light_c, a), (cx, cy + 8), r)

    # --- 斗篷（身后） ---
    if "acc_cape" in accs:
        wave = math.sin(t * 6) * 5
        pts = [(cx - 14, cy - 14), (cx + 14, cy - 14),
               (cx + 26, cy + 28 + wave), (cx - 26, cy + 28 - wave)]
        pygame.draw.polygon(cv, (*hsv(hue - 40, 0.6, 0.55), 200), pts)
        for i in range(3):  # 星纹
            sx = cx - 16 + i * 16
            pygame.draw.circle(cv, (255, 245, 180, 220), (sx, cy + 8 + math.sin(i * 2) * 6), 2)

    # --- 翅膀（身后） ---
    def wing_pts(side, big):
        w = 26 if big else 18
        f = flap * (12 if big else 8)
        bx = cx + side * 12
        by = cy - 16
        return [(bx, by), (bx + side * w, by - w * 0.8 + f),
                (bx + side * w * 1.25, by - w * 0.2 + f * 1.2),
                (bx + side * w * 0.55, by + w * 0.35 + f * 0.3)]

    if "acc_wings" in accs:  # 彩虹翅膀：三层色
        for i, dh in enumerate((0, 45, 90)):
            col = (*hsv(hue + dh, 0.7, 1.0), 120)
            for side in (1, -1):
                p = wing_pts(side, big=True)
                p = [(px + side * i * 3, py - i * 3) for px, py in p]
                pygame.draw.polygon(cv, col, p)
    else:                     # 默认小翅膀
        for side in (1, -1):
            pygame.draw.polygon(cv, wing_c, wing_pts(side, big=False))

    # --- 身体 ---
    body = pygame.Rect(0, 0, int(38 * S), int(44 * S))
    body.center = (cx, cy + 26)
    pygame.draw.ellipse(cv, body_c, body)
    pygame.draw.ellipse(cv, (*hsv(hue, 0.6, 1.0), 160), body, 2)

    # --- 头 ---
    head_r = int(21 * S)
    hx, hy = cx, cy - 22
    pygame.draw.circle(cv, (*light_c, 255), (hx, hy), head_r)
    # 精灵尖耳朵
    for side in (1, -1):
        ear = [(hx + side * head_r * 0.85, hy - 4),
               (hx + side * (head_r + 11), hy - 14),
               (hx + side * head_r * 0.8, hy + 4)]
        pygame.draw.polygon(cv, (*light_c, 255), ear)
    # 眼睛（周期性眨眼）
    blink_now = (t % 4.0) > 3.82
    for side in (1, -1):
        ex, ey = hx + side * 8, hy + 1
        if blink_now:
            pygame.draw.line(cv, (40, 45, 70), (ex - 4, ey), (ex + 4, ey), 2)
        else:
            pygame.draw.circle(cv, (255, 255, 255), (ex, ey), 5)
            pygame.draw.circle(cv, (40, 45, 70), (ex + (1 if facing > 0 else -1), ey), 3)
    # 腮红
    for side in (1, -1):
        pygame.draw.circle(cv, (255, 170, 170, 90), (hx + side * 13, hy + 7), 3)

    # --- 圣光环 ---
    if "acc_halo" in accs:
        bob = math.sin(t * 2) * 2
        hr = pygame.Rect(0, 0, 44, 12)
        hr.center = (cx, hy - head_r - 14 + bob)
        pygame.draw.ellipse(cv, (255, 220, 90, 235), hr, 4)

    # --- 巫师帽 ---
    if "acc_hat" in accs:
        top = hy - head_r - 30
        brim = pygame.Rect(0, 0, 60, 12)
        brim.center = (cx, hy - head_r + 2)
        pygame.draw.ellipse(cv, (70, 55, 130, 255), brim)
        tilt = math.sin(t * 1.5) * 3
        pygame.draw.polygon(cv, (85, 70, 150, 255),
                            [(cx - 20, hy - head_r + 4), (cx + 20, hy - head_r + 4), (cx + tilt, top)])
        pygame.draw.circle(cv, (255, 235, 150, 255), (int(cx + tilt * 0.6), int(top + 12)), 3)

    # --- 萤火光环（预览用几个点；游戏中另有粒子） ---
    if "acc_aura" in accs:
        for i in range(4):
            a = t * 2 + i * math.tau / 4
            px = cx + math.cos(a) * 42
            py = cy + math.sin(a * 1.3) * 34
            pygame.draw.circle(cv, (255, 240, 150, 200), (int(px), int(py)), 3)
            pygame.draw.circle(cv, (255, 240, 150, 70), (int(px), int(py)), 6)

    surf.blit(cv, (x - 85 * S, y - 85 * S))


# ----------------------------------------------------------------------------
# 怪物绘制
# ----------------------------------------------------------------------------
def draw_monster(surf, m, t):
    cv = pygame.Surface((m.r * 3, m.r * 3), pygame.SRCALPHA)
    cx, cy = int(m.r * 1.5), int(m.r * 1.5)
    bob = math.sin(m.phase) * (4 if m.kind != "golem" else 2)
    squash = 1 + math.sin(m.phase * 2) * 0.12

    if m.kind == "slime":
        body = pygame.Rect(0, 0, int(m.r * 2), int(m.r * 2 * squash))
        body.center = (cx, cy + bob * 0.5)
        pygame.draw.ellipse(cv, (96, 205, 105, 235), body)
        pygame.draw.ellipse(cv, (150, 240, 155, 235), body, 3)
        for side in (1, -1):
            ex = cx + side * m.r * 0.35
            ey = cy + bob * 0.5 - m.r * 0.15
            pygame.draw.circle(cv, (255, 255, 255, 255), (int(ex), int(ey)), 5)
            pygame.draw.circle(cv, (30, 60, 35, 255), (int(ex), int(ey) + 1), 2)
        mw = pygame.Rect(cx - 8, cy + bob * 0.5 + 4, 16, 7)
        pygame.draw.arc(cv, (30, 60, 35, 255), mw, math.pi, math.tau, 2)

    elif m.kind == "bat":
        f = math.sin(m.phase * 4) * 10
        for side in (1, -1):
            pygame.draw.polygon(cv, (90, 60, 140, 230), [
                (cx + side * 8, cy + bob), (cx + side * (m.r + 14), cy + bob - 10 + f),
                (cx + side * (m.r + 8), cy + bob + 8 + f * 0.5)])
        pygame.draw.circle(cv, (125, 85, 190, 255), (cx, int(cy + bob)), m.r)
        for side in (1, -1):  # 耳朵
            pygame.draw.polygon(cv, (125, 85, 190, 255), [
                (cx + side * 6, cy + bob - m.r + 2), (cx + side * 12, cy + bob - m.r - 9),
                (cx + side * 1, cy + bob - m.r + 4)])
        for side in (1, -1):
            pygame.draw.circle(cv, (255, 90, 90, 255), (int(cx + side * 7), int(cy + bob - 3)), 3)

    else:  # golem 石魔
        body = pygame.Rect(0, 0, m.r * 2, m.r * 2)
        body.center = (cx, cy + bob)
        pygame.draw.ellipse(cv, (118, 112, 100, 255), body)
        pygame.draw.ellipse(cv, (80, 76, 68, 255), body, 4)
        # 裂纹
        pygame.draw.line(cv, (70, 66, 60, 255), (cx - 12, cy + bob - 8), (cx - 4, cy + bob + 6), 2)
        pygame.draw.line(cv, (70, 66, 60, 255), (cx + 14, cy + bob - 4), (cx + 6, cy + bob + 10), 2)
        # 发光橙眼
        for side in (1, -1):
            pygame.draw.circle(cv, (255, 160, 60, 255), (int(cx + side * 9), int(cy + bob - 6)), 3)
            pygame.draw.circle(cv, (255, 200, 100, 90), (int(cx + side * 9), int(cy + bob - 6)), 6)

    # 受击白闪
    if m.flash > 0:
        a = min(200, int(m.flash * 300))
        pygame.draw.ellipse(cv, (255, 255, 255, a), (0, 0, m.r * 3, m.r * 3))

    surf.blit(cv, (m.x - m.r * 1.5, m.y - m.r * 1.5))
    # 血条
    if m.hp < m.max_hp:
        bw = m.r * 2
        bx, by = m.x - m.r, m.y - m.r - 12
        pygame.draw.rect(surf, (60, 20, 20), (bx, by, bw, 5))
        pygame.draw.rect(surf, (90, 220, 90), (bx, by, bw * m.hp / m.max_hp, 5))


def draw_bolt(surf, b):
    # 旋转四芒星 + 光核
    s = pygame.Surface((30, 30), pygame.SRCALPHA)
    cx = 15
    pygame.draw.circle(s, (170, 220, 255, 90), (cx, cx), 13)
    pygame.draw.circle(s, (255, 255, 255, 230), (cx, cx), 5)
    pts = []
    for i in range(8):
        ang = b.spin + i * math.tau / 8
        r = 13 if i % 2 == 0 else 4
        pts.append((cx + math.cos(ang) * r, cx + math.sin(ang) * r))
    pygame.draw.polygon(s, (200, 235, 255, 200), pts)
    surf.blit(s, (b.x - 15, b.y - 15))


def draw_coin(surf, c, t):
    sx = abs(math.sin(c.phase))          # 旋转的宽度变化
    s = pygame.Surface((26, 26), pygame.SRCALPHA)
    w = max(3, int(10 * sx))
    pygame.draw.ellipse(s, (255, 205, 60, 255), (13 - w, 3, w * 2, 20))
    pygame.draw.ellipse(s, (255, 240, 150, 255), (13 - w, 3, w * 2, 20), 2)
    if sx > 0.5:
        pygame.draw.rect(s, (200, 150, 30, 255), (11, 8, 4, 10))
    surf.blit(s, (c.x - 13, c.y - 13))


# ----------------------------------------------------------------------------
# 背景：夜之森
# ----------------------------------------------------------------------------
def make_background():
    stars = [(random.uniform(0, WIDTH), random.uniform(0, HEIGHT * 0.6),
              random.uniform(0, math.tau)) for _ in range(90)]
    flies = [ {"x": random.uniform(0, WIDTH), "y": random.uniform(80, HEIGHT - 60),
               "p": random.uniform(0, math.tau)} for _ in range(18) ]
    fogs = [ {"x": random.uniform(0, WIDTH), "y": random.uniform(HEIGHT * 0.55, HEIGHT - 90),
              "v": random.uniform(0.15, 0.4), "s": pygame.Surface((320, 90), pygame.SRCALPHA)}
             for _ in range(4) ]
    for f in fogs:
        pygame.draw.ellipse(f["s"], (180, 200, 210, 26), (0, 0, 320, 90))
        pygame.draw.ellipse(f["s"], (180, 200, 210, 20), (60, 20, 200, 50))
    return stars, flies, fogs


def draw_background(surf, bg, t):
    top, bot = (24, 34, 74), (8, 14, 34)
    for y in range(0, HEIGHT, 4):
        k = y / HEIGHT
        surf.fill((int(top[0] * (1 - k) + bot[0] * k),
                   int(top[1] * (1 - k) + bot[1] * k),
                   int(top[2] * (1 - k) + bot[2] * k)), (0, y, WIDTH, 4))
    stars, flies, fogs = bg
    # 月亮
    for r, a in [(62, 26), (50, 40)]:
        pygame.draw.circle(surf, (235, 235, 210, a), (WIDTH - 140, 90), r)
    pygame.draw.circle(surf, (240, 240, 215), (WIDTH - 140, 90), 42)
    pygame.draw.circle(surf, (215, 215, 190), (WIDTH - 128, 78), 8)
    pygame.draw.circle(surf, (215, 215, 190), (WIDTH - 155, 100), 5)
    # 星星（闪烁）
    for sx, sy, p in stars:
        a = int(140 + 100 * math.sin(t * 2 + p))
        s = pygame.Surface((4, 4), pygame.SRCALPHA)
        pygame.draw.circle(s, (255, 255, 230, a), (2, 2), 2)
        surf.blit(s, (sx, sy))
    # 远山两层
    pygame.draw.polygon(surf, (16, 30, 44),
                        [(0, HEIGHT), (0, HEIGHT - 90), (180, HEIGHT - 160), (400, HEIGHT - 70),
                         (620, HEIGHT - 150), (840, HEIGHT - 80), (WIDTH, HEIGHT - 120), (WIDTH, HEIGHT)])
    pygame.draw.polygon(surf, (10, 22, 34),
                        [(0, HEIGHT), (120, HEIGHT - 60), (340, HEIGHT - 110), (560, HEIGHT - 50),
                         (780, HEIGHT - 100), (WIDTH, HEIGHT - 60), (WIDTH, HEIGHT)])
    # 漂移雾带
    for f in fogs:
        f["x"] += f["v"]
        if f["x"] > WIDTH + 160:
            f["x"] = -320
        surf.blit(f["s"], (f["x"], f["y"]))
    # 萤火虫
    for fl in flies:
        fl["p"] += 0.03
        fx = fl["x"] + math.sin(fl["p"] * 1.3) * 30
        fy = fl["y"] + math.cos(fl["p"] * 0.9) * 18
        a = int(120 + 90 * math.sin(fl["p"] * 2))
        s = pygame.Surface((8, 8), pygame.SRCALPHA)
        pygame.draw.circle(s, (220, 255, 150, a), (4, 4), 3)
        surf.blit(s, (fx, fy))


# ----------------------------------------------------------------------------
# UI 按钮
# ----------------------------------------------------------------------------
class Button:
    def __init__(self, cx, cy, w, h, text, font, base=(70, 110, 160)):
        self.rect = pygame.Rect(0, 0, w, h)
        self.rect.center = (cx, cy)
        self.text, self.font, self.base = text, font, base

    def draw(self, surf, mouse):
        hover = self.rect.collidepoint(mouse)
        c = tuple(min(255, ch + 50) for ch in self.base) if hover else self.base
        pygame.draw.rect(surf, c, self.rect, border_radius=10)
        pygame.draw.rect(surf, (200, 220, 255), self.rect, 2, border_radius=10)
        label = self.font.render(self.text, True, (245, 250, 255))
        surf.blit(label, label.get_rect(center=self.rect.center))

    def hit(self, pos):
        return self.rect.collidepoint(pos)


# ----------------------------------------------------------------------------
# 商店（含卡片布局与点击处理）
# ----------------------------------------------------------------------------
def shop_layout():
    """返回商店卡片布局 [(rect, item), ...]，绘制与点击共用，保证一致。"""
    cards = []
    for i, it in enumerate(ITEMS):
        col, row = i % 5, i // 5
        card = pygame.Rect(0, 0, 168, 180)
        card.center = (110 + col * 186, 180 + row * 200)
        cards.append((card, it))
    return cards


def draw_shop(surf, save, fonts, t, mouse):
    surf.fill((30, 26, 50))
    # 商店背景装饰：星点
    for i in range(40):
        a = int(90 + 70 * math.sin(t * 2 + i))
        pygame.draw.circle(surf, (200, 210, 255), ((i * 97 + 30) % WIDTH, (i * 61 + 40) % HEIGHT), 2)
    title = fonts["big"].render("换 装 商 店", True, (255, 240, 180))
    surf.blit(title, title.get_rect(center=(WIDTH // 2, 48)))
    coin_txt = fonts["mid"].render(f"金币 {save['coins']}", True, (255, 215, 90))
    surf.blit(coin_txt, (WIDTH - 190, 20))

    for card, it in shop_layout():
        cx, cy = card.center
        owned = it["id"] in save["owned"]
        equipped = (save["skin"] == it["id"] or it["id"] in save["accs"])
        affordable = save["coins"] >= it["price"]
        border = (255, 210, 90) if equipped else ((160, 160, 180) if owned else
                 ((120, 200, 120) if affordable else (90, 80, 90)))
        pygame.draw.rect(surf, (52, 48, 82), card, border_radius=10)
        pygame.draw.rect(surf, border, card, 3, border_radius=10)
        # 预览
        if it["type"] == "skin":
            draw_sprite(surf, cx, cy - 18, it["hue"], t, scale=0.62,
                        accs=set(save["accs"]))
        else:
            icon_c = {"hat": (85, 70, 150), "cape": hsv(80, 0.5, 0.6), "aura": (255, 240, 150),
                      "wings": (180, 230, 255), "halo": (255, 220, 90)}[it["icon"]]
            if it["icon"] == "hat":
                pygame.draw.ellipse(surf, icon_c, (cx - 30, cy - 8, 60, 14))
                pygame.draw.polygon(surf, icon_c, [(cx - 20, cy - 2), (cx + 20, cy - 2), (cx + 3, cy - 52)])
                pygame.draw.circle(surf, (255, 235, 150), (int(cx + 2), int(cy - 40)), 3)
            elif it["icon"] == "cape":
                wave = math.sin(t * 5) * 6
                pygame.draw.polygon(surf, icon_c, [(cx - 20, cy - 34), (cx + 20, cy - 34),
                                                   (cx + 30, cy + 20 + wave), (cx - 30, cy + 20 - wave)])
            elif it["icon"] == "aura":
                for k in range(6):
                    a = t * 2 + k
                    pygame.draw.circle(surf, icon_c, (int(cx + math.cos(a) * 32),
                                                      int(cy - 10 + math.sin(a * 1.2) * 24)), 4)
            elif it["icon"] == "wings":
                f = math.sin(t * 9) * 10
                for side in (1, -1):
                    for dh in (0, 60):
                        col = hsv(dh + t * 30, 0.7, 1.0)
                        pygame.draw.polygon(surf, col, [(cx + side * 8, cy - 12),
                                                        (cx + side * 40, cy - 34 + f + dh * 0.2),
                                                        (cx + side * 30, cy + 4 + f * 0.4)])
            elif it["icon"] == "halo":
                bob = math.sin(t * 2) * 3
                pygame.draw.ellipse(surf, icon_c, (cx - 28, cy - 26 + bob, 56, 16), 4)
        # 名称与状态
        name = fonts["small"].render(it["name"], True, (240, 240, 255))
        surf.blit(name, name.get_rect(center=(cx, cy + 42)))
        if equipped:
            st, sc = "装备中 · 点击卸下", (255, 210, 90)
        elif owned:
            st, sc = "已拥有 · 点击装备", (170, 220, 170)
        elif affordable:
            st, sc = f"购买 {it['price']} 金币", (255, 215, 90)
        else:
            st, sc = f"需要 {it['price']} 金币", (170, 130, 130)
        lab = fonts["small"].render(st, True, sc)
        surf.blit(lab, lab.get_rect(center=(cx, cy + 66)))


def shop_click(it, save, sounds):
    """商店点击逻辑：买 / 装备 / 卸下。返回提示文本。"""
    if it["id"] in save["owned"]:
        if it["type"] == "skin":
            save["skin"] = it["id"]
            sounds.play(sounds.equip)
            write_save(save)
            return f"已换上 {it['name']}"
        else:
            if it["id"] in save["accs"]:
                save["accs"].remove(it["id"])
                sounds.play(sounds.click)
                write_save(save)
                return f"已卸下 {it['name']}"
            save["accs"].append(it["id"])
            sounds.play(sounds.equip)
            write_save(save)
            return f"已装备 {it['name']}"
    if save["coins"] >= it["price"]:
        save["coins"] -= it["price"]
        save["owned"].append(it["id"])
        if it["type"] == "skin":
            save["skin"] = it["id"]
        else:
            save["accs"].append(it["id"])
        sounds.play(sounds.buy)
        write_save(save)
        return f"购买并装备了 {it['name']}！"
    sounds.play(sounds.deny)
    return "金币不足，去打怪赚金币吧！"


# ----------------------------------------------------------------------------
# 主程序
# ----------------------------------------------------------------------------
def new_run(save):
    hue = item_by_id(save["skin"])["hue"]
    return {"player": Player(WIDTH / 2, HEIGHT / 2, hue),
            "monsters": [], "bolts": [], "coins": [], "parts": [], "texts": [],
            "spawn": 0.0, "time": 0.0, "kills": 0, "fire_cd": 0.0}


async def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("精灵大冒险 · Mouse Elf Adventure")
    clock = pygame.time.Clock()
    sounds = Sounds()
    save = load_save()
    bg = make_background()

    fname = "microsoftyahei,msyh,simhei"
    fonts = {
        "big": pygame.font.SysFont(fname, 46, bold=True),
        "mid": pygame.font.SysFont(fname, 26),
        "small": pygame.font.SysFont(fname, 18),
        "tiny": pygame.font.SysFont(fname, 15),
    }

    menu_btns = [
        Button(WIDTH // 2, 340, 260, 58, "开 始 游 戏", fonts["mid"], (60, 140, 90)),
        Button(WIDTH // 2, 420, 260, 58, "换 装 商 店", fonts["mid"], (150, 110, 60)),
        Button(WIDTH // 2, 500, 260, 58, "退 出 游 戏", fonts["mid"], (110, 60, 70)),
    ]
    over_btns = [
        Button(WIDTH // 2 - 150, 470, 240, 56, "再 来 一 局", fonts["mid"], (60, 140, 90)),
        Button(WIDTH // 2 + 150, 470, 240, 56, "返 回 菜 单", fonts["mid"], (110, 70, 60)),
    ]
    shop_back = Button(100, 596, 140, 46, "返 回", fonts["small"], (110, 60, 70))

    state = "menu"
    run = None
    mouse = (WIDTH // 2, HEIGHT // 2)
    tip = ""
    tip_t = 0.0

    running = True
    while running:
        dt = clock.tick(FPS) / (1000.0 / FPS)
        await asyncio.sleep(0)
        t = pygame.time.get_ticks() / 1000.0

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.MOUSEMOTION:
                mouse = ev.pos
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    if state == "playing":
                        write_save(save)
                        state, run = "menu", None
                    elif state in ("shop", "gameover"):
                        state = "menu"
                elif ev.key == pygame.K_m:
                    sounds.toggle_mute()
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                if state == "menu":
                    if menu_btns[0].hit(ev.pos):
                        sounds.play(sounds.click)
                        run, state = new_run(save), "playing"
                    elif menu_btns[1].hit(ev.pos):
                        sounds.play(sounds.click)
                        state = "shop"
                    elif menu_btns[2].hit(ev.pos):
                        sounds.play(sounds.click)
                        running = False
                elif state == "playing":
                    run["fire_cd"] = 0.0          # 点击立即开火
                elif state == "shop":
                    if shop_back.hit(ev.pos):
                        sounds.play(sounds.click)
                        state = "menu"
                    else:
                        for card, it in shop_layout():
                            if card.collidepoint(ev.pos):
                                tip, tip_t = shop_click(it, save, sounds), 1.8
                                break
                elif state == "gameover":
                    if over_btns[0].hit(ev.pos):
                        sounds.play(sounds.click)
                        run, state = new_run(save), "playing"
                    elif over_btns[1].hit(ev.pos):
                        sounds.play(sounds.click)
                        state = "menu"

        # ---------------- 游戏逻辑 ----------------
        if state == "playing" and run:
            p = run["player"]
            run["time"] += dt / FPS
            run["fire_cd"] -= dt / FPS
            p.update(mouse, dt)

            # 按住左键连发（带辅助瞄准：优先射向鼠标附近最近的怪）
            if pygame.mouse.get_pressed()[0] and run["fire_cd"] <= 0:
                ang = math.atan2(mouse[1] - p.y, mouse[0] - p.x)
                best, bd = None, 200
                for m in run["monsters"]:
                    d = math.hypot(m.x - mouse[0], m.y - mouse[1])
                    if d < bd:
                        bd, best = d, m
                if best is not None:
                    ang = math.atan2(best.y - p.y, best.x - p.x)
                run["bolts"].append(Bolt(p.x, p.y, ang))
                run["fire_cd"] = BOLT_CD
                sounds.play(sounds.shoot)

            # 出怪（难度随时间上升）
            run["spawn"] -= dt / FPS
            interval = max(0.75, 2.1 - run["time"] * 0.022)
            if run["spawn"] <= 0 and len(run["monsters"]) < 14:
                run["spawn"] = interval * random.uniform(0.8, 1.2)
                kind = random.choices(["slime", "bat", "golem"], weights=(5, 3, 2))[0]
                side = random.choice(["top", "bottom", "left", "right"])
                if side == "top":
                    pos = (random.uniform(0, WIDTH), -40)
                elif side == "bottom":
                    pos = (random.uniform(0, WIDTH), HEIGHT + 40)
                elif side == "left":
                    pos = (-40, random.uniform(0, HEIGHT))
                else:
                    pos = (WIDTH + 40, random.uniform(0, HEIGHT))
                run["monsters"].append(Monster(kind, *pos))

            # 魔法弹
            for b in run["bolts"][:]:
                if not b.update(dt, run["monsters"]):
                    run["bolts"].remove(b)
                    continue
                for m in run["monsters"]:
                    if math.hypot(b.x - m.x, b.y - m.y) < m.r + 14:
                        m.hp -= 1
                        m.flash = 0.12
                        sounds.play(sounds.hit)
                        for _ in range(5):
                            run["parts"].append(Particle(b.x, b.y, (170, 220, 255)))
                        if b in run["bolts"]:
                            run["bolts"].remove(b)
                        if m.hp <= 0:
                            run["kills"] += 1
                            sounds.play(sounds.coin)
                            cfg = MOB_TYPES[m.kind]
                            for _ in range(cfg["coins"]):
                                run["coins"].append(Coin(m.x, m.y))
                            for _ in range(14):
                                run["parts"].append(Particle(m.x, m.y,
                                        hsv(random.uniform(0, 360), 0.6, 1.0), speed=3.5, life=40))
                            run["texts"].append(FloatText(m.x, m.y - 20, f"+{cfg['coins']}金币"))
                            run["monsters"].remove(m)
                        break

            # 怪物
            for m in run["monsters"][:]:
                m.update(p, dt)
                if math.hypot(m.x - p.x, m.y - p.y) < m.r + PLAYER_R * 0.7:
                    if p.invuln <= 0:
                        p.hp -= m.dmg
                        p.invuln = 0.8
                        sounds.play(sounds.hurt)
                        run["texts"].append(FloatText(p.x, p.y - 34, f"-{m.dmg}", (255, 120, 120)))
                        for _ in range(10):
                            run["parts"].append(Particle(p.x, p.y, (255, 120, 120), speed=3))
                        m.x -= (m.x - p.x) * 0.5   # 击退
                        m.y -= (m.y - p.y) * 0.5
                        if p.hp <= 0:
                            p.hp = 0
                            save["best"] = max(save["best"], run["kills"])
                            write_save(save)
                            state = "gameover"

            # 金币
            for c in run["coins"][:]:
                if c.update(p, dt):
                    run["coins"].remove(c)
                    save["coins"] += 1
                    run["texts"].append(FloatText(c.x, c.y - 16, "+1", (255, 220, 100)))

            # 萤火光环粒子
            if "acc_aura" in save["accs"] and random.random() < 0.35:
                run["parts"].append(Particle(
                    p.x + random.uniform(-38, 38), p.y + random.uniform(-38, 38),
                    (255, 240, 150), speed=0.4, size=3, life=50))

            for pt in run["parts"][:]:
                if not pt.update(dt):
                    run["parts"].remove(pt)
            for ft in run["texts"][:]:
                if not ft.update(dt):
                    run["texts"].remove(ft)

        # ---------------- 绘制 ----------------
        if state == "menu":
            draw_background(screen, bg, t)
            # 标题
            glow = 0.5 + 0.5 * math.sin(t * 2)
            title = fonts["big"].render("精 灵 大 冒 险", True, (255, 250, 220))
            shadow = fonts["big"].render("精 灵 大 冒 险", True, (120, 200, 255))
            screen.blit(shadow, title.get_rect(center=(WIDTH // 2 + 3, 103)))
            screen.blit(title, title.get_rect(center=(WIDTH // 2, 100)))
            sub = fonts["small"].render("鼠标操控精灵 · 按住左键发射追踪魔法弹（自动瞄准） · 击杀怪物赚金币换装",
                                        True, (190, 210, 240))
            screen.blit(sub, sub.get_rect(center=(WIDTH // 2, 145)))
            # 主角展示
            draw_sprite(screen, WIDTH // 2, 235, item_by_id(save["skin"])["hue"], t,
                        accs=set(save["accs"]))
            for b in menu_btns:
                b.draw(screen, mouse)
            info = fonts["small"].render(
                f"金币 {save['coins']}   最高击杀 {save['best']}", True, (255, 225, 130))
            screen.blit(info, (16, 14))
            hint = fonts["tiny"].render("M 静音 · Esc 退出", True, (150, 160, 190))
            screen.blit(hint, (WIDTH - 150, 16))

        elif state == "playing" and run:
            draw_background(screen, bg, t)
            p = run["player"]
            for pt in run["parts"]:
                pt.draw(screen)
            for c in run["coins"]:
                draw_coin(screen, c, t)
            for m in run["monsters"]:
                draw_monster(screen, m, t)
            for b in run["bolts"]:
                draw_bolt(screen, b)
            blink = p.invuln > 0 and (pygame.time.get_ticks() // 70) % 2 == 0
            draw_sprite(screen, p.x, p.y, p.hue, t, facing=p.facing,
                        accs=set(save["accs"]), blink=blink)
            for ft in run["texts"]:
                ft.draw(screen, fonts["small"])
            # HUD
            pygame.draw.rect(screen, (40, 40, 60), (14, 14, 220, 20), border_radius=6)
            pygame.draw.rect(screen, (90, 220, 110), (16, 16, 216 * max(0, p.hp) / PLAYER_HP, 16),
                             border_radius=5)
            hud = fonts["small"].render(
                f"金币 {save['coins']}    击杀 {run['kills']}    存活 {int(run['time'])}s",
                True, (255, 235, 160))
            screen.blit(hud, (WIDTH - 330, 12))
            tip = ""
            if tip_t > 0:
                tip_t -= dt / FPS

        elif state == "shop":
            draw_shop(screen, save, fonts, t, mouse)
            shop_back.draw(screen, mouse)
            if tip_t > 0:
                tip_t -= dt / FPS
                msg = fonts["mid"].render(tip, True, (255, 240, 180))
                s = pygame.Surface((msg.get_width() + 30, 42), pygame.SRCALPHA)
                s.fill((30, 30, 60, 200))
                screen.blit(s, s.get_rect(center=(WIDTH // 2, 90)))
                screen.blit(msg, msg.get_rect(center=(WIDTH // 2, 90)))

        elif state == "gameover" and run:
            draw_background(screen, bg, t)
            for m in run["monsters"]:
                draw_monster(screen, m, t)
            for c in run["coins"]:
                draw_coin(screen, c, t)
            veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            veil.fill((10, 10, 30, 170))
            screen.blit(veil, (0, 0))
            ttl = fonts["big"].render("冒 险 结 束", True, (255, 160, 150))
            screen.blit(ttl, ttl.get_rect(center=(WIDTH // 2, 190)))
            stat = fonts["mid"].render(
                f"本次击杀 {run['kills']}   存活 {int(run['time'])} 秒", True, (240, 240, 255))
            screen.blit(stat, stat.get_rect(center=(WIDTH // 2, 260)))
            best = fonts["small"].render(
                f"最高击杀记录 {save['best']} · 当前金币 {save['coins']}", True, (255, 225, 130))
            screen.blit(best, best.get_rect(center=(WIDTH // 2, 300)))
            for b in over_btns:
                b.draw(screen, mouse)

        pygame.display.flip()

    write_save(save)
    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    asyncio.run(main())
