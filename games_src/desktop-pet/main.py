"""桌面宠物（网页版重写）

原版（柯荣斌 299820260048）是 PyQt5 无边框置顶窗口里的一只桌宠，状态机：
IDLE 发呆 → 鼠标一动就 CHASE 追鼠标 → 3 秒不动就 SLEEP 睡觉（冒 Zzz） → 学习陪伴 COMPANION。

浏览器里没有置顶窗口，这里把「桌面」换成画布，**美术素材用同学自己的那五张 PNG**
（idle / walk1 / walk2 / sleep / study，已等比压到 420px 高，体积从 17MB 降到 1.4MB）。
玩法保留：追鼠标、累了就睡、点一下进入学习陪伴。

主循环 async，每帧 await asyncio.sleep(0)。
"""

import asyncio
import math
import os
import pygame

WIDTH, HEIGHT = 960, 600
GROUND = HEIGHT - 60
SPEED = 260

IMG_DIR = "img"


def load_frames():
    frames = {}
    for name in ("idle", "walk1", "walk2", "sleep", "study"):
        path = os.path.join(IMG_DIR, name + ".png")
        try:
            frames[name] = pygame.image.load(path).convert_alpha()
        except Exception:
            surface = pygame.Surface((240, 420), pygame.SRCALPHA)
            pygame.draw.ellipse(surface, (230, 200, 180), surface.get_rect())
            frames[name] = surface
    return frames


class DesktopPet:
    def __init__(self, frames):
        self.frames = frames
        self.x = WIDTH * 0.4
        self.y = GROUND
        self.state = "IDLE"
        self.timer = 0.0
        self.idle_time = 0.0
        self.anim = 0.0
        self.facing = 1
        self.zzz = 0.0
        self.last_mouse = pygame.mouse.get_pos()
        self.dragging = False
        self.offset = (0, 0)
        self.study_started = 0.0
        self.sound = None
        try:
            pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
            self.sound = {
                "chase": pygame.mixer.Sound(os.path.join(IMG_DIR, "pb.ogg")),
                "sleep": pygame.mixer.Sound(os.path.join(IMG_DIR, "dhl.ogg")),
                "study": pygame.mixer.Sound(os.path.join(IMG_DIR, "qyy.ogg")),
                "click": pygame.mixer.Sound(os.path.join(IMG_DIR, "xy.ogg")),
            }
        except Exception:
            self.sound = None

    def play(self, name):
        if self.sound:
            try:
                self.sound[name].play()
            except Exception:
                pass

    def set_state(self, state):
        if state == self.state:
            return
        self.state = state
        self.timer = 0.0
        if state == "CHASE":
            self.play("chase")
        elif state == "SLEEP":
            self.play("sleep")
        elif state == "COMPANION":
            self.play("study")
            self.study_started = pygame.time.get_ticks()

    def update(self, dt, mouse, events):
        self.timer += dt
        moved = mouse != self.last_mouse
        self.last_mouse = mouse
        self.idle_time = 0.0 if moved else self.idle_time + dt

        for e in events:
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                rect = self.frames["idle"].get_rect(midbottom=(self.x, self.y))
                if rect.collidepoint(e.pos):
                    self.dragging = True
                    self.offset = (self.x - e.pos[0], self.y - e.pos[1])
                    self.play("click")
            elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                if self.dragging:
                    self.dragging = False
                    self.x = max(80, min(self.x, WIDTH - 80))
                    self.y = GROUND
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 3:
                rect = self.frames["idle"].get_rect(midbottom=(self.x, self.y))
                if rect.collidepoint(e.pos):
                    self.set_state("COMPANION" if self.state != "COMPANION" else "IDLE")

        if self.dragging:
            self.x = mouse[0] + self.offset[0]
            self.y = mouse[1] + self.offset[1]
            self.set_state("IDLE")
            return

        if self.state == "COMPANION":
            # 学习陪伴：持续 8 秒后回到发呆
            if self.timer > 8:
                self.set_state("IDLE")
        elif self.idle_time > 3.0:
            self.set_state("SLEEP")
        elif moved and self.state in ("IDLE", "SLEEP"):
            self.set_state("CHASE")

        if self.state == "CHASE":
            dx = mouse[0] - self.x
            if abs(dx) > 12:
                self.facing = 1 if dx > 0 else -1
                self.x += self.facing * SPEED * dt
                self.anim += dt * 8
                self.y = GROUND
            if self.idle_time > 1.2:
                self.set_state("IDLE")
        else:
            self.anim += dt

        if self.state == "SLEEP":
            self.zzz = (self.zzz + dt) % 3.0

    def current_image(self):
        if self.state == "SLEEP":
            return self.frames["sleep"]
        if self.state == "COMPANION":
            return self.frames["study"]
        if self.state == "CHASE":
            return self.frames["walk1"] if int(self.anim * 2) % 2 == 0 else self.frames["walk2"]
        return self.frames["idle"]

    def draw(self, screen):
        img = self.current_image()
        if self.facing < 0:
            img = pygame.transform.flip(img, True, False)
        rect = img.get_rect(midbottom=(int(self.x), int(self.y)))
        shadow_w = rect.width * 0.55
        shadow = pygame.Surface((int(shadow_w), 34), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 70), shadow.get_rect())
        screen.blit(shadow, (rect.centerx - shadow_w / 2, self.y - 18))
        screen.blit(img, rect)

        if self.state == "SLEEP":
            font = pygame.font.SysFont("simhei", 26)
            for i, ch in enumerate("Zzz"):
                y = rect.top - 10 - i * 26 + math.sin(self.zzz * 2 + i) * 6
                screen.blit(font.render(ch, True, (120, 150, 220)), (rect.right - 26 + i * 12, y))
        if self.state == "COMPANION":
            font = pygame.font.SysFont("simhei", 20)
            sec = (pygame.time.get_ticks() - self.study_started) / 1000
            if int(sec * 2) % 2 == 0:
                screen.blit(font.render("一起学习吧～", True, (90, 120, 90)),
                            (rect.centerx - 60, rect.top - 34))


async def main():
    pygame.display.init()
    pygame.font.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("桌面宠物")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("simhei", 18)
    frames = load_frames()
    pet = DesktopPet(frames)

    running = True
    while running:
        events = pygame.event.get()
        for e in events:
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                running = False
        mouse = pygame.mouse.get_pos()
        dt = min(clock.tick() / 1000.0, 0.05)

        pet.update(dt, mouse, events)

        screen.fill((246, 240, 232))
        pygame.draw.rect(screen, (232, 222, 208), (0, GROUND, WIDTH, HEIGHT - GROUND))
        for i in range(0, WIDTH, 120):
            pygame.draw.line(screen, (222, 212, 198), (i, GROUND), (i, HEIGHT), 2)
        pet.draw(screen)
        screen.blit(font.render("鼠标一动它就追过去 · 3 秒不动就睡着 · 右键切换学习陪伴 · Esc 退出",
                                True, (140, 128, 116)), (24, 18))

        pygame.display.flip()
        await asyncio.sleep(0)
        clock.tick(60)

    pygame.quit()


asyncio.run(main())
