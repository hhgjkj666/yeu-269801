import pygame
from pygame.locals import *
import sys

# ========== 初始化 Pygame ==========
pygame.init()

# ========== 创建窗口 ==========
screen = pygame.display.set_mode((640, 480))
pygame.display.set_caption("Hello, World!")

# ========== 加载图片 ==========
# 说明：
#   background.jpg —— 背景图片，建议尺寸 640x480
#   cursor.png     —— 鼠标光标图片，建议尺寸 80x80，且需要带透明通道
try:
    # 1. 加载背景，并强制缩放到 640x480
    background = pygame.image.load("background.jpg").convert()
    background = pygame.transform.scale(background, (640, 480)) # 新增这行

    # 2. 加载光标，并强制缩放到 50x50（你可以自己改数字）
    mouse_cursor = pygame.image.load("cursor.png").convert_alpha()
    mouse_cursor = pygame.transform.scale(mouse_cursor, (100, 100)) # 新增这行
except pygame.error as e:
    print("=" * 50)
    print("图片加载失败！错误信息：", e)
    print("请检查以下两点：")
    print("1. background.jpg 和 cursor.png 是否与代码文件在同一目录下？")
    print("2. 文件名的大小写是否完全一致？（例如 .JPG 和 .jpg 是不同的）")
    print("=" * 50)
    pygame.quit()
    sys.exit()

# ========== 隐藏系统默认光标 ==========
pygame.mouse.set_visible(False)

# ========== 游戏主循环 ==========
while True:
    # 1. 处理事件（退出）
    for event in pygame.event.get():
        if event.type == QUIT:
            pygame.quit()
            sys.exit()

    # 2. 绘制背景到坐标 (0, 0)
    screen.blit(background, (0, 0))

    # 3. 获取鼠标位置
    x, y = pygame.mouse.get_pos()

    # 4. 让光标图片居中显示（减去图片宽高的一半）
    x -= mouse_cursor.get_width() // 2
    y -= mouse_cursor.get_height() // 2

    # 5. 绘制光标图片
    screen.blit(mouse_cursor, (x, y))

    # 6. 更新屏幕显示
    pygame.display.update()