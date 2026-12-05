"""游戏入口：初始化 pygame，创建窗口，运行主循环"""
import sys
import pygame

from settings import SCREEN_WIDTH, SCREEN_HEIGHT, FPS
from assets import init_assets
from game import Game


def main():
    # 1. 初始化 pygame
    pygame.init()

    # 2. 创建窗口
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption("召唤神龙 - 收集七龙珠")
    clock = pygame.time.Clock()

    # 3. 初始化资源（字体等，必须在 pygame.init() 之后）
    init_assets()

    # 4. 创建游戏实例
    game = Game()

    # 5. 主循环
    running = True
    while running:
        running = game.handle_events()
        game.update()
        game.draw(screen)
        pygame.display.flip()
        clock.tick(FPS)

    # 6. 退出
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()