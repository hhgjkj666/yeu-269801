import pygame
import math
import random
import sys
import asyncio

# ==================== 初始化 ====================
pygame.display.init()  # wasm：先起视频驱动，全量 init 会顺带初始化音频把 display 抢掉
pygame.font.init()

WIDTH, HEIGHT = 960, 680
screen = pygame.display.set_mode((WIDTH, HEIGHT))
np = None  # 网页版：不引入 numpy——pygbag 会为它现场装 wheel，装完 SDL 视频驱动就废了
try:
    pygame.mixer.init(frequency=44100, size=-16, channels=1, buffer=512)
    AUDIO = True
except Exception:
    AUDIO = False

pygame.display.set_caption("梦幻切水果 · 仙女魔法棒")
clock = pygame.time.Clock()

# ==================== 音效合成 ====================
SAMPLE_RATE = 44100

def make_sound(freq1, freq2, dur, vol, wave="sine"):
    if not AUDIO or np is None: return None   # 网页版：没有 numpy 就静音
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    freq = np.linspace(freq1, freq2, n)
    
    if wave == "sine": data = np.sin(2 * np.pi * freq * t)
    elif wave == "square": data = np.sign(np.sin(2 * np.pi * freq * t))
    elif wave == "saw": data = 2 * (t * freq - np.floor(0.5 + t * freq))
    elif wave == "noise": data = np.random.uniform(-1, 1, n)
    
    env = np.ones(n)
    f = int(n * 0.1)
    env[:f] = np.linspace(0, 1, f)
    env[-f:] = np.linspace(1, 0, f)
    data *= env * vol
    data = (data * 32767).astype(np.int16)
    data = np.column_stack((data, data)) # 双声道防报错
    return pygame.sndarray.make_sound(data)

SFX = {
    "watermelon": make_sound(800, 400, 0.15, 0.3, "sine"),   
    "orange":     make_sound(1200, 800, 0.1, 0.25, "sine"),  
    "apple":      make_sound(600, 200, 0.12, 0.3, "square"), 
    "bomb":       make_sound(200, 50, 0.5, 0.4, "saw"),      
}

def play(name):
    if AUDIO and SFX.get(name):
        try: SFX[name].play()
        except Exception: pass

# ==================== 梦幻颜色 & 字体 ====================
BG_TOP = (255, 182, 193)    # 浅粉
BG_BOTTOM = (176, 196, 222) # 浅蓝紫

WHITE = (255, 255, 255)
PINK = (255, 105, 180)
LILAC = (218, 112, 214)
GOLD = (255, 215, 0)
MINT = (152, 251, 152)
CORAL = (255, 127, 80)

# 修复中文显示为方块的问题
font_name = "simhei"
try:
    f_big = pygame.font.SysFont(font_name, 70, bold=True)   # 超大字体用于结算
    f_mid = pygame.font.SysFont(font_name, 30, bold=True)
    f_sml = pygame.font.SysFont(font_name, 20)
except Exception:
    f_big = pygame.font.Font(None, 70)
    f_mid = pygame.font.Font(None, 30)
    f_sml = pygame.font.Font(None, 20)

# ==================== 星星粒子特效 ====================
class StarParticle:
    def __init__(self, x, y, color):
        self.x, self.y = x, y
        ang = random.uniform(0, math.pi * 2)
        spd = random.uniform(2, 8)
        self.vx = math.cos(ang) * spd
        self.vy = math.sin(ang) * spd
        self.life = random.uniform(0.4, 1.0)
        self.max_life = self.life
        self.color = color
        self.size = random.uniform(3, 8)
        self.rot = random.uniform(0, 6.28)

    def update(self, dt):
        self.x += self.vx
        self.y += self.vy
        self.vy += 0.1
        self.vx *= 0.95
        self.life -= dt
        self.rot += 0.1
        return self.life > 0

    def draw(self, surf):
        t = max(0, self.life / self.max_life)
        r = int(self.size * t) + 1
        points = []
        for i in range(5):
            angle = self.rot + i * (math.pi * 2 / 5)
            px = self.x + math.cos(angle) * r
            py = self.y + math.sin(angle) * r
            points.append((px, py))
            angle2 = angle + math.pi / 5
            px2 = self.x + math.cos(angle2) * (r * 0.4)
            py2 = self.y + math.sin(angle2) * (r * 0.4)
            points.append((px2, py2))
        
        color = (int(self.color[0]*t), int(self.color[1]*t), int(self.color[2]*t))
        pygame.draw.polygon(surf, color, points)

