import pygame, sys
from settings import *
from level import Level
import asyncio


class Popup:
    def __init__(self):
        self.active = True
        self.start_time = pygame.time.get_ticks()
        self.duration = 2000  # 显示2000毫秒=2秒
        self.font = pygame.font.Font('font/SourceHanSansCN-Regular.ttf', 40)
        self.text = "欢迎回来~"
        self.text_surf = self.font.render(self.text, True, 'white')
        # 背景框
        self.padding = 20

    def update(self, display_surface):
        if not self.active:
            return
        now = pygame.time.get_ticks()
        if now - self.start_time > self.duration:
            self.active = False
            return
        # 绘制弹窗
        rect = self.text_surf.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 3))
        bg_rect = rect.inflate(self.padding * 2, self.padding * 2)
        pygame.draw.rect(display_surface, (30, 30, 30), bg_rect, border_radius=12)
        display_surface.blit(self.text_surf, rect)


class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption('Sprout land')
        # 网页版：原版靠 pygame.init() 顺带初始化 mixer，wasm 里不会；
        # 这里补一次，并且把 Sound() 换成「失败就返回静音对象」的版本，
        # 否则任一音频文件加载失败都会让整个游戏起不来。
        try:
            pygame.mixer.init(44100, -16, 2, 512)
        except Exception:
            pass
        _RealSound = pygame.mixer.Sound

        class _SilentSound:
            def play(self, *a, **k):
                return None

            def stop(self, *a, **k):
                pass

            def set_volume(self, *a, **k):
                pass

            def fadeout(self, *a, **k):
                pass

            def __getattr__(self, _name):
                return lambda *a, **k: None

        def _Sound(*a, **k):
            try:
                return _RealSound(*a, **k)
            except Exception:
                return _SilentSound()

        pygame.mixer.Sound = _Sound

        self.clock = pygame.time.Clock()
        self.level = Level()
        self.popup = Popup()  # 初始化欢迎弹窗

    async def run(self):
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                self.level.handle_event(event)  # 鼠标事件分发，要放在for event循环内部

            dt = self.clock.tick() / 1000
            await asyncio.sleep(0)
            self.level.run(dt)
            # 在最上层绘制欢迎弹窗
            self.popup.update(self.screen)
            pygame.display.update()


if __name__ == '__main__':
    game = Game()
    # pygbag 里 run 是协程，必须交给 asyncio.run；直接 game.run() 会丢协程 → 黑屏
    asyncio.run(game.run())
