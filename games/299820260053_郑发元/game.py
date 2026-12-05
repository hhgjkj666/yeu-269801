"""游戏主逻辑"""
import random
import math
import pygame

from settings import (
    SCREEN_WIDTH, SCREEN_HEIGHT, MAP_WIDTH, MAP_HEIGHT,
    WHITE, RED, GOLD, BLACK,
)
from assets import (
    get_font, load_player_image, load_kobe_icon, load_hurt_sound,
)
from camera import Camera
from player import Player
from enemy import Enemy
from dragon import Dragon
from dragon_ball import DragonBall, generate_ball_positions
from particles import ParticleSystem
from settings import DRAGON_BALL_COUNT, ENEMY_COUNT


class Game:
    def __init__(self):
        # 加载图片
        player_img = load_player_image()
        self.kobe_icon = load_kobe_icon(target_size=32)
        self.player_image = player_img

        # 加载音效
        self.hurt_sound = load_hurt_sound()

        self.particles = ParticleSystem()
        self.reset()
        self.state = "playing"

    # ---------------- 重置 ----------------
    def reset(self):
        self.player = Player(MAP_WIDTH // 2, MAP_HEIGHT // 2,
                             self.player_image)
        self.camera = Camera(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.camera.snap_to(self.player)

        # 生成敌人
        self.enemies = []
        cx, cy = MAP_WIDTH // 2, MAP_HEIGHT // 2
        for _ in range(ENEMY_COUNT):
            for _ in range(20):
                ex = random.randint(100, MAP_WIDTH - 100)
                ey = random.randint(100, MAP_HEIGHT - 100)
                if math.hypot(ex - cx, ey - cy) > 400:
                    self.enemies.append(Enemy(ex, ey))
                    break

        # 生成龙珠
        self.dragon_balls = []
        positions = generate_ball_positions(DRAGON_BALL_COUNT)
        colors = [
            (255, 200, 0), (255, 150, 0), (255, 100, 0),
            (255, 200, 100), (255, 180, 0), (255, 160, 50), (255, 220, 0),
        ]
        for i in range(DRAGON_BALL_COUNT):
            self.dragon_balls.append(
                DragonBall(positions[i][0], positions[i][1], i + 1, colors[i])
            )

        self.collected_count = 0
        self.score = 0
        self.dragon = None
        self.summon_timer = 0
        self.state = "playing"
        self.minimap_visible = True
        self.particles.clear()

    # ---------------- 事件 ----------------
    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return False
                if event.key == pygame.K_r and self.state in ("victory", "gameover"):
                    self.reset()
                if event.key == pygame.K_m:
                    self.minimap_visible = not self.minimap_visible
        return True

    # ---------------- 更新 ----------------
    def update(self):
        if self.state == "playing":
            self._update_playing()
        elif self.state == "summoning":
            self._update_summoning()
        self.particles.update()

    def _update_playing(self):
        keys = pygame.key.get_pressed()
        self.player.update(keys)
        self.camera.follow(self.player)

        player_rect = self.player.get_rect()

        # 敌人
        for enemy in self.enemies:
            enemy.update(self.player)
            if player_rect.colliderect(enemy.get_rect()):
                if self.player.take_damage(0.5):
                    self.particles.add_burst(self.player.x, self.player.y, RED, 15)
                    # 播放受伤音效
                    if self.hurt_sound:
                        self.hurt_sound.play()

        if not self.player.is_alive():
            self.state = "gameover"
            return

        # 龙珠
        for ball in self.dragon_balls:
            ball.update()
            if not ball.collected and player_rect.colliderect(ball.get_world_rect()):
                ball.collected = True
                self.collected_count += 1
                self.score += 100
                self.particles.add_burst(ball.x, ball.y, ball.color, 25)
                self.player.heal(0.5)

        if self.collected_count >= DRAGON_BALL_COUNT:
            self.state = "summoning"
            self.summon_timer = 0
            self.dragon = Dragon()

    def _update_summoning(self):
        self.summon_timer += 1
        if self.dragon:
            self.dragon.update()

        if self.summon_timer % 5 == 0:
            x = self.camera.x + random.randint(0, SCREEN_WIDTH)
            y = self.camera.y + random.randint(0, SCREEN_HEIGHT)
            self.particles.add_burst(x, y, GOLD, 5)

        if self.dragon and self.dragon.appeared:
            self.state = "victory"
            self.particles.add_burst(
                self.camera.x + SCREEN_WIDTH // 2,
                self.camera.y + 200, GOLD, 100
            )

    # ---------------- 绘制 ----------------
    def draw(self, surface):
        self._draw_background(surface, self.camera)

        for enemy in self.enemies:
            enemy.draw(surface, self.camera)

        for ball in self.dragon_balls:
            ball.draw(surface, self.camera)

        if self.state not in ("victory", "gameover"):
            self.player.draw(surface, self.camera)

        self.particles.draw(surface, self.camera)

        if self.dragon:
            self.dragon.draw(surface)

        self.draw_hp_bar(surface)
        self.draw_minimap(surface)
        self.draw_ui(surface)

        if self.state == "summoning":
            self._draw_summoning_text(surface)
        elif self.state == "victory":
            self._draw_victory_screen(surface)
        elif self.state == "gameover":
            self._draw_gameover_screen(surface)

    def _draw_background(self, surface, camera):
        # 渐变天空
        for y in range(SCREEN_HEIGHT):
            ratio = y / SCREEN_HEIGHT
            r = int(10 + ratio * 30)
            g = int(10 + ratio * 20)
            b = int(40 + ratio * 60)
            pygame.draw.line(surface, (r, g, b), (0, y), (SCREEN_WIDTH, y))

        # 网格
        grid_size = 100
        start_x = int(camera.x // grid_size) * grid_size
        start_y = int(camera.y // grid_size) * grid_size
        grid_color = (30, 35, 70)
        for wx in range(start_x, start_x + SCREEN_WIDTH + grid_size, grid_size):
            sx = wx - camera.x
            pygame.draw.line(surface, grid_color, (sx, 0), (sx, SCREEN_HEIGHT))
        for wy in range(start_y, start_y + SCREEN_HEIGHT + grid_size, grid_size):
            sy = wy - camera.y
            pygame.draw.line(surface, grid_color, (0, sy), (SCREEN_WIDTH, sy))

        # 地图边界
        world_rect = pygame.Rect(-camera.x, -camera.y, MAP_WIDTH, MAP_HEIGHT)
        pygame.draw.rect(surface, (100, 100, 200), world_rect, 4)

        # 地图外的黑边
        if world_rect.left > 0:
            pygame.draw.rect(surface, BLACK,
                             (0, 0, world_rect.left, SCREEN_HEIGHT))
        if world_rect.top > 0:
            pygame.draw.rect(surface, BLACK,
                             (0, 0, SCREEN_WIDTH, world_rect.top))
        if world_rect.right < SCREEN_WIDTH:
            pygame.draw.rect(surface, BLACK,
                             (world_rect.right, 0,
                              SCREEN_WIDTH - world_rect.right, SCREEN_HEIGHT))
        if world_rect.bottom < SCREEN_HEIGHT:
            pygame.draw.rect(surface, BLACK,
                             (0, world_rect.bottom, SCREEN_WIDTH,
                              SCREEN_HEIGHT - world_rect.bottom))

        # 装饰物
        random.seed(12345)
        for _ in range(120):
            wx = random.randint(0, MAP_WIDTH)
            wy = random.randint(0, MAP_HEIGHT)
            sx = wx - camera.x
            sy = wy - camera.y
            if -50 < sx < SCREEN_WIDTH + 50 and -50 < sy < SCREEN_HEIGHT + 50:
                size = random.randint(15, 35)
                pygame.draw.circle(surface, (25, 60, 35), (int(sx), int(sy)), size)
                pygame.draw.circle(surface, (35, 80, 45), (int(sx), int(sy)), size, 2)
        random.seed()

    def draw_hp_bar(self, surface):
        """HP 显示：每 1 点 HP = 1 个 kobe 头像"""
        font_small = get_font("small")

        if not self.kobe_icon:
            # 没有 kobe.png 就退回普通血条
            bar_x, bar_y, bar_w, bar_h = 10, 100, 200, 20
            pygame.draw.rect(surface, (60, 60, 60), (bar_x, bar_y, bar_w, bar_h))
            ratio = self.player.hp / self.player.max_hp
            pygame.draw.rect(surface, RED,
                             (bar_x, bar_y, int(bar_w * ratio), bar_h))
            pygame.draw.rect(surface, WHITE, (bar_x, bar_y, bar_w, bar_h), 2)
            text = font_small.render(f"HP: {self.player.hp:.2f}", True, WHITE)
            surface.blit(text, (bar_x + bar_w + 10, bar_y))
            return

        icon_w = self.kobe_icon.get_width()
        icon_h = self.kobe_icon.get_height()
        spacing = 4
        start_x, start_y = 10, 100

        full_icons = int(self.player.hp)
        partial = self.player.hp - full_icons

        # 完整图标
        for i in range(full_icons):
            x = start_x + i * (icon_w + spacing)
            pygame.draw.rect(surface, (40, 40, 40),
                             (x - 2, start_y - 2, icon_w + 4, icon_h + 4))
            surface.blit(self.kobe_icon, (x, start_y))

        # 部分 HP（>0.01 就显示一个淡化 kobe）
        if partial > 0.01:
            x = start_x + full_icons * (icon_w + spacing)
            pygame.draw.rect(surface, (40, 40, 40),
                             (x - 2, start_y - 2, icon_w + 4, icon_h + 4))
            partial_icon = self.kobe_icon.copy()
            alpha = int(60 + 195 * partial)
            partial_icon.set_alpha(alpha)
            surface.blit(partial_icon, (x, start_y))

        # 数值文字
        hp_text = font_small.render(
            f"HP: {self.player.hp:.2f} / {self.player.max_hp:.2f}",
            True, WHITE
        )
        surface.blit(hp_text, (start_x, start_y + icon_h + 6))

    def draw_minimap(self, surface):
        if not self.minimap_visible:
            return
        font_small = get_font("small")

        map_size = 150
        padding = 10
        map_x = SCREEN_WIDTH - map_size - padding
        map_y = 10

        bg = pygame.Surface((map_size, map_size), pygame.SRCALPHA)
        bg.fill((0, 0, 0, 150))
        pygame.draw.rect(bg, (150, 150, 200), (0, 0, map_size, map_size), 2)
        surface.blit(bg, (map_x, map_y))

        scale_x = map_size / MAP_WIDTH
        scale_y = map_size / MAP_HEIGHT

        # 敌人
        for enemy in self.enemies:
            ex = map_x + enemy.x * scale_x
            ey = map_y + enemy.y * scale_y
            pygame.draw.circle(surface, (255, 80, 80), (int(ex), int(ey)), 2)

        # 龙珠
        for ball in self.dragon_balls:
            if not ball.collected:
                bx = map_x + ball.x * scale_x
                by = map_y + ball.y * scale_y
                pygame.draw.circle(surface, GOLD, (int(bx), int(by)), 3)

        # 玩家
        px = map_x + self.player.x * scale_x
        py = map_y + self.player.y * scale_y
        pygame.draw.circle(surface, RED, (int(px), int(py)), 4)

        # 视野范围
        vx = map_x + self.camera.x * scale_x
        vy = map_y + self.camera.y * scale_y
        vw = SCREEN_WIDTH * scale_x
        vh = SCREEN_HEIGHT * scale_y
        pygame.draw.rect(surface, WHITE,
                         (int(vx), int(vy), int(vw), int(vh)), 1)

        tip = font_small.render("M键切换小地图", True, (180, 180, 180))
        surface.blit(tip, (map_x, map_y + map_size + 4))

    # ---------------- 普通 UI ----------------
    def draw_ui(self, surface):
        font_small = get_font("small")

        score_text = font_small.render(f"分数: {self.score}", True, WHITE)
        surface.blit(score_text, (10, 10))

        progress_text = font_small.render(
            f"龙珠: {self.collected_count}/{DRAGON_BALL_COUNT}", True, GOLD
        )
        surface.blit(progress_text, (10, 40))

        # 7 颗龙珠的收集进度指示
        for i in range(DRAGON_BALL_COUNT):
            x = 10 + i * 30
            y = 70
            if i < self.collected_count:
                pygame.draw.circle(surface, GOLD, (x + 10, y + 10), 10)
                pygame.draw.circle(surface, RED, (x + 10, y + 10), 4)
            else:
                pygame.draw.circle(surface, (80, 80, 80),
                                   (x + 10, y + 10), 10, 2)

        hint = font_small.render(
            "WASD/方向键移动   M键切换小地图", True, (150, 150, 150)
        )
        surface.blit(hint, (SCREEN_WIDTH - 340, SCREEN_HEIGHT - 30))

    # ---------------- 召唤中文字 ----------------
    def _draw_summoning_text(self, surface):
        font_large = get_font("large")
        text = font_large.render("神龙降临！", True, GOLD)
        text_rect = text.get_rect(center=(SCREEN_WIDTH // 2, 60))
        # 闪烁效果
        if (pygame.time.get_ticks() // 200) % 2 == 0:
            surface.blit(text, text_rect)

    # ---------------- 胜利画面 ----------------
    def _draw_victory_screen(self, surface):
        font_large = get_font("large")
        font_medium = get_font("medium")
        font_small = get_font("small")

        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 120))
        surface.blit(overlay, (0, 0))

        text1 = font_large.render("神龙已召唤！", True, GOLD)
        text2 = font_medium.render("你的愿望是什么？", True, WHITE)
        text3 = font_small.render("按 R 重新开始，按 ESC 退出", True, (200, 200, 200))
        text4 = font_small.render(
            f"最终分数: {self.score}", True, GOLD
        )

        surface.blit(text1, text1.get_rect(
            center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 80)))
        surface.blit(text2, text2.get_rect(
            center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 10)))
        surface.blit(text4, text4.get_rect(
            center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 50)))
        surface.blit(text3, text3.get_rect(
            center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 110)))

    # ---------------- 失败画面 ----------------
    def _draw_gameover_screen(self, surface):
        font_large = get_font("large")
        font_medium = get_font("medium")
        font_small = get_font("small")

        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((60, 0, 0, 150))
        surface.blit(overlay, (0, 0))

        text1 = font_large.render("", True, RED)
        text2 = font_medium.render(
            f"收集了 {self.collected_count}/{DRAGON_BALL_COUNT} 颗龙珠",
            True, WHITE
        )
        text3 = font_small.render(
            f"分数: {self.score}", True, GOLD
        )
        text4 = font_small.render(
            "按 R 重新开始，按 ESC 退出", True, (200, 200, 200)
        )

        surface.blit(text1, text1.get_rect(
            center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 80)))
        surface.blit(text2, text2.get_rect(
            center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 10)))
        surface.blit(text3, text3.get_rect(
            center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 40)))
        surface.blit(text4, text4.get_rect(
            center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 100)))