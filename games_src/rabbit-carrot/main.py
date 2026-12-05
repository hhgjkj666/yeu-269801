import pygame
import math
import asyncio

# 网页版（pygbag）：只初始化显示和字体。全量 pygame.init() 会顺带初始化音频，
# 浏览器里会把 SDL 视频驱动抢掉，紧接着的 set_mode 就报 "video driver ... no displays"。
pygame.display.init()
pygame.font.init()
WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("兔子和胡萝卜")
clock = pygame.time.Clock()

# 兔子位置（固定在画面中心）
rabbit_x = WIDTH // 2
rabbit_y = HEIGHT // 2

# 胡萝卜参数
carrot_x = rabbit_x
carrot_y = rabbit_y
speed = 3.5
wave_time = 0

running = True

async def _pygbag_loop():
    global carrot_x, carrot_y, running, wave_time
    while running:
        screen.fill((135, 206, 235))  # 浅蓝天背景

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        mx, my = pygame.mouse.get_pos()
        # 胡萝卜朝向鼠标移动
        dx = mx - carrot_x
        dy = my - carrot_y
        dist = math.hypot(dx, dy)
        if dist > 20:
            carrot_x += dx / dist * speed
            carrot_y += dy / dist * speed

        wave_time += 0.16
        angle_carrot = math.atan2(dy, dx)
        swing = math.sin(wave_time) * 8
        offset_x = -math.sin(angle_carrot) * swing
        offset_y = math.cos(angle_carrot) * swing
        draw_cx = carrot_x + offset_x
        draw_cy = carrot_y + offset_y

        # ========== 画胡萝卜 ==========
        carrot_len = 32
        c_end_x = draw_cx + math.cos(angle_carrot) * carrot_len
        c_end_y = draw_cy + math.sin(angle_carrot) * carrot_len
        pygame.draw.polygon(screen, (255, 120, 30), [
            (draw_cx, draw_cy),
            (c_end_x + math.sin(angle_carrot)*7, c_end_y - math.cos(angle_carrot)*7),
            (c_end_x - math.sin(angle_carrot)*7, c_end_y + math.cos(angle_carrot)*7)
        ])
        # 胡萝卜叶子
        leaf_x = draw_cx - math.cos(angle_carrot)*12
        leaf_y = draw_cy - math.sin(angle_carrot)*12
        pygame.draw.polygon(screen, (30, 160, 60), [
            (leaf_x, leaf_y),
            (leaf_x - math.sin(angle_carrot)*9, leaf_y + math.cos(angle_carrot)*9),
            (leaf_x + math.sin(angle_carrot)*9, leaf_y - math.cos(angle_carrot)*9)
        ])

        # ========== 兔子眼睛朝向胡萝卜 ==========
        eye_angle = math.atan2(carrot_y - rabbit_y, carrot_x - rabbit_x)
        left_eye_x = rabbit_x - 14
        left_eye_y = rabbit_y - 12
        l_pupil_x = left_eye_x + math.cos(eye_angle) * 4
        l_pupil_y = left_eye_y + math.sin(eye_angle) * 4
        right_eye_x = rabbit_x + 14
        right_eye_y = rabbit_y - 12
        r_pupil_x = right_eye_x + math.cos(eye_angle) * 4
        r_pupil_y = right_eye_y + math.sin(eye_angle) * 4

        # ========== 新版圆润兔子身体（先画身体，头在上面） ==========
        # 胖胖的圆形身体
        pygame.draw.circle(screen, (255,255,255), (rabbit_x, rabbit_y + 42), 34)
        # 小巧圆滚滚后腿
        pygame.draw.circle(screen, (255,255,255), (rabbit_x - 22, rabbit_y + 68), 14)
        pygame.draw.circle(screen, (255,255,255), (rabbit_x + 22, rabbit_y + 68), 14)
        # 蓬松小圆尾巴
        pygame.draw.circle(screen, (255,255,255), (rabbit_x - 36, rabbit_y + 38), 11)

        # 兔子头部
        pygame.draw.circle(screen, (255, 255, 255), (rabbit_x, rabbit_y), 42)
        # 长耳朵
        pygame.draw.ellipse(screen, (255,255,255), [rabbit_x-28, rabbit_y-75, 16, 48])
        pygame.draw.ellipse(screen, (255,180,200), [rabbit_x-25, rabbit_y-70, 10, 38])
        pygame.draw.ellipse(screen, (255,255,255), [rabbit_x+12, rabbit_y-75, 16, 48])
        pygame.draw.ellipse(screen, (255,180,200), [rabbit_x+15, rabbit_y-70, 10, 38])

        # 眼睛外圈白色
        pygame.draw.circle(screen, (255,255,255), (left_eye_x, left_eye_y), 11)
        pygame.draw.circle(screen, (255,255,255), (right_eye_x, right_eye_y), 11)
        # 黑色瞳孔
        pygame.draw.circle(screen, (0,0,0), (int(l_pupil_x), int(l_pupil_y)), 5)
        pygame.draw.circle(screen, (0,0,0), (int(r_pupil_x), int(r_pupil_y)), 5)
        # 小鼻子
        pygame.draw.circle(screen, (255,140,160), (rabbit_x, rabbit_y+8), 6)
        # 弯弯微笑嘴巴
        pygame.draw.arc(screen, (180,80,100), [rabbit_x-10, rabbit_y+10, 20, 12], 0.2*math.pi, 0.8*math.pi, 2)

        pygame.display.flip()
        clock.tick(60)
        await asyncio.sleep(0)

    pygame.quit()


asyncio.run(_pygbag_loop())
