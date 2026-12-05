import pygame
import pymunk
import math
import sys

# 初始化
pygame.init()
try:
    pygame.mixer.init()
except Exception:
    pass

# ----------------- 屏幕与基础设置 -----------------
WIDTH, HEIGHT = 1000, 600
FPS = 60
GROUND_Y = HEIGHT - 60

# 颜色定义
SKY_TOP = (100, 180, 255)
SKY_BOTTOM = (200, 230, 255)
GREEN_GRASS = (34, 139, 34)
GRASS_DARK = (20, 100, 20)
BROWN = (139, 69, 19)
BIRD_BLUE = (0, 150, 255)
PIG_GREEN = (50, 205, 50)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
YELLOW = (255, 215, 0)

# 弹弓位置与参数
SLINGSHOT_POS = (250, GROUND_Y - 80)
MAX_PULL_DISTANCE = 110
PULL_POWER = 60 

# ----------------- 音效生成 -----------------
def create_beep_sound(frequency, duration, volume=0.5):
    try:
        sample_rate = 22050
        n_samples = int(sample_rate * duration)
        buf = bytearray(n_samples * 2)
        for i in range(n_samples):
            value = int(32767.0 * volume * math.sin(frequency * 2.0 * math.pi * i / sample_rate))
            if i > n_samples - 1000: 
                value = int(value * (n_samples - i) / 1000)
            buf[2*i] = value & 0xff
            buf[2*i+1] = (value >> 8) & 0xff
        return pygame.mixer.Sound(buffer=bytes(buf))
    except Exception:
        return None

sound_launch = create_beep_sound(150, 0.2, 0.4)
sound_pop = create_beep_sound(800, 0.1, 0.6)

# ----------------- 物理空间初始化 -----------------
space = pymunk.Space()
space.gravity = (0, 900) 
space.iterations = 25     
space.damping = 0.97      

ground_body = space.static_body
ground_shape = pymunk.Segment(ground_body, (-500, GROUND_Y), (WIDTH + 500, GROUND_Y), 5)
ground_shape.friction = 1.0 
ground_shape.elasticity = 0.0
space.add(ground_shape)

# ----------------- 绘制辅助函数 -----------------

def draw_background(surface):
    for y in range(GROUND_Y):
        color = (
            SKY_TOP[0] + (SKY_BOTTOM[0] - SKY_TOP[0]) * y // GROUND_Y,
            SKY_TOP[1] + (SKY_BOTTOM[1] - SKY_TOP[1]) * y // GROUND_Y,
            SKY_TOP[2] + (SKY_BOTTOM[2] - SKY_TOP[2]) * y // GROUND_Y
        )
        pygame.draw.line(surface, color, (0, y), (WIDTH, y))
        
    pygame.draw.polygon(surface, (120, 160, 180), [(0, GROUND_Y), (0, 400), (150, 250), (300, 450), (450, 300), (700, 480), (900, 280), (WIDTH, 400), (WIDTH, GROUND_Y)])
    pygame.draw.polygon(surface, (90, 130, 150), [(0, GROUND_Y), (100, 480), (350, 380), (600, 520), (850, 400), (WIDTH, 500), (WIDTH, GROUND_Y)])
    
    for cx, cy, scale in [(100, 100, 1.5), (600, 150, 2), (850, 80, 1.2)]:
        pygame.draw.ellipse(surface, (250, 250, 250), (cx, cy, 80*scale, 30*scale))
        pygame.draw.ellipse(surface, (250, 250, 250), (cx+20*scale, cy-15*scale, 50*scale, 40*scale))
        
    pygame.draw.rect(surface, GREEN_GRASS, (0, GROUND_Y, WIDTH, HEIGHT - GROUND_Y))
    pygame.draw.line(surface, GRASS_DARK, (0, GROUND_Y), (WIDTH, GROUND_Y), 4)

