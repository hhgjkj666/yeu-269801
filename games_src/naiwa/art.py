# -*- coding: utf-8 -*-
"""全部绘制逻辑：草地背景、三种敌人、奶球、泡泡弹、奶星。

这个模块只负责"画"，不碰任何游戏状态 —— 所以整个世界从"暮色林地"换成
"奶白色草地"，只改这一个文件（主角换成了 naiwa.py 里的真实图片）。

2.5D 的三条做法（答辩要讲的就是这些）：
    1. 所有角色的 pos 是"脚踩在地上的点"，精灵按 midbottom 对齐上去，身体朝上长；
    2. 脚下投影画在单独一层（见 main.Game.slayer），影子永远不会盖住别人的脚；
    3. 每帧按 pos.y 排序绘制（画家算法），站得靠下的后画，自然挡住上面的。

另外所有角色都描了一圈 1px 墨线 —— 奶白色的场景里不描边，一堆浅色形状会糊掉。
"""

import math
import random

import pygame

import settings as S

_cache = {}          # 预渲染的精灵缓存，避免每帧重画几十个多边形
_flash = {}          # 受击发白的版本
_tops = {}           # 每种精灵"真正的内容顶部"，血条要放这儿上面


# ============================================================================
# 基础笔刷
# ============================================================================
def _surf(w, h):
    return pygame.Surface((int(w), int(h)), pygame.SRCALPHA)


def _circ(surf, color, c, r, width=0):
    pygame.draw.circle(surf, color, (int(c[0]), int(c[1])), max(1, int(r)), width)


def _ell(surf, color, c, rx, ry=None, width=0):
    ry = rx if ry is None else ry
    rect = pygame.Rect(int(c[0] - rx), int(c[1] - ry), max(1, int(rx * 2)), max(1, int(ry * 2)))
    pygame.draw.ellipse(surf, color, rect, width)


def _poly(surf, color, pts, width=0):
    pygame.draw.polygon(surf, color, [(int(x), int(y)) for x, y in pts], width)


def _line(surf, color, a, b, w=1):
    pygame.draw.line(surf, color, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), w)


def _arc(surf, color, c, rx, ry, a0, a1, width=2, steps=16):
    pts = []
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((c[0] + math.cos(a) * rx, c[1] + math.sin(a) * ry))
    if len(pts) > 1:
        pygame.draw.lines(surf, color, False, [(int(x), int(y)) for x, y in pts], width)


def _outlined(img, color=(46, 38, 32, 255), w=1):
    """按 alpha 轮廓描一圈墨色边 —— 没有描边，一堆浅色形状会糊成一团。"""
    size = (img.get_width() + w * 2, img.get_height() + w * 2)
    canvas = pygame.Surface(size, pygame.SRCALPHA)
    mask = pygame.mask.from_surface(img, 60)
    sil = mask.to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0))
    for dx, dy in ((-w, 0), (w, 0), (0, -w), (0, w),
                   (-w, -w), (w, -w), (-w, w), (w, w)):
        canvas.blit(sil, (w + dx, w + dy))
    canvas.blit(img, (w, w))
    return canvas


def shadow(surf, x, y, rx, ry=None, alpha=30):
    """脚下一块软投影：两层椭圆叠起来，边缘看起来是虚的。

    颜色用的是偏青的深绿而不是黑 —— 亮草地上压一块黑会像个洞。
    """
    ry = rx * 0.34 if ry is None else ry
    _ell(surf, (52, 88, 60, max(4, int(alpha * 0.5))), (x, y), rx * 1.06, ry * 1.14)
    _ell(surf, (52, 88, 60, max(6, int(alpha * 0.78))), (x, y), rx, ry)


# ============================================================================
# 三种敌人
# ============================================================================
ENEMY_FRAMES = 4


