# -*- coding: utf-8 -*-
"""游戏实体：奶蛙（玩家）、奶球、敌人、奶星。

约定：
    * 所有 update(dt) 里的运动都是 `位置 += 速度 * dt`，与帧率无关；
    * 所有碰撞都用圆检测（圆心距离 < 半径和），简单又便宜；
    * pos 表示"脚踩在地面上的那个点"，精灵用 midbottom 对齐到这里 ——
      这是 2.5D 的关键：坐标是地面坐标，画出来的身体自然朝上生长。
    * 实体不主动修改游戏状态，需要时回调 game 提供的几个小接口。
"""

import math
import random

import pygame
from pygame.math import Vector2

import art
import naiwa
import settings as S


# ---------------------------------------------------------------- 奶球 / 泡泡弹
class Bullet:
    """玩家/敌人通用投射物：owner 区分阵营，半径固定，画法见 art。"""

    RADIUS = 6

    __slots__ = ("pos", "vel", "damage", "owner", "pierce", "hits", "life", "dead")

    def __init__(self, pos, vel, damage, owner="player", pierce=0, life=1.5):
        self.pos = Vector2(pos)
        self.vel = Vector2(vel)
        self.damage = damage
        self.owner = owner
        self.pierce = pierce
        self.hits = 0
        self.life = life
        self.dead = False

    def update(self, dt):
        self.pos += self.vel * dt
        self.life -= dt
        if (self.life <= 0 or self.pos.x < -30 or self.pos.x > S.WIDTH + 30
                or self.pos.y < -30 or self.pos.y > S.HEIGHT + 30):
            self.dead = True

    def draw(self, surf):
        if self.owner == "player":
            art.draw_milk_ball(surf, self.pos)
        else:
            art.draw_bubble_shot(surf, self.pos)


