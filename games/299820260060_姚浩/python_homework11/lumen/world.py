"""Procedural abyss backdrop and the player's persistent coral garden."""

from __future__ import annotations

import math
import random

import pygame

from .config import CORAL_COLORS, GAME_H, GAME_W
from .utils import (
    blit_glow,
    build_vignette,
    clamp,
    lerp_color,
    opaque_surface,
    smoothstep,
    tint,
)


class _Snow:
    __slots__ = ("x", "y", "z", "speed", "phase", "size")

    def __init__(self, rng: random.Random, foreground: bool) -> None:
        self.z = rng.uniform(0.35, 0.75) if not foreground else rng.uniform(0.75, 1.0)
        self.x = rng.uniform(0, GAME_W)
        self.y = rng.uniform(0, GAME_H)
        self.speed = rng.uniform(3.0, 12.0) * self.z
        self.phase = rng.uniform(0, math.tau)
        self.size = 0.7 + self.z * 1.7

    def update(self, dt: float, t: float) -> None:
        self.y -= self.speed * dt
        self.x += math.sin(t * 0.5 + self.phase) * self.z * 5 * dt
        if self.y < -8:
            self.y = GAME_H + 8
            self.x = (self.x + 173) % GAME_W
        if self.x < -5:
            self.x = GAME_W + 5
        elif self.x > GAME_W + 5:
            self.x = -5


class _Jelly:
    __slots__ = ("x", "y", "scale", "phase", "mood")

    def __init__(self, x: float, y: float, scale: float, phase: float, mood: tuple[int, int, int]) -> None:
        self.x = x
        self.y = y
        self.scale = scale
        self.phase = phase
        self.mood = mood


