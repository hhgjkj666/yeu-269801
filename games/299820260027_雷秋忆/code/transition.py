import pygame
from settings import *

class Transition:
    def __init__(self, reset, player):
        # setup
        self.display_surface = pygame.display.get_surface()
        self.reset = reset
        self.player = player

        # overlay image
        self.image = pygame.Surface((SCREEN_WIDTH,SCREEN_HEIGHT))
        self.color = 255
        self.speed = -2

        # =========新增字幕相关=========
        # 使用Font加载本地ttf文件，不要SysFont！
        self.font = pygame.font.Font('../font/AGENCYR.TTF', 45)
        self.sleep_text = "It's getting dark, time to sleep~"
        self.text_surf = self.font.render(self.sleep_text, True, (255, 255, 255))
        self.text_rect = self.text_surf.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 120))
        # =============================

    def play(self):
        self.color += self.speed
        if self.color <= 0:
            self.speed *= -1
            self.color = 0
            self.reset()
        if self.color > 255:
            self.color = 255
            self.player.sleep = False
            self.speed = -2

        self.image.fill((self.color,self.color,self.color))
        self.display_surface.blit(self.image, (0,0), special_flags = pygame.BLEND_RGBA_MULT)

        # =========绘制字幕：只有正在sleep的时候绘制文字=========
        if self.player.sleep:
            self.display_surface.blit(self.text_surf, self.text_rect)