def _curd(i):
    """酸酪球：一坨淡紫色、酸掉的小奶块，蹲着弹跳着往前扑。

    i 是动画帧（0~3），用它做"压扁 / 拉长"的呼吸感 —— 四帧循环起来就是弹跳。
    """
    W, H = 58, 54
    img = _surf(W, H)
    cx = W / 2
    feet = H - 3
    ph = math.sin(i / ENEMY_FRAMES * math.tau)
    squash = ph * 2.2
    rx, ry = 19.0 + squash, 17.0 - squash * 0.8
    cy = feet - ry

    # 两只小脚
    for dx in (-9, 9):
        _ell(img, S.CURD_LO, (cx + dx, feet - 1), 6.0 + squash * 0.2, 3.4)
        _ell(img, (96, 74, 118), (cx + dx, feet - 1), 6.0 + squash * 0.2, 3.4, 1)

    # 身体：先深后浅，底部再压一层暗色，体积就出来了
    _ell(img, S.CURD_LO, (cx, cy + 1), rx, ry)
    _ell(img, S.CURD_C, (cx, cy - 1.5), rx, ry - 1.5)
    _ell(img, S.CURD_HI, (cx - rx * 0.36, cy - ry * 0.55), rx * 0.46, ry * 0.34)
    _ell(img, (138, 112, 172), (cx, cy + ry * 0.62), rx * 0.86, ry * 0.3)

    # 酸败斑点：几颗浅绿霉点
    for k in range(4):
        a = -2.5 + k * 0.9
        px = cx + math.cos(a) * rx * 0.62
        py = cy + math.sin(a) * ry * 0.5
        _circ(img, (172, 200, 150), (px, py), 1.8 + (k % 2) * 0.6)

    # 眼睛 + 生气的眉毛 + 撇嘴（五官要够大，缩到 46px 高还剩得下）
    for dx in (-7.4, 7.4):
        _ell(img, (252, 250, 240), (cx + dx, cy - 2), 4.8, 5.2)
        _circ(img, (42, 36, 36), (cx + dx + 0.7, cy - 1.6), 2.5)
        _circ(img, (255, 255, 255), (cx + dx - 0.4, cy - 3.6), 1.0)
    _line(img, (62, 46, 62), (cx - 11.4, cy - 8.4), (cx - 3.4, cy - 6.2), 2)
    _line(img, (62, 46, 62), (cx + 11.4, cy - 8.4), (cx + 3.4, cy - 6.2), 2)
    _arc(img, (76, 56, 76), (cx, cy + 7.0), 5.4, 3.6, 200, 340, 2)
    for dx in (-12.0, 12.0):                      # 腮红
        _ell(img, (238, 168, 190, 150), (cx + dx, cy + 2.5), 3.2, 2.2)
    return _outlined(img)


def _bubble(i):
    """泡泡仔：半透明的奶泡，飘着走，远远地吐泡泡弹。"""
    W, H = 58, 64
    img = _surf(W, H)
    cx = W / 2
    bob = math.sin(i / ENEMY_FRAMES * math.tau) * 2.0
    cy = H - 26 + bob
    r = 16.0

    body = _surf(W, H)
    _circ(body, (150, 234, 238, 150), (cx, cy), r)
    _circ(body, (216, 250, 252, 175), (cx, cy), r * 0.76)
    _circ(body, (46, 130, 148, 230), (cx, cy), r, 2)
    # 左上高光：一个亮点 + 一段弧，泡泡的质感全靠这个
    _circ(body, (255, 255, 255, 235), (cx - r * 0.4, cy - r * 0.42), 3.0)
    _arc(body, (255, 255, 255, 190), (cx, cy), r - 3.5, r - 3.5, 140, 235, 3)
    img.blit(body, (0, 0))

    # 里面漂着的小奶点
    _circ(img, (238, 252, 250, 170), (cx + 5, cy + 6), 3.2)

    # 表情：两只小眼睛 + 一个"o"嘴
    for dx in (-5.0, 5.0):
        _circ(img, (250, 252, 246), (cx + dx, cy - 2), 3.0)
        _circ(img, (44, 52, 52), (cx + dx + 0.4, cy - 2), 1.6)
    _circ(img, (56, 70, 70), (cx, cy + 4.5), 1.9, 1)

    # 头顶两小片"泡沫"
    for dx, dy, rr in ((-8, -r - 3, 2.6), (5, -r - 5, 3.4), (11, -r + 1, 2.0)):
        _circ(img, (240, 252, 248, 210), (cx + dx, cy + dy), rr)
    return _outlined(img)


