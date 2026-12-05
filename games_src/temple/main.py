import pygame
import random
import sys
import math
import os
import asyncio

# 初始化
pygame.init()

# ============ 基础配置 ============
WIDTH, HEIGHT = 800, 600
FPS = 60
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Temple Run - Tom Cat Escape (Blood Glass Lava)")
clock = pygame.time.Clock()

# ============ 颜色 ============
SKY_TOP = (30, 10, 20)        
SKY_BOTTOM = (80, 20, 30)     
GROUND = (40, 35, 40)         
TEXT_COLOR = (220, 220, 220)  
EYE_COLOR = (255, 50, 50)     

# 炽热红色的玻璃与岩浆配色
LAVA_DARK = (150, 20, 10)
LAVA_BRIGHT = (255, 60, 0)
LAVA_WHITE_HOT = (255, 200, 100)
GLASS_TINT = (180, 30, 30, 90)      # 血红色的半透明玻璃板
GLASS_REFLECT = (255, 150, 150, 50) # 玻璃上的红色反光
GLASS_EDGE = (255, 50, 50, 220)     # 跑道边缘的红光

# ============ 透视参数 ============
HORIZON = 220
GROUND_Y = HEIGHT
LANE_X_NEAR = [200, 400, 600]
LANE_X_FAR = [350, 400, 450]

FONT = pygame.font.Font(None, 30)
BIG_FONT = pygame.font.Font(None, 60)
MONSTER_SCREAM_FONT = pygame.font.Font(None, 45)
CAT_SCREAM_FONT = pygame.font.Font(None, 46)