def draw_hand_cursor(surface, pos, is_grabbing):
    x, y = pos
    color = WHITE
    outline = BLACK
    if is_grabbing:
        pygame.draw.ellipse(surface, color, (x - 15, y - 10, 30, 25))
        pygame.draw.ellipse(surface, outline, (x - 15, y - 10, 30, 25), 2)
        pygame.draw.circle(surface, color, (x + 15, y), 8)
        pygame.draw.circle(surface, outline, (x + 15, y), 8, 2)
        pygame.draw.line(surface, outline, (x - 10, y - 5), (x + 10, y - 5), 2)
    else:
        pygame.draw.ellipse(surface, color, (x - 15, y - 5, 25, 22))
        pygame.draw.ellipse(surface, outline, (x - 15, y - 5, 25, 22), 2)
        pygame.draw.ellipse(surface, color, (x + 5, y + 5, 15, 10))
        pygame.draw.ellipse(surface, outline, (x + 5, y + 5, 15, 10), 2)
        pygame.draw.ellipse(surface, color, (x - 5, y - 20, 8, 20))
        pygame.draw.ellipse(surface, outline, (x - 5, y - 20, 8, 20), 2)
        pygame.draw.ellipse(surface, color, (x + 4, y - 18, 8, 18))
        pygame.draw.ellipse(surface, outline, (x + 4, y - 18, 8, 18), 2)
        pygame.draw.ellipse(surface, color, (x + 13, y - 12, 8, 15))
        pygame.draw.ellipse(surface, outline, (x + 13, y - 12, 8, 15), 2)

# ----------------- 实体类 -----------------
class WoodBlock:
    def __init__(self, x, y, w, h, mass=15):
        self.body = pymunk.Body(mass, pymunk.moment_for_box(mass, (w, h)))
        self.body.position = x, y
        self.shape = pymunk.Poly.create_box(self.body, (w, h))
        self.shape.friction = 0.8     
        self.shape.elasticity = 0.1   
        self.shape.collision_type = 1
        self.shape.parent_obj = self  # 修复：使用自定义属性而不是 pymunk 内部属性
        self.body.sleep_time_threshold = 0.5 
        space.add(self.body, self.shape)
        self.color = BROWN
        self.dead = False

    def draw(self, surface):
        if self.dead: return
        vertices = [self.body.local_to_world(v) for v in self.shape.get_vertices()]
        pygame.draw.polygon(surface, self.color, vertices)
        pygame.draw.polygon(surface, BLACK, vertices, 2)

class Pig:
    def __init__(self, x, y, radius=18, mass=5):
        self.radius = radius 
        self.body = pymunk.Body(mass, pymunk.moment_for_circle(mass, 0, radius))
        self.body.position = x, y
        self.shape = pymunk.Circle(self.body, radius)
        self.shape.friction = 0.8
        self.shape.elasticity = 0.2
        self.shape.collision_type = 2
        self.shape.parent_obj = self  # 修复
        self.body.sleep_time_threshold = 0.5
        space.add(self.body, self.shape)
        self.color = PIG_GREEN
        self.dead = False

    def draw(self, surface):
        if self.dead: return
        angle = self.body.angle
        x, y = self.body.position
        pygame.draw.circle(surface, self.color, (int(x), int(y)), self.radius)
        
        eye_x1 = x + math.cos(angle - 0.5) * self.radius * 0.5
        eye_y1 = y + math.sin(angle - 0.5) * self.radius * 0.5
        eye_x2 = x + math.cos(angle + 0.5) * self.radius * 0.5
        eye_y2 = y + math.sin(angle + 0.5) * self.radius * 0.5
        
        pygame.draw.circle(surface, WHITE, (int(eye_x1), int(eye_y1)), 5)
        pygame.draw.circle(surface, WHITE, (int(eye_x2), int(eye_y2)), 5)
        pygame.draw.circle(surface, BLACK, (int(eye_x1), int(eye_y1)), 2)
        pygame.draw.circle(surface, BLACK, (int(eye_x2), int(eye_y2)), 2)
        
        nose_x = x + math.cos(angle) * self.radius * 0.7
        nose_y = y + math.sin(angle) * self.radius * 0.7
        pygame.draw.circle(surface, (0, 200, 0), (int(nose_x), int(nose_y)), 5)
        pygame.draw.circle(surface, BLACK, (int(nose_x - 2), int(nose_y)), 1)
        pygame.draw.circle(surface, BLACK, (int(nose_x + 2), int(nose_y)), 1)