def _mold(i):
    """霉斑大块：一块长了毛的旧奶酪，走得慢，但很抗揍。"""
    W, H = 84, 78
    img = _surf(W, H)
    cx = W / 2
    feet = H - 3
    ph = math.sin(i / ENEMY_FRAMES * math.tau)
    lift = ph * 1.4

    # 两条粗腿：要先画，露在身体下面，它才"站着"而不是"立着"
    for dx in (-15, 15):
        _poly(img, (138, 118, 74), [(cx + dx - 9, feet - 26), (cx + dx + 9, feet - 26),
                                    (cx + dx + 10, feet - 2), (cx + dx + 6, feet + 1),
                                    (cx + dx - 7, feet + 1), (cx + dx - 10, feet - 3)])
        _poly(img, (168, 146, 96), [(cx + dx - 9, feet - 26), (cx + dx + 1, feet - 26),
                                    (cx + dx + 2, feet - 3), (cx + dx - 10, feet - 3)])

    top = feet - 56 + lift
    bot = feet - 19 + lift
    # 身体：上窄下宽的圆角块
    body = [(cx - 23, bot), (cx - 26, bot - 12), (cx - 27, top + 14), (cx - 23, top + 5),
            (cx - 13, top + 1), (cx + 1, top), (cx + 14, top + 2), (cx + 24, top + 8),
            (cx + 27, top + 20), (cx + 26, bot - 10), (cx + 23, bot)]
    _poly(img, S.MOLD_C, body)
    _poly(img, S.MOLD_HI, [(cx - 22, top + 4), (cx - 2, top + 1),
                           (cx + 14, top + 4), (cx + 6, top + 20), (cx - 14, top + 20)])
    # 底部的暗面
    _poly(img, (138, 118, 76), [(cx - 24, bot - 10), (cx + 25, bot - 10),
                                (cx + 25, bot), (cx - 24, bot)])

    # 洞
    for hx, hy, hr in ((-14, top + 20, 3.4), (7, top + 30, 2.6), (17, top + 15, 2.2)):
        _ell(img, (118, 100, 62), (cx + hx, hy), hr * 1.3, hr)

    # 头顶的霉菌：一团团带小点点的毛
    rnd = random.Random(3)
    for k in range(8):
        px = cx - 23 + k * 6.4 + rnd.uniform(-1.4, 1.4)
        py = top + 1 + rnd.uniform(-1.6, 3.0)
        rr = rnd.uniform(4.0, 6.4)
        _circ(img, S.MOLD_FUZZ, (px, py), rr)
        _circ(img, (176, 204, 138), (px - rr * 0.3, py - rr * 0.3), rr * 0.55)
        for _ in range(2):
            _circ(img, (124, 154, 96),
                  (px + rnd.uniform(-rr, rr), py + rnd.uniform(-rr, rr)), 0.9)

    # 表情：一双压着火气的眼睛
    for dx in (-9, 9):
        _ell(img, (250, 246, 226), (cx + dx, top + 28), 4.8, 4.2)
        _circ(img, (44, 36, 30), (cx + dx + 0.6, top + 28), 2.4)
        _circ(img, (255, 255, 255), (cx + dx - 0.8, top + 26), 0.9)
    _line(img, (62, 48, 36), (cx - 15, top + 19), (cx - 4, top + 23), 3)
    _line(img, (62, 48, 36), (cx + 15, top + 19), (cx + 4, top + 23), 3)
    _arc(img, (72, 56, 42), (cx, top + 38), 7.0, 4.0, 200, 340, 2)
    return _outlined(img)


