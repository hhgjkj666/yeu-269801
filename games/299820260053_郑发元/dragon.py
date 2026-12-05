"""神龙类"""
import math
import pygame
from settings import (
    SCREEN_WIDTH, BLACK, YELLOW, GREEN
)


class Dragon:
    def __init__(self):
        self.x = SCREEN_WIDTH // 2
        self.y = -200
        self.target_y = 200
        self.appeared = False
        self.anim_timer = 0

    def update(self):
        self.anim_timer += 0.05
        if self.y < self.target_y:
            self.y += 3
        else:
            self.appeared = True

    def draw(self, surface):
        px, py = self.x, self.y
        sway = math.sin(self.anim_timer) * 20

        # 龙身
        for i in range(12):
            seg_y = py + i * 25
            seg_x = px + math.sin(self.anim_timer + i * 0.5) * (15 + i * 2)
            seg_radius = 25 - i * 1.5
            if seg_radius > 0:
                color = ((0, 150 + i * 5, 0) if i % 2 == 0
                         else (0, 180 + i * 3, 0))
                pygame.draw.circle(surface, color,
                                   (int(seg_x), int(seg_y)), int(seg_radius))
                pygame.draw.circle(surface, (0, 100, 0),
                                   (int(seg_x), int(seg_y)), int(seg_radius), 2)

        head_x = px + sway
        head_y = py - 20

        # 龙角
        pygame.draw.polygon(surface, (200, 180, 50), [
            (head_x - 20, head_y - 20),
            (head_x - 30, head_y - 50),
            (head_x - 10, head_y - 30),
        ])
        pygame.draw.polygon(surface, (200, 180, 50), [
            (head_x + 20, head_y - 20),
            (head_x + 30, head_y - 50),
            (head_x + 10, head_y - 30),
        ])

        # 龙头
        pygame.draw.circle(surface, (0, 200, 0), (int(head_x), int(head_y)), 30)

        # 眼睛
        pygame.draw.circle(surface, YELLOW, (int(head_x - 12), int(head_y - 8)), 8)
        pygame.draw.circle(surface, YELLOW, (int(head_x + 12), int(head_y - 8)), 8)
        pygame.draw.circle(surface, BLACK, (int(head_x - 12), int(head_y - 8)), 4)
        pygame.draw.circle(surface, BLACK, (int(head_x + 12), int(head_y - 8)), 4)

        # 龙须
        pygame.draw.line(surface, (200, 180, 50),
                         (head_x - 15, head_y + 10),
                         (head_x - 40, head_y + 30), 3)
        pygame.draw.line(surface, (200, 180, 50),
                         (head_x + 15, head_y + 10),
                         (head_x + 40, head_y + 30), 3)

        # 龙嘴
        pygame.draw.arc(surface, BLACK,
                        (head_x - 15, head_y + 5, 30, 20), 0, math.pi, 3)