class Bird:
    def __init__(self, x, y):
        self.radius = 18
        self.mass = 25 
        self.body = pymunk.Body(self.mass, pymunk.moment_for_circle(self.mass, 0, self.radius))
        self.body.position = x, y
        self.shape = pymunk.Circle(self.body, self.radius)
        self.shape.friction = 0.8
        self.shape.elasticity = 0.5
        self.shape.collision_type = 3
        self.shape.parent_obj = self
        self.is_launched = False
        self.trail = []

    def launch(self, velocity):
        if self.shape not in space.shapes:
            space.add(self.body, self.shape)
        self.body.velocity = velocity
        self.body.sleep_time_threshold = 999999.0 # 修复：用大数字替代可能报错的 inf
        self.is_launched = True

    def draw(self, surface):
        x, y = self.body.position
        angle = self.body.angle
        if self.is_launched:
            self.trail.append((int(x), int(y)))
            if len(self.trail) > 40: self.trail.pop(0)
            if len(self.trail) > 1:
                pygame.draw.lines(surface, (255, 255, 255), False, self.trail, 2)
        
        p1 = (x + math.cos(angle) * self.radius, y + math.sin(angle) * self.radius)
        p2 = (x + math.cos(angle + 2.5) * self.radius, y + math.sin(angle + 2.5) * self.radius)
        p3 = (x + math.cos(angle - 2.5) * self.radius, y + math.sin(angle - 2.5) * self.radius)
        
        pygame.draw.polygon(surface, BIRD_BLUE, [p1, p2, p3])
        pygame.draw.polygon(surface, BLACK, [p1, p2, p3], 2)
        
        beak_p1 = p1
        beak_p2 = (x + math.cos(angle + 0.3) * self.radius * 1.2, y + math.sin(angle + 0.3) * self.radius * 1.2)
        beak_p3 = (x + math.cos(angle - 0.3) * self.radius * 1.2, y + math.sin(angle - 0.3) * self.radius * 1.2)
        pygame.draw.polygon(surface, YELLOW, [beak_p1, beak_p2, beak_p3])
        
        eye_x = x + math.cos(angle) * self.radius * 0.3 - math.sin(angle) * self.radius * 0.3
        eye_y = y + math.sin(angle) * self.radius * 0.3 + math.cos(angle) * self.radius * 0.3
        pygame.draw.circle(surface, WHITE, (int(eye_x), int(eye_y)), 5)
        pygame.draw.circle(surface, BLACK, (int(eye_x), int(eye_y)), 2)