class World:
    def __init__(self, reef: list[dict] | None = None, seed: int = 4) -> None:
        self.rng = random.Random(seed)
        self.time = 0.0
        self.base = self._build_base()
        self.vignette = build_vignette(GAME_W, GAME_H, (0, 2, 7), 208)
        self.ray_layer = pygame.Surface((GAME_W, 570), pygame.SRCALPHA)
        self.snow_back = [_Snow(self.rng, False) for _ in range(42)]
        self.snow_front = [_Snow(self.rng, True) for _ in range(30)]
        self.jellies = [
            _Jelly(292, 160, 1.0, 0.0, (49, 122, 132)),
            _Jelly(1038, 240, 0.68, 1.7, (68, 98, 138)),
            _Jelly(648, 112, 0.44, 3.2, (53, 113, 121)),
        ]
        self.reef_layer = pygame.Surface((GAME_W, GAME_H), pygame.SRCALPHA)
        self.reef_glow = pygame.Surface((GAME_W, GAME_H), pygame.SRCALPHA)
        self.reef_tips: list[tuple[float, float, tuple[int, int, int], float, float]] = []
        self.set_reef(reef or [])

    # ------------------------------------------------------------------
    # Static scenery
    # ------------------------------------------------------------------
    def _build_base(self) -> pygame.Surface:
        base = opaque_surface(GAME_W, GAME_H)
        for y in range(GAME_H):
            p = y / GAME_H
            if p < 0.48:
                c = lerp_color((3, 12, 25), (4, 26, 38), smoothstep(0, 0.48, p))
            else:
                c = lerp_color((4, 26, 38), (1, 6, 11), smoothstep(0.48, 1.0, p))
            pygame.draw.line(base, c, (0, y), (GAME_W, y))

        blit_glow(base, (720, 20), 560, (20, 83, 101), 62)
        blit_glow(base, (1130, 420), 370, (12, 51, 76), 30)
        blit_glow(base, (70, 380), 330, (13, 44, 62), 28)

        # Soft, far-away rock walls.
        rock_layer = pygame.Surface((GAME_W, GAME_H), pygame.SRCALPHA)
        pygame.draw.polygon(
            rock_layer,
            (2, 12, 18, 190),
            [(-20, 315), (82, 285), (158, 346), (202, 430), (249, 520), (287, 650), (-20, 680)],
        )
        pygame.draw.polygon(
            rock_layer,
            (4, 17, 23, 150),
            [(GAME_W + 30, 282), (1188, 310), (1122, 380), (1078, 469), (1010, 554), (982, 676), (GAME_W + 30, 700)],
        )
        pygame.draw.lines(
            rock_layer,
            (22, 53, 61, 90),
            False,
            [(0, 360), (77, 339), (143, 394), (183, 478)],
            2,
        )
        pygame.draw.lines(
            rock_layer,
            (20, 46, 58, 80),
            False,
            [(GAME_W, 318), (1198, 350), (1136, 412), (1092, 500)],
            2,
        )
        base.blit(rock_layer, (0, 0))

        # Distant ridges behind the play area.
        for layer, (base_y, amp, color) in enumerate(
            [(562, 16, (2, 13, 18)), (588, 22, (2, 10, 15)), (610, 15, (1, 7, 11))]
        ):
            points = [(-10, GAME_H)]
            for x in range(-10, GAME_W + 30, 28):
                yy = base_y + math.sin(x * 0.006 + layer * 1.7) * amp
                yy += math.sin(x * 0.021 + 0.8 * layer) * amp * 0.32
                points.append((x, yy))
            points.append((GAME_W + 10, GAME_H))
            pygame.draw.polygon(base, color, points)

        # Slumbering background coral silhouettes.  These are scenery; the
        # bright, persistent reef is rendered on top.
        rng = random.Random(91)
        silhouette = pygame.Surface((GAME_W, GAME_H), pygame.SRCALPHA)
        for i in range(28):
            x = rng.uniform(10, GAME_W - 10)
            height = rng.uniform(18, 105)
            color = (3, 20, 25, rng.randint(60, 120))
            bend = rng.uniform(-16, 16)
            points = []
            for k in range(6):
                p = k / 5
                xx = x + math.sin(p * 5.5 + i) * 7 + bend * p
                yy = 660 - height * p
                points.append((xx, yy))
            pygame.draw.lines(silhouette, color, False, points, rng.choice([1, 1, 2]))
            if rng.random() < 0.6:
                tip = points[-1]
                pygame.draw.circle(silhouette, (9, 48, 51, 65), tip, rng.uniform(2, 5))
        base.blit(silhouette, (0, 0))

        # The near sea floor: three layers of dark ripples.
        floor_specs = [
            (628, 14, (3, 13, 17)),
            (657, 19, (2, 9, 13)),
            (685, 24, (1, 5, 8)),
        ]
        for row, (base_y, amp, color) in enumerate(floor_specs):
            points = [(-10, GAME_H)]
            for x in range(-10, GAME_W + 30, 18):
                yy = base_y + math.sin(x * 0.008 + row * 1.3) * amp
                yy += math.sin(x * 0.031 + row * 2.1) * amp * 0.22
                points.append((x, yy))
            points.append((GAME_W + 10, GAME_H))
            pygame.draw.polygon(base, color, points)

        # A wild meadow of grass, fan coral and drifting spores lives at the
        # edge of the trench.  It is scenery, not part of the player's
        # persistent reef; the saved garden is drawn brighter on top of it.
        meadow = pygame.Surface((GAME_W, GAME_H), pygame.SRCALPHA)
        for _ in range(118):
            x = rng.uniform(-10, GAME_W + 10)
            y = rng.uniform(642, 716)
            height = rng.uniform(7, 42) * (0.55 + (y - 640) / 130)
            bend = rng.uniform(-9, 9)
            points = []
            for k in range(5):
                u = k / 4
                points.append((x + math.sin(u * 3.5 + rng.random()) * bend * u, y - height * u))
            col = rng.choice([(4, 27, 29, 150), (5, 33, 34, 120), (7, 39, 38, 90)])
            pygame.draw.lines(meadow, col, False, points, 1)
            if rng.random() < 0.28:
                pygame.draw.circle(meadow, (22, 79, 72, 110), points[-1], 1)
        for cluster_x in (86, 250, 414, 586, 772, 948, 1134):
            cx = cluster_x + rng.uniform(-28, 28)
            base_y = rng.uniform(668, 704)
            height = rng.uniform(28, 55)
            color = rng.choice([(8, 39, 41, 150), (11, 32, 44, 135), (25, 35, 39, 120)])
            edge = rng.choice([(25, 84, 77, 110), (29, 74, 84, 95), (53, 67, 70, 80)])

            def wild_branch(px, py, angle, length, depth):
                ex = px + math.cos(angle) * length
                ey = py + math.sin(angle) * length
                pygame.draw.line(meadow, color, (px, py), (ex, ey), max(1, depth))
                if depth > 1:
                    wild_branch(ex, ey, angle - rng.uniform(0.25, 0.5), length * 0.66, depth - 1)
                    wild_branch(ex, ey, angle + rng.uniform(0.22, 0.46), length * 0.62, depth - 1)
                else:
                    pygame.draw.circle(meadow, edge, (int(ex), int(ey)), 1)

            wild_branch(cx, base_y, -math.pi / 2 + rng.uniform(-0.1, 0.1), height, 4)
            if rng.random() < 0.5:
                wild_branch(cx + rng.uniform(-8, 8), base_y, -math.pi / 2 + rng.uniform(-0.45, 0.45), height * 0.7, 3)
        base.blit(meadow, (0, 0))
        # A handful of far-away light motes growing on the meadow.
        for _ in range(25):
            x = rng.uniform(40, GAME_W - 40)
            y = rng.uniform(606, 660)
            blit_glow(base, (x, y), rng.uniform(3, 7), (44, 125, 112), rng.randint(10, 26))

        # Sparse sand grain / bacterial sparkle.
        for _ in range(190):
            x = rng.uniform(0, GAME_W)
            y = rng.uniform(628, GAME_H)
            c = rng.choice([(7, 31, 33), (6, 23, 29), (11, 38, 39), (3, 13, 18)])
            pygame.draw.circle(base, c, (int(x), int(y)), 1 if rng.random() < 0.85 else 2)

        # A handful of pebbles half-buried in the sand.
        for _ in range(15):
            x = rng.uniform(20, GAME_W - 20)
            y = rng.uniform(654, 713)
            w = rng.uniform(8, 27)
            h = rng.uniform(3, 8)
            pygame.draw.ellipse(base, (2, 8, 11), (int(x), int(y), int(w), int(h)))
            pygame.draw.arc(
                base,
                (8, 26, 29),
                (int(x), int(y), int(w), int(h)),
                math.pi,
                math.tau,
                1,
            )
        return base

    # ------------------------------------------------------------------
    # Persistent reef
    # ------------------------------------------------------------------
    def set_reef(self, specs: list[dict]) -> None:
        self.reef_layer = pygame.Surface((GAME_W, GAME_H), pygame.SRCALPHA)
        self.reef_glow = pygame.Surface((GAME_W, GAME_H), pygame.SRCALPHA)
        self.reef_tips.clear()
        for spec in specs:
            self._draw_coral(spec)
        self.reef_layer = self.reef_layer.convert_alpha()
        self.reef_glow = self.reef_glow.convert_alpha()

    def _coral_palette(self, hue: int) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
        bright = CORAL_COLORS[hue % len(CORAL_COLORS)]
        body = lerp_color(bright, (6, 22, 25), 0.54)
        edge = lerp_color(bright, (132, 255, 235), 0.18)
        return body, edge

    def _add_tip(self, x: float, y: float, color: tuple[int, int, int], rng: random.Random) -> None:
        if len(self.reef_tips) < 150:
            self.reef_tips.append(
                (x, y, color, rng.uniform(0, math.tau), rng.uniform(1.5, 3.0))
            )
        blit_glow(self.reef_glow, (x, y), rng.uniform(8, 18), color, rng.randint(40, 80))

    def _draw_coral(self, spec: dict) -> None:
        rng = random.Random(int(spec.get("seed", 1)))
        kind = spec.get("kind", "fan")
        hue = int(spec.get("hue", 0))
        x = clamp(float(spec.get("x", 0.5)), 0.02, 0.98) * (GAME_W - 100) + 50
        base_y = 686 + rng.uniform(-12, 9)
        scale = rng.uniform(0.62, 1.15)
        body, edge = self._coral_palette(hue)
        glow_color = CORAL_COLORS[hue % len(CORAL_COLORS)]
        draw = self.reef_layer
        glow = self.reef_glow

        if kind == "fan":
            def branch(px: float, py: float, angle: float, length: float, depth: int) -> None:
                if depth <= 0 or length < 8:
                    return
                ex = px + math.cos(angle) * length
                ey = py + math.sin(angle) * length
                width = max(1, int((depth + 1) * 0.8 * scale))
                pygame.draw.line(draw, body, (px, py), (ex, ey), width)
                pygame.draw.line(draw, edge, (px, py), (ex, ey), max(1, width // 4))
                blit_glow(glow, (ex, ey), 7 + depth * 2, glow_color, 16 + depth * 5)
                if depth == 1:
                    self._add_tip(ex, ey, edge, rng)
                    pygame.draw.circle(draw, edge, (int(ex), int(ey)), max(1, int(2 * scale)))
                    return
                spread = rng.uniform(0.28, 0.62)
                branch(ex, ey, angle - spread, length * rng.uniform(0.52, 0.7), depth - 1)
                branch(ex, ey, angle + spread * 0.8, length * rng.uniform(0.48, 0.68), depth - 1)
                if depth >= 3 and rng.random() < 0.5:
                    branch(ex, ey, angle + rng.uniform(-0.18, 0.18), length * 0.5, depth - 1)

            for i in range(3):
                branch(x + (i - 1) * 5, base_y, -math.pi / 2 + (i - 1) * 0.25, rng.uniform(36, 56) * scale, 4)
            pygame.draw.ellipse(draw, (2, 11, 14), (x - 18, base_y - 2, 38, 10))

        elif kind == "tubes":
            count = rng.randint(3, 5)
            for i in range(count):
                px = x + (i - (count - 1) / 2) * rng.uniform(10, 17) * scale
                height = rng.uniform(28, 82) * scale
                width = rng.uniform(8, 15) * scale
                top = base_y - height
                pygame.draw.rect(draw, body, (px - width / 2, top, width, height), border_radius=max(1, int(width / 2)))
                pygame.draw.ellipse(
                    draw,
                    body,
                    (px - width / 2 - 1, top - width * 0.34, width + 2, width * 0.8),
                )
                pygame.draw.ellipse(
                    draw,
                    tint(body, 0.6),
                    (px - width / 3, top - width * 0.16, width * 0.66, width * 0.38),
                )
                pygame.draw.line(draw, edge, (px - width * 0.28, top + 3), (px - width * 0.12, base_y - 4), 1)
                blit_glow(glow, (px, top), width * 1.8, glow_color, 42)
                self._add_tip(px, top, edge, rng)
            pygame.draw.ellipse(draw, (2, 10, 13), (x - 28, base_y - 2, 56, 10))

        elif kind == "kelp":
            for strand in range(rng.randint(2, 3)):
                px = x + (strand - 1) * rng.uniform(11, 20)
                height = rng.uniform(50, 140) * scale
                phases = rng.uniform(0, math.tau)
                points = []
                for i in range(11):
                    p = i / 10
                    points.append(
                        (
                            px + math.sin(p * 5.5 + phases) * (5 + p * 13) * scale,
                            base_y - height * p,
                        )
                    )
                width = max(1, int(2.2 * scale))
                pygame.draw.lines(draw, body, False, points, width + 1)
                pygame.draw.lines(draw, edge, False, points, 1)
                for i in range(2, 10, 2):
                    side = -1 if i % 4 == 0 else 1
                    leaf_x = points[i][0] + side * rng.uniform(4, 11)
                    leaf_y = points[i][1] - rng.uniform(1, 7)
                    pygame.draw.ellipse(
                        draw,
                        lerp_color(body, edge, 0.25),
                        (leaf_x - 4, leaf_y - 2, 10, 4),
                    )
                self._add_tip(points[-1][0], points[-1][1], edge, rng)
            pygame.draw.ellipse(draw, (2, 9, 12), (x - 22, base_y - 2, 44, 9))

        else:  # anemone
            top_y = base_y - rng.uniform(18, 32) * scale
            pygame.draw.line(draw, body, (x, base_y), (x, top_y), max(2, int(4 * scale)))
            pygame.draw.ellipse(draw, body, (x - 14 * scale, top_y - 5, 28 * scale, 10))
            for i in range(9):
                a = -math.pi + i * math.pi / 8
                length = rng.uniform(17, 35) * scale
                tipx = x + math.cos(a) * length * 1.12
                tipy = top_y + math.sin(a) * length
                pygame.draw.line(draw, body, (x, top_y), (tipx, tipy), 1)
                pygame.draw.circle(draw, edge, (int(tipx), int(tipy)), 2)
                if i % 3 == 0:
                    self._add_tip(tipx, tipy, edge, rng)
                else:
                    blit_glow(glow, (tipx, tipy), 7, glow_color, 26)
            pygame.draw.arc(draw, edge, (x - 18, top_y - 6, 36, 16), 0.2, math.pi - 0.2, 1)
            pygame.draw.ellipse(draw, (2, 9, 12), (x - 19, base_y - 2, 38, 8))

    # ------------------------------------------------------------------
    # Frame rendering
    # ------------------------------------------------------------------
    def update(self, dt: float) -> None:
        self.time += dt
        for snow in self.snow_back:
            snow.update(dt, self.time)
        for snow in self.snow_front:
            snow.update(dt, self.time)

    def _draw_rays(self, surface: pygame.Surface) -> None:
        layer = self.ray_layer
        layer.fill((0, 0, 0, 0))
        sway = math.sin(self.time * 0.17)
        rays = [
            (170, 54, 245, 8, (45, 128, 139)),
            (420, 92, 350, 6, (38, 110, 123)),
            (710, 35, 255, 5, (46, 133, 142)),
            (950, 73, 390, 8, (33, 101, 117)),
            (1160, 44, 250, 6, (42, 116, 126)),
        ]
        for i, (x, width, length, alpha, color) in enumerate(rays):
            shift = sway * (12 + i * 5) + math.sin(self.time * 0.23 + i) * 8
            pts = [
                (x + shift, -20),
                (x + width * 0.6 + shift, -20),
                (x + width + 92 + shift, length),
                (x + 42 + shift, length),
            ]
            pygame.draw.polygon(layer, (*color, alpha), pts)
            pygame.draw.polygon(
                layer,
                (*color, max(2, alpha - 4)),
                [(x + width * 0.22 + shift, 0), (x + width * 0.38 + shift, 0), (x + width * 0.7 + shift, length), (x + width * 0.52 + shift, length)],
            )
        surface.blit(layer, (0, 0))

    def _draw_jellies(self, surface: pygame.Surface) -> None:
        for jelly in self.jellies:
            x = jelly.x + math.sin(self.time * 0.11 + jelly.phase) * 24
            y = jelly.y + math.sin(self.time * 0.27 + jelly.phase) * 15
            s = jelly.scale
            color = jelly.mood
            pulse = 0.5 + 0.5 * math.sin(self.time * 1.1 + jelly.phase)
            blit_glow(surface, (x, y), 84 * s, color, 16)
            dome = pygame.Rect(int(x - 42 * s), int(y - 22 * s), int(84 * s), int(53 * s))
            for i in range(3):
                inner = dome.inflate(-8 * s * i, -5 * s * i)
                pygame.draw.arc(surface, tint(color, 0.7 + i * 0.08), inner, math.pi, math.tau, 1)
            pygame.draw.arc(surface, tint(color, 1.15), dome, math.pi + 0.18, math.tau - 0.18, 1)
            for i in range(6):
                tx = x - 31 * s + i * 12.4 * s
                length = (42 + 18 * math.sin(self.time * 0.8 + i + jelly.phase)) * s
                points = []
                for k in range(5):
                    p = k / 4
                    points.append(
                        (
                            tx + math.sin(self.time * 0.7 + i * 1.4 + p * 4.0) * 6 * s * p,
                            y + 13 * s + p * length,
                        )
                    )
                pygame.draw.lines(surface, tint(color, 0.8), False, points, 1)
                if i % 2 == 0:
                    pygame.draw.circle(surface, tint(color, 1.2), points[-1], max(1, int(1.7 * s)))
            # a few photocytes inside the bell
            for i in range(3):
                blit_glow(
                    surface,
                    (x - 18 * s + i * 17 * s, y + 4 * s + math.sin(self.time * 2 + i) * 3),
                    7 * s,
                    color,
                    int(28 * (0.4 + 0.6 * pulse)),
                )

    def _draw_snow(self, surface: pygame.Surface, front: bool) -> None:
        for snow in self.snow_front if front else self.snow_back:
            alpha = int(24 + snow.z * 76)
            color = lerp_color((97, 166, 170), (192, 241, 232), snow.z * 0.7)
            if snow.size > 1.9:
                blit_glow(surface, (snow.x, snow.y), snow.size * 3.8, color, int(alpha * 0.28))
            pygame.draw.circle(
                surface,
                tint(color, 0.46 + snow.z * 0.26),
                (int(snow.x), int(snow.y)),
                max(1, int(snow.size)),
            )
            if front and snow.size > 2.2 and int(self.time * 1.4 + snow.phase * 5) % 11 == 0:
                pygame.draw.circle(surface, tint(color, 0.8), (int(snow.x), int(snow.y)), 1)

    def draw(self, surface: pygame.Surface) -> None:
        surface.blit(self.base, (0, 0))
        self._draw_rays(surface)
        self._draw_jellies(surface)
        self._draw_snow(surface, False)
        surface.blit(self.reef_layer, (0, 0))
        if self.reef_tips:
            surface.blit(self.reef_glow, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
            for x, y, color, phase, size in self.reef_tips:
                pulse = 0.5 + 0.5 * math.sin(self.time * 0.85 + phase)
                blit_glow(surface, (x, y), 6 + size * 2 + pulse * 3, color, int(35 + pulse * 42))
        self._draw_snow(surface, True)

    def draw_vignette(self, surface: pygame.Surface) -> None:
        surface.blit(self.vignette, (0, 0))


def draw_coral_preview(
    surface: pygame.Surface,
    specs: list[dict],
    rect: pygame.Rect,
    *,
    background: tuple[int, int, int] = (2, 10, 15),
) -> None:
    """A compact, characterful aquarium strip for the result screen."""
    layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    for y in range(rect.height):
        p = y / max(1, rect.height - 1)
        col = lerp_color((5, 24, 33), (1, 5, 9), p)
        pygame.draw.line(layer, col, (0, y), (rect.width, y))
    blit_glow(layer, (rect.width * 0.5, -10), 180, (25, 94, 94), 35)
    for i in range(18):
        x = (i * 97 + 31) % rect.width
        y = (i * 43 + 18) % (rect.height - 18)
        blit_glow(layer, (x, y), 2 + (i % 3), (96, 216, 194), 16)
    pygame.draw.line(layer, (17, 45, 47), (10, rect.height - 14), (rect.width - 10, rect.height - 14), 1)

    shown = specs[-14:]
    if not shown:
        surface.blit(layer, rect.topleft)
        return
    rng = random.Random(18)
    slot_w = (rect.width - 42) / max(1, len(shown))
    for i, spec in enumerate(shown):
        hue = CORAL_COLORS[int(spec.get("hue", 0)) % len(CORAL_COLORS)]
        kind = str(spec.get("kind", "fan"))
        cx = 21 + (i + 0.5) * slot_w
        base_y = rect.height - 15
        scale = 0.72 + (rng.random() * 0.22)
        height = (38 + (i * 17) % 30) * scale
        width = max(9, slot_w * 0.34)
        x = cx + rng.uniform(-5, 5)
        if kind == "fan":
            for b in range(3):
                ang = -math.pi / 2 + (b - 1) * 0.48
                ex = x + math.cos(ang) * height * 1.2
                ey = base_y + math.sin(ang) * height * 1.2
                pygame.draw.line(layer, tint(hue, 0.7), (x, base_y), (ex, ey), 1)
                pygame.draw.line(layer, tint(hue, 0.9), (ex, ey), (ex + math.cos(ang - 0.4) * height * 0.45, ey + math.sin(ang - 0.4) * height * 0.45), 1)
                blit_glow(layer, (ex, ey), 9, hue, 72)
        elif kind == "tubes":
            for t in range(3):
                tx = x + (t - 1) * width * 0.55
                ty = base_y - height * (0.72 + t * 0.16)
                pygame.draw.rect(layer, tint(hue, 0.58), (tx - width * 0.18, ty, max(2, width * 0.36), base_y - ty), border_radius=2)
                pygame.draw.circle(layer, tint(hue, 0.84), (int(tx), int(ty)), 2)
                blit_glow(layer, (tx, ty), 9, hue, 46)
        elif kind == "kelp":
            for strand in range(3):
                px = x + (strand - 1) * 6
                pts = []
                for k in range(7):
                    u = k / 6
                    pts.append((px + math.sin(u * 4.2 + strand) * 5, base_y - height * 1.4 * u))
                pygame.draw.lines(layer, tint(hue, 0.65), False, pts, 1)
                pygame.draw.circle(layer, hue, (int(pts[-1][0]), int(pts[-1][1])), 1)
                blit_glow(layer, pts[-1], 8, hue, 52)
        else:
            top = base_y - height * 0.8
            pygame.draw.line(layer, tint(hue, 0.55), (x, base_y), (x, top), 2)
            for t in range(6):
                ang = -math.pi + t * math.pi / 5
                ex = x + math.cos(ang) * height * 0.65
                ey = top + math.sin(ang) * height * 0.65
                pygame.draw.line(layer, tint(hue, 0.8), (x, top), (ex, ey), 1)
                blit_glow(layer, (ex, ey), 7, hue, 45)
    # Tiny foreground silhouettes.
    pygame.draw.arc(layer, (9, 27, 30), (0, rect.height - 25, 130, 28), math.pi, math.tau, 1)
    pygame.draw.arc(layer, (8, 24, 28), (rect.width - 170, rect.height - 21, 180, 26), math.pi, math.tau, 1)
    mask = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=10)
    layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surface.blit(layer, rect.topleft)
    pygame.draw.rect(surface, (35, 65, 66), rect, width=1, border_radius=10)
