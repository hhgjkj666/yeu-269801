# -*- coding: utf-8 -*-
"""界面绘制：字体、文字、进度条、HUD、升级三选一、结算。

刻意做得朴素：全部微软雅黑，没有圆角卡片、没有图标绘制、没有描边装饰。
界面只干一件事 —— 把血条、波次、三个选项说清楚。

main.py 只调用这里的 draw_hud / draw_levelup / draw_gameover / draw_crosshair。
"""

import pygame

import settings as S

_FONT_CACHE = {}
FONT_NAME = "microsoftyahei"

# 面板底色（半透黑，压在任何背景上都看得清）
BOX_COLOR = (0, 0, 0, 120)
TEXT_WHITE = (245, 245, 245)
TEXT_GRAY = (190, 190, 190)


def get_font(size, bold=False):
    key = (size, bold)
    font = _FONT_CACHE.get(key)
    if font is None:
        font = pygame.font.SysFont(FONT_NAME, size, bold=bold)
        _FONT_CACHE[key] = font
    return font


def text(surf, s, size, color, center=None, topleft=None, bold=False, alpha=255):
    """画一行字。center / topleft 二选一。"""
    img = get_font(size, bold).render(s, True, color)
    if alpha < 255:
        img.set_alpha(alpha)
    rect = img.get_rect()
    if center:
        rect.center = (int(center[0]), int(center[1]))
    if topleft:
        rect.topleft = (int(topleft[0]), int(topleft[1]))
    surf.blit(img, rect)
    return rect


def wrap(s, size, max_w, bold=False):
    """按像素宽度折行（卡片描述用）。"""
    font = get_font(size, bold)
    lines, cur = [], ""
    for ch in s:
        if font.size(cur + ch)[0] > max_w and cur:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def box(surf, rect, color=BOX_COLOR):
    """一块半透明底色，给文字做衬底。"""
    s = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
    s.fill(color)
    surf.blit(s, (rect.x, rect.y))


def bar(surf, rect, ratio, color, back=(40, 40, 40)):
    """一条实心进度条：没有圆角、没有高光。"""
    ratio = max(0.0, min(1.0, ratio))
    pygame.draw.rect(surf, back, rect)
    if ratio > 0:
        fill = pygame.Rect(rect.x, rect.y, max(1, int(rect.w * ratio)), rect.h)
        pygame.draw.rect(surf, color, fill)


def dim(surf, alpha):
    """把整个画面压暗一层。"""
    veil = pygame.Surface((S.WIDTH, S.HEIGHT), pygame.SRCALPHA)
    veil.fill((0, 0, 0, alpha))
    surf.blit(veil, (0, 0))


# ---------------------------------------------------------------- HUD
def draw_hud(surf, game):
    p = game.player
    w = S.WIDTH

    # 顶部经验条
    pygame.draw.rect(surf, (35, 35, 35), (0, 0, w, 6))
    bar(surf, pygame.Rect(0, 0, w, 6), game.xp / game.xp_need, S.BUTTER,
        back=(35, 35, 35))

    # 左上：生命 + 等级
    box(surf, pygame.Rect(14, 12, 300, 54))
    ratio = p.hp / p.stats["max_hp"]
    text(surf, f"HP  {int(max(0, p.hp))} / {int(p.stats['max_hp'])}", 16,
         TEXT_WHITE, topleft=(26, 18))
    bar(surf, pygame.Rect(26, 42, 216, 12), ratio,
        (226, 96, 80) if ratio < 0.3 else (120, 200, 120))
    text(surf, f"Lv.{game.level}", 18, S.BUTTER, topleft=(254, 18), bold=True)

    # 右上：波次 / 击杀 / 存活时间
    box(surf, pygame.Rect(w - 224, 12, 210, 54))
    text(surf, f"第 {game.wave} 波    击杀 {game.kills}", 16,
         TEXT_WHITE, topleft=(w - 212, 18))
    text(surf, f"存活 {game.time_text()}", 15, TEXT_GRAY, topleft=(w - 212, 42))


# ---------------------------------------------------------------- 准星
def draw_crosshair(surf, pos):
    """自绘准星（系统光标已被 set_visible(False) 隐藏）。"""
    x, y = int(pos[0]), int(pos[1])
    pygame.draw.circle(surf, (20, 20, 20), (x, y), 9, 3)
    pygame.draw.circle(surf, S.BUTTER, (x, y), 9, 1)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        pygame.draw.line(surf, (20, 20, 20), (x + dx * 12, y + dy * 12),
                         (x + dx * 18, y + dy * 18), 3)
        pygame.draw.line(surf, S.BUTTER, (x + dx * 12, y + dy * 12),
                         (x + dx * 18, y + dy * 18), 1)


# ---------------------------------------------------------------- 升级三选一
CARD_W, CARD_H, CARD_GAP = 250, 162, 30


def card_rects():
    total = CARD_W * 3 + CARD_GAP * 2
    x0 = (S.WIDTH - total) // 2
    y0 = (S.HEIGHT - CARD_H) // 2 + 20
    return [pygame.Rect(x0 + i * (CARD_W + CARD_GAP), y0, CARD_W, CARD_H)
            for i in range(3)]


def draw_levelup(surf, game):
    dim(surf, 170)
    cx = S.WIDTH // 2
    text(surf, "升 级", 42, S.BUTTER, center=(cx, 128), bold=True)
    text(surf, "点击一张卡片", 16, TEXT_GRAY, center=(cx, 170))

    for rect, up in zip(card_rects(), game.choices):
        hover = rect.collidepoint(game.mouse_pos)
        # 白底卡片 + 一条彩色顶边，鼠标移到哪张哪张亮一点
        box(surf, rect, (250, 250, 250, 255) if hover else (238, 238, 238, 235))
        pygame.draw.rect(surf, up.color, (rect.x, rect.y, rect.w, 6))
        pygame.draw.rect(surf, (60, 60, 60), rect, 2)

        text(surf, up.name, 26, (25, 25, 25), center=(rect.centerx, rect.y + 52),
             bold=True)
        for j, line in enumerate(wrap(up.desc, 15, rect.w - 40)):
            text(surf, line, 15, (80, 80, 80),
                 center=(rect.centerx, rect.y + 96 + j * 24))


# ---------------------------------------------------------------- 结算
def draw_gameover(surf, game):
    dim(surf, 190)
    cx = S.WIDTH // 2

    text(surf, "游 戏 结 束", 46, (255, 210, 160), center=(cx, 200), bold=True)

    rows = [
        ("存活时间", game.time_text()),
        ("坚持波次", f"第 {game.wave} 波"),
        ("击杀数量", str(game.kills)),
        ("最终等级", f"Lv.{game.level}"),
    ]
    y = 268
    for name, value in rows:
        text(surf, name, 18, TEXT_GRAY, topleft=(cx - 130, y + 4))
        text(surf, value, 24, TEXT_WHITE, topleft=(cx + 20, y), bold=True)
        y += 46

    remain = max(0, int(-(-(game.restart_delay - game.restart_timer) // 1)))
    text(surf, f"{remain} 秒后自动开始下一局", 22, S.BUTTER, center=(cx, 500))
