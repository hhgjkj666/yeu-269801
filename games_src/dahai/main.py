import pygame
import sys
import asyncio

# 初始化
pygame.init()

# 窗口尺寸
WIDTH, HEIGHT = 640, 480
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("图片悬停换指针")

CURSOR_SIZE = 64

# 加载图片
try:
    main_img = pygame.image.load("IMG_7915.JPG").convert_alpha()
    cursor_img = pygame.image.load("IMG_7917.JPG").convert_alpha()
except pygame.error as e:
    print("图片加载失败，请确认 IMG_7915.JPG 和 IMG_7917.JPG 在当前目录下：", e)
    pygame.quit()
    sys.exit()

# ===== 关键：把光标图片缩小到 32x32 =====
cursor_img = pygame.transform.smoothscale(cursor_img, (CURSOR_SIZE, CURSOR_SIZE))

# 主图片居中显示（如果主图比窗口大，也顺便缩放一下，避免超出窗口）
# 若主图本来就合适，可删掉这两行
if main_img.get_width() > WIDTH or main_img.get_height() > HEIGHT:
    scale = min(WIDTH / main_img.get_width(), HEIGHT / main_img.get_height())
    new_size = (int(main_img.get_width() * scale), int(main_img.get_height() * scale))
    main_img = pygame.transform.smoothscale(main_img, new_size)

main_rect = main_img.get_rect(center=(WIDTH // 2, HEIGHT // 2))

# 把缩小后的图片做成自定义光标
custom_cursor = pygame.cursors.Cursor((0, 0), cursor_img)

# 默认系统箭头光标
default_cursor = pygame.cursors.Cursor(pygame.SYSTEM_CURSOR_ARROW)

# 记录当前是否已切换到自定义光标
is_custom = False

clock = pygame.time.Clock()


async def _pygbag_loop():
    global is_custom
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

        # 获取鼠标位置
        mouse_pos = pygame.mouse.get_pos()

        # 判断鼠标是否在主图片区域内
        if main_rect.collidepoint(mouse_pos):
            if not is_custom:
                pygame.mouse.set_cursor(custom_cursor)
                is_custom = True
        else:
            if is_custom:
                pygame.mouse.set_cursor(default_cursor)
                is_custom = False

        # 绘制
        screen.fill((240, 240, 240))          # 背景色
        screen.blit(main_img, main_rect)      # 绘制主图片

        pygame.display.flip()
        clock.tick(60)
        await asyncio.sleep(0)


asyncio.run(_pygbag_loop())
