import pygame
import sys
import random
import math
import asyncio

# 初始化
# 网页版（pygbag）：只初始化显示和字体。全量 pygame.init() 会顺带初始化音频，
# 浏览器里会把 SDL 视频驱动抢掉，紧接着的 set_mode 就报 "video driver ... no displays"。
pygame.display.init()
pygame.font.init()
WIDTH, HEIGHT = 1350, 650
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("赛博键盘 - 完整终极版")

# ================= 🎨 配色 =================
BG_COLOR = (20, 18, 25)
PINK = (255, 75, 140)
CYAN = (0, 240, 210)
PURPLE = (80, 60, 120)
DARK_PURPLE = (40, 30, 60)
TEXT_COLOR = (255, 255, 255)
GLOW_COLOR = (255, 0, 100)

font = pygame.font.SysFont('Arial', 18, bold=True)
small_font = pygame.font.SysFont('Arial', 11, bold=True)

# ================= 🕸️ 键盘专属蜘蛛网生成 =================
web_alpha = 120  

def generate_local_web(width, height):
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    centers = [(150, 150), (500, 100), (850, 180), (1000, 120)]
    for cx, cy in centers:
        num_radials = random.randint(12, 18)
        radials = []
        for i in range(num_radials):
            angle = (i / num_radials) * math.pi * 2 + random.uniform(-0.1, 0.1)
            length = random.uniform(150, 300)
            radials.append({"angle": angle, "length": length})
        r = 30
        while r < 250:
            points_this_ring = []
            for rad in radials:
                if r <= rad["length"]:
                    x = cx + math.cos(rad["angle"]) * r
                    y = cy + math.sin(rad["angle"]) * r
                    points_this_ring.append((x, y))
            if len(points_this_ring) > 1:
                for i in range(len(points_this_ring) - 1):
                    p1 = points_this_ring[i]
                    p2 = points_this_ring[i+1]
                    mid_x = (p1[0] + p2[0]) / 2 + random.uniform(-10, 10)
                    mid_y = (p1[1] + p2[1]) / 2 + random.uniform(-10, 10)
                    pygame.draw.lines(surf, (255, 255, 255, 255), False, [p1, (mid_x, mid_y), p2], 1)
            r += random.randint(20, 35)
        for rad in radials:
            end_x = cx + math.cos(rad["angle"]) * rad["length"]
            end_y = cy + math.sin(rad["angle"]) * rad["length"]
            pygame.draw.line(surf, (255, 255, 255, 255), (cx, cy), (end_x, end_y), 1)
    return surf

# ================= 特效系统 =================
particles = []
input_buffer = ""

class Particle:
    def __init__(self, x, y, is_skull=False):
        self.x, self.y = x, y
        self.is_skull = is_skull
        self.vx = random.uniform(-4, 4)
        self.vy = random.uniform(-6, -2)
        self.size = random.uniform(15, 25) if is_skull else random.uniform(8, 15)
        self.life = 1.0
        self.fade_speed = random.uniform(0.02, 0.04)
        self.color = random.choice([(255, 75, 140), (255, 150, 200), (255, 0, 100)])

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vy += 0.05
        self.life -= self.fade_speed

    def draw(self, surface):
        if self.life <= 0: return
        alpha = max(0, int(255 * self.life))
        temp_surf = pygame.Surface((int(self.size*3), int(self.size*3)), pygame.SRCALPHA)
        center = (int(self.size*1.5), int(self.size*1.5))
        
        if self.is_skull:
            skull_rect = pygame.Rect(0, 0, self.size*1.5, self.size*1.5)
            skull_rect.center = center
            pygame.draw.rect(temp_surf, (*self.color, alpha), skull_rect, border_radius=int(self.size*0.5))
            eye_color = (30, 20, 40, alpha)
            pygame.draw.circle(temp_surf, eye_color, (center[0]-int(self.size*0.4), center[1]-int(self.size*0.2)), int(self.size*0.3))
            pygame.draw.circle(temp_surf, eye_color, (center[0]+int(self.size*0.4), center[1]-int(self.size*0.2)), int(self.size*0.3))
        else:
            pygame.draw.circle(temp_surf, (*self.color, alpha), (center[0]-int(self.size*0.3), center[1]-int(self.size*0.2)), int(self.size*0.4))
            pygame.draw.circle(temp_surf, (*self.color, alpha), (center[0]+int(self.size*0.3), center[1]-int(self.size*0.2)), int(self.size*0.4))
            points = [(center[0]-int(self.size*0.7), center[1]), (center[0]+int(self.size*0.7), center[1]), (center[0], center[1]+int(self.size*0.8))]
            pygame.draw.polygon(temp_surf, (*self.color, alpha), points)
        surface.blit(temp_surf, (self.x - center[0], self.y - center[1]))

