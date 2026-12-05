# -*- coding: utf-8 -*-
"""奶蛙素材处理：把 media/ 里的三张渲染图变成游戏里的小精灵。

三张原图的问题是"太大 + 白底"，直接用会糊成一团。这里做四件事：

    1. 白底转透明 —— 按"离白色有多远"算 alpha，再反解掉白边
       （图片在导出时是压在白底上的，边缘像素=本体色和白色的混合，
       不反解的话贴到绿地上会有一圈白毛）
    2. 裁掉四周空白，只留本体
    3. 缩到游戏里的实际大小（66 像素高左右）
    4. 取 alpha 轮廓加一圈墨色描边 —— 和场景里其它角色统一

处理结果缓存在 _cache 里，只在第一次用到时算一次。
"""

import math
import os

import pygame

HERE = os.path.dirname(os.path.abspath(__file__))
ASSET_DIR = os.path.join(HERE, "media")

# 三种姿势 -> (素材文件名, 游戏里显示的高度)
# 攻击姿势是半蹲的，所以目标高度比站立略小一点，切换时才不会"抽一下"
SOURCES = {
    "idle":   ("naiwa-idle.png", 76),
    "attack": ("naiwa-attack.png", 72),
    "laugh":  ("naiwa-laugh.jpg", 76),
}


def _resolve(name):
    """素材都在 media/ 里；找不到就返回 None，由 _fallback 顶上。"""
    path = os.path.join(ASSET_DIR, name)
    return path if os.path.exists(path) else None

# 每张素材"自己"的朝向：-1 朝左 / 1 朝右。
# 站立和大笑是朝左的，攻击那张是朝右的 —— 原图不统一，必须逐个记。
NATIVE_FACING = {"idle": -1, "attack": 1, "laugh": -1}

OUTLINE = (46, 36, 30)      # 描边墨色，和 art.py 里的角色一致
_cache = {}                 # key -> Surface（已含描边）
_flipped = {}               # key -> 镜像版本


# ---------------------------------------------------------------- 图像处理
def _strip_white(surf):
    """白底（以及渲染图自带的灰色投影）转成透明。

    做法是从四条边往里"灌水"：只有能从边界连通的浅色像素才算背景。
    这样灰投影会被一起清掉，而肚皮那种奶油色虽然也浅，却是被身体
    包住的封闭区域，灌不进去 —— 比单纯按亮度抠图稳得多。
    """
    from collections import deque

    w, h = surf.get_size()

    def is_bg(x, y):
        r, g, b, a = surf.get_at((x, y))
        # 纯白、灰投影、淡淡的过渡色都算背景
        return a < 8 or min(r, g, b) >= 165

    bg = bytearray(w * h)
    dq = deque()
    for x in range(w):
        for y in (0, h - 1):
            if not bg[y * w + x] and is_bg(x, y):
                bg[y * w + x] = 1
                dq.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if not bg[y * w + x] and is_bg(x, y):
                bg[y * w + x] = 1
                dq.append((x, y))

    while dq:
        x, y = dq.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h:
                i = ny * w + nx
                if not bg[i] and is_bg(nx, ny):
                    bg[i] = 1
                    dq.append((nx, ny))

    out = pygame.Surface((w, h), pygame.SRCALPHA)
    for y in range(h):
        row = y * w
        for x in range(w):
            if bg[row + x]:
                continue
            r, g, b, a = surf.get_at((x, y))
            # 紧贴背景的一圈像素是"本体色和白的混合"，按亮度补一点 alpha，
            # 缩小时就有了自然的抗锯齿边缘，不会出现硬啃的锯齿
            edge = (x > 0 and bg[row + x - 1]) or (x < w - 1 and bg[row + x + 1]) \
                   or (y > 0 and bg[row - w + x]) or (y < h - 1 and bg[row + w + x])
            if edge:
                alpha = int(max(60, min(255, (200 - min(r, g, b)) * 3.2)))
            else:
                alpha = a
            out.set_at((x, y), (r, g, b, alpha))
    return out


