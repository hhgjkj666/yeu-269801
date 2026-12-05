"""神秘桌宠（网页版重写）

原版是 PyQt5 的无边框透明置顶窗口：一颗金黄色的小团子待在屏幕底部，
眼睛一直盯着鼠标，被点会弹跳，被拖会甩出去再落地，落地时有挤压回弹。

浏览器里做不了「透明置顶窗口」，所以把「屏幕」换成画布：
· 小团子有重力，会落地、挤压、回弹
· 眼睛和瞳孔跟着鼠标转（这是原版最有辨识度的地方，保留）
· 点一下 → 弹起来翻个身；拖动 → 跟着鼠标，松手甩出去
· 待机久了会打哈欠（闭眼 + 小气泡）

主循环 async，每帧 await asyncio.sleep(0)。
"""

import asyncio
import math
import random
import pygame

WIDTH, HEIGHT = 960, 600
GROUND = HEIGHT - 90
GOLD = (255, 215, 0)
GOLD_EDGE = (200, 160, 0)
CHEEK = (255, 168, 128)
BG_TOP = (24, 26, 44)
BG_BOTTOM = (46, 42, 74)


class Pet:
    def __init__(self):
        self.x = WIDTH / 2
        self.y = GROUND - 90
        self.r = 90.0
        self.vy = 0.0
        self.squash = 1.0          # 1.0 = 圆形；落地时 >1（横向压扁）
        self.eye = pygame.Vector2(0, 0)
        self.dragging = False
        self.boredom = 0.0
        self.yawn = 0.0
        self.blink = 0.0

    def update(self, dt, mouse, events):
        pressed = pygame.mouse.get_pressed()
        mx, my = mouse
        dist = math.hypot(mx - self.x, my - self.y)

        for e in events:
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and dist < self.r:
                self.dragging = True
                self.vy = 0
            elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                if self.dragging:
                    self.dragging = False
                    self.vy = -abs(mx - self.x) * 2 - 120   # 甩一下

        if self.dragging:
            self.x, self.y = mx, my
            self.squash += (1.06 - self.squash) * 0.3
            self.boredom = 0
        else:
            # 重力 + 落地
            self.vy += 1800 * dt
            self.y += self.vy * dt
            if self.y > GROUND - self.r * 0.85:
                self.y = GROUND - self.r * 0.85
                if abs(self.vy) > 120:
                    self.squash = 1.0 + min(0.45, abs(self.vy) / 2200)
                self.vy = -self.vy * 0.42
                if abs(self.vy) < 60:
                    self.vy = 0
            self.squash += (1.0 - self.squash) * 0.18
            if pressed[0] and dist < self.r * 3:
                self.boredom = 0

        # 眼睛看向鼠标（限制在眼眶内）
        eye_cap = self.r * 0.22
        v = pygame.Vector2(mx - self.x, my - self.y)
        if v.length_squared() > 1:
            v.scale_to_length(min(eye_cap, v.length() / 14))
        self.eye += (v - self.eye) * 0.15

        self.boredom += dt
        if self.boredom > 6:
            self.yawn = min(1.0, self.yawn + dt * 0.8)
        else:
            self.yawn = max(0.0, self.yawn - dt * 2)
        self.blink = max(0.0, self.blink - dt * 3)
        if random.random() < dt * 0.35:
            self.blink = 1.0

    def draw(self, screen):
        w = self.r * self.squash
        h = self.r / self.squash
        # 影子
        shadow_w = w * (1.0 - min(0.35, (GROUND - self.y) / 900))
        shadow = pygame.Surface((int(shadow_w * 2), 46), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 90), shadow.get_rect())
        screen.blit(shadow, (self.x - shadow_w, GROUND - 22))

        # 身体
        rect = pygame.Rect(0, 0, int(w * 2), int(h * 2))
        rect.center = (int(self.x), int(self.y))
        pygame.draw.ellipse(screen, GOLD, rect)
        pygame.draw.ellipse(screen, GOLD_EDGE, rect, 5)

        # 腮红
        for sx in (-1, 1):
            pygame.draw.ellipse(screen, CHEEK,
                                (rect.centerx + sx * w * 0.62 - 14, rect.centery + h * 0.28, 28, 16))

        # 眼睛：打哈欠/眨眼时压扁成一条
        eye_w, eye_h = w * 0.34, h * 0.36 * (1 - 0.92 * max(self.blink, self.yawn))
        for sx in (-1, 1):
            cx = rect.centerx + sx * w * 0.36
            cy = rect.centery - h * 0.1
            eye_rect = pygame.Rect(0, 0, int(eye_w), int(max(4, eye_h)))
            eye_rect.center = (int(cx), int(cy))
            pygame.draw.ellipse(screen, (255, 255, 255), eye_rect)
            if eye_h > 10:
                pupil = pygame.Vector2(cx + self.eye.x * 1.4, cy + self.eye.y * 1.4)
                pygame.draw.circle(screen, (20, 20, 20), (int(pupil.x), int(pupil.y)), int(eye_w * 0.42))

        # 嘴（哈欠时张大）
        mouth_h = 10 + 26 * self.yawn
        pygame.draw.arc(screen, (120, 80, 20),
                        (rect.centerx - 16, rect.centery + h * 0.24, 32, mouth_h),
                        math.pi * 0.15, math.pi * 0.85, 3)

        if self.yawn > 0.3:
            font = pygame.font.SysFont("simhei", 22)
            screen.blit(font.render("呼——", True, (200, 200, 230)),
                        (rect.right + 6, rect.top + 10))


async def main():
    pygame.display.init()
    pygame.font.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("神秘桌宠")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("simhei", 18)
    pet = Pet()
    t = 0.0

    running = True
    while running:
        events = pygame.event.get()
        for e in events:
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                running = False
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if math.hypot(e.pos[0] - pet.x, e.pos[1] - pet.y) < pet.r and pet.vy == 0:
                    pet.vy = -520.0          # 单击：弹一下
                    pet.squash = 0.9

        mouse = pygame.mouse.get_pos()
        dt = min(clock.tick() / 1000.0, 0.05)
        t += dt
        pet.update(dt, mouse, events)

        # 背景：夜色渐变 + 地面
        for i in range(HEIGHT):
            k = i / HEIGHT
            color = (int(BG_TOP[0] + (BG_BOTTOM[0] - BG_TOP[0]) * k),
                     int(BG_TOP[1] + (BG_BOTTOM[1] - BG_TOP[1]) * k),
                     int(BG_TOP[2] + (BG_BOTTOM[2] - BG_TOP[2]) * k))
            pygame.draw.line(screen, color, (0, i), (WIDTH, i))
        pygame.draw.rect(screen, (58, 52, 88), (0, GROUND, WIDTH, HEIGHT - GROUND))
        pygame.draw.line(screen, (90, 84, 128), (0, GROUND), (WIDTH, GROUND), 2)

        pet.draw(screen)
        screen.blit(font.render("单击弹跳 · 按住拖动 · 松手甩出去 · Esc 退出", True, (150, 150, 190)),
                    (24, 20))

        pygame.display.flip()
        await asyncio.sleep(0)
        clock.tick(60)

    pygame.quit()


asyncio.run(main())
