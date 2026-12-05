import pygame
import math
import random
import os
import asyncio

# 初始化
# 网页版（pygbag）：只初始化显示和字体。全量 pygame.init() 会顺带初始化音频，
# 浏览器里会把 SDL 视频驱动抢掉，紧接着的 set_mode 就报 "video driver ... no displays"。
pygame.display.init()
pygame.font.init()
pygame.font.init()

BASE_DIR = "media"   # 网页版：素材都在包内 media/ 目录（不能在 wasm 里用 __file__ 拼绝对路径）

def get_font(size):
    for n in ["microsoftyahei", "msyh", "simhei", "simsun"]:
        path = pygame.font.match_font(n)
        if path:
            return pygame.font.Font(path, size)
    return pygame.font.SysFont("arial", size)

FONT_S = get_font(16)
FONT_M = get_font(22)
FONT_L = get_font(28)
FONT_XL = get_font(48)

WIDTH, HEIGHT = 960, 640
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("龙息的秘密 - 冒险者传说")
clock = pygame.time.Clock()

# 状态机
STATE_DIALOG = 0
STATE_EXPLORE = 1
STATE_TRANSITION = 2
STATE_END = 3

class DamageText:
    def __init__(self, x, y, text, color=(255, 50, 50)):
        self.x, self.y = x + random.randint(-20, 20), y
        self.text, self.color = text, color
        self.life, self.speed = 1.0, 50
    def update(self, dt):
        self.y -= self.speed * dt
        self.life -= dt
    def draw(self, surf):
        if self.life > 0:
            alpha = int(255 * min(1, self.life * 2))
            img = FONT_M.render(self.text, True, self.color)
            img.set_alpha(alpha)
            surf.blit(img, (self.x, self.y))

class Player:
    def __init__(self, x, y):
        self.pos = pygame.Vector2(x, y)
        self.speed = 350
        self.facing_right = True
        self.attack_cooldown = 0
        self.attack_anim = 0 
        self.has_dealt_damage = False
        
        try:
            img = pygame.image.load(os.path.join(BASE_DIR, "player.png")).convert_alpha()
            h = int(HEIGHT * 0.25)
            w = int(img.get_width() * (h / img.get_height()))
            self.image = pygame.transform.smoothscale(img, (w, h))
        except:
            self.image = pygame.Surface((60, 100), pygame.SRCALPHA)
            pygame.draw.rect(self.image, (100, 150, 250), (0, 0, 60, 100), border_radius=10)

        try:
            sword = pygame.image.load(os.path.join(BASE_DIR, "sword.png")).convert_alpha()
            sword.set_colorkey((0, 0, 0)) 
            self.sword_img = pygame.transform.smoothscale(sword, (40, 40))
        except:
            self.sword_img = pygame.Surface((40, 40), pygame.SRCALPHA)
            pygame.draw.polygon(self.sword_img, (200, 200, 50), [(20, 0), (30, 30), (10, 30)])
            pygame.draw.rect(self.sword_img, (139, 69, 19), (15, 30, 10, 10))

    def update(self, dt, mouse_pos, is_dialog):
        if self.attack_cooldown > 0: self.attack_cooldown -= dt
        if self.attack_anim > 0: self.attack_anim -= dt
        
        if is_dialog: return
        
        target = pygame.Vector2(mouse_pos)
        if self.pos.distance_to(target) > 30:
            direction = target - self.pos
            self.pos += direction.normalize() * self.speed * dt
            if abs(direction.x) > 1: self.facing_right = (direction.x > 0)
        
        self.pos.x = max(50, min(WIDTH-50, self.pos.x))
        self.pos.y = max(100, min(HEIGHT-50, self.pos.y))

    def draw(self, surf):
        x, y = int(self.pos.x), int(self.pos.y)
        pygame.draw.ellipse(surf, (0, 0, 0, 150), (x - 30, y + 30, 60, 15))
        img = self.image if self.facing_right else pygame.transform.flip(self.image, True, False)
        
        hand_x = x + (30 if self.facing_right else -30)
        hand_y = y - 20
        
        if self.attack_anim > 0:
            swing_angle = math.sin(self.attack_anim * 30) * 45
            sword = pygame.transform.rotate(self.sword_img, swing_angle if self.facing_right else -swing_angle)
            surf.blit(sword, sword.get_rect(center=(hand_x, hand_y)))
            
        surf.blit(img, img.get_rect(midbottom=(x, y + 40)))