# ============ 玩家类 (平滑版汤姆猫背影) ============
class TomCatPlayer:
    def __init__(self):
        self.lane = 1          
        self.y_offset = 0      
        self.jump_vel = 0
        self.is_jumping = False
        self.is_sliding = False
        self.slide_timer = 0
        
        self.base_width = 70
        self.base_height = 90
        self.anim_timer = 0

    def jump(self):
        if not self.is_jumping and not self.is_sliding:
            self.is_jumping = True
            self.jump_vel = 16

    def slide(self):
        if not self.is_jumping and not self.is_sliding:
            self.is_sliding = True
            self.slide_timer = 30

    def move(self, direction):
        new_lane = self.lane + direction
        if 0 <= new_lane <= 2:
            self.lane = new_lane

    def update(self):
        self.anim_timer += 1
        if self.is_jumping:
            self.y_offset += self.jump_vel
            self.jump_vel -= 1
            if self.y_offset <= 0:
                self.y_offset = 0
                self.is_jumping = False
                self.jump_vel = 0
        if self.is_sliding:
            self.slide_timer -= 1
            if self.slide_timer <= 0:
                self.is_sliding = False

    def draw(self, surface):
        x = LANE_X_NEAR[self.lane]
        base_y = GROUND_Y - 40 - self.y_offset
        
        w = self.base_width
        h = self.base_height
        
        CAT_BLUE = (110, 140, 170)
        CAT_DARK = (80, 100, 130)
        CAT_WHITE = (240, 240, 240)

        if self.is_sliding:
            w = int(self.base_width * 1.6)
            h = int(self.base_height * 0.4)
            pygame.draw.ellipse(surface, CAT_BLUE, (x - w//2, base_y - h, w, h))
            tail_wag = math.sin(self.anim_timer * 0.5) * 15
            pygame.draw.line(surface, CAT_BLUE, (x, base_y - h//2), (x + w*0.8, base_y + tail_wag), 8)
            pygame.draw.ellipse(surface, CAT_DARK, (x - 25, base_y - 12, 20, 12))
            pygame.draw.ellipse(surface, CAT_DARK, (x + 5, base_y - 12, 20, 12))
        else:
            tail_wag = math.sin(self.anim_timer * 0.4) * 25
            tail_start = (x, base_y - h * 0.6)
            tail_mid = (x + 30 + tail_wag * 0.5, base_y - h * 0.8)
            tail_end = (x + 40 + tail_wag, base_y - h * 0.4) 
            pygame.draw.line(surface, CAT_BLUE, tail_start, tail_mid, 12)
            pygame.draw.line(surface, CAT_BLUE, tail_mid, tail_end, 10)
            tail_tip = (tail_end[0] + 10, tail_end[1] + 10)
            pygame.draw.line(surface, CAT_DARK, tail_end, tail_tip, 8)

            leg_w = 10
            if self.is_jumping:
                pygame.draw.line(surface, CAT_DARK, (x - 20, base_y - 30), (x - 20, base_y + 10), leg_w)
                pygame.draw.line(surface, CAT_DARK, (x + 20, base_y - 30), (x + 20, base_y + 10), leg_w)
                pygame.draw.line(surface, CAT_DARK, (x - 10, base_y - 25), (x - 10, base_y + 5), leg_w)
                pygame.draw.line(surface, CAT_DARK, (x + 10, base_y - 25), (x + 10, base_y + 5), leg_w)
            else:
                leg_phase = math.sin(self.anim_timer * 0.5) * 15
                pygame.draw.line(surface, CAT_DARK, (x - 20, base_y - 30), (x - 20 - leg_phase, base_y), leg_w)
                pygame.draw.line(surface, CAT_DARK, (x + 12, base_y - 30), (x + 12 + leg_phase, base_y), leg_w)
                pygame.draw.line(surface, CAT_DARK, (x + 20, base_y - 30), (x + 20 + leg_phase, base_y), leg_w)
                pygame.draw.line(surface, CAT_DARK, (x - 12, base_y - 30), (x - 12 - leg_phase, base_y), leg_w)

            pygame.draw.ellipse(surface, CAT_BLUE, (x - w//2, base_y - h, w, h))
            pygame.draw.ellipse(surface, CAT_WHITE, (x - w//3, base_y - h//3, int(w*0.66), h//3))

            head_w = w * 1.1
            head_y = base_y - h - 5
            
            pygame.draw.polygon(surface, CAT_BLUE, [
                (x - head_w//2 + 10, head_y + 10), 
                (x - head_w//2 - 15, head_y - 30), 
                (x - head_w//4, head_y - 5)
            ])
            pygame.draw.polygon(surface, (255, 180, 180), [
                (x - head_w//2 + 5, head_y + 5), 
                (x - head_w//2 - 10, head_y - 22), 
                (x - head_w//4, head_y - 2)
            ])
            
            pygame.draw.polygon(surface, CAT_BLUE, [
                (x + head_w//2 - 10, head_y + 10), 
                (x + head_w//2 + 15, head_y - 30), 
                (x + head_w//4, head_y - 5)
            ])
            pygame.draw.polygon(surface, (255, 180, 180), [
                (x + head_w//2 - 5, head_y + 5), 
                (x + head_w//2 + 10, head_y - 22), 
                (x + head_w//4, head_y - 2)
            ])

            pygame.draw.circle(surface, CAT_BLUE, (int(x), int(head_y)), int(head_w//2))
            pygame.draw.ellipse(surface, CAT_WHITE, (x - head_w//4, head_y - head_w//4, head_w//2, head_w//2))

            ahoge_wag = math.sin(self.anim_timer * 0.6) * 8
            pygame.draw.line(surface, CAT_BLUE, (x, head_y - head_w//2), (x + ahoge_wag, head_y - head_w//2 - 15), 5)


# ============ 100个不一样的怪兽生成器 ============
class MonsterFactory:
    def __init__(self):
        self.available_ids = list(range(100))
        random.shuffle(self.available_ids)
        
        self.colors = [
            (180, 50, 50), (50, 180, 50), (50, 50, 180), 
            (180, 180, 50), (180, 50, 180), (50, 180, 180),
            (120, 60, 20), (60, 20, 120), (200, 100, 150)
        ]

    def get_monster(self, lane):
        if not self.available_ids:
            self.available_ids = list(range(100))
            random.shuffle(self.available_ids)
            
        m_id = self.available_ids.pop()
        kind = "block" if m_id < 50 else "bar"
        
        return Obstacle(lane, kind, m_id, self.colors)

# ============ 障碍物类 ============
class Obstacle:
    def __init__(self, lane, kind, m_id, colors):
        self.lane = lane
        self.kind = kind        
        self.distance = 1.0     
        self.speed = 0.012
        self.passed = False
        self.anim_timer = random.randint(0, 100)
        
        self.m_id = m_id
        self.body_color = random.choice(colors)
        self.eye_count = random.choice([1, 2, 2, 3, 5])
        self.has_horns = random.choice([True, False, False])
        self.mouth_type = random.choice(["saw", "open", "none"])

    def update(self):
        self.distance -= self.speed
        self.anim_timer += 1

    def get_rect_and_scale(self):
        t = self.distance
        x = LANE_X_FAR[self.lane] + (LANE_X_NEAR[self.lane] - LANE_X_FAR[self.lane]) * (1 - t)
        y = HORIZON + (GROUND_Y - HORIZON) * (1 - t)
        scale = (1 - t) * 1.0 + 0.1
        return x, y, scale

    def draw(self, surface):
        x, y, scale = self.get_rect_and_scale()
        
        if self.kind == "block":
            w = int((50 + (self.m_id % 5) * 10) * scale)
            h = int((50 + (self.m_id % 3) * 15) * scale)
            rect_x = x - w // 2
            rect_y = y - h - 10
        else:
            w = int(120 * scale)
            h = int(40 * scale)
            rect_x = x - w // 2
            rect_y = y - int(90 * scale)
            
        if self.m_id % 4 == 0:
            pygame.draw.ellipse(surface, self.body_color, (rect_x, rect_y, w, h))
        elif self.m_id % 4 == 1:
            pygame.draw.rect(surface, self.body_color, (rect_x, rect_y, w, h), border_radius=int(10*scale))
        elif self.m_id % 4 == 2:
            pygame.draw.polygon(surface, self.body_color, [
                (x, rect_y), (x + w//2, rect_y + h//2), (x, rect_y + h), (x - w//2, rect_y + h//2)
            ])
        else:
            pygame.draw.polygon(surface, self.body_color, [
                (rect_x + 10*scale, rect_y), (rect_x + w - 10*scale, rect_y),
                (rect_x + w, rect_y + h), (rect_x, rect_y + h)
            ])
            
        if self.has_horns:
            horn_color = (min(255, self.body_color[0] + 50), min(255, self.body_color[1] + 50), min(255, self.body_color[2] + 50))
            pygame.draw.polygon(surface, horn_color, [
                (rect_x + w*0.2, rect_y), (rect_x + w*0.1, rect_y - 15*scale), (rect_x + w*0.3, rect_y)
            ])
            pygame.draw.polygon(surface, horn_color, [
                (rect_x + w*0.7, rect_y), (rect_x + w*0.9, rect_y - 15*scale), (rect_x + w*0.8, rect_y)
            ])

        eye_r = int(8 * scale)
        eye_y = rect_y + h * 0.3
        
        if self.eye_count == 1:
            pygame.draw.circle(surface, (255, 255, 255), (int(x), int(eye_y)), eye_r)
            pygame.draw.circle(surface, (255, 0, 0), (int(x), int(eye_y)), int(eye_r * 0.5))
        elif self.eye_count == 2:
            pygame.draw.circle(surface, (255, 255, 255), (int(x - w*0.2), int(eye_y)), eye_r)
            pygame.draw.circle(surface, (255, 0, 0), (int(x - w*0.2), int(eye_y)), int(eye_r * 0.5))
            pygame.draw.circle(surface, (255, 255, 255), (int(x + w*0.2), int(eye_y)), eye_r)
            pygame.draw.circle(surface, (255, 0, 0), (int(x + w*0.2), int(eye_y)), int(eye_r * 0.5))
        elif self.eye_count == 3:
            pygame.draw.circle(surface, (255, 255, 255), (int(x), int(eye_y - 5*scale)), eye_r)
            pygame.draw.circle(surface, (255, 0, 0), (int(x), int(eye_y - 5*scale)), int(eye_r * 0.5))
            pygame.draw.circle(surface, (255, 255, 255), (int(x - w*0.25), int(eye_y + 5*scale)), eye_r)
            pygame.draw.circle(surface, (255, 0, 0), (int(x - w*0.25), int(eye_y + 5*scale)), int(eye_r * 0.5))
            pygame.draw.circle(surface, (255, 255, 255), (int(x + w*0.25), int(eye_y + 5*scale)), eye_r)
            pygame.draw.circle(surface, (255, 0, 0), (int(x + w*0.25), int(eye_y + 5*scale)), int(eye_r * 0.5))
        else:
            for i in range(5):
                ex = rect_x + w * (0.2 + i * 0.15)
                pygame.draw.circle(surface, (255, 255, 255), (int(ex), int(eye_y)), int(eye_r * 0.7))
                pygame.draw.circle(surface, (255, 0, 0), (int(ex), int(eye_y)), int(eye_r * 0.3))

        if self.mouth_type == "saw":
            mouth_y = rect_y + h * 0.7
            points = []
            for i in range(5):
                px = rect_x + w * 0.2 + (w * 0.6 / 4) * i
                py = mouth_y + (int(6*scale) if i % 2 == 0 else 0)
                points.append((px, py))
            pygame.draw.lines(surface, (0, 0, 0), False, points, max(1, int(3*scale)))
        elif self.mouth_type == "open":
            mouth_y = rect_y + h * 0.7
            pygame.draw.ellipse(surface, (0, 0, 0), (x - w*0.3, mouth_y - 5*scale, w*0.6, h*0.3))

    def collide(self, player):
        if self.distance > 0.12:
            return False
        if self.lane != player.lane:
            return False
        if self.kind == "block":
            return not player.is_jumping and player.y_offset < 40
        else:
            return not player.is_sliding

# ============ 背景与玻璃岩浆跑道绘制 (血红版) ============
def draw_background(surface, offset, time_tick):
    # 1. 绘制天空和远景怪兽
    for y in range(HORIZON):
        r = int(SKY_TOP[0] + (SKY_BOTTOM[0] - SKY_TOP[0]) * (y / HORIZON))
        g = int(SKY_TOP[1] + (SKY_BOTTOM[1] - SKY_TOP[1]) * (y / HORIZON))
        b = int(SKY_TOP[2] + (SKY_BOTTOM[2] - SKY_TOP[2]) * (y / HORIZON))
        pygame.draw.line(surface, (r, g, b), (0, y), (WIDTH, y))

    monster_back = []
    for x in range(0, WIDTH + 20, 20):
        y_offset = math.sin(x * 0.02 + time_tick * 0.001) * 15 + math.cos(x * 0.05) * 10
        monster_back.append((x, HORIZON + y_offset))
    monster_back.append((WIDTH, HORIZON + 50))
    monster_back.append((0, HORIZON + 50))
    pygame.draw.polygon(surface, (20, 15, 15), monster_back)

    blink = 1.0
    if (time_tick // 200) % 5 == 0:
        blink = abs(math.sin(time_tick * 0.02)) 

    eye1_x, eye1_y = 250, 120
    pygame.draw.ellipse(surface, (10, 5, 5), (eye1_x - 60, eye1_y - 40 * blink, 120, 80 * blink))
    if blink > 0.2:
        pygame.draw.ellipse(surface, EYE_COLOR, (eye1_x - 40, eye1_y - 25 * blink, 80, 50 * blink))
        pygame.draw.ellipse(surface, (0, 0, 0), (eye1_x - 10, eye1_y - 25 * blink, 20, 50 * blink))

    eye2_x, eye2_y = 550, 120
    pygame.draw.ellipse(surface, (10, 5, 5), (eye2_x - 60, eye2_y - 40 * blink, 120, 80 * blink))
    if blink > 0.2:
        pygame.draw.ellipse(surface, EYE_COLOR, (eye2_x - 40, eye2_y - 25 * blink, 80, 50 * blink))
        pygame.draw.ellipse(surface, (0, 0, 0), (eye2_x - 10, eye2_y - 25 * blink, 20, 50 * blink))

    # 2. 绘制基础的暗色深渊地面（非跑道区域）
    pygame.draw.rect(surface, GROUND, (0, HORIZON, WIDTH, HEIGHT - HORIZON))

    # ================= 玻璃与岩浆跑道核心 (血红版) =================
    left_far = LANE_X_FAR[0] - 30
    left_near = LANE_X_NEAR[0] - 100
    right_far = LANE_X_FAR[2] + 30
    right_near = LANE_X_NEAR[2] + 100

    track_surface = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    
    # A. 铺底：流动的红色岩浆
    for i in range(20):
        t = i / 20
        y = HORIZON + (GROUND_Y - HORIZON) * t
        flow = math.sin(time_tick * 0.05 + i * 0.5) * 15
        lx = left_far + (left_near - left_far) * t - flow * t
        rx = right_far + (right_near - right_far) * t + flow * t
        
        # 更加鲜红的岩浆交替
        color = LAVA_DARK if i % 2 == 0 else LAVA_BRIGHT
        if i % 4 == 0:
            color = LAVA_WHITE_HOT # 偶尔加入极其耀眼的亮黄色反光
            
        pygame.draw.line(track_surface, color, (lx, y), (rx, y), max(2, int(10 * t)))
        
    # B. 覆盖：血红色的半透明玻璃板
    pygame.draw.polygon(track_surface, GLASS_TINT, [
        (left_far, HORIZON), (right_far, HORIZON),
        (right_near, GROUND_Y), (left_near, GROUND_Y)
    ])
    
    # C. 玻璃上的血色高光反射
    for i in range(6):
        reflect_offset = (time_tick * 2 + i * 120) % (WIDTH + 200) - 100
        pygame.draw.polygon(track_surface, GLASS_REFLECT, [
            (left_far + reflect_offset, HORIZON), 
            (left_far + reflect_offset + 40, HORIZON),
            (left_near + reflect_offset - 80, GROUND_Y),
            (left_near + reflect_offset - 120, GROUND_Y)
        ])

    # D. 玻璃横向接缝（透出极其耀眼的红光）
    for i in range(12):
        t = ((i / 12) + offset) % 1.0
        y = HORIZON + (GROUND_Y - HORIZON) * t
        lx = left_far + (left_near - left_far) * t
        rx = right_far + (right_near - right_far) * t
        
        # 接缝红光闪烁
        seam_alpha = 180 + int(75 * math.sin(time_tick * 0.1 + i))
        seam_color = (255, 30, 30, seam_alpha) 
        
        # 粗壮的接缝红光
        pygame.draw.line(track_surface, seam_color, (lx, y), (rx, y), max(3, int(8 * t)))
        # 缝隙上方的反光白点
        pygame.draw.line(track_surface, (255, 200, 200, 150), (lx, y - 2), (rx, y - 2), max(1, int(3 * t)))

    # E. 跑道边缘的红光警戒线
    pygame.draw.line(track_surface, GLASS_EDGE, (left_far, HORIZON), (left_near, GROUND_Y), 4)
    pygame.draw.line(track_surface, GLASS_EDGE, (right_far, HORIZON), (right_near, GROUND_Y), 4)

    surface.blit(track_surface, (0, 0))

# ============ 追击怪兽绘制 ============
def draw_chasing_monster(surface, time_tick, is_hit_this_frame=False):
    shake_x = random.randint(-6, 6)
    shake_y = random.randint(-6, 6)
    
    pygame.draw.polygon(surface, (15, 5, 5), [
        (0 + shake_x, 450 + shake_y), 
        (150 + shake_x, 400 + shake_y), 
        (200 + shake_x, 600 + shake_y), 
        (0 + shake_x, 600 + shake_y)
    ])
    for i in range(3):
        pygame.draw.polygon(surface, (80, 80, 80), [
            (50 + i*40 + shake_x, 480 + shake_y),
            (90 + i*40 + shake_x, 450 + shake_y),
            (70 + i*40 + shake_x, 530 + shake_y)
        ])
    
    pygame.draw.polygon(surface, (15, 5, 5), [
        (WIDTH - 0 + shake_x, 450 + shake_y), 
        (WIDTH - 150 + shake_x, 400 + shake_y), 
        (WIDTH - 200 + shake_x, 600 + shake_y), 
        (WIDTH - 0 + shake_x, 600 + shake_y)
    ])
    for i in range(3):
        pygame.draw.polygon(surface, (80, 80, 80), [
            (WIDTH - 50 - i*40 + shake_x, 480 + shake_y),
            (WIDTH - 90 - i*40 + shake_x, 450 + shake_y),
            (WIDTH - 70 - i*40 + shake_x, 530 + shake_y)
        ])

    for _ in range(20):
        fx = random.randint(0, WIDTH)
        fy = random.randint(HEIGHT - 40, HEIGHT)
        f_size = random.randint(5, 20)
        pygame.draw.circle(surface, (255, random.randint(50, 150), 0), (fx, fy), f_size)
        
    if is_hit_this_frame:
        roar_text = MONSTER_SCREAM_FONT.render("I WILL EAT YOU, KITTY!", True, (255, 50, 50))
        surface.blit(roar_text, (WIDTH - 400 + random.randint(-5, 5), 80 + random.randint(-5, 5)))

# ============ 主游戏 ============
async def main():
    player = TomCatPlayer()
    monster_factory = MonsterFactory()
    obstacles = []
    score = 0
    best = 0
    game_over = False
    
    lives = 2                
    is_being_chased = False  
    hit_cooldown = 0         
    
    cat_scream_timer = 0
    monster_scream_timer = 0

    spawn_timer = 0
    offset = 0.0
    speed_multiplier = 1.0

    last_mouse_x = pygame.mouse.get_pos()[0]
    time_tick = 0 

    while True:
        dt = clock.tick(FPS)
        await asyncio.sleep(0)
        time_tick += 1

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            
            if event.type == pygame.MOUSEBUTTONDOWN:
                if game_over:
                    if event.button == 1: 
                        return await main()
                else:
                    if event.button == 1: 
                        player.jump()
                    elif event.button == 3: 
                        player.slide()

            if event.type == pygame.KEYDOWN:
                if game_over:
                    if event.key == pygame.K_SPACE:
                        return await main()
                else:
                    if event.key in (pygame.K_SPACE, pygame.K_UP):
                        player.jump()
                    if event.key == pygame.K_DOWN:
                        player.slide()
                    if event.key == pygame.K_LEFT:
                        player.move(-1)
                    if event.key == pygame.K_RIGHT:
                        player.move(1)

        if not game_over:
            current_mouse_x = pygame.mouse.get_pos()[0]
            if current_mouse_x - last_mouse_x > 40:
                player.move(1)
                last_mouse_x = current_mouse_x
            elif last_mouse_x - current_mouse_x > 40:
                player.move(-1)
                last_mouse_x = current_mouse_x

        if not game_over:
            player.update()
            offset = (offset + 0.008 * speed_multiplier) % 1.0
            
            if is_being_chased:
                speed_multiplier = min(3.8, speed_multiplier + 0.0005)
            else:
                speed_multiplier = min(3.0, speed_multiplier + 0.0002)

            if hit_cooldown > 0:
                hit_cooldown -= 1
            if cat_scream_timer > 0:
                cat_scream_timer -= 1
            if monster_scream_timer > 0:
                monster_scream_timer -= 1

            spawn_timer -= 1
            if spawn_timer <= 0:
                lane = random.randint(0, 2)
                obstacles.append(monster_factory.get_monster(lane))
                spawn_timer = max(25, int(70 / speed_multiplier))

            for ob in obstacles:
                ob.speed = 0.012 * speed_multiplier
                ob.update()
                
                if ob.collide(player) and hit_cooldown == 0:
                    lives -= 1
                    hit_cooldown = 60  
                    
                    cat_scream_timer = 40
                    monster_scream_timer = 40
                    
                    if lives <= 0:
                        game_over = True
                        best = max(best, score)
                    else:
                        is_being_chased = True
                        
                if ob.distance < 0 and not ob.passed:
                    ob.passed = True
                    score += 10

            obstacles = [ob for ob in obstacles if ob.distance > -0.2]

        # 绘制画面
        draw_background(screen, offset, time_tick)

        for ob in sorted(obstacles, key=lambda o: -o.distance):
            ob.draw(screen)

        if hit_cooldown > 0 and (hit_cooldown // 5) % 2 == 0:
            pass 
        else:
            player.draw(screen)

        if is_being_chased or game_over:
            draw_chasing_monster(screen, time_tick, is_hit_this_frame=(monster_scream_timer > 0))

            if is_being_chased and not game_over:
                warn_text = FONT.render("DANGER! RUN FOR YOUR LIFE!", True, (255, 50, 50))
                screen.blit(warn_text, (WIDTH // 2 - warn_text.get_width() // 2, 150))

        if cat_scream_timer > 0:
            target_x = LANE_X_NEAR[player.lane]
            bubble_rect = pygame.Rect(target_x - 60, GROUND_Y - 260, 120, 60)
            pygame.draw.ellipse(screen, (255, 255, 255), bubble_rect)
            pygame.draw.ellipse(screen, (0, 0, 0), bubble_rect, 2)
            
            pygame.draw.polygon(screen, (255, 255, 255), [
                (target_x - 20, GROUND_Y - 200),
                (target_x + 20, GROUND_Y - 200),
                (target_x, GROUND_Y - 180)
            ])
            pygame.draw.line(screen, (0, 0, 0), (target_x - 20, GROUND_Y - 200), (target_x, GROUND_Y - 180), 2)
            pygame.draw.line(screen, (0, 0, 0), (target_x + 20, GROUND_Y - 200), (target_x, GROUND_Y - 180), 2)

            scream = CAT_SCREAM_FONT.render("HELP!", True, (255, 50, 50))
            screen.blit(scream, (bubble_rect.x + 25 + random.randint(-3, 3), bubble_rect.y + 18 + random.randint(-3, 3)))

        for i in range(lives):
            pygame.draw.circle(screen, (255, 50, 50), (WIDTH - 40 - i*40, 40), 12)

        score_surf = FONT.render(f"Score: {score}", True, TEXT_COLOR)
        best_surf = FONT.render(f"Best: {best}", True, TEXT_COLOR)
        screen.blit(score_surf, (20, 20))
        screen.blit(best_surf, (20, 55))

        if game_over:
            over = BIG_FONT.render("GAME OVER", True, (255, 50, 50))
            tip = FONT.render("Click Left Mouse / SPACE to restart", True, TEXT_COLOR)
            screen.blit(over, (WIDTH // 2 - over.get_width() // 2, HEIGHT // 2 - 60))
            screen.blit(tip, (WIDTH // 2 - tip.get_width() // 2, HEIGHT // 2 + 10))

        pygame.display.flip()

if __name__ == "__main__":
    asyncio.run(main())
