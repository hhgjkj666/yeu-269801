"""粒子特效系统"""
import random
import math
import pygame
from settings import SCREEN_WIDTH, SCREEN_HEIGHT


class ParticleSystem:
    def __init__(self):
        self.particles = []

    def add_burst(self, x, y, color, count=15, speed_range=(2, 6)):
        """在指定位置生成爆发粒子"""
        for _ in range(count):
            angle = random.uniform(0, math.pi * 2)
            speed = random.uniform(*speed_range)
            self.particles.append({
                'x': x, 'y': y,
                'vx': math.cos(angle) * speed,
                'vy': math.sin(angle) * speed,
                'life': 1.0,
                'color': color,
                'size': random.randint(3, 8),
            })

    def update(self):
        for p in self.particles[:]:
            p['x'] += p['vx']
            p['y'] += p['vy']
            p['vy'] += 0.15
            p['life'] -= 0.02
            if p['life'] <= 0:
                self.particles.remove(p)

    def draw(self, surface, camera):
        for p in self.particles:
            alpha = int(255 * p['life'])
            color = (*p['color'][:3], alpha)
            size = int(p['size'] * p['life'])
            if size > 0:
                surf = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
                pygame.draw.circle(surf, color, (size, size), size)
                surface.blit(surf, (p['x'] - camera.x - size,
                                    p['y'] - camera.y - size))

    def clear(self):
        self.particles.clear()