particles = []
def burst(x, y, color, n=20):
    for _ in range(n):
        particles.append(StarParticle(x, y, color))

# ==================== 背景云朵 ====================
class Cloud:
    def __init__(self):
        self.x = random.randint(-200, WIDTH + 200)
        self.y = random.randint(50, HEIGHT // 2)
        self.speed = random.uniform(0.2, 0.6)
        self.size = random.uniform(30, 70)

    def update(self):
        self.x += self.speed
        if self.x > WIDTH + 150:
            self.x = -150
            self.y = random.randint(50, HEIGHT // 2)

    def draw(self, surf):
        s = int(self.size)
        pygame.draw.circle(surf, (255, 255, 255, 100), (int(self.x), int(self.y)), s)
        pygame.draw.circle(surf, (255, 255, 255, 100), (int(self.x - s*0.7), int(self.y + s*0.3)), s*0.7)
        pygame.draw.circle(surf, (255, 255, 255, 100), (int(self.x + s*0.7), int(self.y + s*0.2)), s*0.6)

clouds = [Cloud() for _ in range(5)]

# ==================== 水果对象 ====================
class Fruit:
    def __init__(self, x, y):
        self.x, self.y = x, y
        self.r = 38
        self.type = random.choice(["watermelon", "orange", "apple", "bomb"])
        
        self.vx = random.uniform(-3, 3)
        self.vy = random.uniform(-22, -18) # 极高抛物线
        
        self.sliced = False
        self.alive = True
        self.rot = random.uniform(0, 6.28)
        self.split_x = 0 

    def update(self, dt):
        if not self.alive: return
        self.x += self.vx
        self.y += self.vy
        self.vy += 0.35
        
        if self.sliced:
            self.split_x += 7 
            self.y += 2 
            
        if self.y > HEIGHT + 100:
            self.alive = False

    def draw(self, surf):
        if not self.alive or self.y < -100: return
        
        if self.sliced and self.type != "bomb":
            pygame.draw.circle(surf, WHITE, (int(self.x - self.split_x), int(self.y - self.split_x*0.2)), self.r//2 + 2)
            c = (230, 50, 50) if self.type=="watermelon" else (GOLD if self.type=="orange" else (220, 30, 30))
            pygame.draw.circle(surf, c, (int(self.x - self.split_x), int(self.y - self.split_x*0.2)), self.r//2)
            
            pygame.draw.circle(surf, WHITE, (int(self.x + self.split_x), int(self.y + self.split_x*0.2)), self.r//2 + 2)
            pygame.draw.circle(surf, c, (int(self.x + self.split_x), int(self.y + self.split_x*0.2)), self.r//2)
            return
            
        if self.type == "bomb":
            pygame.draw.circle(surf, (50, 50, 60), (int(self.x), int(self.y)), self.r)
            pygame.draw.circle(surf, (200, 50, 50), (int(self.x), int(self.y)), self.r, 3)
            pygame.draw.line(surf, GOLD, (self.x, self.y - self.r), (self.x + 15, self.y - self.r - 15), 4)
            return

        if self.type == "watermelon":
            pygame.draw.circle(surf, (144, 238, 144), (int(self.x), int(self.y)), self.r)
            pygame.draw.circle(surf, (34, 139, 34), (int(self.x), int(self.y)), self.r, 4)
            pygame.draw.circle(surf, (255, 105, 180), (int(self.x), int(self.y)), self.r - 8)
            for _ in range(5):
                pygame.draw.circle(surf, (255, 255, 255), (int(self.x + random.randint(-15, 15)), int(self.y + random.randint(-15, 15))), 3)
        elif self.type == "orange":
            pygame.draw.circle(surf, (255, 165, 0), (int(self.x), int(self.y)), self.r)
            pygame.draw.circle(surf, (255, 200, 100), (int(self.x), int(self.y)), self.r, 3)
            pygame.draw.circle(surf, WHITE, (int(self.x - self.r*0.3), int(self.y - self.r*0.3)), self.r//4)
        elif self.type == "apple":
            pygame.draw.circle(surf, (255, 99, 71), (int(self.x), int(self.y)), self.r)
            pygame.draw.circle(surf, (200, 50, 50), (int(self.x), int(self.y)), self.r, 2)
            pygame.draw.ellipse(surf, MINT, (self.x - 5, self.y - self.r - 10, 15, 10))
            pygame.draw.line(surf, (139, 69, 19), (self.x, self.y - self.r), (self.x, self.y - self.r - 15), 3)

# ==================== 游戏主循环 ====================
async def main():
    score = 0
    time_left = 30.0
    state = "playing"
    fruits = []
    spawn_timer = 0
    
    mouse_prev = pygame.mouse.get_pos()
    swing_angle = 0
    is_slicing = False
    trail_points = []
    
    pygame.mouse.set_visible(False)

    # 预渲染梦幻渐变背景
    bg_surf = pygame.Surface((WIDTH, HEIGHT))
    for y in range(HEIGHT):
        t = y / HEIGHT
        r = int(BG_TOP[0] * (1-t) + BG_BOTTOM[0] * t)
        g = int(BG_TOP[1] * (1-t) + BG_BOTTOM[1] * t)
        b = int(BG_TOP[2] * (1-t) + BG_BOTTOM[2] * t)
        pygame.draw.line(bg_surf, (r, g, b), (0, y), (WIDTH, y))

    while True:
        dt = clock.tick(60) / 1000.0
        await asyncio.sleep(0)
        mx, my = pygame.mouse.get_pos()
        
        dx, dy = mx - mouse_prev[0], my - mouse_prev[1]
        dist = math.hypot(dx, dy)
        if dist > 5:
            swing_angle = math.atan2(dy, dx)
            is_slicing = True
        else:
            is_slicing = False
        mouse_prev = (mx, my)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if state != "playing":
                if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                    pygame.mouse.set_visible(True)
                    return await main()

        if state == "playing":
            time_left -= dt
            if time_left <= 0:
                state = "gameover"

            if is_slicing or pygame.mouse.get_pressed()[0]:
                trail_points.append((mx, my))
                if len(trail_points) > 8: trail_points.pop(0)
                
                for f in fruits:
                    if not f.alive or f.sliced: continue
                    if math.hypot(f.x - mx, f.y - my) < f.r + 25:
                        if f.type == "bomb":
                            f.alive = False
                            state = "gameover"
                            play("bomb")
                            burst(f.x, f.y, CORAL, 50)
                        else:
                            f.sliced = True
                            f.vx = math.cos(swing_angle) * 6
                            f.vy = math.sin(swing_angle) * 6 - 3
                            
                            if f.type == "watermelon":
                                score += 10
                                play("watermelon")
                                burst(f.x, f.y, PINK, 20)
                            elif f.type == "orange":
                                score += 15
                                play("orange")
                                burst(f.x, f.y, GOLD, 20)
                            elif f.type == "apple":
                                score += 20
                                play("apple")
                                burst(f.x, f.y, CORAL, 20)
            else:
                trail_points.clear()

        if state == "playing":
            spawn_timer -= dt
            if spawn_timer <= 0:
                spawn_timer = random.uniform(0.5, 0.8)
                for _ in range(random.randint(1, 2)):
                    x = random.randint(100, WIDTH - 100)
                    y = HEIGHT + 50
                    f = Fruit(x, y)
                    if random.random() < 0.08: f.type = "bomb"
                    fruits.append(f)

        for f in fruits: f.update(dt)
        fruits = [f for f in fruits if f.alive]
        particles[:] = [p for p in particles if p.update(dt)]
        for c in clouds: c.update()

        # ==================== 绘制 ====================
        screen.blit(bg_surf, (0, 0))
        for c in clouds: c.draw(screen)
        for f in fruits: f.draw(screen)
        for p in particles: p.draw(screen)

        # 绘制魔法棒
        if len(trail_points) > 1:
            for i in range(1, len(trail_points)):
                colors = [PINK, LILAC, GOLD, MINT]
                color = colors[i % len(colors)]
                width = int(2 + (i / len(trail_points)) * 8)
                pygame.draw.line(screen, color, trail_points[i-1], trail_points[i], width)

        stick_len = 70
        cos_a = math.cos(swing_angle)
        sin_a = math.sin(swing_angle)
        tip = (mx, my)
        base_x = mx - cos_a * stick_len
        base_y = my - sin_a * stick_len
        
        pygame.draw.line(screen, (255, 182, 193), (mx, my), (base_x, base_y), 6)
        pygame.draw.circle(screen, GOLD, (int(base_x), int(base_y)), 8)
        
        star_r = 15 + math.sin(pygame.time.get_ticks() * 0.01) * 3
        star_pts = []
        for i in range(5):
            angle = swing_angle + i * (math.pi * 2 / 5) - math.pi/2
            px = mx + math.cos(angle) * star_r
            py = my + math.sin(angle) * star_r
            star_pts.append((px, py))
            angle2 = angle + math.pi / 5
            px2 = mx + math.cos(angle2) * (star_r * 0.4)
            py2 = my + math.sin(angle2) * (star_r * 0.4)
            star_pts.append((px2, py2))
        pygame.draw.polygon(screen, GOLD, star_pts)
        pygame.draw.polygon(screen, WHITE, star_pts, 2)

        # HUD
        screen.blit(f_mid.render(f"✨ 得分: {score}", True, WHITE), (20, 20))
        screen.blit(f_mid.render(f"⏳ 倒计时: {max(0, int(time_left))}s", True, WHITE), (WIDTH - 220, 20))
        screen.blit(f_sml.render("挥动魔法棒切开水果，避开黑刺球哦~", True, (255, 255, 255)), (20, HEIGHT - 30))

        # ==================== 超级华丽的结算页面 ====================
        if state == "gameover":
            # 半透明毛玻璃遮罩
            ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            ov.fill((255, 255, 255, 120)) 
            screen.blit(ov, (0, 0))
            
            # 居中卡片
            card_w, card_h = 550, 400
            card_x = (WIDTH - card_w) // 2
            card_y = (HEIGHT - card_h) // 2
            
            card_surf = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
            pygame.draw.rect(card_surf, (255, 255, 255, 240), (0, 0, card_w, card_h), border_radius=20)
            pygame.draw.rect(card_surf, PINK, (0, 0, card_w, card_h), 4, border_radius=20)
            screen.blit(card_surf, (card_x, card_y))
            
            # 1. 结束大字
            if time_left <= 0:
                title_text = "✨ 魔法时间到啦 ✨"
                title_color = LILAC
            else:
                title_text = "💥 哎呀！切到黑刺球了 💥"
                title_color = CORAL
                
            t_surf = f_mid.render(title_text, True, title_color)
            screen.blit(t_surf, (WIDTH//2 - t_surf.get_width()//2, card_y + 50))
            
            # 2. 巨型最终得分
            score_label = f_mid.render("最终得分", True, (150, 150, 150))
            screen.blit(score_label, (WIDTH//2 - score_label.get_width()//2, card_y + 130))
            
            s_surf = f_big.render(f"{score}", True, PINK)
            screen.blit(s_surf, (WIDTH//2 - s_surf.get_width()//2, card_y + 170))
            
            # 3. 提示文字
            tip = f_sml.render("按 R 键重新施展魔法", True, (100, 100, 100))
            screen.blit(tip, (WIDTH//2 - tip.get_width()//2, card_y + 320))

        pygame.display.flip()

if __name__ == "__main__":
    asyncio.run(main())
