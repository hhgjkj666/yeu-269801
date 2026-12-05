"""网页版入口（给 pygbag 用）。

桌面版仍然是 `main.py`；网页版必须把主循环写成 async 并每帧让出控制权，
否则浏览器会卡死、什么都不显示。逻辑完全复用 game.py，没有改动原代码。

用法（在 pygbag 构建时指定本文件作为入口）：
    pygbag --build web_main.py
"""

import asyncio

import pygame

from assets import init_assets
from game import Game
from settings import FPS, SCREEN_HEIGHT, SCREEN_WIDTH


async def main() -> None:
    pygame.init()

    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption("召唤神龙 - 收集七龙珠")
    clock = pygame.time.Clock()

    init_assets()
    game = Game()

    running = True
    while running:
        running = game.handle_events()
        game.update()
        game.draw(screen)
        pygame.display.flip()
        clock.tick(FPS)
        # 关键：把控制权交还给浏览器，否则页面会卡死
        await asyncio.sleep(0)

    pygame.quit()


asyncio.run(main())
