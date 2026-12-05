import math
import random
import tkinter as tk
from tkinter import ttk

CW = 900
CH = 700

COLORS = {
    "bg1": "#0a0e27",
    "bg2": "#1a237e",
    "star_slow": "#ffffff",
    "star_mid": "#b3e5fc",
    "star_fast": "#fff9c4",
    "ship_body": "#29b6f6",
    "ship_edge": "#01579b",
    "ship_core": "#ffeb3b",
    "ship_wing": "#0277bd",
    "bullet_p": "#ffc107",
    "bullet_p2": "#ff5722",
    "bullet_e": "#f44336",
    "enemy1": "#e91e63",
    "enemy2": "#9c27b0",
    "enemy3": "#ff5722",
    "boss": "#6a1b9a",
    "boss_core": "#ff1744",
    "power_fire": "#ff6e40",
    "power_health": "#69f0ae",
    "power_speed": "#40c4ff",
    "explode": "#ff9100",
}


class Ship:
    def __init__(self, canvas):
        self.canvas = canvas
        self.x = CW // 2
        self.y = CH - 120
        self.target_x = self.x
        self.target_y = self.y
        self.r = 16
        self.hp = 3
        self.max_hp = 3
        self.invincible = 0
        self.fire_cooldown = 0
        self.fire_rate = 8
        self.power = 1
        self.speed_mult = 1.0
        self.power_timer = 0
        self.speed_timer = 0
        self.draw_ids = []

    def set_target(self, mx, my):
        self.target_x = max(self.r, min(CW - self.r, mx))
        self.target_y = max(self.r, min(CH - self.r, my))

    def update(self):
        sp = 0.32 * self.speed_mult
        self.x += (self.target_x - self.x) * sp
        self.y += (self.target_y - self.y) * sp

        self.fire_cooldown = max(0, self.fire_cooldown - 1)
        self.invincible = max(0, self.invincible - 1)
        self.power_timer = max(0, self.power_timer - 1)
        self.speed_timer = max(0, self.speed_timer - 1)
        if self.power_timer == 0 and self.power > 1:
            self.power = 1
        if self.speed_timer == 0:
            self.speed_mult = 1.0

        self._draw()

    def try_fire(self):
        if self.fire_cooldown > 0:
            return []
        self.fire_cooldown = self.fire_rate
        bullets = []
        bx, by = self.x, self.y - self.r

        if self.power == 1:
            bullets.append(PlayerBullet(bx, by, 0))
        elif self.power == 2:
            bullets.append(PlayerBullet(bx - 8, by, 0))
            bullets.append(PlayerBullet(bx + 8, by, 0))
        elif self.power == 3:
            bullets.append(PlayerBullet(bx, by, 0))
            bullets.append(PlayerBullet(bx - 12, by + 4, -0.12))
            bullets.append(PlayerBullet(bx + 12, by + 4, 0.12))
        else:
            bullets.append(PlayerBullet(bx, by, 0))
            bullets.append(PlayerBullet(bx - 10, by + 2, -0.08))
            bullets.append(PlayerBullet(bx + 10, by + 2, 0.08))
            bullets.append(PlayerBullet(bx - 18, by + 8, -0.2))
            bullets.append(PlayerBullet(bx + 18, by + 8, 0.2))
        return bullets

    def hit(self):
        if self.invincible > 0:
            return False
        self.hp -= 1
        self.invincible = 90
        if self.power > 1:
            self.power -= 1
        return True

    def _draw(self):
        for i in self.draw_ids:
            self.canvas.delete(i)
        self.draw_ids.clear()

        if self.invincible > 0 and self.invincible % 6 < 3:
            return

        cx, cy = self.x, self.y
        r = self.r

        nose = (cx, cy - r * 1.4)
        l_wing = (cx - r * 1.2, cy + r * 0.5)
        r_wing = (cx + r * 1.2, cy + r * 0.5)
        l_tip = (cx - r * 0.6, cy + r * 0.3)
        r_tip = (cx + r * 0.6, cy + r * 0.3)
        tail = (cx, cy + r * 1.0)

        self.draw_ids.append(self.canvas.create_polygon(
            nose, l_tip, tail, r_tip,
            fill=COLORS["ship_body"], outline="#fff", width=2, smooth=True))
        self.draw_ids.append(self.canvas.create_polygon(
            l_wing, l_tip, tail,
            fill=COLORS["ship_wing"], outline="#fff", width=1))
        self.draw_ids.append(self.canvas.create_polygon(
            r_wing, r_tip, tail,
            fill=COLORS["ship_wing"], outline="#fff", width=1))
        self.draw_ids.append(self.canvas.create_oval(
            cx - 5, cy - 5, cx + 5, cy + 5,
            fill=COLORS["ship_core"], outline=""))

        flame = 8 + random.random() * 10
        self.draw_ids.append(self.canvas.create_line(
            cx, cy + r, cx, cy + r + flame,
            fill="#ff6e40", width=3))
        self.draw_ids.append(self.canvas.create_line(
            cx, cy + r, cx, cy + r + flame * 0.5,
            fill="#fff59d", width=2))