# ---------------------------------------------------------------- 玩家：奶蛙
class Player:
    """奶蛙。

    设计要点（对应课程内容）：
        * 面朝方向由"鼠标位置 - 自身位置"算出的角度决定 -> mouse.get_pos
        * 站在地上：精灵按 midbottom 贴到 pos.y，朝左时用 transform.flip 镜像
        * 位移来自键盘（WASD），和鼠标各管一件事，这就是"键鼠配合"

    贴图只来自 naiwa.py 的三张静态图（站立 / 攻击 / 大笑），
    但"只有三张图"不等于"只有三个动作"，中间状态的衔接全靠程序化动画：

        * 姿势混合 pose_blend：站立 <-> 攻击 之间做 55ms 的交叉，
          不是硬切，所以看不到"啪"地一跳；
        * 连射保持 attack_hold：一梭子打完之前一直保持攻击姿势，
          否则 0.17 秒的射击间隔会让两张图每秒来回切五六次（闪得很脏）；
        * 后坐 recoil：开火瞬间朝准星反方向顶 3~4px 再弹回，有力度感；
        * 走路上浮 + 摇摆：按 sin 相位上下小跳、左右轻摆，站着时改成呼吸起伏。

    加起来是"用代码补出中间帧"，而不是每多一个动作就多要一张素材。
    """

    RADIUS = 17
    BODY_LIFT = 8            # 精灵底边比 pos.y 低多少（脚正好踩在地上）
    POSE_BLEND = 0.045       # 站立 <-> 攻击 的过渡时长（秒，约 3 帧）
    RECOIL_TIME = 0.15       # 后坐回弹时长（秒）
    RECOIL_DIST = 3.6        # 后坐位移（像素）

    def __init__(self, pos):
        self.pos = Vector2(pos)
        self.stats = dict(S.PLAYER_BASE)
        self.hp = float(self.stats["max_hp"])
        self.aim_angle = 0.0          # 面朝角度（度）
        self.fire_cd = 0.0
        self.dash_cd = 0.0
        self.dash_time = 0.0
        self.dash_dir = Vector2(1, 0)
        self.invuln = 0.0
        self.moving = False
        self.facing = 1               # 1 右 / -1 左（决定是否镜像）
        self.attack_t = 0.0           # >0 时用"攻击"姿势（连射期间会被反复续期）
        self.pose_blend = 0.0         # 0=站立 1=攻击，中间值是过渡帧
        self.recoil = 0.0             # 后坐：1 -> 0
        self.idle_t = 0.0             # 站立呼吸相位
        self.step_t = 0.0             # 走路相位
        self.forced_pose = None       # 由 Game 在升级界面设成 "laugh"

    # ---------------- 每帧 ----------------
    def update(self, dt, move_dir, aim_pos, want_dash, game):
        # ---- 1) 面朝鼠标：这就是本课"用鼠标控制精灵"的核心 ----
        d = Vector2(aim_pos) - self.pos
        if d.length_squared() > 1:
            self.aim_angle = math.degrees(math.atan2(d.y, d.x))
            self.facing = 1 if d.x >= 0 else -1

        # ---- 2) 计时器 ----
        self.fire_cd = max(0.0, self.fire_cd - dt)
        self.dash_cd = max(0.0, self.dash_cd - dt)
        self.invuln = max(0.0, self.invuln - dt)
        self.attack_t = max(0.0, self.attack_t - dt)
        self.recoil = max(0.0, self.recoil - dt / self.RECOIL_TIME)
        self.idle_t += dt * 2.4
        if self.moving:
            self.step_t += dt * 9.5

        # 姿势混合：一步一步靠近目标值，dt 变了也不会跳
        target = 1.0 if self.attack_t > 0 else 0.0
        step = dt / self.POSE_BLEND
        if self.pose_blend < target:
            self.pose_blend = min(target, self.pose_blend + step)
        elif self.pose_blend > target:
            self.pose_blend = max(target, self.pose_blend - step)

        # ---- 3) 冲刺（右键触发）----
        if want_dash and self.dash_cd <= 0.0:
            direction = Vector2(move_dir)
            if direction.length_squared() < 0.01:
                direction = Vector2(d) if d.length_squared() > 0 else Vector2(1, 0)
            self.dash_dir = direction.normalize()
            self.dash_time = S.DASH_TIME
            self.dash_cd = self.stats["dash_cd"]
            self.invuln = max(self.invuln, S.DASH_INVULN)

        # ---- 4) 位移 ----
        if self.dash_time > 0:
            self.dash_time -= dt
            self.pos += self.dash_dir * S.DASH_SPEED * dt
            self.moving = True
        else:
            mv = Vector2(move_dir)
            self.moving = mv.length_squared() > 0.01
            if self.moving:
                self.pos += mv.normalize() * self.stats["speed"] * dt

        # 限制在场地内
        m = self.RADIUS + 4
        self.pos.x = max(m, min(S.WIDTH - m, self.pos.x))
        self.pos.y = max(m + 12, min(S.HEIGHT - m, self.pos.y))

    def take_damage(self, amount):
        if self.invuln > 0:
            return False
        self.hp -= amount
        self.invuln = S.HURT_INVULN
        return True

    def heal(self, amount):
        self.hp = min(self.stats["max_hp"], self.hp + amount)

    # ---------------- 绘制 ----------------
    def _blit(self, surf, key, alpha, anchor, tilt, scale=1.0):
        """把某种姿势贴到"脚底锚点"上，顺带做一点倾斜、缩放和透明度。

        set_alpha 每次都重新设：不设的话上一帧的透明度会留在缓存图上。
        """
        img = naiwa.get(key, self.facing)
        if abs(tilt) > 0.35 or abs(scale - 1.0) > 0.005:
            img = pygame.transform.rotozoom(img, tilt, scale)
        img.set_alpha(alpha)
        surf.blit(img, img.get_rect(midbottom=(int(anchor[0]), int(anchor[1]))))

    def draw_shadow(self, layer):
        # 脚下一小片暖光：既是氛围，也帮玩家在怪堆里一眼找到自己
        glow = pygame.Surface((86, 40), pygame.SRCALPHA)
        for rr, aa in ((40, 26), (27, 30), (16, 34)):
            pygame.draw.ellipse(glow, (255, 236, 168, aa),
                                (43 - rr, 20 - rr * 0.42, rr * 2, rr * 0.84))
        layer.blit(glow, (int(self.pos.x) - 43, int(self.pos.y) - 10))
        art.shadow(layer, self.pos.x, self.pos.y + 12, 21, 7.6, alpha=46)

    def draw(self, surf, t=0.0):
        # 受伤/无敌时闪烁
        if self.invuln > 0 and self.dash_time <= 0 and int(self.invuln * 24) % 2 == 0:
            return
        px, py = int(self.pos.x), int(self.pos.y)

        # ---- 1) 起伏：走路是小跳步 + 左右摆，站着是缓慢呼吸 ----
        if self.moving:
            bob = -abs(math.sin(self.step_t)) * 2.2
            tilt = math.sin(self.step_t * 0.5) * 2.6
        else:
            bob = math.sin(self.idle_t * 0.8) * 1.1
            tilt = 0.0

        # ---- 2) 后坐：朝准星的反方向顶一下再弹回来（平方让回弹更"脆"）----
        kick = self.recoil * self.recoil
        a = math.radians(self.aim_angle)
        rx = -math.cos(a) * self.RECOIL_DIST * kick
        ry = -math.sin(a) * self.RECOIL_DIST * kick
        anchor = (px + rx, py + self.BODY_LIFT + bob + ry)

        # ---- 3) 姿势：三种情况 —— 强制姿势 / 纯站立 / 纯攻击 / 中间过渡 ----
        if self.forced_pose:
            self._blit(surf, self.forced_pose, 255, anchor, tilt)
        elif self.pose_blend <= 0.001:
            self._blit(surf, "idle", 255, anchor, tilt)
        elif self.pose_blend >= 0.999:
            self._blit(surf, "attack", 255, anchor, tilt)
        else:
            # 过渡帧：站立先退、攻击后出，两条曲线都带幂次。
            # 这样"两张图同时半透明"的时间只剩一两帧 —— 看上去是
            # "收势 -> 出手"的连招，而不是两只蛙叠在一起的重影。
            b = self.pose_blend
            a_idle = int(255 * max(0.0, 1.0 - b * 1.9) ** 0.8)
            a_atk = int(255 * max(0.0, b * 1.25 - 0.22) ** 0.75)
            if a_idle > 3:
                self._blit(surf, "idle", a_idle, anchor, tilt)
            if a_atk > 3:                      # 攻击图从 0.94 弹到 1.0，像发力的起手
                self._blit(surf, "attack", a_atk, anchor, tilt, 0.94 + 0.06 * b)



