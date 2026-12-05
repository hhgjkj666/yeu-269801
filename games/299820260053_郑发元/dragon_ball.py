"""龙珠类"""
import random
import math
import pygame
from settings import (
    SCREEN_WIDTH, SCREEN_HEIGHT,
    WHITE, RED, DRAGON_BALL_RADIUS
)


class DragonBall:
    def __init__(self, x, y, stars, color):
        self.x = x
        self.y = y
        self.stars = stars
        self.color = color
        self.radius = DRAGON_BALL_RADIUS
        self.collected = False
        self.float_offset = random.uniform(0, math.pi * 2)

    def update(self):
        self.float_offset += 0.05

    def get_world_rect(self):
        return pygame.Rect(self.x - self.radius, self.y - self.radius,
                           self.radius * 2, self.radius * 2)

    def draw(self, surface, camera):
        if self.collected:
            return

        offset_y = math.sin(self.float_offset) * 5
        sx = self.x - camera.x
        sy = self.y + offset_y - camera.y

        # 视口裁剪
        if (sx < -60 or sx > SCREEN_WIDTH + 60
                or sy < -60 or sy > SCREEN_HEIGHT + 60):
            return

        # 光晕
        glow_size = self.radius + 14
        glow_surf = pygame.Surface((glow_size * 2, glow_size * 2), pygame.SRCALPHA)
        for r in range(glow_size, self.radius, -2):
            alpha = int(90 * (1 - (r - self.radius) /
                              (glow_size - self.radius + 1)))
            pygame.draw.circle(glow_surf, (*self.color, alpha),
                               (glow_size, glow_size), r)
        surface.blit(glow_surf, (sx - glow_size, sy - glow_size))

        # 主体
        pygame.draw.circle(surface, self.color, (int(sx), int(sy)), self.radius)
        pygame.draw.circle(surface, WHITE, (int(sx), int(sy)), self.radius, 2)

        # 星星
        for pos in self._star_positions():
            px = sx + pos[0] * (self.radius / 18)
            py = sy + pos[1] * (self.radius / 18)
            pygame.draw.circle(surface, RED, (int(px), int(py)), 5)

    def _star_positions(self):
        positions = {
            1: [(0, 0)],
            2: [(-7, -3), (7, 3)],
            3: [(-7, -5), (7, -5), (0, 6)],
            4: [(-7, -7), (7, -7), (-7, 7), (7, 7)],
            5: [(-7, -7), (7, -7), (0, 0), (-7, 7), (7, 7)],
            6: [(-7, -7), (7, -7), (-7, 0), (7, 0), (-7, 7), (7, 7)],
            7: [(-7, -7), (7, -7), (0, -5), (-7, 0), (7, 0), (-4, 7), (4, 7)],
        }
        return positions.get(self.stars, [(0, 0)])


def generate_ball_positions(count, margin=150, min_distance=200,
                            avoid_center_radius=300):
    """生成不重叠的龙珠位置"""
    from settings import MAP_WIDTH, MAP_HEIGHT
    positions = []
    cx, cy = MAP_WIDTH // 2, MAP_HEIGHT // 2

    for _ in range(count):
        for _ in range(200):
            x = random.randint(margin, MAP_WIDTH - margin)
            y = random.randint(margin, MAP_HEIGHT - margin)

            if math.hypot(x - cx, y - cy) < avoid_center_radius:
                continue

            valid = True
            for px, py in positions:
                if math.hypot(x - px, y - py) < min_distance:
                    valid = False
                    break
            if valid:
                positions.append((x, y))
                break
        else:
            positions.append((
                random.randint(margin, MAP_WIDTH - margin),
                random.randint(margin, MAP_HEIGHT - margin),
            ))
    return positions