class PlayerBullet:
    def __init__(self, x, y, angle):
        self.x = x
        self.y = y
        self.angle = angle
        self.speed = 14
        self.alive = True

    def update(self, canvas):
        self.x += math.sin(self.angle) * self.speed
        self.y -= math.cos(self.angle) * self.speed
        if self.y < -20 or self.x < -20 or self.x > CW + 20:
            self.alive = False
            return
        self._id = canvas.create_oval(
            self.x - 3, self.y - 8, self.x + 3, self.y + 4,
            fill=COLORS["bullet_p"], outline=COLORS["bullet_p2"])

    def destroy(self, canvas):
        canvas.delete(getattr(self, '_id', None))


class EnemyBullet:
    def __init__(self, x, y, vx, vy):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.r = 6
        self.alive = True

    def update(self, canvas):
        self.x += self.vx
        self.y += self.vy
        if self.y > CH + 20 or self.y < -20 or self.x < -20 or self.x > CW + 20:
            self.alive = False
            return
        self._id = canvas.create_oval(
            self.x - self.r, self.y - self.r,
            self.x + self.r, self.y + self.r,
            fill=COLORS["bullet_e"], outline="#fff", width=1)

    def destroy(self, canvas):
        canvas.delete(getattr(self, '_id', None))


class Enemy:
    SHOOT_CHANCE = 0.0
    BULLET_SPEED = 0

    def __init__(self, x, y, level=1):
        self.x = x
        self.y = y
        self.level = level
        self.alive = True
        self.hit_flash = 0
        self.vx = 0
        self.vy = 2.0
        self.hp = level
        self.max_hp = level
        self.r = 14
        self.type = 1
        self.draw_ids = []
        self.shoot_timer = 60
        self.escaped = False

    def update(self, canvas, ship_x, ship_y):
        self._move()
        if self.y > CH + 40:
            self.alive = False
            self.escaped = True
            return []
        self.escaped = False
        self.hit_flash = max(0, self.hit_flash - 1)
        self._draw(canvas)
        new_bullets = self._try_shoot(ship_x, ship_y)
        return new_bullets

    def _move(self):
        self.y += self.vy
        if self.type == 2:
            self.vx = math.sin(self.y * 0.04) * 2.5
            self.x += self.vx
        self.x = max(self.r, min(CW - self.r, self.x))

    def _try_shoot(self, sx, sy):
        self.shoot_timer -= 1
        if self.shoot_timer <= 0 and self.SHOOT_CHANCE > 0:
            self.shoot_timer = random.randint(40, 120)
            if random.random() < self.SHOOT_CHANCE:
                return self._fire(sx, sy)
        return []

    def _fire(self, sx, sy):
        dx = sx - self.x
        dy = sy - self.y
        dist = math.hypot(dx, dy) or 1
        sp = self.BULLET_SPEED

        if self.type == 2:
            perp_x = -dy / dist
            perp_y = dx / dist
            return [EnemyBullet(self.x, self.y + self.r,
                                dx / dist * sp + perp_x * 1.5,
                                dy / dist * sp + perp_y * 1.5),
                    EnemyBullet(self.x, self.y + self.r,
                                dx / dist * sp - perp_x * 1.5,
                                dy / dist * sp - perp_y * 1.5)]
        elif self.type == 3:
            bullets = []
            for i in range(-1, 2):
                a = math.atan2(dy, dx) + i * 0.18
                bullets.append(EnemyBullet(self.x, self.y + self.r,
                                           math.cos(a) * sp,
                                           math.sin(a) * sp))
            return bullets
        else:
            return [EnemyBullet(self.x, self.y + self.r,
                                dx / dist * sp, dy / dist * sp)]

    def hit(self):
        self.hp -= 1
        self.hit_flash = 6
        if self.hp <= 0:
            self.alive = False
            return True
        return False

    def _draw(self, canvas):
        for i in self.draw_ids:
            canvas.delete(i)
        self.draw_ids.clear()

        color = {1: COLORS["enemy1"], 2: COLORS["enemy2"], 3: COLORS["enemy3"]}.get(self.type, COLORS["enemy1"])
        if self.hit_flash > 0:
            color = "#fff"

        cx, cy, r = self.x, self.y, self.r
        if self.type == 1:
            pts = [(cx, cy + r),
                   (cx - r, cy - r * 0.5),
                   (cx - r * 0.5, cy - r),
                   (cx + r * 0.5, cy - r),
                   (cx + r, cy - r * 0.5)]
        elif self.type == 2:
            pts = [(cx - r, cy),
                   (cx, cy - r),
                   (cx + r, cy),
                   (cx, cy + r)]
        else:
            pts = [(cx, cy - r),
                   (cx + r, cy),
                   (cx, cy + r),
                   (cx - r, cy)]

        self.draw_ids.append(canvas.create_polygon(
            *pts, fill=color, outline="#fff", width=2))
        self.draw_ids.append(canvas.create_oval(
            cx - 4, cy - 4, cx + 4, cy + 4, fill="#fff", outline=""))

    def destroy(self, canvas):
        for i in self.draw_ids:
            canvas.delete(i)