# ----------------- 游戏控制类 -----------------
class Game:
    def __init__(self):
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("愤怒的小鸟 - 完美稳定版")
        self.clock = pygame.time.Clock()
        
        # 修复：自动寻找电脑里有的中文字体，彻底告别方块乱码
        font_names = ["SimHei", "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", "Arial"]
        self.font = pygame.font.SysFont(font_names, 36)
        
        pygame.mouse.set_visible(False)
        self.setup_game()

    def setup_game(self):
        for shape in list(space.shapes):
            if shape != ground_shape:
                space.remove(shape, shape.body)
                
        self.score = 0
        self.game_over = False
        self.is_win = False
        self.dragging = False
        
        self.blocks = []
        self.pigs = []
        self.bird_queue = []
        self.current_bird = None 
        
        bx, by = 750, GROUND_Y
        
        self.blocks.append(WoodBlock(bx - 45, by - 50.5, 22, 100, mass=15))
        self.blocks.append(WoodBlock(bx + 45, by - 50.5, 22, 100, mass=15))
        self.blocks.append(WoodBlock(bx, by - 111.5, 130, 22, mass=12))
        
        self.pigs.append(Pig(bx - 25, by - 140, 18, mass=5))
        self.pigs.append(Pig(bx + 25, by - 140, 18, mass=5))
        
        self.blocks.append(WoodBlock(bx - 35, by - 171.5, 20, 80, mass=8))
        self.blocks.append(WoodBlock(bx + 35, by - 171.5, 20, 80, mass=8))
        self.blocks.append(WoodBlock(bx, by - 221.5, 110, 20, mass=8))
        
        self.pigs.append(Pig(bx, by - 250, 20, mass=5))
        
        # 物理引擎预热
        for _ in range(60):
            space.step(1.0/60.0)
            
        self.queue_size = 4
        self.bird_queue = []
        for i in range(self.queue_size):
            b = Bird(SLINGSHOT_POS[0] - 60 - i * 50, SLINGSHOT_POS[1]) 
            self.bird_queue.append(b)
        self.load_next_bird()

    def load_next_bird(self):
        if len(self.bird_queue) > 0:
            self.current_bird = self.bird_queue.pop(0)
            if self.current_bird.shape in space.shapes:
                space.remove(self.current_bird.body, self.current_bird.shape)
            self.current_bird.body.position = SLINGSHOT_POS[0], SLINGSHOT_POS[1]
            self.current_bird.body.velocity = (0, 0)
            self.current_bird.body.angular_velocity = 0
            self.current_bird.is_launched = False
            self.current_bird.trail = []
        else:
            self.current_bird = None
            if len(self.pigs) > 0:
                self.game_over = True

    def handle_input(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            
            if self.game_over:
                continue
            
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.current_bird is not None and not self.current_bird.is_launched:
                    mouse_x, mouse_y = event.pos
                    bx, by = self.current_bird.body.position
                    if math.hypot(mouse_x - bx, mouse_y - by) < 60:
                        self.dragging = True

            if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.dragging:
                self.dragging = False
                if self.current_bird is not None:
                    bx, by = self.current_bird.body.position
                    dx = SLINGSHOT_POS[0] - bx
                    dy = SLINGSHOT_POS[1] - by
                    
                    if math.hypot(dx, dy) < 15:
                        self.current_bird.body.position = SLINGSHOT_POS[0], SLINGSHOT_POS[1]
                    else:
                        self.current_bird.launch((dx * PULL_POWER, dy * PULL_POWER))
                        if sound_launch: sound_launch.play()

            if event.type == pygame.MOUSEMOTION and self.dragging:
                if self.current_bird is not None:
                    mouse_x, mouse_y = event.pos
                    dx = mouse_x - SLINGSHOT_POS[0]
                    dy = mouse_y - SLINGSHOT_POS[1]
                    dist = math.hypot(dx, dy)
                    if dist > MAX_PULL_DISTANCE:
                        dx = (dx / dist) * MAX_PULL_DISTANCE
                        dy = (dy / dist) * MAX_PULL_DISTANCE
                    self.current_bird.body.position = SLINGSHOT_POS[0] + dx, SLINGSHOT_POS[1] + dy

    def update(self):
        dt = 1.0 / FPS
        space.step(dt)

        for i, b in enumerate(self.bird_queue):
            target_x = SLINGSHOT_POS[0] - 60 - i * 50
            target_y = SLINGSHOT_POS[1]
            b.body.position = (
                b.body.position.x + (target_x - b.body.position.x) * 0.15,
                b.body.position.y + (target_y - b.body.position.y) * 0.15
            )

        for block in self.blocks[:]:
            if block.dead:
                if block.shape in space.shapes:
                    space.remove(block.shape, block.body)
                self.blocks.remove(block)
                self.score += 500
                
        for pig in self.pigs[:]:
            if pig.dead or pig.body.position.y > HEIGHT + 100:
                if pig.shape in space.shapes:
                    space.remove(pig.shape, pig.body)
                self.pigs.remove(pig)
                if not pig.dead:
                    self.score += 5000

        if self.current_bird and self.current_bird.is_launched:
            pos = self.current_bird.body.position
            if pos.y + self.current_bird.radius >= GROUND_Y - 5:
                if self.current_bird.shape in space.shapes:
                    space.remove(self.current_bird.body, self.current_bird.shape)
                self.load_next_bird()
            elif pos.x > WIDTH + 100 or pos.y > HEIGHT + 100:
                if self.current_bird.shape in space.shapes:
                    space.remove(self.current_bird.body, self.current_bird.shape)
                self.load_next_bird()

        if len(self.pigs) == 0 and not self.game_over:
            self.game_over = True
            self.is_win = True

    def draw(self):
        draw_background(self.screen)
        
        pygame.draw.line(self.screen, (80, 40, 20), (SLINGSHOT_POS[0], GROUND_Y), (SLINGSHOT_POS[0], SLINGSHOT_POS[1]), 10)
        pygame.draw.line(self.screen, (80, 40, 20), (SLINGSHOT_POS[0]-15, SLINGSHOT_POS[1]), (SLINGSHOT_POS[0]+15, SLINGSHOT_POS[1]), 10)
        
        for b in self.bird_queue:
            b.draw(self.screen)

        if self.dragging and self.current_bird is not None:
            bx, by = self.current_bird.body.position
            pygame.draw.line(self.screen, (80, 40, 20), (SLINGSHOT_POS[0]-10, SLINGSHOT_POS[1]), (bx, by), 8)
            pygame.draw.line(self.screen, (80, 40, 20), (SLINGSHOT_POS[0]+10, SLINGSHOT_POS[1]), (bx, by), 8)
            
            dx = SLINGSHOT_POS[0] - bx
            dy = SLINGSHOT_POS[1] - by
            vx = dx * PULL_POWER
            vy = dy * PULL_POWER
            sim_x, sim_y = bx, by
            for i in range(1, 40):
                sim_x += vx / 60 
                sim_y += vy / 60
                vy += space.gravity[1] / 60
                if i % 3 == 0:
                    pygame.draw.circle(self.screen, (255, 255, 255), (int(sim_x), int(sim_y)), 3)

        for block in self.blocks: block.draw(self.screen)
        for pig in self.pigs: pig.draw(self.screen)
        if self.current_bird: self.current_bird.draw(self.screen)

        score_text = self.font.render(f"得分: {self.score}", True, BLACK)
        self.screen.blit(score_text, (WIDTH - 200, 20))
        
        blit_x = 50
        if self.current_bird:
            pygame.draw.circle(self.screen, BIRD_BLUE, (blit_x, 50), 10)
            blit_x += 30
        for i in range(len(self.bird_queue)):
            pygame.draw.circle(self.screen, (50, 100, 150), (blit_x + i*30, 50), 10)
        
        if self.game_over:
            msg_text = "YOU WIN! 恭喜通关" if self.is_win else "GAME OVER! 小鸟用尽"
            msg = self.font.render(msg_text, True, (200, 0, 0))
            msg_rect = msg.get_rect(center=(WIDTH // 2, HEIGHT // 2))
            s = pygame.Surface((msg_rect.width + 40, msg_rect.height + 20))
            s.set_alpha(220); s.fill((255, 255, 255))
            self.screen.blit(s, (msg_rect.x - 20, msg_rect.y - 10))
            self.screen.blit(msg, msg_rect)

        mouse_pos = pygame.mouse.get_pos()
        draw_hand_cursor(self.screen, mouse_pos, self.dragging)

        pygame.display.flip()

    def run(self):
        while True:
            self.handle_input()
            self.update()
            self.draw()
            self.clock.tick(FPS)

# ----------------- 碰撞回调 (完美适配 Pymunk 7.x) -----------------
# 修复：去掉了旧版的 post_solve，使用现代的碰撞回调方式，去掉了 pymunk 拒绝的 parent 属性
def bird_hit_pig(arbiter, space, data):
    bird_shape, pig_shape = arbiter.shapes
    if bird_shape.body.velocity.length > 150: 
        pig_shape.parent_obj.dead = True

def bird_hit_wood(arbiter, space, data):
    bird_shape, wood_shape = arbiter.shapes
    if bird_shape.body.velocity.length > 300: 
        wood_shape.parent_obj.dead = True

if __name__ == "__main__":
    game = Game()
    space.on_collision(3, 2, begin=bird_hit_pig, data=None)
    space.on_collision(3, 1, begin=bird_hit_wood, data=None)
    game.run()