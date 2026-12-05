"""玩家类，使用 pixel_plane.png，带 HP 系统，支持按方向旋转"""
import math
import pygame
from settings import (
    MAP_WIDTH, MAP_HEIGHT,
    ORANGE, BLACK, WHITE, RED,
    PLAYER_BASE_SIZE, PLAYER_SPEED,
    PLAYER_MAX_HP, PLAYER_INVINCIBLE_FRAMES,
)


class Player:
    def __init__(self, x, y, image=None):
        self.x = x
        self.y = y
        self.speed = PLAYER_SPEED
        self.anim_frame = 0

        # HP 系统
        self.max_hp = PLAYER_MAX_HP
        self.hp = PLAYER_MAX_HP
        self.invincible_timer = 0
        self.invincible_duration = PLAYER_INVINCIBLE_FRAMES

        # 朝向角度（度）。约定：图片原图朝上 = 0°
        # 内部存储使用"图片原图朝上为 0°"的角度，
        # 绘制时再转换为 pygame 旋转所需的角度
        self.angle = 0.0

        # 图片
        self.image = None            # 原始缩放图（朝上）
        self.image_rotated = None    # 旋转后的当前帧
        self.width = PLAYER_BASE_SIZE
        self.height = PLAYER_BASE_SIZE

        if image:
            orig_w, orig_h = image.get_size()
            scale = PLAYER_BASE_SIZE / max(orig_w, orig_h)
            new_w = int(orig_w * scale)
            new_h = int(orig_h * scale)
            # 原图朝上，直接缩放即可
            self.image = pygame.transform.smoothscale(image, (new_w, new_h))
            self.image_rotated = self.image
            self.width = new_w
            self.height = new_h

    def get_rect(self):
        # 碰撞箱始终按原始尺寸算，避免旋转后碰撞箱忽大忽小
        return pygame.Rect(self.x - self.width * 0.35,
                           self.y - self.height * 0.35,
                           self.width * 0.7, self.height * 0.7)

    def take_damage(self, amount):
        if self.invincible_timer > 0:
            return False
        self.hp = max(0.0, self.hp - amount)
        self.invincible_timer = self.invincible_duration
        return True

    def heal(self, amount):
        self.hp = min(self.max_hp, self.hp + amount)

    def is_alive(self):
        return self.hp > 0.0

    def update(self, keys):
        if self.invincible_timer > 0:
            self.invincible_timer -= 1

        dx = dy = 0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            dx = -1
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            dx = 1
        if keys[pygame.K_UP] or keys[pygame.K_w]:
            dy = -1
        if keys[pygame.K_DOWN] or keys[pygame.K_s]:
            dy = 1

        # 有方向输入时才更新朝向
        if dx != 0 or dy != 0:
            # 屏幕上 y 轴向下为正
            # 我们希望：上=0°，右=90°，下=180°，左=270°
            # atan2 返回值范围 -π ~ π，y 轴向下为正，
            # 所以 angle = atan2(dy, dx) 时，右=0°，下=90°，左=180°，上=-90°
            # 为了对齐"上=0°，顺时针为正"，调整如下：
            self.angle = math.degrees(math.atan2(dy, dx)) + 90.0
            self.angle %= 360.0

            # 归一化速度
            length = math.hypot(dx, dy)
            move_x = dx / length * self.speed
            move_y = dy / length * self.speed
            self.x += move_x
            self.y += move_y

            self.anim_frame += 0.2

        # 边界限制
        self.x = max(self.width // 2, min(MAP_WIDTH - self.width // 2, self.x))
        self.y = max(self.height // 2, min(MAP_HEIGHT - self.height // 2, self.y))

        # 按当前角度旋转图片
        if self.image:
            # pygame.transform.rotate 的角度是逆时针为正
            # 我们的 angle 约定是"顺时针为正、0°=朝上"
            # 因为原图朝上，若顺时针旋转 90° 应变成朝右
            # pygame 的 rotate(-90) 效果是顺时针旋转 90°
            # 因此这里传 -angle 即可
            self.image_rotated = pygame.transform.rotate(self.image, -self.angle)
            # 旋转后尺寸会变，记录中心即可
        else:
            self.image_rotated = None

    def draw(self, surface, camera):
        # 无敌闪烁
        if self.invincible_timer > 0 and (self.invincible_timer // 5) % 2 == 0:
            return

        bob = math.sin(self.anim_frame) * 3
        sx = self.x - camera.x
        sy = self.y + bob - camera.y

        if self.image_rotated:
            rect = self.image_rotated.get_rect(center=(int(sx), int(sy)))
            surface.blit(self.image_rotated, rect)
        elif self.image:
            rect = self.image.get_rect(center=(int(sx), int(sy)))
            surface.blit(self.image, rect)
        else:
            # 备用：三角形飞机（朝上）
            angle_rad = math.radians(self.angle)
            forward = (math.sin(angle_rad), -math.cos(angle_rad))
            right = (math.cos(angle_rad), math.sin(angle_rad))
            tip = (sx + forward[0] * 30, sy + forward[1] * 30)
            left_wing = (sx - forward[0] * 25 - right[0] * 25,
                         sy - forward[1] * 25 - right[1] * 25)
            right_wing = (sx - forward[0] * 25 + right[0] * 25,
                          sy - forward[1] * 25 + right[1] * 25)
            pygame.draw.polygon(surface, (180, 180, 180),
                                [tip, left_wing, right_wing])
            pygame.draw.polygon(surface, BLACK,
                                [tip, left_wing, right_wing], 3)