class NPC:
    def __init__(self, x, y, name, image_name=None):
        self.pos = pygame.Vector2(x, y)
        self.name = name
        self.t = random.uniform(0, 6.28)
        self.rect = pygame.Rect(x-60, y-80, 120, 160)
        self.image = None
        if image_name:
            try:
                img = pygame.image.load(os.path.join(BASE_DIR, image_name)).convert_alpha()
                h = int(HEIGHT * 0.22)
                w = int(img.get_width() * (h / img.get_height()))
                self.image = pygame.transform.smoothscale(img, (w, h))
            except: pass
        
    def update(self, dt): self.t += dt
            
    def draw(self, surf, has_quest=False):
        x, y = int(self.pos.x), int(self.pos.y)
        if has_quest:
            bob = math.sin(self.t * 6) * 5
            pygame.draw.circle(surf, (255, 215, 0), (x, y - 80 + bob), 12)
            q = FONT_L.render("!", True, (0, 0, 0))
            surf.blit(q, (x - 5, y - 92 + bob))
            
        if self.image:
            pygame.draw.ellipse(surf, (0, 0, 0, 100), (x - 20, y + 10, 40, 15))
            surf.blit(self.image, self.image.get_rect(midbottom=(x, y + 30)))
        else:
            pygame.draw.circle(surf, (100, 200, 255), (x, y), 20)
            
        name = FONT_S.render(self.name, True, (255, 255, 255))
        surf.blit(name, (x - name.get_width()//2, y + 35))

class Monster:
    def __init__(self, x, y):
        self.pos = pygame.Vector2(x, y)
        self.max_hp, self.hp = 100, 100
        self.rect = pygame.Rect(x-80, y-80, 160, 160)
        self.alive, self.t, self.hurt_flash = True, 0, 0
        self.image = None
        try:
            img = pygame.image.load(os.path.join(BASE_DIR, "monster.png")).convert_alpha()
            h = int(HEIGHT * 0.25)
            w = int(img.get_width() * (h / img.get_height()))
            self.image = pygame.transform.smoothscale(img, (w, h))
        except: pass

    def update(self, dt):
        self.t += dt
        if self.hurt_flash > 0: self.hurt_flash -= dt
        
    def take_damage(self, dmg):
        self.hp -= dmg
        self.hurt_flash = 0.15
        if self.hp <= 0: self.hp = 0; self.alive = False
            
    def draw(self, surf):
        if not self.alive: return
        x, y = int(self.pos.x), int(self.pos.y)
        bob = math.sin(self.t * 5) * 5
        
        if self.image:
            img = self.image
            if self.hurt_flash > 0:
                img = self.image.copy(); img.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_ADD)
            pygame.draw.ellipse(surf, (0, 0, 0, 150), (x - 40, y + 40, 80, 20))
            surf.blit(img, img.get_rect(midbottom=(x, y + 50 + bob)))
        else:
            color = (255, 255, 255) if self.hurt_flash > 0 else (150, 50, 150)
            pygame.draw.circle(surf, color, (x, int(y + bob)), 40)
            
        pygame.draw.rect(surf, (50, 50, 50), (x - 40, y - 80, 80, 10), border_radius=3)
        pygame.draw.rect(surf, (200, 50, 50), (x - 40, y - 80, int(80 * (self.hp / self.max_hp)), 10), border_radius=3)

class Chest:
    def __init__(self, x, y):
        self.pos = pygame.Vector2(x, y)
        self.rect = pygame.Rect(x-60, y-60, 120, 120)
        self.opened, self.visible = False, False
        self.image = None
        try:
            img = pygame.image.load(os.path.join(BASE_DIR, "chest.png")).convert_alpha()
            h = int(HEIGHT * 0.15)
            w = int(img.get_width() * (h / img.get_height()))
            self.image = pygame.transform.smoothscale(img, (w, h))
        except: pass

    def draw(self, surf):
        if not self.visible: return
        x, y = int(self.pos.x), int(self.pos.y)
        if not self.opened:
            if self.image: surf.blit(self.image, self.image.get_rect(center=(x, y)))
            else:
                pygame.draw.rect(surf, (139, 69, 19), (x - 25, y - 15, 50, 30))

class DialogBox:
    def __init__(self):
        self.rect = pygame.Rect(60, HEIGHT - 240, WIDTH - 120, 200)
        self.text = ""
        self.name = ""
        self.avatar = None
        self.char_index = 0
        self.speed = 30 
        self.timer = 0
        self.full_text = ""

    def get_avatar(self, image_name):
        try:
            img = pygame.image.load(os.path.join(BASE_DIR, image_name)).convert_alpha()
            w, h = img.get_size()
            head_img = img.subsurface((0, 0, w, h//2)) 
            return pygame.transform.smoothscale(head_img, (140, 140))
        except:
            surf = pygame.Surface((140, 140), pygame.SRCALPHA)
            pygame.draw.circle(surf, (100, 100, 100), (70, 70), 70)
            return surf

    def wrap_text(self, text, font, max_width):
        lines = []
        current_line = ""
        for char in text:
            if char == '\n':
                lines.append(current_line)
                current_line = ""
                continue
            test_line = current_line + char
            if font.size(test_line)[0] <= max_width:
                current_line = test_line
            else:
                lines.append(current_line)
                current_line = char
        lines.append(current_line)
        return '\n'.join(lines)

    def set_text(self, name, text, image_name):
        self.name = name
        self.full_text = self.wrap_text(text, FONT_M, 620)
        self.text = ""
        self.char_index = 0
        self.timer = 0
        self.avatar = self.get_avatar(image_name)

    def update(self, dt):
        if self.char_index < len(self.full_text):
            self.timer += dt
            while self.timer > 1.0 / self.speed and self.char_index < len(self.full_text):
                self.text += self.full_text[self.char_index]
                self.char_index += 1
                self.timer -= 1.0 / self.speed

    def draw(self, surf):
        pygame.draw.rect(surf, (20, 25, 35), self.rect, border_radius=15)
        pygame.draw.rect(surf, (150, 180, 220), self.rect, 2, border_radius=15)
        
        avatar_rect = pygame.Rect(self.rect.x + 20, self.rect.y - 40, 160, 160)
        pygame.draw.rect(surf, (50, 80, 150), avatar_rect, border_radius=10)
        pygame.draw.rect(surf, (100, 200, 255), avatar_rect, 3, border_radius=10)
        if self.avatar:
            surf.blit(self.avatar, (avatar_rect.x + 10, avatar_rect.y + 10))

        name_rect = pygame.Rect(self.rect.x + 200, self.rect.y - 20, 150, 40)
        pygame.draw.rect(surf, (40, 60, 100), name_rect, border_radius=8)
        name_surf = FONT_M.render(self.name, True, (255, 255, 255))
        surf.blit(name_surf, (name_rect.centerx - name_surf.get_width()//2, name_rect.centery - name_surf.get_height()//2))
        
        y_offset = self.rect.y + 40
        for line in self.text.split('\n'):
            line_surf = FONT_M.render(line, True, (255, 255, 255))
            surf.blit(line_surf, (self.rect.x + 200, y_offset))
            y_offset += 35
            
        if self.char_index >= len(self.full_text):
            bob = math.sin(pygame.time.get_ticks() * 0.01) * 5
            pygame.draw.polygon(surf, (255, 215, 0), [
                (self.rect.right - 40, self.rect.bottom - 30 + bob),
                (self.rect.right - 20, self.rect.bottom - 30 + bob),
                (self.rect.right - 30, self.rect.bottom - 15 + bob)
            ])

class Game:
    def __init__(self):
        self.state = STATE_EXPLORE 
        self.dialog = DialogBox()
        self.player = Player(WIDTH // 2, HEIGHT - 150)
        
        self.quest_state = 0
        self.dialog_queue = [] 
        self.effects, self.damage_texts = [], []
        self.transition_timer = 0
        self.transition_text = ""
        
        self.monster = None
        self.chest = Chest(WIDTH - 200, HEIGHT // 2 + 50) 
        
        self.load_scene()

    def load_scene(self):
        if self.quest_state in [0, 1, 2, 3, 6, 7]:
            # 黑枯森
            try:
                self.bg = pygame.image.load(os.path.join(BASE_DIR, "bg1.png")).convert()
                self.bg = pygame.transform.scale(self.bg, (WIDTH, HEIGHT))
            except: 
                self.bg = pygame.Surface((WIDTH, HEIGHT)); self.bg.fill((30, 45, 40))
            
            self.mimi = NPC(WIDTH // 2 - 150, HEIGHT // 2 - 50, "缪缪", "mimi.png")
            
            if self.quest_state == 1 and self.monster is None:
                self.monster = Monster(WIDTH - 200, HEIGHT // 2 - 50)
                
        elif self.quest_state in [4, 5]:
            # 公会山庄
            try:
                self.bg = pygame.image.load(os.path.join(BASE_DIR, "bg2.png")).convert()
                self.bg = pygame.transform.scale(self.bg, (WIDTH, HEIGHT))
            except: 
                self.bg = pygame.Surface((WIDTH, HEIGHT)); self.bg.fill((50, 40, 40))
            
            self.youyou = NPC(WIDTH // 2, HEIGHT // 2 - 50, "悠悠", "youyou.png")
            self.player.pos = pygame.Vector2(150, HEIGHT // 2)

    def start_dialogue(self, dialogue_list):
        self.dialog_queue = list(dialogue_list)
        self.state = STATE_DIALOG
        self.show_next_dialog()

    def show_next_dialog(self):
        if self.dialog_queue:
            d = self.dialog_queue.pop(0)
            self.dialog.set_text(d["name"], d["text"], d["avatar"])
        else:
            self.state = STATE_EXPLORE
            if self.quest_state == 0:
                self.quest_state = 1 
                self.load_scene()
                self.player.pos = pygame.Vector2(150, HEIGHT // 2)
                self.monster = Monster(WIDTH - 200, HEIGHT // 2 - 50)
            elif self.quest_state == 4:
                self.quest_state = 6 
                self.state = STATE_TRANSITION
                self.transition_timer = 2.0
                self.transition_text = "返回黑枯森..."
            elif self.quest_state == 6:
                self.quest_state = 7 
                self.state = STATE_END

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE: return "quit"
        
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.state == STATE_DIALOG:
                if self.dialog.char_index < len(self.dialog.full_text):
                    self.dialog.char_index = len(self.dialog.full_text)
                    self.dialog.text = self.dialog.full_text
                else:
                    self.show_next_dialog()
                return

            if self.state == STATE_EXPLORE:
                # 1. 点击 NPC 缪缪
                if self.quest_state in [0, 6] and hasattr(self, 'mimi') and self.mimi.rect.collidepoint(event.pos):
                    if self.player.pos.distance_to(self.mimi.pos) < 150: 
                        if self.quest_state == 0:
                            self.start_dialogue([
                                {"name": "缪缪", "text": "冒险者，你可算来了！", "avatar": "mimi.png"},
                                {"name": "冒险者", "text": "缪缪，你在这里是遇到麻烦了吗？", "avatar": "player.png"},
                                {"name": "缪缪", "text": "黑枯森深处盘踞着不少魔物，一直捣乱山林、影响山庄物资补给，魔物巢穴旁还有个封存的宝箱。", "avatar": "mimi.png"},
                                {"name": "缪缪", "text": "我一个人不敢前去，想拜托你帮我打败魔物，取出宝箱里的东西，可以吗？", "avatar": "mimi.png"},
                                {"name": "冒险者", "text": "没问题，拿到东西之后需要交给谁？", "avatar": "player.png"},
                                {"name": "缪缪", "text": "麻烦送到公会山庄交给悠悠。宝箱里的物资，是山庄修补防护屏障、抵御魔物侵扰的关键物品，特别重要！", "avatar": "mimi.png"},
                                {"name": "冒险者", "text": "我明白了，交给我就好，放心吧。", "avatar": "player.png"},
                                {"name": "缪缪", "text": "太谢谢你了！森林里魔物很危险，你一定要多加小心，我就在这里等你回来。", "avatar": "mimi.png"},
                            ])
                        elif self.quest_state == 6:
                            self.start_dialogue([
                                {"name": "缪缪", "text": "冒险者！你回来啦！事情一切顺利吗？东西悠悠收到了吗？", "avatar": "mimi.png"},
                                {"name": "冒险者", "text": "很顺利，东西已经交给悠悠了。她说这批物资修复了山庄的防护屏障，彻底解决了魔物侵扰的难题，特别感谢你。", "avatar": "player.png"},
                                {"name": "缪缪", "text": "原来是这样！能帮到山庄真是太好了！", "avatar": "mimi.png"},
                                {"name": "缪缪", "text": "真的超级谢谢你愿意帮我！", "avatar": "mimi.png"},
                            ])
                        return

                # 2. 点击 NPC 悠悠
                if self.quest_state == 4 and hasattr(self, 'youyou') and self.youyou.rect.collidepoint(event.pos):
                    if self.player.pos.distance_to(self.youyou.pos) < 150:
                        self.start_dialogue([
                            {"name": "悠悠", "text": "是冒险者！我猜，你是缪缪拜托来送东西的吧？", "avatar": "youyou.png"},
                            {"name": "冒险者", "text": "没错，这是黑枯森宝箱里的物资，缪缪让我转交给你。", "avatar": "player.png"},
                            {"name": "悠悠", "text": "真的太感谢你和缪缪了！最近黑枯森魔物泛滥，山庄的防护屏障破损严重，一直缺少修复材料。", "avatar": "youyou.png"},
                            {"name": "悠悠", "text": "再拖下去魔物就会侵扰整个山庄，这批物资刚好能彻底修好屏障，解决我们最大的难题！辛苦你专程奔波一趟。", "avatar": "youyou.png"},
                            {"name": "冒险者", "text": "不用客气，我回去会把你的谢意转告缪缪的。", "avatar": "player.png"},
                        ])
                        return

                # 3. 点击宝箱
                if self.quest_state == 2 and self.chest.visible and self.chest.rect.collidepoint(event.pos):
                    if self.player.pos.distance_to(self.chest.pos) < 120: 
                        self.chest.opened = True
                        self.quest_state = 3
                        self.damage_texts.append(DamageText(self.chest.pos.x, self.chest.pos.y - 20, "获得：物资", (255, 215, 0)))
                        self.state = STATE_TRANSITION
                        self.transition_timer = 2.5
                        self.transition_text = "前往公会山庄"  # 修改了这里的文本
                        return

                # 4. 攻击怪物
                if self.quest_state == 1 and self.monster and self.monster.alive:
                    if self.player.pos.distance_to(self.monster.pos) < 180:
                        if self.player.attack_cooldown <= 0:
                            self.player.facing_right = (self.monster.pos.x > self.player.pos.x)
                            self.player.attack_anim = 0.4 
                            self.player.attack_cooldown = 0.4 
                            self.player.has_dealt_damage = False 

    def update(self, dt):
        if self.state == STATE_TRANSITION:
            self.transition_timer -= dt
            if self.transition_timer <= 0:
                if self.quest_state == 3: 
                    self.quest_state = 4
                    self.load_scene()
                    self.state = STATE_EXPLORE
                elif self.quest_state == 6: 
                    self.load_scene()
                    self.state = STATE_EXPLORE 
                    self.player.pos = pygame.Vector2(WIDTH // 2, HEIGHT - 150)
            return
            
        if self.state == STATE_DIALOG:
            self.dialog.update(dt)
            return
        if self.state == STATE_END: return

        self.player.update(dt, pygame.mouse.get_pos(), False)
        
        if self.quest_state == 1 and self.monster and self.monster.alive:
            self.monster.update(dt)
            if self.player.attack_anim > 0 and not self.player.has_dealt_damage:
                if self.player.attack_anim <= 0.2:
                    dmg = random.randint(25, 35) 
                    self.monster.take_damage(dmg)
                    self.damage_texts.append(DamageText(self.monster.pos.x, self.monster.pos.y - 40, f"-{dmg}"))
                    self.player.has_dealt_damage = True 
                    
                    if not self.monster.alive:
                        self.quest_state = 2
                        self.chest.visible = True

        for e in self.damage_texts[:]:
            e.update(dt)
            if e.life <= 0: self.damage_texts.remove(e)

    def draw(self, surf):
        if self.state == STATE_TRANSITION:
            try:
                trans_img = pygame.image.load(os.path.join(BASE_DIR, "transition.png")).convert()
                trans_img = pygame.transform.scale(trans_img, (WIDTH, HEIGHT))
                surf.blit(trans_img, (0, 0))
            except:
                surf.fill((0, 0, 0)) 
                
            overlay = pygame.Surface((WIDTH, 100), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 150))
            surf.blit(overlay, (0, HEIGHT//2 - 50))
                
            alpha = int(255 * (1 - abs(1.0 - self.transition_timer) / 1.0))
            text1 = FONT_XL.render(self.transition_text, True, (255, 255, 255))
            text1.set_alpha(alpha)
            surf.blit(text1, (WIDTH//2 - text1.get_width()//2, HEIGHT//2 - text1.get_height()//2))
            return

        if self.state == STATE_END:
            try:
                trans_img = pygame.image.load(os.path.join(BASE_DIR, "transition.png")).convert()
                trans_img = pygame.transform.scale(trans_img, (WIDTH, HEIGHT))
                surf.blit(trans_img, (0, 0))
            except:
                surf.fill((0, 0, 0))
                
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 150))
            surf.blit(overlay, (0,0))
            
            t = FONT_XL.render("感谢游玩！", True, (255, 215, 0))
            surf.blit(t, (WIDTH//2 - t.get_width()//2, HEIGHT//2 - t.get_height()//2))
            return

        surf.blit(self.bg, (0, 0))
        
        if self.quest_state in [0, 1, 2, 3, 6, 7]:
            if hasattr(self, 'mimi'):
                self.mimi.draw(surf, self.quest_state == 0 or self.quest_state == 6)
            if self.monster: self.monster.draw(surf)
            if self.chest.visible: self.chest.draw(surf)
        elif self.quest_state in [4, 5]:
            if hasattr(self, 'youyou'):
                self.youyou.draw(surf)
        
        self.player.draw(surf)
        
        for e in self.damage_texts: e.draw(surf)

        self.draw_ui(surf)

        if self.state == STATE_EXPLORE and self.quest_state == 0 and hasattr(self, 'mimi'):
            offset = math.sin(pygame.time.get_ticks() / 200) * 10
            pygame.draw.polygon(surf, (255, 215, 0), [
                (self.mimi.pos.x, self.mimi.pos.y - 100 + offset),
                (self.mimi.pos.x - 15, self.mimi.pos.y - 120 + offset),
                (self.mimi.pos.x + 15, self.mimi.pos.y - 120 + offset)
            ])

        if self.state == STATE_DIALOG:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 100))
            surf.blit(overlay, (0,0))
            self.dialog.draw(surf)

    def draw_ui(self, surf):
        panel = pygame.Surface((320, 80), pygame.SRCALPHA)
        panel.fill((20, 20, 30, 180))
        surf.blit(panel, (20, 20))
        pygame.draw.rect(surf, (150, 180, 220), (20, 20, 320, 80), 2, border_radius=8)
        
        if self.quest_state == 0:
            text = "任务：和缪缪对话"
        elif self.quest_state == 1:
            text = "任务：击败黑枯森魔物"
        elif self.quest_state == 2:
            text = "任务：打开宝箱获取物资"
        elif self.quest_state == 3:
            text = "任务：前往公会山庄"
        elif self.quest_state in [4, 5]:
            text = "任务：将物资交给悠悠"
        elif self.quest_state in [6, 7]:
            text = "任务：向缪缪复命"
        else:
            text = ""
            
        t_surf = FONT_M.render(text, True, (255, 215, 0))
        surf.blit(t_surf, (35, 45))

async def main():
    game = Game()
    running = True
    while running:
        dt = clock.tick(60) / 1000.0
        await asyncio.sleep(0)
        for event in pygame.event.get():
            if event.type == pygame.QUIT: running = False
            elif game.handle_event(event) == "quit": running = False
        game.update(dt)
        game.draw(screen)
        pygame.display.flip()
    pygame.quit()

if __name__ == "__main__":
    asyncio.run(main())
