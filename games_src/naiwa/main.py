# -*- coding: utf-8 -*-
"""奶蛙大冒险 Naiwa Adventure —— 主程序（2.5D 俯视的键鼠协同生存射击）

操作：
    WASD / 方向键   移动（键盘负责走位）
    鼠标移动        瞄准，奶蛙始终面向准星（鼠标负责攻击方向）
    鼠标左键        发射奶球
    鼠标右键        冲刺（短暂无敌）

全程不需要按任何"开始 / 继续 / 重来"的键，键盘只负责走路：
    启动即进战斗 -> 阵亡 10 秒后自动开下一局 -> 想退出直接关窗口。
    （升级三选一也是纯鼠标点击，不设数字键。）

玩法循环：
    打怪 -> 掉奶星 -> 吸收升级 -> 三选一强化 -> 撑过更难的下一波

运行：
    python main.py
"""

import math
import random

import pygame
from pygame.math import Vector2

import art
import entities as E
import naiwa
import settings as S
import ui
import upgrades
import asyncio


# ============================================================================
class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((S.WIDTH, S.HEIGHT))
        pygame.display.set_caption(S.TITLE)
        self.clock = pygame.time.Clock()

        # 世界画面先画到离屏 surface，再整体贴到屏幕 —— 这样才能做屏幕震动
        # 主角贴图是把 media/ 里的奶蛙图片现场处理出来的（见 naiwa.py）
        naiwa.build()

        self.world = pygame.Surface((S.WIDTH, S.HEIGHT)).convert()
        self.bg = art.build_background()
        # 投影单独一层：所有角色先在地上落影子，再按 y 排序画身体
        self.slayer = pygame.Surface((S.WIDTH, S.HEIGHT), pygame.SRCALPHA)

        self.running = True
        self.cursor_visible = True

        self.start()

    # ------------------------------------------------------------ 状态初始化
    def start(self):
        """开一局。首次启动和阵亡后重开都走这里。"""
        self.state = "playing"
        # 出生点略微偏下：鼠标一进来通常在屏幕正中，这样准星不会正好压在角色身上
        self.player = E.Player((S.WIDTH // 2, S.HEIGHT // 2 + 110))
        self.enemies = []
        self.pbullets = []      # 玩家发射的奶球
        self.ebullets = []      # 敌人吐出的泡泡弹
        self.pickups = []       # 奶星（经验）

        self.wave = 1
        self.wave_timer = S.WAVE_TIME
        self.spawn_timer = 1.2
        self.time = 0.0
        self.kills = 0
        self.level = 1
        self.xp = 0.0
        self.xp_need = float(S.xp_for_level(1))
        self.pending_levels = 0

        self.choices = []
        self.shake = 0.0
        self.restart_delay = 10.0    # 阵亡后自动重开的等待时间（秒）
        self.restart_timer = 0.0
        self.dash_request = False
        self.mouse_pos = (S.WIDTH / 2, S.HEIGHT / 2)

        self.show_banner("第 1 波")

    def time_text(self):
        m, s = divmod(int(max(0.0, self.time)), 60)
        return f"{m:02d}:{s:02d}"

    # ------------------------------------------------------------ 小工具
    def show_banner(self, s):
        self.banner_text, self.banner_timer = s, 2.0

    # ------------------------------------------------------------ 输入
    def gather_input(self):
        """返回 (移动向量, 瞄准点, 是否开火, 是否冲刺)。"""
        keys = pygame.key.get_pressed()
        mx = int(bool(keys[pygame.K_d] or keys[pygame.K_RIGHT])) - \
            int(bool(keys[pygame.K_a] or keys[pygame.K_LEFT]))
        my = int(bool(keys[pygame.K_s] or keys[pygame.K_DOWN])) - \
            int(bool(keys[pygame.K_w] or keys[pygame.K_UP]))
        move = Vector2(mx, my)

        aim = Vector2(pygame.mouse.get_pos())
        self.mouse_pos = (aim.x, aim.y)

        # ★ 课程知识点：get_pressed 读鼠标按键状态，左键连射
        shoot = pygame.mouse.get_pressed()[0]

        dash = self.dash_request
        self.dash_request = False
        return move, aim, shoot, dash

    # ------------------------------------------------------------ 事件
    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.MOUSEBUTTONDOWN:
                self.on_mouse(event.button, event.pos)

    def on_mouse(self, button, pos):
        """鼠标是唯一的输入事件源：左键选升级卡 / 右键冲刺。

        没有暂停、没有手动重开，所以不需要监听任何按键。
        """
        self.mouse_pos = pos
        if button == 1 and self.state == "levelup":
            for i, rect in enumerate(ui.card_rects()):
                if rect.collidepoint(pos):
                    self.choose_upgrade(i)
                    break
        elif button == 3 and self.state == "playing":
            self.dash_request = True

    # ------------------------------------------------------------ 战斗接口
    def player_fire(self):
        """左键发射奶球：从奶蛙胸口甩出一颗黄色奶球，沿准星方向飞。"""
        p = self.player
        if p.fire_cd > 0:
            return
        p.fire_cd = p.stats["fire_rate"]
        # 关键：保持时间长于射击间隔，所以按住左键的整梭子都是"攻击"姿势，
        # 松手之后才慢慢回到站立 —— 否则两张图每秒切五六次，就是闪烁。
        p.attack_t = max(0.15, p.stats["fire_rate"] * 1.5)
        p.recoil = 1.0                     # 后坐，0.15 秒内弹回

        count = p.stats["bullet_count"]
        spread = 7.0 if count > 1 else 0.0
        # 奶球从奶蛙胸口高度射出，不是从脚下 —— 看着才像"吐"出来的
        muzzle = p.pos + Vector2(0, -34)
        for i in range(count):
            ang = math.radians(p.aim_angle + (i - (count - 1) / 2) * spread)
            d = Vector2(math.cos(ang), math.sin(ang))
            self.pbullets.append(E.Bullet(
                muzzle + d * 16, d * p.stats["bullet_speed"], p.stats["damage"],
                "player", p.stats["pierce"], 1.2))

    def enemy_shoot(self, enemy, direction, speed=250, damage=10):
        self.ebullets.append(E.Bullet(
            enemy.pos + Vector2(0, -18) + direction * (enemy.radius + 6),
            direction * speed, damage, "enemy", 0, 3.0))

    def hit_enemy(self, e, damage):
        knock = Vector2(random.uniform(-3, 3), random.uniform(-3, 3))
        e.hurt(damage, knock)
        if e.dead:
            self.kill_enemy(e)

    def kill_enemy(self, e):
        self.kills += 1
        self.pickups.append(E.Pickup(e.pos, e.xp))

        ls = self.player.stats["lifesteal"]
        if ls > 0:
            self.player.heal(ls)

    def on_player_hurt(self, damage):
        # 全游戏只有这里震屏：被咬到才有反馈，打怪、刷怪、阵亡都不震
        self.shake = min(9.0, self.shake + 6.0)

    # ------------------------------------------------------------ 升级
    def add_xp(self, value):
        self.xp += value
        while self.xp >= self.xp_need:
            self.xp -= self.xp_need
            self.level += 1
            self.xp_need = float(S.xp_for_level(self.level))
            self.pending_levels += 1
        if self.pending_levels > 0 and self.state == "playing":
            self.open_levelup()

    def open_levelup(self):
        self.choices = upgrades.roll_three(self.player, self)
        self.state = "levelup"

    def choose_upgrade(self, index):
        if not (0 <= index < len(self.choices)):
            return
        up = self.choices[index]
        up.apply(self.player, self)
        self.pending_levels = max(0, self.pending_levels - 1)
        self.choices = []
        self.state = "playing" if self.pending_levels == 0 else "levelup"
        if self.state == "levelup":
            self.open_levelup()

    # ------------------------------------------------------------ 刷怪 / 波次
    def spawn_pack(self):
        """刷一波怪。三种敌人按波次逐步登场，后面越来越偏向硬块。"""
        w = self.wave
        kinds = ["curd"]
        weights = [6.0]
        if w >= 2:
            kinds.append("bubble")
            weights.append(2.6)
        if w >= 4:
            kinds.append("mold")
            weights.append(1.2)

        count = min(6, 2 + w // 3)
        for _ in range(count):
            kind = random.choices(kinds, weights=weights)[0]
            pos = Vector2(S.WIDTH / 2, S.HEIGHT / 2)
            for _try in range(24):
                cand = Vector2(random.uniform(70, S.WIDTH - 70),
                               random.uniform(120, S.HEIGHT - 60))
                if (cand - self.player.pos).length() > 250:
                    pos = cand
                    break
            self.enemies.append(E.Enemy(kind, w, pos))

    def update_waves(self, dt):
        self.wave_timer -= dt

        interval = max(0.34, 0.76 - 0.03 * self.wave)
        self.spawn_timer -= dt
        if self.spawn_timer <= 0 and len(self.enemies) < S.MAX_ENEMIES:
            self.spawn_timer = interval
            self.spawn_pack()

        # 本波时间到就进入下一波
        if self.wave_timer <= 0:
            self.wave += 1
            self.wave_timer = S.WAVE_TIME
            self.show_banner(f"第 {self.wave} 波")

    # ------------------------------------------------------------ 碰撞
    def resolve_collisions(self):
        p = self.player

        # 奶球 -> 敌人
        for b in self.pbullets:
            if b.dead:
                continue
            for e in self.enemies:
                if e.dead or e.spawn_time > 0:
                    continue
                if (b.pos - e.pos).length_squared() <= (e.radius + b.RADIUS) ** 2:
                    self.hit_enemy(e, b.damage)
                    b.hits += 1
                    if b.hits > b.pierce:
                        b.dead = True
                        break

        # 泡泡弹 -> 玩家
        for b in self.ebullets:
            if b.dead:
                continue
            if (b.pos - p.pos).length_squared() <= (p.RADIUS + b.RADIUS) ** 2:
                if p.take_damage(b.damage):
                    self.on_player_hurt(b.damage)
                b.dead = True

        # 敌人撞玩家
        for e in self.enemies:
            if e.dead or e.spawn_time > 0 or e.touch_cd > 0:
                continue
            if (e.pos - p.pos).length_squared() <= (e.radius + p.RADIUS) ** 2:
                e.touch_cd = 0.75
                if p.take_damage(e.damage):
                    self.on_player_hurt(e.damage)

        # 奶星
        for q in self.pickups:
            if q.life <= 0:
                continue
            if (q.pos - p.pos).length_squared() <= 20 ** 2:
                q.life = 0
                self.add_xp(q.value)

    # ------------------------------------------------------------ 每帧更新
    def update_playing(self, dt):
        self.time += dt
        p = self.player

        move, aim, shoot, dash = self.gather_input()
        self.mouse_pos = (aim.x, aim.y)

        p.update(dt, move, aim, dash, self)
        if shoot:
            self.player_fire()

        for e in self.enemies:
            e.update(dt, self)
        for b in self.pbullets:
            b.update(dt)
        for b in self.ebullets:
            b.update(dt)
        for q in self.pickups:
            q.update(dt, p)

        self.resolve_collisions()
        self.update_waves(dt)

        # 清理
        self.pbullets = [b for b in self.pbullets if not b.dead]
        self.ebullets = [b for b in self.ebullets if not b.dead]
        self.enemies = [e for e in self.enemies if not e.dead]
        self.pickups = [q for q in self.pickups if q.life > 0]

        self.shake = max(0.0, self.shake - dt * 30)
        self.banner_timer = max(0.0, self.banner_timer - dt)

        if p.hp <= 0:
            self.game_over()

    def update_frozen(self, dt):
        """升级 / 阵亡结算时：世界冻结，只衰减震动和横幅。"""
        self.shake = max(0.0, self.shake - dt * 60)
        self.banner_timer = max(0.0, self.banner_timer - dt)

        # 阵亡结算不强迫玩家点鼠标：倒计时结束自动开下一局
        if self.state == "gameover":
            self.restart_timer += dt
            if self.restart_timer >= self.restart_delay:
                self.start()

    def update(self, dt):
        if self.state != "playing":
            self.mouse_pos = pygame.mouse.get_pos()

        if self.state == "playing":
            self.update_playing(dt)
        else:
            self.update_frozen(dt)

    def game_over(self):
        self.state = "gameover"
        self.player.hp = 0
        # 致命一击的震屏已经由 on_player_hurt 触发，这里不再叠加
        self.restart_timer = 0.0     # 从 0 开始倒计时，10 秒后自动开下一局


    # ------------------------------------------------------------ 渲染
    def draw(self):
        w = self.world
        w.blit(self.bg, (0, 0))

        # 1) 地面层：投影 + 地上的奶星
        sl = self.slayer
        sl.fill((0, 0, 0, 0))
        for e in self.enemies:
            e.draw_shadow(sl)
        if self.state != "gameover":
            self.player.draw_shadow(sl)
        w.blit(sl, (0, 0))
        for q in self.pickups:
            q.draw(w, self.time)

        # 升级选卡时让奶蛙张嘴大笑（用的也是素材里的第三张图）
        self.player.forced_pose = "laugh" if self.state == "levelup" else None

        # 2) 2.5D 的核心：按 y 排序，站在下面的后画，自然挡住上面的
        bodies = list(self.enemies)
        if self.state != "gameover":
            bodies.append(self.player)
        bodies.sort(key=lambda o: o.pos.y)
        for o in bodies:
            o.draw(w, self.time)

        # 3) 空中层：敌我双方的子弹
        for b in self.pbullets:
            b.draw(w)
        for b in self.ebullets:
            b.draw(w)

        # 震动：整个世界的贴图位置偏移
        ox = oy = 0
        if self.shake > 0.3:
            ox = random.uniform(-self.shake, self.shake)
            oy = random.uniform(-self.shake, self.shake)
        self.screen.fill((0, 0, 0))
        self.screen.blit(w, (int(ox), int(oy)))

        # HUD 不跟着抖
        if self.state == "playing":
            ui.draw_hud(self.screen, self)
            if self.banner_timer > 0:
                alpha = int(255 * min(1.0, self.banner_timer / 0.5))
                ui.text(self.screen, self.banner_text, 34, (255, 250, 232),
                        center=(S.WIDTH / 2, 126), alpha=alpha, bold=True)
        elif self.state == "levelup":
            ui.draw_levelup(self.screen, self)
            # HUD 放在卡片之后画：升级界面会先把整个画面压暗，
            # 先画 HUD 的话血量和等级会被那层暗色盖掉，看不清
            ui.draw_hud(self.screen, self)
        elif self.state == "gameover":
            ui.draw_gameover(self.screen, self)

        if self.state in ("playing", "levelup"):
            ui.draw_crosshair(self.screen, self.mouse_pos)
        pygame.display.update()

    # ------------------------------------------------------------ 主循环
    def sync_cursor(self):
        """★ 课程知识点：set_visible

        阵亡结算界面用系统光标，战斗/升级界面隐藏系统光标、改画自绘准星。
        """
        want_visible = self.state == "gameover"
        if want_visible != self.cursor_visible:
            pygame.mouse.set_visible(want_visible)
            self.cursor_visible = want_visible

    async def run(self):
        while self.running:
            dt = min(self.clock.tick(S.FPS) / 1000.0, 1 / 30)  # 卡顿时不让物理爆炸
            await asyncio.sleep(0)

            self.handle_events()
            self.update(dt)
            self.sync_cursor()
            self.draw()

        pygame.quit()


# ============================================================================
if __name__ == "__main__":
    asyncio.run(Game().run())
