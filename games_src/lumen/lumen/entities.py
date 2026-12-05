"""The inhabitants of the trench: fish, star-motes, urchins and the Listener."""

from __future__ import annotations

import math
import random
from collections import deque
from dataclasses import dataclass

import pygame

from .config import (
    GAME_H,
    GAME_W,
    GOLD,
    WHITE,
)
from .utils import (
    angle_lerp,
    blit_glow,
    blit_ring,
    clamp,
    draw_text,
    lerp_color,
    smoothstep,
    tint,
)

PLAY_BOUNDS = pygame.Rect(32, 124, GAME_W - 64, 502)


def combo_accent(combo: int) -> tuple[int, int, int]:
    if combo >= 8:
        return (231, 220, 255)
    if combo >= 6:
        return (255, 200, 141)
    if combo >= 4:
        return (255, 150, 183)
    if combo >= 2:
        return (143, 247, 226)
    return (105, 230, 211)


# ---------------------------------------------------------------------------
# The player's little lantern-tailed fish
# ---------------------------------------------------------------------------
class PlayerFish:
    def __init__(
        self,
        pos: tuple[float, float] | pygame.Vector2,
        role_color: tuple[int, int, int] | None = None,
    ) -> None:
        self.pos = pygame.Vector2(pos)
        self.vel = pygame.Vector2(0, 0)
        self.heading = 0.0
        self.tail_phase = 0.0
        self.trail: deque[tuple[pygame.Vector2, float]] = deque(maxlen=34)
        self.trail_clock = 0.0
        self.orbit_angle = 0.0
        self.orbit_radius = 38.0
        self.bob_phase = random.random() * math.tau
        self.spawn_grace = 0.7
        self.role_color = role_color

    @property
    def speed(self) -> float:
        return self.vel.length()

    def _accent(self, combo: int) -> tuple[int, int, int]:
        accent = combo_accent(combo)
        if self.role_color is not None:
            accent = lerp_color(accent, self.role_color, 0.60)
        return accent

    def update(self, dt: float, target: pygame.Vector2, t: float, idle_time: float) -> None:
        target = pygame.Vector2(target)
        target.x = clamp(target.x, PLAY_BOUNDS.left, PLAY_BOUNDS.right)
        target.y = clamp(target.y, PLAY_BOUNDS.top, PLAY_BOUNDS.bottom)

        # When the hand is still, the fish no longer pins itself to the cursor:
        # it slowly circles it, like the original tutorial fish come alive.
        idle = smoothstep(0.45, 1.7, idle_time)
        orbit_speed = 1.25 + 0.25 * math.sin(t * 1.3)
        self.orbit_angle += dt * orbit_speed
        orbit = pygame.Vector2(
            math.cos(self.orbit_angle) * self.orbit_radius,
            math.sin(self.orbit_angle) * self.orbit_radius * 0.52,
        )
        orbit += pygame.Vector2(0, math.sin(t * 1.8 + self.bob_phase) * 8)
        desired = target + orbit * idle
        desired.x = clamp(desired.x, PLAY_BOUNDS.left, PLAY_BOUNDS.right)
        desired.y = clamp(desired.y, PLAY_BOUNDS.top, PLAY_BOUNDS.bottom)

        delta = desired - self.pos
        distance = delta.length()
        accel = delta * 47.0 - self.vel * 10.2
        if distance > 230:
            accel += delta.normalize() * (distance - 230) * 17.0
        if distance > 0.01:
            lateral = pygame.Vector2(-delta.y, delta.x).normalize()
            accel += lateral * math.sin(self.tail_phase * 0.48) * 16.0
        if accel.length_squared() > 6200.0 ** 2:
            accel = accel.normalize() * 6200.0
        self.vel += accel * dt
        if self.vel.length() > 790:
            self.vel.scale_to_length(790)
        self.pos += self.vel * dt

        bounced = False
        if self.pos.x < PLAY_BOUNDS.left:
            self.pos.x = PLAY_BOUNDS.left
            self.vel.x = abs(self.vel.x) * 0.25
            bounced = True
        elif self.pos.x > PLAY_BOUNDS.right:
            self.pos.x = PLAY_BOUNDS.right
            self.vel.x = -abs(self.vel.x) * 0.25
            bounced = True
        if self.pos.y < PLAY_BOUNDS.top:
            self.pos.y = PLAY_BOUNDS.top
            self.vel.y = abs(self.vel.y) * 0.25
            bounced = True
        elif self.pos.y > PLAY_BOUNDS.bottom:
            self.pos.y = PLAY_BOUNDS.bottom
            self.vel.y = -abs(self.vel.y) * 0.25
            bounced = True
        if bounced:
            self.vel *= 0.94

        if self.vel.length() > 18:
            self.heading = angle_lerp(
                self.heading,
                math.atan2(self.vel.y, self.vel.x),
                clamp(dt * (6.5 + min(6.0, self.speed / 120.0)), 0, 1),
            )
        self.tail_phase += dt * (7.5 + min(17.0, self.speed / 32.0))
        self.trail_clock += dt
        if self.trail_clock >= 0.032:
            self.trail_clock = 0.0
            self.trail.append((self.pos.copy(), t))

    def update_keyboard(
        self,
        dt: float,
        direction: pygame.Vector2,
        t: float,
        *,
        speed: float = 460.0,
    ) -> None:
        """Keyboard locomotion for local player 2.

        The movement is deliberately not a direct coordinate write: the fish
        accelerates, banks and swings its tail, so it still feels like the same
        creature as the mouse-driven player.
        """
        direction = pygame.Vector2(direction)
        if direction.length_squared() > 1:
            direction = direction.normalize()
        target_velocity = direction * speed
        steer = 8.6 if direction.length_squared() > 0 else 5.2
        self.vel += (target_velocity - self.vel) * min(1.0, dt * steer)
        self.pos += self.vel * dt

        if self.pos.x < PLAY_BOUNDS.left:
            self.pos.x = PLAY_BOUNDS.left
            self.vel.x = abs(self.vel.x) * 0.18
        elif self.pos.x > PLAY_BOUNDS.right:
            self.pos.x = PLAY_BOUNDS.right
            self.vel.x = -abs(self.vel.x) * 0.18
        if self.pos.y < PLAY_BOUNDS.top:
            self.pos.y = PLAY_BOUNDS.top
            self.vel.y = abs(self.vel.y) * 0.18
        elif self.pos.y > PLAY_BOUNDS.bottom:
            self.pos.y = PLAY_BOUNDS.bottom
            self.vel.y = -abs(self.vel.y) * 0.18

        if self.vel.length() > 18:
            self.heading = angle_lerp(
                self.heading,
                math.atan2(self.vel.y, self.vel.x),
                clamp(dt * (8.5 + self.speed / 180.0), 0, 1),
            )
        self.tail_phase += dt * (8.0 + min(18.0, self.speed / 24.0))
        self.trail_clock += dt
        if self.trail_clock >= 0.032:
            self.trail_clock = 0.0
            self.trail.append((self.pos.copy(), t))

    def knock_away(self, source: pygame.Vector2, power: float = 580.0) -> None:
        away = self.pos - source
        if away.length_squared() < 1:
            away = pygame.Vector2(1, 0)
        self.vel += away.normalize() * power

    def draw_trail(self, surface: pygame.Surface, t: float, combo: int) -> None:
        accent = self._accent(combo)
        points = list(self.trail)
        for index, (point, stamp) in enumerate(points):
            age = t - stamp
            if age < 0 or age > 0.88:
                continue
            fade = (1.0 - age / 0.88) ** 1.5
            weight = (index + 1) / max(1, len(points))
            radius = 2.0 + 7.5 * fade * (0.45 + weight * 0.55)
            blit_glow(surface, point, radius * 2.1, accent, int(18 + 46 * fade))
            if fade > 0.25:
                core = lerp_color(accent, WHITE, 0.45)
                pygame.draw.circle(
                    surface,
                    tint(core, 0.55 + 0.35 * fade),
                    (int(point.x), int(point.y)),
                    max(1, int(radius * 0.26)),
                )
        # A few drifting light flecks peel away from the tail.
        if len(points) > 6:
            for i in range(2, len(points), 6):
                point, stamp = points[-i]
                age = t - stamp
                if age < 0.65:
                    p = point + pygame.Vector2(
                        math.sin(t * 8 + i) * 8, math.cos(t * 7 + i * 1.7) * 5
                    )
                    blit_glow(surface, p, 5, accent, int(25 * (1 - age / 0.65)))

    def draw(self, surface: pygame.Surface, t: float, combo: int, invulnerable: bool = False) -> None:
        accent = self._accent(combo)
        speed_glow = min(1.0, self.speed / 500.0)
        blit_glow(surface, self.pos, 88 + speed_glow * 28, accent, 34)
        blit_glow(surface, self.pos, 35, lerp_color(accent, WHITE, 0.35), 68)

        if invulnerable and int(t * 22) % 2 == 0:
            return

        sprite = self._sprite(t, accent, combo)
        angle = -math.degrees(self.heading)
        rotated = pygame.transform.rotozoom(sprite, angle, 1.0)
        bob = math.sin(t * 2.4 + self.bob_phase) * 2.0
        rect = rotated.get_rect(center=(int(self.pos.x), int(self.pos.y + bob)))
        if invulnerable:
            rotated = rotated.copy()
            rotated.set_alpha(150)
        if self.role_color is not None:
            # A silhouette rim turns the identical fish body into a readable
            # second player without duplicating the whole procedural sprite.
            mask = pygame.mask.from_surface(rotated)
            rim = mask.to_surface(setcolor=(*self.role_color, 82), unsetcolor=(0, 0, 0, 0))
            rim = pygame.transform.smoothscale(
                rim, (rotated.get_width() + 10, rotated.get_height() + 10)
            )
            surface.blit(rim, rim.get_rect(center=rect.center))
        surface.blit(rotated, rect)

        # Fireflies that gather around a hot combo.
        if combo >= 4:
            count = min(7, combo - 2)
            for i in range(count):
                a = t * (1.2 + i * 0.13) + i * math.tau / max(1, count)
                radius = 32 + i * 4
                pos = self.pos + pygame.Vector2(math.cos(a), math.sin(a) * 0.62) * radius
                blit_glow(surface, pos, 7, lerp_color(accent, GOLD, i / count), 75)
                pygame.draw.circle(surface, lerp_color(accent, WHITE, 0.6), pos, 1)

    _body_cache: pygame.Surface | None = None

    @classmethod
    def _body_layer(cls) -> pygame.Surface:
        """A high-resolution, pre-rendered fish body.

        Fins are drawn per frame (they flutter), but the body's gradient,
        scales, gill and eye are expensive and constant, so they live in a
        cache.  This keeps the 60 fps target comfortable on a demo laptop.
        """
        if cls._body_cache is not None:
            return cls._body_cache
        ss = 2
        w, h = 200, 124
        full = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
        cx, cy = w * ss // 2, h * ss // 2

        def P(points: list[tuple[float, float]]) -> list[tuple[int, int]]:
            return [(int(cx + x * ss), int(cy + y * ss)) for x, y in points]

        top: list[tuple[float, float]] = []
        bottom: list[tuple[float, float]] = []
        for i in range(53):
            u = i / 52
            x = -43 + 95 * u
            half = 19.2 * (math.sin(math.pi * (u ** 0.9)) ** 0.62)
            top.append((x, -half * 1.03 - 1.7 * (1 - u) ** 2))
            bottom.append((x, half * 0.86 + 0.8 * (1 - u) ** 2))
        body_pts = top + list(reversed(bottom))

        mask = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
        pygame.draw.polygon(mask, (255, 255, 255, 255), P(body_pts))

        fill = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
        x0, x1 = int(cx - 43 * ss), int(cx + 52 * ss)
        for px in range(x0, x1 + 1):
            u = (px - x0) / max(1, x1 - x0)
            c = lerp_color((9, 62, 84), (27, 135, 132), smoothstep(0.0, 0.58, u))
            c = lerp_color(c, (137, 249, 219), smoothstep(0.58, 1.0, u))
            pygame.draw.line(fill, c, (px, cy - 30 * ss), (px, cy + 30 * ss))
        # A warm top rim and a cool belly.
        highlight = []
        for i in range(10, 50):
            u = i / 52
            x = -43 + 95 * u
            half = 19.2 * (math.sin(math.pi * (u ** 0.9)) ** 0.62)
            highlight.append((x, -half * 0.72))
        highlight += [(x, y + 3.0) for x, y in reversed(highlight)]
        pygame.draw.polygon(fill, (63, 187, 171), P(highlight))
        belly = [(31, 7), (10, 12), (-12, 12), (-28, 7), (-7, 8), (17, 5)]
        pygame.draw.polygon(fill, (8, 69, 78), P(belly))
        # Soft cheek and a pale patch behind the gill.
        pygame.draw.ellipse(
            fill,
            (32, 152, 145),
            pygame.Rect(int(cx + 7 * ss), int(cy - 13 * ss), 31 * ss, 26 * ss),
        )
        # Clip the gradients to the body silhouette.
        fill.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        full.blit(fill, (0, 0))

        # Fine outline, top rim.
        pygame.draw.lines(full, (3, 34, 39), True, P(body_pts), int(1.5 * ss))
        rim = [(x, y + 1.0) for x, y in top[7:-4]]
        pygame.draw.lines(full, (169, 255, 231), False, P(rim), max(1, ss // 2))

        # Scales: sparse crescents rather than a grid.
        for row in range(3):
            for col in range(4 - (row % 2)):
                sx = -20 + col * 12 + (row % 2) * 6
                sy = -7 + row * 6
                rect = pygame.Rect(int(cx + (sx - 5) * ss), int(cy + (sy - 4) * ss), 10 * ss, 8 * ss)
                pygame.draw.arc(full, (18, 94, 98), rect, 0.35, 2.65, max(1, ss // 2))
        pygame.draw.aalines(
            full,
            (139, 255, 231),
            False,
            P([(30, 0), (12, 3), (-8, 2), (-25, -1), (-34, -3)]),
        )

        # Gill.
        pygame.draw.arc(
            full,
            (5, 61, 70),
            pygame.Rect(int(cx + 14 * ss), int(cy - 14 * ss), 16 * ss, 28 * ss),
            1.7,
            4.5,
            ss,
        )
        pygame.draw.arc(
            full,
            (153, 255, 234),
            pygame.Rect(int(cx + 16 * ss), int(cy - 12 * ss), 12 * ss, 24 * ss),
            1.8,
            4.3,
            max(1, ss // 2),
        )

        # An almond-shaped eye with a small warm iris reads as a living
        # creature; the concentric rings of the first pass looked like a
        # compass rose.
        eye = (31, -3)
        pygame.draw.ellipse(
            full,
            (2, 16, 20),
            pygame.Rect(int(cx + (eye[0] - 7) * ss), int(cy + (eye[1] - 4.8) * ss), 14 * ss, 9.6 * ss),
        )
        pygame.draw.arc(
            full,
            (110, 236, 214),
            pygame.Rect(int(cx + (eye[0] - 7) * ss), int(cy + (eye[1] - 4.8) * ss), 14 * ss, 9.6 * ss),
            3.2,
            5.8,
            max(1, ss // 2),
        )
        pygame.draw.circle(full, (235, 199, 126), P([(eye[0] + 1.6, eye[1])])[0], 2.9 * ss)
        pygame.draw.circle(full, (4, 23, 25), P([(eye[0] + 1.6, eye[1] + 0.2)])[0], 1.9 * ss)
        pygame.draw.circle(full, (255, 255, 246), P([(eye[0] + 0.9, eye[1] - 1.1)])[0], max(1, int(0.9 * ss)))
        pygame.draw.circle(full, (4, 36, 39), P([(44, -1)])[0], max(1, ss // 2))
        pygame.draw.arc(
            full,
            (4, 31, 34),
            pygame.Rect(int(cx + 42 * ss), int(cy - 1 * ss), 10 * ss, 8 * ss),
            0.2,
            2.6,
            ss,
        )
        # Tiny bioluminescent freckles.
        for x, y, c in [(-31, -1, (86, 233, 207)), (-18, 4, (72, 208, 187)), (3, -6, (156, 255, 230)), (18, 3, (123, 255, 223))]:
            pygame.draw.circle(full, c, P([(x, y)])[0], max(1, ss // 2))
        cls._body_cache = full
        return full

    @staticmethod
    def _curve(
        p0: tuple[float, float],
        p1: tuple[float, float],
        p2: tuple[float, float],
        steps: int = 5,
    ) -> list[tuple[float, float]]:
        out = []
        for i in range(steps + 1):
            t = i / steps
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            out.append((x, y))
        return out

    def _sprite(self, t: float, accent: tuple[int, int, int], combo: int) -> pygame.Surface:
        ss = 2
        w, h = 200, 124
        surf = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
        cx, cy = w * ss // 2, h * ss // 2

        def P(points: list[tuple[float, float]]) -> list[tuple[int, int]]:
            return [(int(cx + x * ss), int(cy + y * ss)) for x, y in points]

        swing = math.sin(self.tail_phase) * 13.0
        fin = lerp_color((39, 166, 165), accent, 0.42)
        fin_edge = lerp_color((159, 255, 235), accent, 0.2)

        # The caudal fin: two curved lobes with a soft trailing notch.
        tail: list[tuple[float, float]] = [(-34, -3)]
        tail += self._curve((-34, -3), (-56, -12), (-83, -35 + swing), 6)
        tail += self._curve((-83, -35 + swing), (-73, -14 + swing * 0.2), (-56, swing * 0.22), 4)[1:]
        tail += self._curve((-56, swing * 0.22), (-72, 14 + swing * 0.2), (-80, 33 + swing), 4)[1:]
        tail += self._curve((-80, 33 + swing), (-55, 13), (-34, 3), 4)[1:]
        # The fish is called "lantern tail": two little lights live at the
        # ends of the caudal fin.  They are part of the silhouette, not a
        # particle effect.
        tail_top = (-83, -35 + swing)
        tail_bottom = (-80, 33 + swing)
        pygame.draw.polygon(surf, (*fin, 168), P(tail))
        pygame.draw.lines(surf, (*fin_edge, 205), True, P(tail), ss)
        blit_glow(surf, (cx + tail_top[0] * ss, cy + tail_top[1] * ss), 12 * ss, accent, 62)
        blit_glow(surf, (cx + tail_bottom[0] * ss, cy + tail_bottom[1] * ss), 10 * ss, accent, 46)
        pygame.draw.circle(surf, lerp_color(accent, WHITE, 0.7), (int(cx + tail_top[0] * ss), int(cy + tail_top[1] * ss)), max(1, int(1.2 * ss)))
        pygame.draw.circle(surf, lerp_color(accent, WHITE, 0.55), (int(cx + tail_bottom[0] * ss), int(cy + tail_bottom[1] * ss)), max(1, int(1.0 * ss)))
        for ray in range(4):
            end_y = -25 + ray * 16 + swing * (0.7 + ray * 0.12)
            end_x = -74 - abs(ray - 1.5) * 4
            pygame.draw.line(
                surf,
                (*fin_edge, 70),
                (int(cx - 36 * ss), int(cy + (-3 + ray * 2) * ss)),
                (int(cx + end_x * ss), int(cy + end_y * ss)),
                max(1, ss // 2),
            )
        # A long, almost transparent veil adds the "made of light" feel.
        veil = [(-31, -1)]
        veil += self._curve((-31, -1), (-60, -5), (-94, 8 + swing * 0.4), 4)
        veil += self._curve((-94, 8 + swing * 0.4), (-70, 18), (-34, 4), 3)[1:]
        pygame.draw.lines(surf, (*fin_edge, 58), False, P(veil), max(1, ss // 2))

        # An anal fin under the tail and the large, curved dorsal sail make
        # the silhouette read as a stylised betta rather than a torpedo.
        anal = [(-21, 9)]
        anal += self._curve((-21, 9), (-42, 21), (-47, 32 + swing * 0.25), 4)[1:]
        anal += self._curve((-47, 32 + swing * 0.25), (-18, 19), (1, 15), 3)[1:]
        pygame.draw.polygon(surf, (*fin, 112), P(anal))
        pygame.draw.lines(surf, (*fin_edge, 140), False, P(anal), max(1, ss // 2))

        dorsal = [(-7, -16)]
        dorsal += self._curve((-7, -16), (-8, -36), (12, -37 + swing * 0.2), 5)[1:]
        dorsal += self._curve((12, -37 + swing * 0.2), (27, -30), (35, -13 - swing * 0.1), 3)[1:]
        pygame.draw.polygon(surf, (*fin, 142), P(dorsal))
        pygame.draw.lines(surf, (*fin_edge, 185), False, P(dorsal), ss)
        for ray in range(3):
            pygame.draw.line(
                surf,
                (*fin_edge, 65),
                (int(cx + (-3 + ray * 4) * ss), int(cy - 19 * ss)),
                (int(cx + (4 + ray * 9) * ss), int(cy - (32 - ray * 2) * ss)),
                max(1, ss // 2),
            )
        # A hair-thin filament and one last lantern above the dorsal fin.
        filament = self._curve((12, -35 + swing * 0.2), (30, -42), (39, -33), 4)
        pygame.draw.aalines(surf, (*fin_edge, 130), False, P(filament))
        blit_glow(surf, (cx + 39 * ss, cy - 33 * ss), 8 * ss, accent, 68)
        pygame.draw.circle(surf, lerp_color(accent, WHITE, 0.65), (int(cx + 39 * ss), int(cy - 33 * ss)), max(1, int(1.4 * ss)))

        surf.blit(self._body_layer(), (0, 0))

        # Pectoral fin in front of the body.
        pectoral = [(8, 8)]
        pectoral += self._curve((8, 8), (-8, 22), (-22, 28 + swing * 0.3), 4)[1:]
        pectoral += self._curve((-22, 28 + swing * 0.3), (0, 18), (19, 13), 3)[1:]
        pygame.draw.polygon(surf, (*fin, 86), P(pectoral))
        pygame.draw.lines(surf, (*fin_edge, 110), False, P(pectoral), ss)
        pygame.draw.line(
            surf,
            (*fin_edge, 70),
            (int(cx + 7 * ss), int(cy + 10 * ss)),
            (int(cx - 15 * ss), int(cy + 24 * ss)),
            max(1, ss // 2),
        )

        if combo >= 6:
            for i in range(2):
                ribbon = [(-28, 6 + i * 3)]
                ribbon += self._curve(
                    (-28, 6 + i * 3),
                    (-50 - i * 4, 30 + swing),
                    (-78 - i * 8, 17 + swing + i * 7),
                    4,
                )[1:]
                pygame.draw.lines(
                    surf,
                    (*lerp_color(accent, GOLD, 0.4), 55 - i * 16),
                    False,
                    P(ribbon),
                    ss,
                )

        return pygame.transform.smoothscale(surf, (int(w * 1.10), int(h * 1.10)))

    def sample_trail(self, t: float, delay: float) -> pygame.Vector2:
        if not self.trail:
            return self.pos.copy()
        target_t = t - delay
        previous = self.trail[0]
        for point, stamp in self.trail:
            if stamp >= target_t:
                if stamp == previous[1]:
                    return point.copy()
                blend = clamp((target_t - previous[1]) / (stamp - previous[1]), 0, 1)
                return previous[0].lerp(point, blend)
            previous = (point, stamp)
        return self.trail[-1][0].copy()


class Companion:
    _base_sprite: pygame.Surface | None = None

    def __init__(self, index: int, pos: pygame.Vector2) -> None:
        self.index = index
        self.pos = pygame.Vector2(pos) + pygame.Vector2(random.uniform(-12, 12), random.uniform(-12, 12))
        self.vel = pygame.Vector2(0, 0)
        self.angle = 0.0
        self.phase = random.random() * math.tau
        self.delay = 0.10 + index * 0.055
        self.side = (index - 2.0) * 10.0
        self.size = 0.65 + 0.12 * ((index * 7) % 3)
        self.scatter = 0.0

    @classmethod
    def _sprite(cls) -> pygame.Surface:
        if cls._base_sprite is None:
            surf = pygame.Surface((54, 36), pygame.SRCALPHA)
            cx, cy = 27, 18
            pygame.draw.polygon(
                surf,
                (62, 194, 188, 145),
                [(cx + 14, cy), (cx - 8, cy - 8), (cx - 18, cy), (cx - 8, cy + 8)],
            )
            pygame.draw.polygon(
                surf,
                (183, 255, 240, 125),
                [(cx + 13, cy), (cx + 2, cy - 5), (cx - 4, cy), (cx + 2, cy + 5)],
            )
            pygame.draw.circle(surf, (225, 255, 248, 190), (cx + 8, cy - 2), 2)
            cls._base_sprite = surf
        return cls._base_sprite

    def update(self, dt: float, fish: PlayerFish, t: float) -> None:
        base = fish.sample_trail(t, self.delay)
        forward = fish.vel.normalize() if fish.vel.length() > 20 else pygame.Vector2(1, 0)
        side = pygame.Vector2(-forward.y, forward.x)
        sway = math.sin(t * 2.0 + self.phase) * 12.0
        desired = base + side * (self.side + sway) + forward * (-8 - self.index * 5)
        if self.scatter > 0:
            desired += side * math.sin(self.phase) * 100
            self.scatter = max(0, self.scatter - dt)
        delta = desired - self.pos
        self.vel += (delta * 15.0 - self.vel * 5.4) * dt
        if self.vel.length() > 360:
            self.vel.scale_to_length(360)
        self.pos += self.vel * dt
        if self.vel.length() > 16:
            self.angle = angle_lerp(self.angle, math.atan2(self.vel.y, self.vel.x), clamp(dt * 8, 0, 1))

    def scare(self) -> None:
        self.scatter = 1.0

    def draw(self, surface: pygame.Surface, t: float) -> None:
        sprite = pygame.transform.rotozoom(self._sprite(), -math.degrees(self.angle), self.size)
        if int(t * 7 + self.phase * 3) % 9 == 0:
            sprite = sprite.copy()
            sprite.set_alpha(125)
        blit_glow(surface, self.pos, 17, (85, 240, 213), 28)
        surface.blit(sprite, sprite.get_rect(center=self.pos))


# ---------------------------------------------------------------------------
# Collectibles
# ---------------------------------------------------------------------------
class Mote:
    def __init__(self, pos: pygame.Vector2, color: tuple[int, int, int], seed: int) -> None:
        self.pos = pygame.Vector2(pos)
        self.anchor = self.pos.copy()
        self.color = color
        self.phase = random.random() * math.tau
        self.age = 0.0
        self.ttl = random.uniform(15.0, 21.0)
        self.seed = seed
        self.alive = True
        self.radius = random.uniform(4.2, 6.0)
        self.drift = pygame.Vector2(random.uniform(-7, 7), random.uniform(-5, 5))

    def update(self, dt: float, t: float, player: pygame.Vector2, magnet: float) -> None:
        self.age += dt
        if self.age > self.ttl:
            self.alive = False
            return
        desired = self.anchor + self.drift * self.age * 0.12
        desired += pygame.Vector2(
            math.sin(t * 0.7 + self.phase) * 7.0,
            math.cos(t * 0.58 + self.phase * 1.3) * 5.0,
        )
        if self.age > self.ttl - 3.2:
            desired += pygame.Vector2(0, math.sin(t * 3.2 + self.phase) * 3)
        offset = player - desired
        distance = offset.length()
        if distance < magnet:
            strength = (1.0 - distance / magnet) ** 1.5
            desired += offset.normalize() * (magnet - distance) * (0.35 + 0.65 * strength)
        self.pos += (desired - self.pos) * min(1.0, dt * 7.5)

    def draw(self, surface: pygame.Surface, t: float) -> None:
        life_fade = 1.0
        if self.age > self.ttl - 3.0:
            life_fade = clamp((self.ttl - self.age) / 3.0, 0, 1)
            if life_fade < 0.35 and int(t * 9) % 2 == 0:
                return
        pulse = 0.5 + 0.5 * math.sin(t * 3.1 + self.phase)
        bob = pygame.Vector2(0, math.sin(t * 2.2 + self.phase) * 2)
        pos = self.pos + bob
        blit_glow(surface, pos, 29 + pulse * 10, self.color, int(72 * life_fade))
        blit_glow(surface, pos, 12, lerp_color(self.color, WHITE, 0.5), int(120 * life_fade))
        size = self.radius * (0.9 + pulse * 0.15)
        points = []
        for i in range(8):
            radius = size * (1.9 if i % 2 == 0 else 0.55)
            angle = t * 0.7 + self.phase + i * math.pi / 4
            points.append((pos.x + math.cos(angle) * radius, pos.y + math.sin(angle) * radius))
        pygame.draw.polygon(surface, tint(self.color, 0.92), points)
        pygame.draw.circle(surface, (255, 255, 255), (int(pos.x), int(pos.y)), max(1, int(size * 0.34)))
        if pulse > 0.7:
            blit_ring(surface, pos, size * 2.5, self.color, int(45 * life_fade), 1)


class Pearl:
    def __init__(self, pos: pygame.Vector2) -> None:
        self.pos = pygame.Vector2(pos)
        self.anchor = self.pos.copy()
        self.phase = random.random() * math.tau
        self.reveal = 0.0
        self.age = 0.0
        self.alive = True
        self.radius = 11.0

    def update(self, dt: float, t: float) -> None:
        self.age += dt
        self.reveal = max(0.0, self.reveal - dt)
        self.pos = self.anchor + pygame.Vector2(
            math.sin(t * 0.6 + self.phase) * 10, math.sin(t * 1.1 + self.phase) * 8
        )

    def reveal_for(self, seconds: float) -> None:
        self.reveal = max(self.reveal, seconds)

    def draw(self, surface: pygame.Surface, t: float) -> None:
        pulse = 0.5 + 0.5 * math.sin(t * 1.8 + self.phase)
        if self.reveal <= 0:
            glint = max(0.0, math.sin(self.age * 1.65 + self.phase)) ** 12
            if glint < 0.2:
                return
            blit_glow(surface, self.pos, 16, GOLD, int(45 * glint))
            pygame.draw.circle(surface, (255, 236, 185), self.pos, 1)
            return
        blit_glow(surface, self.pos, 64 + pulse * 14, GOLD, 73)
        blit_glow(surface, self.pos, 27, (255, 244, 206), 120)
        for i in range(2):
            radius = 19 + i * 8 + pulse * 3
            blit_ring(surface, self.pos, radius, (255, 221, 148), 80 - i * 20, 1)
        pygame.draw.circle(surface, (255, 238, 194), self.pos, 8.5)
        pygame.draw.circle(surface, (255, 255, 247), self.pos + pygame.Vector2(-2, -2), 3.2)
        for i in range(4):
            angle = t * 0.5 + i * math.pi / 2
            p = self.pos + pygame.Vector2(math.cos(angle), math.sin(angle) * 0.7) * 28
            pygame.draw.circle(surface, (255, 230, 168), p, 1)


class Urchin:
    def __init__(self, pos: pygame.Vector2, seed: int) -> None:
        self.pos = pygame.Vector2(pos)
        self.seed = seed
        rng = random.Random(seed)
        self.spikes = [(rng.uniform(0, math.tau), rng.uniform(13, 28)) for _ in range(11)]
        self.phase = rng.uniform(0, math.tau)
        self.reveal = 0.0
        self.alive = True
        self.radius = 22.0

    def update(self, dt: float) -> None:
        self.reveal = max(0.0, self.reveal - dt)

    def reveal_for(self, seconds: float) -> None:
        self.reveal = max(self.reveal, seconds)

    def draw(self, surface: pygame.Surface, t: float, player_pos: pygame.Vector2) -> None:
        distance = self.pos.distance_to(player_pos)
        near = 1.0 - smoothstep(80, 185, distance)
        pulse = 0.5 + 0.5 * math.sin(t * 2.2 + self.phase)
        revealed = self.reveal > 0
        strength = 1.0 if revealed else 0.16 + near * 0.36
        core = lerp_color((31, 23, 46), (129, 82, 160), strength)
        tip = lerp_color((42, 32, 49), (215, 151, 255), min(1.0, strength + 0.2))
        if strength < 0.38 and not revealed and int(t * 2.4 + self.phase) % 7 != 0:
            tip = tint(tip, 0.66)
        if revealed:
            blit_glow(surface, self.pos, 50 + pulse * 9, (161, 106, 218), 55)
            blit_ring(surface, self.pos, 34 + pulse * 3, (255, 144, 167), 92, 1)
        elif near > 0.05:
            blit_glow(surface, self.pos, 26, (94, 50, 133), int(30 * near))
        for angle, length in self.spikes:
            wobble = math.sin(t * 1.4 + self.phase + angle) * 1.5
            start = self.pos + pygame.Vector2(math.cos(angle), math.sin(angle)) * 9
            end = self.pos + pygame.Vector2(
                math.cos(angle), math.sin(angle)
            ) * (length + wobble)
            pygame.draw.line(surface, tip, start, end, 2 if revealed else 1)
            if revealed:
                pygame.draw.circle(surface, (232, 190, 255), end, 1 + (0.5 + pulse * 0.5))
        pygame.draw.circle(surface, core, self.pos, 12)
        pygame.draw.circle(surface, tip, self.pos, 12, 1)
        pygame.draw.circle(surface, (10, 9, 18), self.pos, 7)
        for i in range(3):
            angle = t * 0.35 + i * math.tau / 3 + self.phase
            inner = self.pos + pygame.Vector2(math.cos(angle), math.sin(angle)) * 4
            pygame.draw.circle(surface, tint(tip, 0.75), inner, 1)


# ---------------------------------------------------------------------------
# The Listener: a predator that learns where you will be
# ---------------------------------------------------------------------------
class Predator:
    def __init__(self) -> None:
        self.pos = pygame.Vector2(GAME_W + 140, 260)
        self.vel = pygame.Vector2(0, 0)
        self.heading = math.pi
        self.active = False
        self.state = "dormant"
        self.timer = 0.0
        self.locked_target = pygame.Vector2(GAME_W / 2, GAME_H / 2)
        self.hunts = 0
        self.anger = 0
        self.phase = random.random() * math.tau
        self.lure_angle = 0.0
        self.hit_done = False
        self.state_time = 0.0
        self.speed = 0.0
        self.trail: deque[pygame.Vector2] = deque(maxlen=24)
        self.activation_flash = 0.0

    def activate(self, player_pos: pygame.Vector2) -> None:
        self.active = True
        side = -1 if player_pos.x > GAME_W / 2 else 1
        self.pos = pygame.Vector2(
            -120 if side > 0 else GAME_W + 120,
            clamp(player_pos.y + random.uniform(-120, 120), 150, GAME_H - 220),
        )
        self.state = "stalk"
        self.timer = 2.0
        self.state_time = 0.0
        self.activation_flash = 2.2
        self.hit_done = False
        self.heading = 0 if side > 0 else math.pi
        self.vel = pygame.Vector2(150 if side > 0 else -150, 0)

    def _enter_state(self, state: str, duration: float) -> None:
        self.state = state
        self.timer = duration
        self.state_time = 0.0

    def update(
        self, dt: float, t: float, player_pos: pygame.Vector2, player_vel: pygame.Vector2
    ) -> str | None:
        if not self.active:
            return None
        event: str | None = None
        self.timer -= dt
        self.state_time += dt
        self.activation_flash = max(0.0, self.activation_flash - dt)
        self.lure_angle += dt * (1.8 if self.state != "dash" else 7.0)

        if self.state == "stalk":
            orbit = player_pos + pygame.Vector2(
                math.cos(t * 0.52 + self.phase) * 260,
                math.sin(t * 0.52 + self.phase) * 150,
            )
            desired = orbit - self.pos
            self.vel += (desired * 1.25 - self.vel * 1.8) * dt
            if self.timer <= 0:
                self.hunts += 1
                lead = 0.24 + min(0.50, self.hunts * 0.075)
                self.locked_target = player_pos + player_vel * lead
                self.locked_target.x = clamp(self.locked_target.x, PLAY_BOUNDS.left + 20, PLAY_BOUNDS.right - 20)
                self.locked_target.y = clamp(self.locked_target.y, PLAY_BOUNDS.top + 20, PLAY_BOUNDS.bottom - 20)
                self._enter_state("telegraph", 1.12)
                event = "telegraph"
        elif self.state == "telegraph":
            desired = self.locked_target - self.pos
            if desired.length_squared() > 0:
                self.vel += (desired.normalize() * 60 - self.vel) * dt * 1.4
            if self.timer <= 0:
                self.hit_done = False
                self._enter_state("dash", 0.9)
                self.speed = 760 + min(170, self.hunts * 13)
                self.trail.clear()
                event = "dash"
        elif self.state == "dash":
            direction = self.locked_target - self.pos
            if direction.length_squared() > 1:
                self.vel = direction.normalize() * self.speed
            else:
                self.vel = pygame.Vector2(math.cos(self.heading), math.sin(self.heading)) * self.speed
            self.trail.append(self.pos.copy())
            if self.timer <= 0:
                self._enter_state("recover", 1.35)
        elif self.state == "recover":
            away = self.pos - player_pos
            if away.length_squared() > 1:
                self.vel += ((away.normalize() * 120) - self.vel) * dt * 1.6
            if self.timer <= 0:
                self._enter_state("stalk", max(1.15, 2.55 - self.anger * 0.16))
        elif self.state == "stunned":
            self.vel *= max(0.0, 1.0 - dt * 2.0)
            if self.timer <= 0:
                self._enter_state("recover", 1.1)
                self.anger = max(0, self.anger - 1)

        self.pos += self.vel * dt
        if self.vel.length() > 18:
            self.heading = angle_lerp(self.heading, math.atan2(self.vel.y, self.vel.x), min(1.0, dt * 4.2))
        self.pos.x = clamp(self.pos.x, -180, GAME_W + 180)
        self.pos.y = clamp(self.pos.y, 90, GAME_H - 100)
        return event

    def ping(self, distance: float) -> str:
        """Sonar can repel it, but only if it is close enough to hear."""
        if not self.active:
            return ""
        self.anger += 1
        if distance <= 545 and self.state in {"stalk", "telegraph", "dash", "recover"}:
            self._enter_state("stunned", 2.45)
            self.hit_done = True
            return "stunned"
        if self.state == "stalk":
            self.timer = min(self.timer, 1.05)
        return "alerted"

    def bite(self) -> None:
        self._enter_state("stunned", 1.55)
        self.hit_done = True

    @property
    def hit_radius(self) -> float:
        return 38.0

    def draw(self, surface: pygame.Surface, t: float) -> None:
        if not self.active:
            return
        # Predictor reticle.  Making its thought visible turns a "cheap"
        # homing attack into a fair, readable duel.
        if self.state == "telegraph":
            target = self.locked_target
            pulse = 0.5 + 0.5 * math.sin(t * 18)
            fade = 1.0 - clamp(self.timer / 1.12, 0, 1)
            for offset in (0, 3):
                blit_ring(surface, target, 19 + fade * 12 + offset, (255, 106, 115), 60 + int(65 * pulse), 1)
            pygame.draw.line(
                surface, (157, 58, 72), self.pos, target, 1
            )
            for i in range(1, 7):
                p = self.pos.lerp(target, i / 7)
                pygame.draw.circle(surface, (255, 132, 132), p, 1)
            for angle in range(0, 360, 90):
                rad = math.radians(angle + 45)
                p = target + pygame.Vector2(math.cos(rad), math.sin(rad)) * 26
                pygame.draw.circle(surface, (255, 134, 130), p, 1)

        if self.state == "dash":
            for index, point in enumerate(self.trail):
                alpha = int(80 * (index / max(1, len(self.trail) - 1)))
                blit_glow(surface, point, 26, (255, 80, 96), alpha)
            for i in range(5):
                p = self.pos - pygame.Vector2(math.cos(self.heading), math.sin(self.heading)) * (18 + i * 12)
                offset = pygame.Vector2(-math.sin(self.heading), math.cos(self.heading)) * math.sin(t * 15 + i) * (4 + i)
                pygame.draw.line(
                    surface,
                    (127, 52, 64),
                    p + offset,
                    p - pygame.Vector2(math.cos(self.heading), math.sin(self.heading)) * 18,
                    1,
                )

        forward = pygame.Vector2(math.cos(self.heading), math.sin(self.heading))
        side = pygame.Vector2(-forward.y, forward.x)
        jaw_open = 1.0 if self.state == "dash" else 0.35
        tail_swing = math.sin(t * 3.4 + self.phase) * 12

        def world(points: list[tuple[float, float]]) -> list[pygame.Vector2]:
            return [self.pos + forward * x + side * y for x, y in points]

        if self.state == "stunned":
            blit_glow(surface, self.pos, 100, (91, 218, 255), 44)
            for i in range(4):
                start = self.pos + side * (-24 + i * 15) + forward * 8
                pts = [
                    start + forward * (math.sin(t * 7 + i) * 5),
                    start + forward * 12 + side * 8,
                    start + forward * 2 + side * 16,
                ]
                pygame.draw.lines(surface, (189, 246, 255), False, pts, 1)
        else:
            blit_glow(surface, self.pos, 100, (120, 31, 51), 24)

        # Tail and fins behind the silhouette.
        tail = world(
            [
                (-70, -4),
                (-105, -28 + tail_swing),
                (-94, 2),
                (-111, 31 + tail_swing),
                (-68, 7),
            ]
        )
        pygame.draw.polygon(surface, (6, 12, 18), tail)
        pygame.draw.lines(surface, (44, 29, 39), False, tail, 1)
        dorsal = world([(-42, -22), (-30, -50), (-4, -33), (18, -25)])
        pygame.draw.polygon(surface, (7, 16, 20), dorsal)
        body = world(
            [
                (58, 0),
                (43, -20),
                (18, -31),
                (-13, -29),
                (-44, -19),
                (-65, -8),
                (-76, 0),
                (-65, 8),
                (-42, 20),
                (-11, 29),
                (20, 31),
                (44, 20),
            ]
        )
        pygame.draw.polygon(surface, (5, 12, 17), body)
        pygame.draw.lines(surface, (76, 83, 78), True, body, 1)
        # A faint bioluminescent rim helps in the dark without lighting up the
        # whole silhouette.
        pygame.draw.lines(surface, (70, 120, 112), False, body[:5], 1)
        gill = world([(11, -20), (3, -4), (13, 17)])
        pygame.draw.lines(surface, (42, 52, 49), False, gill, 1)

        jaw_y = 11 + jaw_open * 9
        jaw = world([(54, 3), (32, jaw_y), (14, jaw_y + 6), (2, jaw_y)])
        pygame.draw.lines(surface, (142, 66, 75), False, jaw, 1)
        for i in range(4):
            x = 37 - i * 8
            tooth_top = self.pos + forward * x + side * (5 + i * 0.5)
            tooth_bottom = self.pos + forward * (x + 2) + side * (5 + i * 0.5 + 4)
            tri = [tooth_top, tooth_bottom, self.pos + forward * (x + 5) + side * (5 + i * 0.5)]
            pygame.draw.polygon(surface, (175, 177, 154), tri)

        eye = self.pos + forward * 34 + side * -10
        eye_color = (255, 83, 92) if self.state in {"telegraph", "dash"} else (132, 48, 48)
        blit_glow(surface, eye, 22, eye_color, int(80 + 50 * (0.5 + 0.5 * math.sin(t * 4.0))))
        pygame.draw.circle(surface, eye_color, eye, 4)
        pygame.draw.circle(surface, (255, 210, 196), eye + pygame.Vector2(-1, -1), 1)
        second = self.pos + forward * 20 + side * -14
        pygame.draw.circle(surface, (71, 24, 30), second, 2)

        # Angler lure.
        base = self.pos + forward * 45 + side * -18
        wobble = math.sin(self.lure_angle) * 12
        lure = base + forward * (12 + math.cos(self.lure_angle * 0.7) * 5) + side * (-40 + wobble)
        mid = base + forward * 4 + side * -20
        pygame.draw.lines(surface, (44, 34, 35), False, [base, mid, lure], 1)
        lure_color = GOLD if self.state != "stunned" else (142, 238, 255)
        blit_glow(surface, lure, 45 + math.sin(t * 3 + self.phase) * 6, lure_color, 80)
        blit_glow(surface, lure, 12, (255, 255, 241), 170)
        pygame.draw.circle(surface, (255, 248, 211), lure, 4)
        if self.activation_flash > 0:
            blit_ring(surface, self.pos, 40 + (2.2 - self.activation_flash) * 90, (255, 107, 105), 80, 1)


# ---------------------------------------------------------------------------
# Effects
# ---------------------------------------------------------------------------
@dataclass
class Particle:
    pos: pygame.Vector2
    vel: pygame.Vector2
    life: float
    max_life: float
    radius: float
    color: tuple[int, int, int]
    kind: str = "spark"
    drag: float = 1.0
    gravity: float = 0.0
    seed: float = 0.0


class ParticleSystem:
    def __init__(self) -> None:
        self.items: list[Particle] = []
        self.rng = random.Random(777)

    def clear(self) -> None:
        self.items.clear()

    def _limit(self) -> None:
        if len(self.items) > 320:
            del self.items[: len(self.items) - 320]

    def burst(
        self,
        pos: pygame.Vector2,
        color: tuple[int, int, int],
        count: int = 14,
        speed: tuple[float, float] = (35, 150),
        radius: tuple[float, float] = (1.2, 4.0),
        life: tuple[float, float] = (0.35, 0.95),
        kind: str = "spark",
    ) -> None:
        for _ in range(count):
            angle = self.rng.uniform(0, math.tau)
            vel = pygame.Vector2(math.cos(angle), math.sin(angle)) * self.rng.uniform(*speed)
            life_span = self.rng.uniform(*life)
            self.items.append(
                Particle(
                    pos=pygame.Vector2(pos) + pygame.Vector2(self.rng.uniform(-4, 4), self.rng.uniform(-4, 4)),
                    vel=vel,
                    life=life_span,
                    max_life=life_span,
                    radius=self.rng.uniform(*radius),
                    color=color,
                    kind=kind,
                    drag=self.rng.uniform(1.5, 3.4),
                    gravity=self.rng.uniform(-9, 5),
                    seed=self.rng.random() * math.tau,
                )
            )
        self._limit()

    def trail_bubble(self, pos: pygame.Vector2, color: tuple[int, int, int]) -> None:
        life_span = self.rng.uniform(0.4, 0.9)
        self.items.append(
            Particle(
                pos=pygame.Vector2(pos) + pygame.Vector2(self.rng.uniform(-8, 8), self.rng.uniform(-4, 4)),
                vel=pygame.Vector2(self.rng.uniform(-12, 12), self.rng.uniform(-38, -14)),
                life=life_span,
                max_life=life_span,
                radius=self.rng.uniform(0.8, 2.2),
                color=color,
                kind="bubble",
                drag=1.0,
                gravity=-4,
                seed=self.rng.random() * math.tau,
            )
        )
        self._limit()

    def ring(self, pos: pygame.Vector2, color: tuple[int, int, int], radius: float = 60) -> None:
        self.items.append(
            Particle(
                pos=pygame.Vector2(pos),
                vel=pygame.Vector2(),
                life=0.55,
                max_life=0.55,
                radius=radius,
                color=color,
                kind="ring",
                drag=1,
                gravity=0,
            )
        )

    def update(self, dt: float) -> None:
        alive: list[Particle] = []
        for p in self.items:
            p.life -= dt
            if p.life <= 0:
                continue
            p.pos += p.vel * dt
            p.vel *= max(0.0, 1.0 - p.drag * dt)
            p.vel.y += p.gravity * dt
            alive.append(p)
        self.items = alive

    def draw(self, surface: pygame.Surface) -> None:
        for p in self.items:
            k = clamp(p.life / p.max_life, 0, 1)
            if p.kind == "ring":
                progress = 1.0 - k
                blit_ring(surface, p.pos, p.radius * (0.25 + 0.75 * progress), p.color, int(120 * k), 1)
                continue
            if p.kind == "bubble":
                glow = lerp_color(p.color, WHITE, 0.4)
                blit_glow(surface, p.pos, p.radius * 3.2, glow, int(38 * k))
                pygame.draw.circle(surface, tint(glow, 0.65), p.pos, max(1, int(p.radius)), 1)
                continue
            color = lerp_color(p.color, WHITE, 0.3 * k)
            blit_glow(surface, p.pos, p.radius * 4.5, color, int(65 * k))
            pygame.draw.circle(
                surface,
                tint(color, 0.6 + 0.4 * k),
                (int(p.pos.x), int(p.pos.y)),
                max(1, int(p.radius * (0.55 + k * 0.6))),
            )


class SonarPulse:
    def __init__(
        self,
        pos: pygame.Vector2,
        strength: float = 1.0,
        color: tuple[int, int, int] = (96, 250, 225),
        accent: tuple[int, int, int] = (184, 255, 246),
    ) -> None:
        self.pos = pygame.Vector2(pos)
        self.age = 0.0
        self.duration = 1.15
        self.max_radius = 660 * strength
        self.alive = True
        self.color = color
        self.accent = accent

    def update(self, dt: float) -> None:
        self.age += dt
        if self.age >= self.duration:
            self.alive = False

    def draw(self, surface: pygame.Surface, t: float) -> None:
        progress = clamp(self.age / self.duration, 0, 1)
        eased = 1.0 - (1.0 - progress) ** 3
        radius = 25 + eased * self.max_radius
        alpha = int(155 * (1.0 - progress) ** 1.5)
        if alpha <= 0:
            return
        blit_ring(surface, self.pos, radius, self.color, alpha, 2)
        blit_ring(surface, self.pos, max(1, radius * 0.82), self.accent, int(alpha * 0.48), 1)
        blit_ring(surface, self.pos, max(1, radius * 1.15), tint(self.color, 0.8), int(alpha * 0.22), 1)
        if progress < 0.2:
            blit_glow(
                surface,
                self.pos,
                90 + progress * 160,
                self.accent,
                int(100 * (1.0 - progress / 0.2)),
            )
        for i in range(6):
            angle = t * 0.6 + i * math.tau / 6
            p = self.pos + pygame.Vector2(math.cos(angle), math.sin(angle)) * radius
            blit_glow(surface, p, 7, lerp_color(self.accent, WHITE, 0.25), int(alpha * 0.65))


@dataclass
class FloatingText:
    text: str
    pos: pygame.Vector2
    color: tuple[int, int, int]
    life: float = 1.2
    max_life: float = 1.2
    size: int = 21
    big: bool = False

    def update(self, dt: float) -> None:
        self.life -= dt
        self.pos.y -= 26 * dt

    @property
    def dead(self) -> bool:
        return self.life <= 0

    def draw(self, surface: pygame.Surface, fonts) -> None:
        k = clamp(self.life / self.max_life, 0, 1)
        alpha = int(255 * min(1.0, k * 2.2))
        font = fonts.get(self.size, bold=self.big)
        draw_text(
            surface,
            self.text,
            font,
            self.color,
            self.pos,
            anchor="center",
            alpha=alpha,
            shadow=True,
        )
