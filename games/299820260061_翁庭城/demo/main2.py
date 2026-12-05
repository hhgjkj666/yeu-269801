import pygame
import sys

# 初始化 Pygame
pygame.init()

# 创建 640x480 的窗口
screen = pygame.display.set_mode((640, 480))
pygame.display.set_caption("鼠标悬停换图")

# 加载背景图片（第一张图）
background = pygame.image.load("1.jpg")
background = pygame.transform.scale(background, (640, 480))

# 加载光标图片（第二张图），并适当缩小一点，不然太大
cursor_img = pygame.image.load("2.jpg")
cursor_img = pygame.transform.scale(cursor_img, (80, 80))

# 隐藏系统默认鼠标
pygame.mouse.set_visible(False)

# 主循环
running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                running = False

    # 获取鼠标当前位置
    mouse_x, mouse_y = pygame.mouse.get_pos()

    # 先画背景图
    screen.blit(background, (0, 0))

    # 判断鼠标是否在窗口内（Pygame 里鼠标移出窗口时坐标可能为负或超出）
    if 0 <= mouse_x < 640 and 0 <= mouse_y < 480:
        # 在鼠标位置画第二张图（让图片中心对准鼠标）
        screen.blit(cursor_img, (mouse_x - 40, mouse_y - 40))

    # 更新屏幕
    pygame.display.flip()

pygame.quit()
sys.exit()