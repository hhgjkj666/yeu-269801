import pygame
from settings import *


class Inventory:
    def __init__(self, player, toggle_inventory):
        self.player = player
        self.toggle_inventory = toggle_inventory
        self.display_surface = pygame.display.get_surface()
        self.font = pygame.font.Font('../font/LycheeSoda.ttf', 30)
        self.x_font = pygame.font.Font('../font/LycheeSoda.ttf', 35)

        self.width = 380
        self.space = 10
        self.padding = 8

        # 关闭按钮
        self.close_btn_rect = pygame.Rect(0, 0, 35, 35)

    def check_click(self, mouse_pos):
        """检测鼠标点击关闭按钮"""
        if self.close_btn_rect.collidepoint(mouse_pos):
            self.toggle_inventory()

    def draw_close_button(self):
        """绘制X关闭按钮"""
        pygame.draw.rect(self.display_surface, (220, 220, 220), self.close_btn_rect, 0, 6)
        pygame.draw.rect(self.display_surface, 'black', self.close_btn_rect, 2, 6)
        x_surf = self.x_font.render("X", True, (180, 0, 0))
        x_rect = x_surf.get_rect(center=self.close_btn_rect.center)
        self.display_surface.blit(x_surf, x_rect)

    def display_items(self):
        # 每一帧实时拿最新种子列表，名字和数量一一对应
        seed_keys = list(self.player.seed_inventory.keys())
        amount_list = [self.player.seed_inventory[k] for k in seed_keys]

        # 单行高度
        line_height = self.font.size("test")[1] + self.padding * 2
        # 种子区域总高度（只算种子行）
        seed_area_height = len(seed_keys) * line_height + (len(seed_keys) - 1) * self.space
        # 金钱行高度
        money_line_height = self.font.size("test")[1] + self.padding * 2
        # 整个背包总高度 = 种子高度 + 间隔 + 金钱行高度
        total_height = seed_area_height + self.space + money_line_height

        menu_top = SCREEN_HEIGHT / 2 - total_height / 2
        main_rect = pygame.Rect(
            SCREEN_WIDTH / 2 - self.width / 2,
            menu_top,
            self.width,
            total_height
        )

        # ========= 设置关闭按钮位置【弹窗框内部右上角】 =========
        # 后面的数字可以调：右边偏移 -5，顶部偏移 +5，数值越小越靠右
        self.close_btn_rect.topleft = (
            main_rect.right - self.close_btn_rect.width,
            main_rect.top - self.close_btn_rect.height
        )

        # 绘制每一行种子
        for idx, seed_name in enumerate(seed_keys):
            top = main_rect.top + idx * (line_height + self.space)
            bg_rect = pygame.Rect(main_rect.left, top, self.width, line_height)
            pygame.draw.rect(self.display_surface, 'white', bg_rect, 0, 4)

            # 种子名字
            text_surf = self.font.render(seed_name, False, 'Black')
            text_rect = text_surf.get_rect(midleft=(main_rect.left + 20, bg_rect.centery))
            self.display_surface.blit(text_surf, text_rect)

            # 种子数量
            amount = amount_list[idx]
            amount_surf = self.font.render(str(amount), False, 'Black')
            amount_rect = amount_surf.get_rect(midright=(main_rect.right - 20, bg_rect.centery))
            self.display_surface.blit(amount_surf, amount_rect)

        # ========== 金钱行 ==========
        money_top = main_rect.top + seed_area_height + self.space
        money_text = f'Money: ${self.player.money}'
        money_surf = self.font.render(money_text, False, 'Black')
        money_bg = pygame.Rect(main_rect.left, money_top, self.width, money_line_height)
        pygame.draw.rect(self.display_surface, 'white', money_bg, 0, 4)
        money_rect = money_surf.get_rect(center=money_bg.center)
        self.display_surface.blit(money_surf, money_rect)

        # 绘制关闭X按钮
        self.draw_close_button()

    def update(self):
        self.display_items()