_ENEMY_PAINTERS = {"curd": _curd, "bubble": _bubble, "mold": _mold}


def enemy_frame(art_key, i):
    key = (art_key, i % ENEMY_FRAMES)
    surf = _cache.get(key)
    if surf is None:
        surf = _ENEMY_PAINTERS[art_key](key[1])
        _cache[key] = surf
    return surf


def sprite_top(art_key, frame):
    """精灵里第一条不透明像素的 y：血条要放在"头顶之上"，不是画布之上。"""
    key = (art_key, frame % ENEMY_FRAMES)
    v = _tops.get(key)
    if v is None:
        v = enemy_frame(art_key, key[1]).get_bounding_rect().top
        _tops[key] = v
    return v


def flash_copy(surf):
    """受击时整体提亮一下的版本（缓存起来，别每帧新建）。"""
    key = id(surf)
    c = _flash.get(key)
    if c is None:
        c = surf.copy()
        c.fill((96, 76, 62), special_flags=pygame.BLEND_RGB_ADD)
        _flash[key] = c
    return c


# ============================================================================
# 投射物
# ============================================================================
def draw_milk_ball(surf, pos):
    """主角射出的奶球：一个带高光的黄色圆球，没有拖尾。"""
    x, y = float(pos[0]), float(pos[1])
    _circ(surf, (196, 126, 28), (x, y), 8.0)                 # 深色描边
    _circ(surf, S.BUTTER, (x, y), 6.6)                       # 球体
    _circ(surf, (255, 252, 226), (x - 1.8, y - 2.0), 2.8)    # 高光
    _circ(surf, (255, 255, 252), (x - 2.6, y - 2.8), 1.3)


def draw_bubble_shot(surf, pos):
    """敌人吐出的酸泡弹。

    原来是半透明的淡青色 —— 在这片浅绿草地上基本看不见，等看清已经贴脸了。
    现在改成"深红描边 + 亮红实心 + 白高光"：不透明的小球在绿底上对比最强，
    远远就能看出"有东西朝我飞过来"，这是可玩性问题，不只是好看问题。
    """
    x, y = float(pos[0]), float(pos[1])
    # 只有三层：深红描边把轮廓"钉"在草地上，红球本身够亮，再加一个高光。
    # 试过加外发光，结果最外圈又是一层亮红，三层套在一起像个靶心 —— 去掉反而更像弹丸。
    _circ(surf, (104, 22, 20), (x, y), 6.8)                  # 深红描边
    _circ(surf, S.BULLET_BAD, (x, y), 5.9)                   # 球体
    _circ(surf, (255, 248, 240), (x - 2.1, y - 2.3), 1.4)    # 高光


def draw_milk_star(surf, pos, t):
    """掉落的奶星（经验值）：一颗会呼吸的奶白色小星点。

    画法是三个越来越小的圆叠成一颗带尖的小星点 —— 比"圆 + 三角"圆润得多，
    三角尖在缩到 6px 时会变成一根白刺，看着像图钉。
    """
    x, y = float(pos[0]), float(pos[1])
    pulse = 0.5 + 0.5 * math.sin(t * 5 + x * 0.05)

    glow = _surf(24, 24)
    _circ(glow, (255, 246, 206, int(30 + 24 * pulse)), (12, 12), 10)
    surf.blit(glow, (x - 12, y - 12))

    r = 3.6 + pulse * 0.5
    body = (255, 250, 226)                                        # 偏暖的奶白
    _circ(surf, body, (x, y + 0.8), r + 0.8)                      # 身体
    _circ(surf, body, (x, y - 1.6), r * 0.72)                     # 往上收
    _circ(surf, body, (x, y - 3.6), r * 0.44)                     # 尖
    _circ(surf, (255, 255, 255), (x - r * 0.32, y - 0.4), r * 0.34)
    _circ(surf, (216, 178, 112), (x, y + 0.9), r + 1.4, 1)        # 琥珀色描边，一眼区分白花


