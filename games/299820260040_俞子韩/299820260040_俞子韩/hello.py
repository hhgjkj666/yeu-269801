import pygame

pygame.init()
screen = pygame.display.set_mode((800, 600))
pygame.display.set_caption("hello")

# 图片文件名，注意：图片必须放在 pygame_demo 文件夹里面，和hello.py同目录
bg = pygame.image.load("bg.png").convert()
mouse_img = pygame.image.load("mouse.png").convert_alpha()

clock = pygame.time.Clock()
running = True

while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    x, y = pygame.mouse.get_pos()
    screen.blit(bg, (0, 0))
    screen.blit(mouse_img, (x, y))

    pygame.display.flip()
    clock.tick(60)

pygame.quit()