class Enemy1(Enemy):
    SHOOT_CHANCE = 0.15
    BULLET_SPEED = 3.5
    def __init__(self, x, y):
        super().__init__(x, y, 1)
        self.type = 1
        self.r = 14
        self.vy = random.uniform(3.0, 4.5)


class Enemy2(Enemy):
    SHOOT_CHANCE = 0.6
    BULLET_SPEED = 5.0
    def __init__(self, x, y):
        super().__init__(x, y, 2)
        self.type = 2
        self.r = 16
        self.vy = random.uniform(2.0, 3.5)


class Enemy3(Enemy):
    SHOOT_CHANCE = 0.9
    BULLET_SPEED = 6.5
    def __init__(self, x, y):
        super().__init__(x, y, 3)
        self.type = 3
        self.r = 18
        self.vy = random.uniform(1.2, 2.0)


class Boss(Enemy):
    SHOOT_CHANCE = 1.0
    BULLET_SPEED = 5.0
    def __init__(self, x, y, level):
        super().__init__(x, y, 10 + level * 5)
        self.type = 99
        self.r = 45
        self.vy = 1.0
        self.target_y = 120
        self.hp = 30 + level * 15
        self.max_hp = self.hp
        self.shoot_timer = 30
        self.phase = 0
        self.phase_timer = 0

    def _move(self):
        if self.y < self.target_y:
            self.y += self.vy
        else:
            self.vx = math.sin(self.phase_timer * 0.02) * 4
            self.x += self.vx
            self.phase_timer += 1
        self.x = max(self.r, min(CW - self.r, self.x))

    def _fire(self, sx, sy):
        self.phase += 1
        if self.phase % 3 == 1:
            bullets = []
            for i in range(5):
                a = math.pi / 2 + (i - 2) * 0.2
                bullets.append(EnemyBullet(
                    self.x, self.y + self.r,
                    math.cos(a) * self.BULLET_SPEED,
                    math.sin(a) * self.BULLET_SPEED))
            return bullets
        elif self.phase % 3 == 2:
            dx, dy = sx - self.x, sy - self.y
            d = math.hypot(dx, dy) or 1
            return [EnemyBullet(self.x, self.y + self.r,
                                dx / d * self.BULLET_SPEED * 1.3,
                                dy / d * self.BULLET_SPEED * 1.3)]
        else:
            bullets = []
            for i in range(8):
                a = i * math.pi / 4
                bullets.append(EnemyBullet(
                    self.x, self.y,
                    math.cos(a) * self.BULLET_SPEED * 0.8,
                    math.sin(a) * self.BULLET_SPEED * 0.8))
            return bullets

    def _draw(self, canvas):
        for i in self.draw_ids:
            canvas.delete(i)
        self.draw_ids.clear()

        cx, cy, r = self.x, self.y, self.r
        color = COLORS["boss_core"] if self.hit_flash > 0 else COLORS["boss"]

        body = [(cx, cy - r),
                (cx + r * 0.7, cy - r * 0.5),
                (cx + r, cy),
                (cx + r * 0.8, cy + r * 0.6),
                (cx + r * 0.3, cy + r),
                (cx - r * 0.3, cy + r),
                (cx - r * 0.8, cy + r * 0.6),
                (cx - r, cy),
                (cx - r * 0.7, cy - r * 0.5)]
        self.draw_ids.append(canvas.create_polygon(
            *body, fill=color, outline="#fff", width=3))
        self.draw_ids.append(canvas.create_oval(
            cx - r * 0.4, cy - r * 0.4,
            cx + r * 0.4, cy + r * 0.4,
            fill="#ffeb3b", outline="#fff", width=2))

        pct = self.hp / self.max_hp
        bw, bh = 200, 12
        bx = (CW - bw) // 2
        by = 55
        self.draw_ids.append(canvas.create_rectangle(
            bx, by, bx + bw, by + bh,
            outline="#fff", fill="#333", width=2))
        self.draw_ids.append(canvas.create_rectangle(
            bx + 1, by + 1, bx + bw * pct, by + bh - 1,
            fill="#ff1744", outline=""))
        self.draw_ids.append(canvas.create_text(
            bx + bw // 2, by + bh // 2,
            text="BOSS", fill="#fff",
            font=("Microsoft YaHei", 8, "bold")))