def _has_alpha(surf):
    """素材本身已经抠好图（有透明区域）就不用再算一遍白底。"""
    w, h = surf.get_size()
    for x, y in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 2)):
        if surf.get_at((x, y))[3] < 40:
            return True
    return False


def _crop(surf):
    rect = surf.get_bounding_rect(min_alpha=24)
    if rect.w < 2 or rect.h < 2:
        return surf
    return surf.subsurface(rect).copy()


def _outline(img, color=OUTLINE, w=1):
    """按 alpha 轮廓描一圈边：先在四周画剪影，再把本体盖上去。"""
    size = (img.get_width() + w * 2, img.get_height() + w * 2)
    canvas = pygame.Surface(size, pygame.SRCALPHA)
    mask = pygame.mask.from_surface(img, 60)
    sil = mask.to_surface(setcolor=(*color, 255), unsetcolor=(0, 0, 0, 0))
    for dx, dy in ((-w, 0), (w, 0), (0, -w), (0, w),
                   (-w, -w), (w, -w), (-w, w), (w, w)):
        canvas.blit(sil, (w + dx, w + dy))
    canvas.blit(img, (w, w))
    return canvas


def _fallback(target_h):
    """素材缺失时的兜底：一个程序化画的黄色小蛙，保证游戏还能跑。"""
    w, h = 56, target_h
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    body = pygame.Rect(6, 12, w - 12, h - 16)
    pygame.draw.ellipse(s, (246, 200, 74), body)
    pygame.draw.ellipse(s, (250, 232, 196), (14, 32, w - 28, h - 42))
    for ex in (w // 2 - 9, w // 2 + 9):
        pygame.draw.circle(s, (250, 250, 240), (ex, 18), 7)
        pygame.draw.circle(s, (36, 40, 34), (ex + 1, 19), 4)
    return _outline(s)


def build():
    """预处理三种姿势（幂等，重复调用只是命中缓存）。"""
    if _cache:
        return
    for key, (name, target_h) in SOURCES.items():
        path = _resolve(name)
        img = None
        if path is not None:
            try:
                raw = pygame.image.load(path)
                raw = raw.convert_alpha()
                if not _has_alpha(raw):
                    # 先缩到 2 倍目标高再算 alpha：1320x1864 逐像素处理太慢，
                    # 缩一次只要几十毫秒，边缘也更干净
                    k = (target_h * 2) / raw.get_height()
                    small = pygame.transform.smoothscale(
                        raw, (max(2, int(raw.get_width() * k)), target_h * 2))
                    small = _strip_white(small)
                    img = small
                else:
                    img = _crop(raw)
            except Exception:
                img = None
        if img is None:
            _cache[key] = _fallback(target_h)
            continue

        img = _crop(img)
        if img.get_height() != target_h:
            k = target_h / img.get_height()
            img = pygame.transform.smoothscale(
                img, (max(2, int(img.get_width() * k)), target_h))
        _cache[key] = _outline(_crop(img))


def get(key, facing=1):
    """取某种姿势的精灵。facing：1 = 朝右，-1 = 朝左。

    ★ 三张素材的原图朝向并不统一（真的踩过这个坑）：
        站立 / 大笑 是朝**左**站的，
        攻击那张是朝**右**的（伸手的方向在右边）。
    所以不能"一刀切"地翻或不翻，得按 NATIVE 里记录的基准方向来换算：
        目标方向 == 原图方向 -> 直接用原图
        目标方向 != 原图方向 -> 用镜像

    一开始只按站立图判断，结果站立修好了、一开火攻击姿势又反了 ——
    原因就是这两张图的基准方向本来就相反。
    """
    build()
    if key not in _cache:
        key = "idle"
    surf = _cache[key]
    if facing == NATIVE_FACING.get(key, -1):
        return surf
    flip = _flipped.get(key)
    if flip is None:
        flip = pygame.transform.flip(surf, True, False)
        _flipped[key] = flip
    return flip