# ---------------------------------------------------------------- 敌人
class Enemy:
    """三种敌人：酸酪球（贴脸）/ 泡泡仔（远程）/ 霉斑大块（肉盾）。"""

    def __init__(self, kind, wave, pos):
        spec = S.ENEMY_SPECS[kind]
        self.kind = kind
        self.spec = spec
        self.pos = Vector2(pos)
        self.radius = spec["radius"]
        self.art_key = spec["art"]

        hp_scale = 1.0 + S.HP_GROWTH * (wave - 1)
        dmg_scale = 1.0 + S.DMG_GROWTH * (wave - 1)
        spd_scale = min(S.SPEED_CAP, 1.0 + S.SPEED_GROWTH * (wave - 1))

        self.max_hp = spec["hp"] * hp_scale
        self.hp = self.max_hp
        self.speed = spec["speed"] * spd_scale
        self.damage = spec["damage"] * dmg_scale
        self.xp = spec["xp"]
        self.color = spec["color"]
        self.vel = Vector2(0, 0)
        self.touch_cd = 0.0
        self.flash = 0.0
        self.dead = False
        self.spawn_time = S.SPAWN_WARN      # >0 时为"预告"阶段，不可被击中
        self.shoot_cd = spec.get("shoot_cd", 0.0) * random.uniform(0.6, 1.2)
        self.wobble = random.uniform(0, 6.28)
        self.anim = random.uniform(0, 4.0)
        self.facing = 1

    # ---------------- 行为 ----------------
    def update(self, dt, game):
        self.flash = max(0.0, self.flash - dt)
        self.touch_cd = max(0.0, self.touch_cd - dt)
        if self.spawn_time > 0:
            self.spawn_time -= dt
            return

        p = game.player
        to_p = p.pos - self.pos
        dist = to_p.length() or 1.0
        direction = to_p / dist
        self.facing = 1 if direction.x >= 0 else -1

        if self.kind == "bubble":
            # 远程：保持一个距离绕圈，到点了就吐泡泡
            keep = self.spec["keep_range"]
            self.wobble += dt * 1.6
            if dist < keep - 40:
                move = -direction
            elif dist > keep + 40:
                move = direction
            else:
                move = Vector2(-direction.y, direction.x) * 0.55 * math.sin(self.wobble)
            self.pos += move * self.speed * dt
            self.shoot_cd -= dt
            if self.shoot_cd <= 0 and dist < 520:
                self.shoot_cd = self.spec["shoot_cd"]
                game.enemy_shoot(self, direction, speed=250, damage=self.damage)

        else:
            # 近战：直接朝玩家扑，酸酪球会带一点左右摇摆（像在弹跳）
            if self.kind == "curd":
                self.wobble += dt * 5.0
                side = Vector2(-direction.y, direction.x) * 0.3 * math.sin(self.wobble)
                move = direction + side
            else:
                move = direction
            self.pos += move.normalize() * self.speed * dt

        # 动画帧：小的跳得快，大的慢悠悠
        rate = {"curd": 7.0, "bubble": 3.0, "mold": 2.4}.get(self.kind, 4.0)
        self.anim += dt * rate

        # 限制在场地附近（允许略微出界后进来）
        self.pos.x = max(-40, min(S.WIDTH + 40, self.pos.x))
        self.pos.y = max(-40, min(S.HEIGHT + 40, self.pos.y))

    def hurt(self, damage, knock=None):
        self.hp -= damage
        self.flash = 0.09
        if knock is not None and self.kind != "mold":
            self.pos += knock
        if self.hp <= 0:
            self.dead = True

    # ---------------- 绘制 ----------------
    def sprite(self):
        return art.enemy_frame(self.art_key, int(self.anim) % art.ENEMY_FRAMES)

    def draw_shadow(self, layer):
        r = self.radius
        if self.kind == "bubble":
            # 飘在空中的东西，影子更淡更小
            art.shadow(layer, self.pos.x, self.pos.y + 10, r * 0.8, r * 0.28, alpha=20)
        elif self.kind == "mold":
            art.shadow(layer, self.pos.x, self.pos.y + 6, r * 1.05, r * 0.4, alpha=34)
        else:
            art.shadow(layer, self.pos.x, self.pos.y + 6, r * 0.9, r * 0.34, alpha=28)

    def draw(self, surf, t=0.0):
        x, y = int(self.pos.x), int(self.pos.y)

        # 出生预警：地上先鼓出一团奶泡，然后"破开"冒出怪来
        if self.spawn_time > 0:
            k = 1.0 - self.spawn_time / S.SPAWN_WARN
            r = self.radius * (0.5 + 0.75 * k)
            _warn_bubble(surf, x, y + 2, r, self.color, k)
            return

        img = self.sprite()
        if self.facing < 0 and self.art_key != "bubble":
            img = pygame.transform.flip(img, True, False)
        if self.flash > 0:
            img = art.flash_copy(img)
        rect = img.get_rect(midbottom=(x, y + int(self.radius * 0.55)))
        surf.blit(img, rect)

        # 小怪血条：贴在"头顶"之上（用精灵实际内容高度算，不是画布高度）
        if self.hp < self.max_hp:
            frame = int(self.anim) % art.ENEMY_FRAMES
            top = rect.top + art.sprite_top(self.art_key, frame) - 7
            w = max(16, int(self.radius * 1.5))
            rx, ry = x - w // 2, top
            pygame.draw.rect(surf, (58, 66, 52), (rx, ry, w, 3))
            pygame.draw.rect(surf, (232, 120, 96),
                             (rx, ry, int(w * max(0.0, self.hp) / self.max_hp), 2))


def _warn_bubble(surf, x, y, r, color, k):
    """生怪前的预警：一个由小变大的空心圆，够用了。"""
    rr = max(4, int(r * (0.4 + 0.6 * k)))
    pygame.draw.circle(surf, color, (x, y), rr, 2)
    pygame.draw.circle(surf, (255, 255, 255), (x, y), max(1, rr // 3))


# ---------------------------------------------------------------- 奶星（经验）
class Pickup:
    """敌人掉落的奶星：就落在被打死的那个位置。

    没有初速度、没有惯性，不弹也不滑 —— 只有玩家靠近到 pickup_radius 以内，
    才被直接朝自己拉过来（越近拉得越快）。
    """

    __slots__ = ("pos", "value", "life")

    def __init__(self, pos, value):
        self.pos = Vector2(pos)
        self.value = value
        self.life = 11.0

    def update(self, dt, player):
        self.life -= dt
        r = player.stats["pickup_radius"]
        to_p = player.pos - self.pos
        dist = to_p.length()
        if 1 < dist < r:
            self.pos += to_p / dist * (150 + 520 * (1 - dist / r)) * dt

    def draw(self, surf, t):
        art.draw_milk_star(surf, self.pos, t)