class PowerUp:
    TYPES = {
        "fire": (COLORS["power_fire"], "F"),
        "health": (COLORS["power_health"], "+"),
        "speed": (COLORS["power_speed"], "S"),
    }

    def __init__(self, x, y, kind=None):
        self.x = x
        self.y = y
        self.r = 12
        self.vy = 1.8
        self.alive = True
        self.kind = kind or random.choice(list(self.TYPES.keys()))
        self.t = 0

    def update(self, canvas):
        self.y += self.vy
        self.t += 1
        if self.y > CH + 20:
            self.alive = False
            return
        color, label = self.TYPES[self.kind]
        offset = math.sin(self.t * 0.15) * 2
        self._id = canvas.create_oval(
            self.x - self.r, self.y - self.r + offset,
            self.x + self.r, self.y + self.r + offset,
            fill=color, outline="#fff", width=2)
        self._id2 = canvas.create_text(
            self.x, self.y + offset,
            text=label, fill="#fff",
            font=("Microsoft YaHei", 10, "bold"))

    def destroy(self, canvas):
        canvas.delete(getattr(self, '_id', None))
        canvas.delete(getattr(self, '_id2', None))


class Particle:
    def __init__(self, x, y, color):
        self.x = x
        self.y = y
        a = random.uniform(0, math.pi * 2)
        sp = random.uniform(2, 7)
        self.vx = math.cos(a) * sp
        self.vy = math.sin(a) * sp
        self.life = random.randint(15, 40)
        self.color = color
        self.alive = True

    def update(self, canvas):
        self.x += self.vx
        self.y += self.vy
        self.vx *= 0.93
        self.vy *= 0.93
        self.life -= 1
        if self.life <= 0:
            self.alive = False
            return
        s = max(1, self.life // 7)
        self._id = canvas.create_oval(
            self.x - s, self.y - s, self.x + s, self.y + s,
            fill=self.color, outline="")

    def destroy(self, canvas):
        canvas.delete(getattr(self, '_id', None))


class Star:
    def __init__(self, layer=0):
        self.layer = layer
        self.x = random.randint(0, CW)
        self.y = random.randint(0, CH)
        self.r = [1, 1.5, 2.5][layer]
        self.speed = [1.0, 2.5, 4.5][layer]
        self.color = [COLORS["star_slow"], COLORS["star_mid"], COLORS["star_fast"]][layer]

    def update(self, canvas):
        self.y += self.speed
        if self.y > CH:
            self.y = 0
            self.x = random.randint(0, CW)
        canvas.create_oval(
            self.x - self.r, self.y - self.r,
            self.x + self.r, self.y + self.r,
            fill=self.color, outline="")


class Game:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("鼠标精灵 - 雷霆战机")
        self.root.resizable(False, False)

        top = ttk.Frame(self.root)
        top.pack(fill="x", padx=10, pady=(8, 0))

        self.score_label = ttk.Label(top, text="得分: 0", font=("Microsoft YaHei", 14, "bold"))
        self.score_label.pack(side="left")
        self.hp_label = ttk.Label(top, text="HP: ♥♥♥", font=("Microsoft YaHei", 14, "bold"))
        self.hp_label.pack(side="left", padx=20)
        self.level_label = ttk.Label(top, text="第 1 关", font=("Microsoft YaHei", 14, "bold"))
        self.level_label.pack(side="left")
        self.power_label = ttk.Label(top, text="火力: ★", font=("Microsoft YaHei", 14, "bold"))
        self.power_label.pack(side="left", padx=20)

        self.restart_btn = ttk.Button(top, text="重新开始", command=self.start)
        self.restart_btn.pack(side="right")

        self.canvas = tk.Canvas(self.root, width=CW, height=CH,
                                bg=COLORS["bg1"], highlightthickness=0)
        self.canvas.pack(padx=10, pady=10)

        self.canvas.bind("<Motion>", self._on_move)
        self.canvas.bind("<Leave>", lambda e: None)

        self.state = "menu"
        self.canvas.bind("<Button-1>", self._on_click)

        self.start()
        self._loop()
        self.root.mainloop()

    def start(self):
        self.canvas.delete("all")
        self.ship = Ship(self.canvas)
        self.bullets_p = []
        self.bullets_e = []
        self.enemies = []
        self.powerups = []
        self.particles = []
        self.stars = ([Star(0) for _ in range(50)] +
                      [Star(1) for _ in range(30)] +
                      [Star(2) for _ in range(15)])
        self.score = 0
        self.level = 1
        self.spawn_timer = 60
        self.kill_count = 0
        self.kills_for_boss = 30
        self.boss_active = False
        self.frame = 0
        self.game_over = False

    def _on_move(self, event):
        if self.state == "playing" and not self.game_over:
            self.ship.set_target(event.x, event.y)

    def _on_click(self, event):
        if self.state == "menu":
            self.state = "playing"
        elif self.state == "over":
            self.start()
            self.state = "playing"

    def _loop(self):
        self.frame += 1
        self.canvas.delete("all")

        for s in self.stars:
            s.update(self.canvas)

        if self.state == "menu":
            self._draw_menu()
        elif self.state == "playing" and not self.game_over:
            self._update_play()
        elif self.game_over:
            self._update_over()

        self._update_ui()
        self.root.after(16, self._loop)

    def _draw_menu(self):
        self.canvas.create_text(
            CW // 2, CH // 2 - 80,
            text="雷霆战机", fill="#29b6f6",
            font=("Microsoft YaHei", 60, "bold"))
        self.canvas.create_text(
            CW // 2, CH // 2 - 20,
            text="鼠标控制飞船移动  |  自动发射子弹",
            fill="#fff", font=("Microsoft YaHei", 16))
        self.canvas.create_text(
            CW // 2, CH // 2 + 20,
            text="躲避敌机和子弹，消灭敌人，收集道具！",
            fill="#fff", font=("Microsoft YaHei", 14))

        self.canvas.create_oval(
            CW // 2 - 100, CH // 2 + 60,
            CW // 2 + 100, CH // 2 + 110,
            fill="#ffc107", outline="#fff", width=2)
        self.canvas.create_text(
            CW // 2, CH // 2 + 85,
            text="点我开始", fill="#333",
            font=("Microsoft YaHei", 16, "bold"))

        self.canvas.create_text(
            CW // 2, CH // 2 + 150,
            text="F 强化火力   + 回血   S 加速",
            fill="#90caf9", font=("Microsoft YaHei", 12))

    def _update_play(self):
        self.ship.update()

        if self.frame % 2 == 0:
            self.bullets_p.extend(self.ship.try_fire())

        self._spawn()

        new_be = []
        for e in self.enemies:
            b = e.update(self.canvas, self.ship.x, self.ship.y)
            new_be.extend(b)
            if e.escaped and not isinstance(e, Boss):
                if self.ship.hit():
                    self._explode(self.ship.x, self.ship.y, "#29b6f6")
        self.bullets_e.extend(new_be)

        for b in self.bullets_p:
            b.update(self.canvas)
        for b in self.bullets_e:
            b.update(self.canvas)
        for p in self.powerups:
            p.update(self.canvas)

        self._check_collisions()

        self.bullets_p = [b for b in self.bullets_p if b.alive]
        self.bullets_e = [b for b in self.bullets_e if b.alive]
        self.enemies = [e for e in self.enemies if e.alive]

        for p in self.particles:
            p.destroy(self.canvas)
        self.particles = [p for p in self.particles if p.alive]
        for p in self.particles:
            p.update(self.canvas)

        for p in self.powerups:
            p.destroy(self.canvas)
        self.powerups = [p for p in self.powerups if p.alive]

        if self.ship.hp <= 0:
            self.game_over = True

    def _update_over(self):
        self._update_play()
        self.canvas.create_rectangle(
            0, 0, CW, CH, fill="#000", stipple="gray50")
        self.canvas.create_text(
            CW // 2, CH // 2 - 40,
            text="游戏结束", fill="#ff1744",
            font=("Microsoft YaHei", 52, "bold"))
        self.canvas.create_text(
            CW // 2, CH // 2 + 20,
            text=f"最终得分: {self.score}", fill="#fff",
            font=("Microsoft YaHei", 22, "bold"))
        self.canvas.create_text(
            CW // 2, CH // 2 + 70,
            text=f"击杀敌机: {self.kill_count}  |  通过关卡: {self.level}",
            fill="#fff", font=("Microsoft YaHei", 14))
        self.canvas.create_text(
            CW // 2, CH // 2 + 120,
            text="点击屏幕再来一局", fill="#ffc107",
            font=("Microsoft YaHei", 16))
        self.state = "over"

    def _spawn(self):
        if self.boss_active:
            return

        self.spawn_timer -= 1
        if self.spawn_timer > 0:
            return

        if self.kill_count > 0 and self.kill_count % self.kills_for_boss == 0:
            self._spawn_boss()
            return

        batch = 1
        if self.level >= 2:
            batch = random.choices([1, 2, 3], weights=[50, 35, 15])[0]
        if self.level >= 4:
            batch = random.choices([1, 2, 3, 4], weights=[30, 35, 25, 10])[0]

        for _ in range(batch):
            r = random.random()
            if self.level <= 1:
                e = Enemy1(random.randint(30, CW - 30), -20 - random.randint(0, 60))
            elif self.level <= 2:
                if r < 0.55:
                    e = Enemy1(random.randint(30, CW - 30), -20 - random.randint(0, 80))
                else:
                    e = Enemy2(random.randint(30, CW - 30), -20 - random.randint(0, 80))
            elif self.level <= 4:
                if r < 0.4:
                    e = Enemy1(random.randint(30, CW - 30), -20 - random.randint(0, 100))
                elif r < 0.75:
                    e = Enemy2(random.randint(30, CW - 30), -20 - random.randint(0, 100))
                else:
                    e = Enemy3(random.randint(30, CW - 30), -20 - random.randint(0, 100))
            else:
                if r < 0.3:
                    e = Enemy1(random.randint(30, CW - 30), -20 - random.randint(0, 120))
                elif r < 0.6:
                    e = Enemy2(random.randint(30, CW - 30), -20 - random.randint(0, 120))
                else:
                    e = Enemy3(random.randint(30, CW - 30), -20 - random.randint(0, 120))

            self.enemies.append(e)

        self.spawn_timer = max(15, random.randint(28, 55) - self.level * 4)

    def _spawn_boss(self):
        self.boss_active = True
        self.enemies.append(Boss(CW // 2, -80, self.level))

    def _check_collisions(self):
        for b in self.bullets_p:
            if not b.alive:
                continue
            for e in self.enemies:
                if not e.alive:
                    continue
                dx, dy = b.x - e.x, b.y - e.y
                if math.hypot(dx, dy) < e.r + 4:
                    b.alive = False
                    destroyed = e.hit()
                    if destroyed:
                        pts = e.max_hp * 10
                        self.score += pts
                        self.kill_count += 1
                        self._explode(e.x, e.y, COLORS["explode"])
                        self._maybe_drop(e.x, e.y, e.type)
                        if isinstance(e, Boss):
                            self.boss_active = False
                            self.level += 1
                            self.kills_for_boss += 15
                    break

        ship = self.ship
        for b in self.bullets_e:
            if not b.alive:
                continue
            dx, dy = b.x - ship.x, b.y - ship.y
            if math.hypot(dx, dy) < ship.r + b.r - 4:
                b.alive = False
                if ship.hit():
                    self._explode(ship.x, ship.y, "#29b6f6")

        for e in self.enemies:
            if not e.alive or isinstance(e, Boss):
                continue
            dx, dy = e.x - ship.x, e.y - ship.y
            if math.hypot(dx, dy) < e.r + ship.r - 4:
                self._explode(e.x, e.y, COLORS["explode"])
                e.alive = False
                if ship.hit():
                    self._explode(ship.x, ship.y, "#29b6f6")

        for p in self.powerups:
            if not p.alive:
                continue
            dx, dy = p.x - ship.x, p.y - ship.y
            if math.hypot(dx, dy) < ship.r + p.r:
                p.alive = False
                self._apply_power(p.kind)

    def _apply_power(self, kind):
        if kind == "fire":
            self.ship.power = min(4, self.ship.power + 1)
            self.ship.power_timer = 600
        elif kind == "health":
            self.ship.hp = min(self.ship.max_hp, self.ship.hp + 1)
        elif kind == "speed":
            self.ship.speed_mult = 1.6
            self.ship.speed_timer = 400

    def _maybe_drop(self, x, y, etype):
        chance = 0.15 if etype == 1 else 0.3 if etype == 2 else 0.5
        if random.random() < chance:
            self.powerups.append(PowerUp(x, y))

    def _explode(self, x, y, color):
        for _ in range(20):
            self.particles.append(Particle(x, y, color))

    def _update_ui(self):
        self.score_label.config(text=f"得分: {self.score}")
        hp = "♥" * max(0, self.ship.hp) + "♡" * max(0, self.ship.max_hp - self.ship.hp)
        self.hp_label.config(text=f"HP: {hp}")
        self.level_label.config(text=f"第 {self.level} 关")
        stars = "★" * self.ship.power
        self.power_label.config(text=f"火力: {stars}")


if __name__ == "__main__":
    Game()