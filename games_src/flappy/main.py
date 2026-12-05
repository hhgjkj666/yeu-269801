import pygame
import random
import asyncio

# ---------------------- 小鸟类 ----------------------
class Bird(pygame.sprite.Sprite):
    def __init__(self, HEIGHT, WIDTH):
        pygame.sprite.Sprite.__init__(self)
        self.ori_bird = pygame.image.load("resources/images/bird.jpg")
        self.rotated_bird = pygame.image.load("resources/images/bird.jpg")
        self.rect = self.rotated_bird.get_rect()
        self.HEIGHT = HEIGHT
        self.WIDTH = WIDTH
        self.angle = 0
        self.max_angle = 15
        self.angle_speed = 300
        self.down_speed = 300
        self.jump_speed = 120
        self.cur_jump_height = 0
        self.jump_height_thresh = 3
        self.is_jump = False
        self.jump_power = 0
        self.max_power = 3
        self.x = 150
        self.y = (self.HEIGHT - self.ori_bird.get_height()) / 2
        self.set_bird()

    def set_bird(self):
        self.rotated_bird = pygame.transform.rotate(self.ori_bird, self.angle)
        delta_width = (self.rotated_bird.get_rect().width - self.ori_bird.get_rect().width) / 2
        delta_height = (self.rotated_bird.get_rect().width - self.ori_bird.get_rect().height) / 2
        self.rect.left, self.rect.top = self.x - delta_width, self.y - delta_height

    def is_dead(self):
        if self.y >= self.HEIGHT:
            return True
        else:
            return False

    def update(self, time_passed):
        if self.is_jump:
            if self.angle < self.max_angle:
                self.angle = min(time_passed * self.angle_speed + self.angle, self.max_angle)
                self.set_bird()
                return
            jump_limit = self.jump_height_thresh * self.jump_power
            if self.cur_jump_height < jump_limit:
                self.cur_jump_height += time_passed * self.jump_speed
                self.y = max(0, self.y - self.cur_jump_height)
                self.set_bird()
                return
            self.cur_jump_height = 0
            self.jump_power = 0
            self.is_jump = False
        if self.angle > -self.max_angle:
            self.angle = max(-self.max_angle, self.angle - self.angle_speed * time_passed)
            self.set_bird()
            return
        self.y += self.down_speed * time_passed
        self.set_bird()

    def reset(self):
        self.angle = 0
        self.cur_jump_height = 0
        self.jump_power = 0
        self.is_jump = False
        self.x = 150
        self.y = (self.HEIGHT - self.ori_bird.get_height()) / 2
        self.set_bird()

# ---------------------- 管道类【这里是调好的！】 ----------------------
class Pipe:
    def __init__(self, HEIGHT, WIDTH):
        self.HEIGHT = HEIGHT
        self.WIDTH = WIDTH
        self.x = WIDTH
        self.speed = 150
        self.add_score = False
        self.pipe = pygame.sprite.Group()
        pipe_head_img = pygame.image.load("resources/images/pipe_head.jpg")
        pipe_body_img = pygame.image.load("resources/images/pipe_body.jpg")

        # 缝隙：170 ~ 240，很好过
        gap = random.randint(140, 280)
        top_y = random.randint(90, 220)

        top_head = pygame.sprite.Sprite()
        top_head.img = pipe_head_img
        top_head.rect = pipe_head_img.get_rect()
        top_head.rect.left, top_head.rect.top = self.x, top_y
        self.pipe.add(top_head)

        body_h = abs(top_y)
        top_body = pygame.sprite.Sprite()
        top_body.img = pygame.transform.scale(pipe_body_img, (pipe_body_img.get_width(), body_h))
        top_body.rect = top_body.img.get_rect()
        top_body.rect.left, top_body.rect.bottom = self.x, top_head.rect.top
        self.pipe.add(top_body)

        bottom_head = pygame.sprite.Sprite()
        bottom_head.img = pipe_head_img
        bottom_head.rect = pipe_head_img.get_rect()
        bottom_head.rect.left, bottom_head.rect.top = self.x, top_y + pipe_head_img.get_height() + gap
        self.pipe.add(bottom_head)

        bottom_body_h = self.HEIGHT - bottom_head.rect.top - pipe_head_img.get_height()
        bottom_body = pygame.sprite.Sprite()
        bottom_body.img = pygame.transform.scale(pipe_body_img, (pipe_body_img.get_width(), bottom_body_h))
        bottom_body.rect = bottom_body.img.get_rect()
        bottom_body.rect.left, bottom_body.rect.top = self.x, bottom_head.rect.bottom
        self.pipe.add(bottom_body)

    def update(self, time_passed):
        self.x -= self.speed * time_passed
        for p in self.pipe:
            p.rect.left = self.x

# ---------------------- 主函数 ----------------------
async def main():
    pygame.init()
    WIDTH = 600
    HEIGHT = 800
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Flappy Bird")

    background_img = pygame.image.load('resources/images/background.jpg')
    gameover_img = pygame.image.load('resources/images/gameover.jpg')
    gameover_img = pygame.transform.scale(gameover_img, (WIDTH, HEIGHT))

    jump_sound = pygame.mixer.Sound('resources/audios/jump.wav')

    pygame.mixer.music.load('resources/audios/moonlight.wav')
    pygame.mixer.music.play(-1, 0.0)
    pygame.mixer.music.set_volume(0.3)

    clock = pygame.time.Clock()
    bird = Bird(HEIGHT, WIDTH)

    pipes = []
    time0 = 0
    time_interval = 2
    SCORE = 0
    running = True

    while running:
        screen.fill(0)
        for x in range(WIDTH // background_img.get_width() + 1):
            for y in range(HEIGHT // background_img.get_height() + 1):
                screen.blit(background_img, (x * 100, y * 100))

        time_passed = clock.tick() / 1000
        await asyncio.sleep(0)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                exit(0)
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    if not bird.is_jump:
                        bird.jump_power += 1
                        if bird.jump_power > bird.max_power:
                            bird.jump_power = bird.max_power
                        jump_sound.play()
                        bird.cur_jump_height = 0
                        bird.is_jump = True

        bird.update(time_passed)
        screen.blit(bird.rotated_bird, bird.rect)
        if bird.is_dead():
            running = False

        time1 = pygame.time.get_ticks() / 1000
        if time1 - time0 > time_interval:
            time0 = time1
            pipes.append(Pipe(HEIGHT, WIDTH))

        for i, pipe in enumerate(pipes):
            pipe.update(time_passed)
            for p in pipe.pipe:
                screen.blit(p.img, p.rect)
            if bird.rect.left > pipe.x + 50 and not pipe.add_score:
                SCORE += 1
                pipe.add_score = True
            if pipe.x + 50 < 0:
                pipes.pop(i)
            if pygame.sprite.spritecollide(bird, pipe.pipe, False):
                running = False

        pygame.display.flip()
        pygame.display.update()

    # 游戏结束全屏GameOver
    screen.blit(gameover_img, (0, 0))
    pygame.display.flip()
    pygame.display.update()
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                exit(0)

if __name__ == "__main__":
    asyncio.run(main())
