"""敌人类"""
import random
import math
import pygame
from settings import (
    MAP_WIDTH, MAP_HEIGHT,
    SCREEN_WIDTH, SCREEN_HEIGHT,
    BLACK, WHITE, ENEMY_DETECT_RANGE,
)


class Enemy:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.radius = 20
        self.speed = random.uniform(1.0, 2.0)
        self.angle = random.uniform(0, math.pi * 2)
        self.anim_timer = random.uniform(0, math.pi * 2)
        self.detect_range = ENEMY_DETECT_RANGE

    def get_rect(self):
        return pygame.Rect(self.x - self.radius, self.y - self.radius,
                           self.radius * 2, self.radius * 2)

    def update(self, player):
        self.anim_timer += 0.1
        dist = math.hypot(player.x - self.x, player.y - self.y)

        if dist < self.detect_range:
            angle = math.atan2(player.y - self.y, player.x - self.x)
            self.x += math.cos(angle) * self.speed
            self.y += math.sin(angle) * self.speed
        else:
            self.angle += random.uniform(-0.05, 0.05)
            self.x += math.cos(self.angle) * self.speed * 0.5
            self.y += math.sin(self.angle) * self.speed * 0.5

        self.x = max(self.radius, min(MAP_WIDTH - self.radius, self.x))
        self.y = max(self.radius, min(MAP_HEIGHT - self.radius, self.y))

    def draw(self, surface, camera):
        sx = self.x - camera.x
        sy = self.y - camera.y
        if (sx < -60 or sx > SCREEN_WIDTH + 60
                or sy < -60 or sy > SCREEN_HEIGHT + 60):
            return

        pulse = math.sin(self.anim_timer) * 3
        r = self.radius + pulse

        glow = pygame.Surface((int(r * 2 + 20), int(r * 2 + 20)), pygame.SRCALPHA)
        pygame.draw.circle(glow, (255, 0, 0, 60),
                           (int(r + 10), int(r + 10)), int(r + 10))
        surface.blit(glow, (sx - r - 10, sy - r - 10))

        pygame.draw.circle(surface, (200, 30, 30), (int(sx), int(sy)), int(r))
        pygame.draw.circle(surface, BLACK, (int(sx), int(sy)), int(r), 2)

        pygame.draw.circle(surface, WHITE, (int(sx - 6), int(sy - 4)), 5)
        pygame.draw.circle(surface, WHITE, (int(sx + 6), int(sy - 4)), 5)
        pygame.draw.circle(surface, BLACK, (int(sx - 6), int(sy - 4)), 2)
        pygame.draw.circle(surface, BLACK, (int(sx + 6), int(sy - 4)), 2)