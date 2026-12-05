"""Small drawing, maths and font helpers used by every scene."""

from __future__ import annotations

import math
import os
import sys
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Sequence

import pygame


# ---------------------------------------------------------------------------
# Maths
# ---------------------------------------------------------------------------

def clamp(value: float, low: float, high: float) -> float:
    return low if value < low else high if value > high else value


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge0 == edge1:
        return 0.0
    t = clamp((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def ease_out_cubic(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return 1.0 - (1.0 - t) ** 3


def ease_out_back(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * (t - 1.0) ** 3 + c1 * (t - 1.0) ** 2


def lerp_color(a: Sequence[int], b: Sequence[int], t: float) -> tuple[int, int, int]:
    t = clamp(t, 0.0, 1.0)
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


def tint(color: Sequence[int], factor: float) -> tuple[int, int, int]:
    return tuple(int(clamp(c * factor, 0, 255)) for c in color[:3])  # type: ignore[return-value]


def rgba(color: Sequence[int], alpha: float | int) -> tuple[int, int, int, int]:
    a = int(clamp(alpha, 0, 255))
    return (int(color[0]), int(color[1]), int(color[2]), a)


def angle_to_vector(angle: float) -> pygame.Vector2:
    return pygame.Vector2(math.cos(angle), math.sin(angle))


def angle_lerp(current: float, target: float, amount: float) -> float:
    """Shortest-path angular interpolation."""
    delta = (target - current + math.pi) % (math.tau) - math.pi
    return current + delta * clamp(amount, 0.0, 1.0)


def rotate_points(points: Iterable[Sequence[float]], angle: float) -> list[tuple[float, float]]:
    c, s = math.cos(angle), math.sin(angle)
    out = []
    for x, y in points:
        out.append((x * c - y * s, x * s + y * c))
    return out


def format_score(score: int) -> str:
    return f"{max(0, int(score)):,}"


def format_time(seconds: float) -> str:
    seconds = max(0, int(math.ceil(seconds)))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


# ---------------------------------------------------------------------------
# Fonts
# ---------------------------------------------------------------------------

def _candidate_font_paths(serif: bool) -> list[Path]:
    if sys.platform.startswith("win"):
        win = Path(os.environ.get("WINDIR", r"C:\Windows"))
        if serif:
            names = ["STZHONGS.TTF", "msyh.ttc", "simsun.ttc"]
        else:
            names = ["msyh.ttc", "msyhbd.ttc", "Deng.ttf", "simhei.ttf", "simsun.ttc"]
        return [win / "Fonts" / n for n in names]

    if sys.platform == "darwin":
        if serif:
            return [
                Path("/System/Library/Fonts/Supplemental/Songti.ttc"),
                Path("/System/Library/Fonts/STHeiti Medium.ttc"),
                Path("/System/Library/Fonts/Hiragino Sans GB.ttc"),
                Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
            ]
        return [
            Path("/System/Library/Fonts/Hiragino Sans GB.ttc"),
            Path("/System/Library/Fonts/STHeiti Medium.ttc"),
            Path("/System/Library/Fonts/PingFang.ttc"),
            Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
        ]

    if serif:
        names = [
            "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        ]
    else:
        names = [
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    return [Path(n) for n in names]


_UI_GLYPH_SAMPLE = "荧渊灯尾回声声呐连光盛放记忆礁盘拾光潮汐灯焰鼠标控制精灵珊瑚倾听者震慑×·"
_TITLE_GLYPH_SAMPLE = "荧渊灯尾"


def _font_supports(path: str, sample: str) -> bool:
    """Check that a font actually has glyphs for the UI's CJK characters.

    This catches the classic Windows/conda case where a Latin-only fallback is
    selected and the title turns into tofu boxes.  It also avoids a TTC face
    whose dividers/arrows have zero advance.
    """
    try:
        font = pygame.font.Font(path, 28)
    except (OSError, pygame.error, ValueError):
        return False
    for ch in sample:
        try:
            metrics = font.metrics(ch)
        except (OSError, pygame.error):
            return False
        if not metrics or metrics[0] is None or metrics[0][1] <= 0:
            return False
    return True


def _find_font_path(serif: bool = False) -> str | None:
    env_name = "LUMEN_TITLE_FONT" if serif else "LUMEN_UI_FONT"
    override = os.environ.get(env_name)
    sample = _TITLE_GLYPH_SAMPLE if serif else _UI_GLYPH_SAMPLE
    fallback: str | None = None
    if override and Path(override).exists():
        if _font_supports(override, sample):
            return override
        fallback = override

    seen: set[str] = set()
    for candidate in _candidate_font_paths(serif):
        key = str(candidate)
        if not candidate.exists() or key in seen:
            continue
        seen.add(key)
        if fallback is None:
            fallback = key
        if _font_supports(key, sample):
            return key

    names = (
        ["songti", "simsun", "stzhongsong", "notoserifcjk", "georgia"]
        if serif
        else ["microsoftyahei", "pingfangsc", "hiraginosansgb", "notosanscjk", "simhei", "arialunicodems", "arial"]
    )
    for name in names:
        matched = pygame.font.match_font(name)
        if matched and Path(matched).exists() and matched not in seen:
            seen.add(matched)
            if fallback is None:
                fallback = matched
            if _font_supports(matched, sample):
                return matched
    return fallback


class FontBook:
    """Loads a CJK-capable sans face plus an optional serif title face.

    Both Windows and macOS ship a usable CJK font.  The lookup intentionally
    does not rely on a particular conda environment.
    """

    def __init__(self) -> None:
        pygame.font.init()
        self._sans_path = _find_font_path(False)
        self._serif_path = _find_font_path(True) or self._sans_path
        self._cache: dict[tuple[str, int, bool], pygame.font.Font] = {}
        if self._sans_path is None or not _font_supports(self._sans_path, _UI_GLYPH_SAMPLE):
            print("[Lumen] No suitable CJK font found; UI may show placeholder glyphs.")

    def get(self, size: int, *, serif: bool = False, bold: bool = False) -> pygame.font.Font:
        size = max(8, int(size))
        kind = "serif" if serif else "sans"
        key = (kind, size, bold)
        if key not in self._cache:
            path = self._serif_path if serif else self._sans_path
            try:
                font = pygame.font.Font(path, size)
            except (OSError, pygame.error, TypeError):
                try:
                    font = pygame.font.SysFont(
                        "microsoftyahei,pingfangsc,hiraginosansgb,notosanscjk,arialunicodems",
                        size,
                        bold=bold,
                    )
                except (OSError, pygame.error):
                    font = pygame.font.Font(None, size)
            font.set_bold(bold)
            self._cache[key] = font
        return self._cache[key]


def opaque_surface(width: int, height: int) -> pygame.Surface:
    """A fast 32-bit XRGB surface with **no alpha mask**.

    ``pygame.Surface(...).convert()`` inherits the display format's alpha mask
    on Cocoa.  That alone is harmless, but an opaque blit of a converted
    background can leave the destination alpha at zero, corrupting every
    subsequent alpha blend on the real macOS window.  An explicit 32-bit
    XRGB target avoids that trap and is substantially faster than a 24-bit
    surface for the dozens of alpha blits the game does per frame.
    """
    return pygame.Surface(
        (width, height),
        0,
        32,
        (0x00FF0000, 0x0000FF00, 0x000000FF, 0),
    )


# ---------------------------------------------------------------------------
# Glow / vignette primitives
# ---------------------------------------------------------------------------

@lru_cache(maxsize=320)
def _glow_surface(radius: int, color: tuple[int, int, int], alpha: int) -> pygame.Surface:
    radius = max(2, int(radius))
    alpha = max(0, min(255, int(alpha)))
    diameter = radius * 2 + 2
    surf = pygame.Surface((diameter, diameter), pygame.SRCALPHA)
    center = diameter // 2
    steps = 13
    for i in range(steps, 0, -1):
        r = max(1, int(radius * i / steps))
        a = int(alpha * (1.0 - i / steps) ** 1.45)
        # pygame's additive blend adds raw colour channels and ignores the
        # alpha channel.  Pre-multiply the colour so a faint halo stays faint
        # instead of becoming a flat, solid disc.
        pre = tuple(int(c * a / 255.0) for c in color)
        pygame.draw.circle(surf, (*pre, a), (center, center), r)
    return surf


def blit_glow(
    target: pygame.Surface,
    center: Sequence[float],
    radius: float,
    color: Sequence[int],
    alpha: float = 255,
    *,
    additive: bool = True,
) -> None:
    alpha_i = int(clamp(alpha, 0, 255))
    if alpha_i <= 0 or radius <= 0:
        return
    surf = _glow_surface(max(2, int(radius)), (int(color[0]), int(color[1]), int(color[2])), alpha_i)
    pos = (int(center[0] - surf.get_width() / 2), int(center[1] - surf.get_height() / 2))
    if additive:
        target.blit(surf, pos, special_flags=pygame.BLEND_RGBA_ADD)
    else:
        target.blit(surf, pos)


@lru_cache(maxsize=180)
def _ring_surface(
    radius: int, color: tuple[int, int, int], thickness: int, alpha: int
) -> pygame.Surface:
    radius = max(4, int(radius))
    pad = thickness * 2 + 3
    size = radius * 2 + pad * 2
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size // 2
    # Outer haze then a crisp centre line.  Drawn from wide to narrow.
    for spread in range(thickness * 2, 0, -1):
        a = int(alpha * (1.0 - spread / (thickness * 2 + 1)) ** 2)
        width = max(1, int(thickness * 0.28))
        pygame.draw.circle(surf, (*color, a), (c, c), radius + spread, width)
    pygame.draw.circle(surf, (*color, alpha), (c, c), radius, max(1, thickness // 2))
    return surf


def blit_ring(
    target: pygame.Surface,
    center: Sequence[float],
    radius: float,
    color: Sequence[int],
    alpha: float = 180,
    thickness: int = 2,
) -> None:
    a = int(clamp(alpha, 0, 255))
    if a <= 0 or radius <= 2:
        return
    surf = _ring_surface(
        int(radius),
        (int(color[0]), int(color[1]), int(color[2])),
        max(1, int(thickness)),
        a,
    )
    target.blit(surf, (int(center[0] - surf.get_width() / 2), int(center[1] - surf.get_height() / 2)))


def build_vignette(
    width: int, height: int, color: tuple[int, int, int] = (0, 2, 7), strength: int = 205
) -> pygame.Surface:
    sw, sh = 72, 40
    small = pygame.Surface((sw, sh), pygame.SRCALPHA)
    for y in range(sh):
        for x in range(sw):
            nx = (x / (sw - 1)) * 2.0 - 1.0
            ny = (y / (sh - 1)) * 2.0 - 1.0
            d = min(1.0, math.sqrt(nx * nx + ny * ny) / 1.22)
            edge = smoothstep(0.34, 1.0, d)
            small.set_at((x, y), (*color, int(strength * edge)))
    return pygame.transform.smoothscale(small, (width, height))


def build_top_shade(width: int, height: int = 150) -> pygame.Surface:
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    for y in range(height):
        a = int(170 * (1.0 - y / height) ** 1.7)
        pygame.draw.line(surf, (1, 7, 13, a), (0, y), (width, y))
    return surf


# ---------------------------------------------------------------------------
# Text
# ---------------------------------------------------------------------------

def draw_text(
    target: pygame.Surface,
    text: object,
    font: pygame.font.Font,
    color: Sequence[int],
    pos: Sequence[float],
    *,
    anchor: str = "topleft",
    alpha: int = 255,
    shadow: bool = True,
    shadow_color: Sequence[int] = (0, 2, 7),
    shadow_offset: tuple[int, int] = (0, 2),
) -> pygame.Rect:
    text_str = str(text)
    alpha_i = int(clamp(alpha, 0, 255))
    if alpha_i <= 0 or text_str == "":
        return pygame.Rect(int(pos[0]), int(pos[1]), 0, 0)
    image = font.render(text_str, True, tuple(color[:3]))
    if alpha_i < 255:
        image = image.copy()
        image.set_alpha(alpha_i)
    rect = image.get_rect()
    setattr(rect, anchor, (int(pos[0]), int(pos[1])))
    if shadow:
        shadow_img = font.render(text_str, True, tuple(shadow_color[:3]))
        shadow_img.set_alpha(int(alpha_i * 0.72))
        target.blit(shadow_img, rect.move(shadow_offset))
    target.blit(image, rect)
    return rect


def draw_spaced_text(
    target: pygame.Surface,
    text: str,
    font: pygame.font.Font,
    color: Sequence[int],
    pos: Sequence[float],
    *,
    spacing: int = 4,
    anchor: str = "midleft",
    alpha: int = 255,
    shadow: bool = True,
) -> pygame.Rect:
    glyphs: list[tuple[pygame.Surface, int]] = []
    total = 0
    for ch in text:
        glyph = font.render(ch, True, tuple(color[:3]))
        if alpha < 255:
            glyph = glyph.copy()
            glyph.set_alpha(int(clamp(alpha, 0, 255)))
        glyphs.append((glyph, total))
        total += glyph.get_width() + spacing
    total = max(0, total - spacing)

    if anchor.endswith("right"):
        x = int(pos[0] - total)
    elif anchor in ("center", "midtop", "midbottom") or anchor.startswith("mid") and anchor != "midleft":
        x = int(pos[0] - total / 2)
    else:
        x = int(pos[0])
    if anchor.startswith("top") or anchor == "topleft":
        y = int(pos[1])
    elif anchor.startswith("bottom"):
        y = int(pos[1] - font.get_height())
    else:
        y = int(pos[1] - font.get_height() / 2)

    for glyph, offset in glyphs:
        if shadow:
            sh = glyph.copy()
            sh.fill((0, 0, 0, 115), special_flags=pygame.BLEND_RGBA_MULT)
            target.blit(sh, (x + offset, y + 2))
        target.blit(glyph, (x + offset, y))
    return pygame.Rect(x, y, total, font.get_height())


def draw_pill(
    target: pygame.Surface,
    rect: pygame.Rect,
    fill: tuple[int, int, int, int],
    border: tuple[int, int, int, int],
    radius: int | None = None,
) -> None:
    radius = rect.height // 2 if radius is None else radius
    layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(layer, fill, layer.get_rect(), border_radius=radius)
    pygame.draw.rect(layer, border, layer.get_rect(), width=1, border_radius=radius)
    target.blit(layer, rect.topleft)


def draw_dashed_line(
    target: pygame.Surface,
    color: Sequence[int],
    start: Sequence[float],
    end: Sequence[float],
    *,
    dash: float = 8.0,
    gap: float = 7.0,
    width: int = 1,
) -> None:
    a = pygame.Vector2(start)
    b = pygame.Vector2(end)
    delta = b - a
    length = delta.length()
    if length < 0.01:
        return
    direction = delta / length
    t = 0.0
    while t < length:
        p1 = a + direction * t
        p2 = a + direction * min(length, t + dash)
        pygame.draw.line(target, color, p1, p2, width)
        t += dash + gap