def spawn_effect(x, y):
    global web_alpha
    web_alpha = 255
    particles.append(Particle(x, y, is_skull=True))
    for _ in range(3):
        particles.append(Particle(x + random.randint(-20, 20), y + random.randint(-20, 20), is_skull=False))

def spawn_heart_explosion():
    for _ in range(100):
        particles.append(Particle(random.randint(0, WIDTH), random.randint(HEIGHT//2, HEIGHT), is_skull=random.random() < 0.3))

# ================= 键盘与鼠标 =================
layout = [
    [["`", pygame.K_BACKQUOTE, 1, CYAN], ["1", pygame.K_1, 1, PURPLE], ["2", pygame.K_2, 1, PURPLE], ["3", pygame.K_3, 1, PURPLE], ["4", pygame.K_4, 1, PURPLE], ["5", pygame.K_5, 1, PURPLE], ["6", pygame.K_6, 1, PURPLE], ["7", pygame.K_7, 1, PURPLE], ["8", pygame.K_8, 1, PURPLE], ["9", pygame.K_9, 1, PURPLE], ["0", pygame.K_0, 1, PURPLE], ["-", pygame.K_MINUS, 1, PURPLE], ["=", pygame.K_EQUALS, 1, PURPLE], ["Backspace", pygame.K_BACKSPACE, 2, PINK]],
    [["Tab", pygame.K_TAB, 1.5, PINK], ["Q", pygame.K_q, 1, PURPLE], ["W", pygame.K_w, 1, PURPLE], ["E", pygame.K_e, 1, PURPLE], ["R", pygame.K_r, 1, PURPLE], ["T", pygame.K_t, 1, PURPLE], ["Y", pygame.K_y, 1, PURPLE], ["U", pygame.K_u, 1, PURPLE], ["I", pygame.K_i, 1, PURPLE], ["O", pygame.K_o, 1, PURPLE], ["P", pygame.K_p, 1, PURPLE], ["[", pygame.K_LEFTBRACKET, 1, PURPLE], ["]", pygame.K_RIGHTBRACKET, 1, PURPLE], ["\\", pygame.K_BACKSLASH, 1.5, PURPLE]],
    [["Caps", pygame.K_CAPSLOCK, 1.8, PINK], ["A", pygame.K_a, 1, PURPLE], ["S", pygame.K_s, 1, PURPLE], ["D", pygame.K_d, 1, PURPLE], ["F", pygame.K_f, 1, PURPLE], ["G", pygame.K_g, 1, PURPLE], ["H", pygame.K_h, 1, PURPLE], ["J", pygame.K_j, 1, PURPLE], ["K", pygame.K_k, 1, PURPLE], ["L", pygame.K_l, 1, PURPLE], [";", pygame.K_SEMICOLON, 1, PURPLE], ["'", pygame.K_QUOTE, 1, PURPLE], ["Enter", pygame.K_RETURN, 2.2, CYAN]],
    [["Shift", pygame.K_LSHIFT, 2.3, PINK], ["Z", pygame.K_z, 1, PURPLE], ["X", pygame.K_x, 1, PURPLE], ["C", pygame.K_c, 1, PURPLE], ["V", pygame.K_v, 1, PURPLE], ["B", pygame.K_b, 1, PURPLE], ["N", pygame.K_n, 1, PURPLE], ["M", pygame.K_m, 1, PURPLE], [",", pygame.K_COMMA, 1, PURPLE], [".", pygame.K_PERIOD, 1, PURPLE], ["/", pygame.K_SLASH, 1, PURPLE], ["Shift", pygame.K_RSHIFT, 2.5, PINK]],
    [["Ctrl", pygame.K_LCTRL, 1.5, PINK], ["Win", pygame.K_LSUPER, 1.5, PURPLE], ["Alt", pygame.K_LALT, 1.5, PURPLE], ["Space", pygame.K_SPACE, 7, PINK], ["Alt", pygame.K_RALT, 1.5, PURPLE], ["Win", pygame.K_RSUPER, 1.5, PURPLE], ["Ctrl", pygame.K_RCTRL, 1.5, PINK]]
]
KEY_SIZE = 50
KEY_MARGIN = 8
START_X = 40
START_Y = 220
KEYBOARD_WIDTH = 1120
KEYBOARD_HEIGHT = 282

local_web_surface = generate_local_web(KEYBOARD_WIDTH, KEYBOARD_HEIGHT)

class Key:
    def __init__(self, text, key_code, width_mult, base_color, x, y):
        self.text, self.key_code = text, key_code
        self.width = KEY_SIZE * width_mult + KEY_MARGIN * (width_mult - 1)
        self.rect = pygame.Rect(x, y, self.width, KEY_SIZE)
        self.base_color, self.is_pressed = base_color, False

    def draw(self, surface, mouse_pos):
        is_hovered = self.rect.collidepoint(mouse_pos)
        if self.is_pressed:
            pygame.draw.rect(surface, GLOW_COLOR, self.rect, border_radius=6)
            pygame.draw.rect(surface, (255, 255, 255), self.rect, 2, border_radius=6)
            text_surface = font.render(self.text, True, (255, 255, 255))
        else:
            color = tuple(min(255, c + 30) for c in self.base_color) if is_hovered else self.base_color
            pygame.draw.rect(surface, color, self.rect, border_radius=6)
            pygame.draw.rect(surface, DARK_PURPLE, self.rect, 1, border_radius=6)
            text_color = (255, 255, 255) if self.base_color == PURPLE else (20, 20, 25)
            text_surface = font.render(self.text, True, text_color)
        if len(self.text) > 1:
            text_surface = small_font.render(self.text, True, text_color if not self.is_pressed else (255,255,255))
        text_rect = text_surface.get_rect(center=self.rect.center)
        surface.blit(text_surface, text_rect)

keys = []
for row_idx, row in enumerate(layout):
    current_x = START_X
    for item in row:
        text, key_code, width_mult, color = item
        y = START_Y + row_idx * (KEY_SIZE + KEY_MARGIN)
        keys.append(Key(text, key_code, width_mult, color, current_x, y))
        current_x += (KEY_SIZE * width_mult + KEY_MARGIN * (width_mult - 1)) + KEY_MARGIN

# 🚀 找回丢失的虚拟鼠标
class VirtualMouse:
    def __init__(self, x, y):
        self.left_rect = pygame.Rect(x, y, 50, 70)
        self.right_rect = pygame.Rect(x+50, y, 50, 70)
        self.wheel_rect = pygame.Rect(x+40, y+15, 20, 30)
        self.body_rect = pygame.Rect(x, y+70, 100, 90)
        self.left_pressed = self.right_pressed = self.middle_pressed = False

    def draw(self, surface):
        l_color = GLOW_COLOR if self.left_pressed else PINK
        r_color = GLOW_COLOR if self.right_pressed else PINK
        pygame.draw.rect(surface, l_color, self.left_rect, border_top_left_radius=50, border_bottom_left_radius=10)
        pygame.draw.rect(surface, r_color, self.right_rect, border_top_right_radius=50, border_bottom_right_radius=10)
        pygame.draw.rect(surface, PURPLE, self.body_rect, border_bottom_left_radius=50, border_bottom_right_radius=50)
        pygame.draw.rect(surface, GLOW_COLOR if self.middle_pressed else CYAN, self.wheel_rect, border_radius=10)
        
        pygame.draw.rect(surface, DARK_PURPLE, self.left_rect, 2, border_top_left_radius=50, border_bottom_left_radius=10)
        pygame.draw.rect(surface, DARK_PURPLE, self.right_rect, 2, border_top_right_radius=50, border_bottom_right_radius=10)
        pygame.draw.rect(surface, DARK_PURPLE, self.body_rect, 2, border_bottom_left_radius=50, border_bottom_right_radius=50)

v_mouse = VirtualMouse(1150, 300)

# ================= 主循环 =================
clock = pygame.time.Clock()
input_text = ""
running = True

last_delete_time = 0
DELETE_DELAY = 80 


async def _pygbag_loop():
    global input_buffer, input_text, last_delete_time, running, web_alpha
    while running:
        screen.fill(BG_COLOR)
        mouse_pos = pygame.mouse.get_pos()
        current_time = pygame.time.get_ticks()
    
        # 顶部终端
        text_box_rect = pygame.Rect(40, 50, 1270, 100)
        pygame.draw.rect(screen, (10, 10, 15), text_box_rect, border_radius=10)
        pygame.draw.rect(screen, PINK, text_box_rect, 2, border_radius=10)
        screen.blit(font.render("Cyberpunk Terminal:", True, CYAN), (60, 75))

        all_keys_pressed = pygame.key.get_pressed()

        # 🚀 长按删除逻辑统一处理区
        delete_triggered = False
        if all_keys_pressed[pygame.K_BACKSPACE]:
            if current_time - last_delete_time > DELETE_DELAY:
                if len(input_text) > 0:
                    input_text = input_text[:-1]
                    input_buffer = ""
                    last_delete_time = current_time
                    delete_triggered = True
        elif pygame.mouse.get_pressed()[0]: 
            for key in keys:
                if key.text == "Backspace" and key.rect.collidepoint(mouse_pos):
                    if current_time - last_delete_time > DELETE_DELAY:
                        if len(input_text) > 0:
                            input_text = input_text[:-1]
                            input_buffer = ""
                            last_delete_time = current_time
                            delete_triggered = True

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            
            elif event.type == pygame.KEYDOWN:
                spawn_effect(WIDTH//2 + random.randint(-100, 100), 160)
                if event.key == pygame.K_SPACE:
                    input_text += " "
                elif 97 <= event.key <= 122:
                    input_text += chr(event.key).upper()
                    input_buffer += chr(event.key).upper()
                    if len(input_buffer) > 4: input_buffer = input_buffer[1:]
                    if input_buffer == "LOVE":
                        spawn_heart_explosion()
                        input_buffer, input_text = "", "LOVE! <3 " + input_text

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1: 
                    for key in keys:
                        if key.rect.collidepoint(mouse_pos):
                            spawn_effect(key.rect.centerx, key.rect.centery)
                            if key.text == "Space": 
                                input_text += " "
                            elif len(key.text) == 1 and key.text.isalnum():
                                input_text += key.text.upper()
                                input_buffer += key.text.upper()
                                if len(input_buffer) > 4: input_buffer = input_buffer[1:]
                                if input_buffer == "LOVE":
                                    spawn_heart_explosion()
                                    input_buffer, input_text = "", "LOVE! <3 " + input_text
                
                    # 🚀 鼠标点击特效
                    v_mouse.left_pressed = True
                elif event.button == 2: 
                    v_mouse.middle_pressed = True
                elif event.button == 3: 
                    v_mouse.right_pressed = True
                            
            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    for key in keys: key.is_pressed = False
                    v_mouse.left_pressed = False
                elif event.button == 2: 
                    v_mouse.middle_pressed = False
                elif event.button == 3: 
                    v_mouse.right_pressed = False

        for key in keys:
            if key.text == "Backspace" and delete_triggered:
                key.is_pressed = True
            else:
                key.is_pressed = all_keys_pressed[key.key_code] or key.is_pressed

        # 1. 画键盘
        for key in keys:
            key.draw(screen, mouse_pos)
    
        # 🚀 2. 画鼠标
        v_mouse.draw(screen)

        # 3. 贴膜：精准蜘蛛网
        local_web_surface.set_alpha(web_alpha)
        screen.blit(local_web_surface, (START_X, START_Y - 15)) 
        if web_alpha > 120: web_alpha -= 5

        # 4. 粒子特效
        for p in particles[:]:
            p.update()
            if p.life <= 0: particles.remove(p)
            else: p.draw(screen)

        # 5. 顶部文字
        if len(input_text) > 35: input_text = input_text[-35:]
        if input_text:
            base_surface = font.render(input_text, True, TEXT_COLOR)
            screen.blit(base_surface, base_surface.get_rect(midright=(1250, 100)))

        pygame.display.flip()
        clock.tick(60)
        await asyncio.sleep(0)

    pygame.quit()
    sys.exit()


asyncio.run(_pygbag_loop())