# ============================================================================
# 背景
# ============================================================================
def _blob(surf, color, c, rx, ry, rnd, wob=0.16, n=22):
    """一圈半径带点随机的多边形：画奶洼、石头这类"不规则的圆"很好用。"""
    pts = []
    for k in range(n):
        a = math.tau * k / n
        r = 1.0 + rnd.uniform(-wob, wob)
        pts.append((c[0] + math.cos(a) * rx * r, c[1] + math.sin(a) * ry * r))
    pygame.draw.polygon(surf, color, [(int(x), int(y)) for x, y in pts])


def build_background():
    """草地背景：竖向渐变 + 稀疏草簇 + 几块奶白水洼。

    只在启动时画一次，之后每帧直接 blit（见 main.Game.__init__）。
    """
    W, H = S.WIDTH, S.HEIGHT
    bg = pygame.Surface((W, H)).convert()
    rnd = random.Random(20261112)

    # ---- 1. 竖向渐变：上面亮、下面暗，画面有点纵深 ----
    for y in range(H):
        k = y / H
        if k < 0.5:
            kk = k / 0.5
            c = tuple(int(S.GRASS_TOP[i] + (S.GRASS_MID[i] - S.GRASS_TOP[i]) * kk)
                      for i in range(3))
        else:
            kk = (k - 0.5) / 0.5
            c = tuple(int(S.GRASS_MID[i] + (S.GRASS_BOT[i] - S.GRASS_MID[i]) * kk)
                      for i in range(3))
        pygame.draw.line(bg, c, (0, y), (W, y))

    # ---- 2. 草皮的深浅块：让地面不至于是一整片纯色 ----
    tex = _surf(W, H)
    for _ in range(90):
        x = rnd.uniform(-20, W + 20)
        y = rnd.uniform(-20, H + 20)
        r = rnd.uniform(14, 40)
        col = rnd.choice([(148, 188, 130), (100, 142, 98), (120, 162, 110)])
        _ell(tex, (col[0], col[1], col[2], rnd.randint(10, 18)), (x, y), r, r * 0.62)
    bg.blit(tex, (0, 0))

    # ---- 3. 奶白水洼 ----
    for px, py, prx, pry in [(152, 118, 62, 26), (742, 88, 52, 22), (396, 512, 74, 30),
                             (872, 496, 58, 24), (262, 404, 40, 17), (604, 224, 44, 18)]:
        _blob(bg, S.PUDDLE, (px, py), prx, pry, rnd, 0.1)

    # ---- 4. 草丛：越靠下越大，制造透视 ----
    for _ in range(220):
        x = rnd.uniform(-10, W + 10)
        y = rnd.uniform(60, H + 10)
        depth = (y - 50) / (H - 50)
        s_ = 3.2 + depth * 5.4
        col = rnd.choice([(84, 122, 84), (70, 106, 74), (104, 146, 96)])
        n = rnd.randint(2, 4)
        for k in range(n):
            bx = x + (k - n / 2) * s_ * 0.6
            lean = rnd.uniform(-0.55, 0.55) * s_
            _line(bg, col, (bx, y), (bx + lean, y - s_ * rnd.uniform(0.9, 1.6)),
                  max(1, int(s_ * 0.2)))

    # ---- 5. 暗角：四边压一圈，视线收在中间 ----
    # 注意要画在 SRCALPHA 的图层上：直接画到 bg 上，颜色的 alpha 会被忽略，
    # 结果就是一圈实心深色边框（一开始就是这么错的）。
    vig = _surf(W, H)
    for i in range(12):
        a = int(38 * (1 - i / 11) ** 1.6)
        if a <= 0:
            continue
        pygame.draw.rect(vig, (28, 56, 40, a),
                         (i * 6, i * 4, W - i * 12, H - i * 8), 4)
    bg.blit(vig, (0, 0))
    return bg
