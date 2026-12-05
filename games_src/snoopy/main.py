import pygame
import random
import sys
import os
import math
import asyncio

pygame.display.init()  # wasm：先起视频驱动，全量 init 会顺带初始化音频把 display 抢掉
pygame.font.init()
WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
np = None  # 网页版：不引入 numpy——pygbag 会为它现场装 wheel，装完 SDL 视频驱动就废了
try:
    pygame.mixer.init(frequency=44100, size=-16, channels=2)
except:
    print("音频设备初始化失败，将静音运行")

pygame.mouse.set_visible(False)

pygame.display.set_caption("Snoopy Joyland")
clock = pygame.time.Clock()

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (255, 100, 100)
GREEN = (100, 255, 100)
BLUE = (100, 200, 255)
YELLOW = (255, 204, 0)
DARK_BLUE = (30, 30, 70)
DARK_PURPLE = (40, 20, 50)
SKY_BLUE = (135, 206, 235)
PINK = (255, 100, 200)


# ================= 音效生成器 =================
def create_sound(frequency, duration, volume=0.4, wave_type='sine'):
    if np is None:
        return None          # 网页版：没有 numpy 就不合成音效，走静音
    sample_rate = 44100
    n_samples = int(sample_rate * duration)
    max_amplitude = 32767 * volume
    buf = np.zeros((n_samples, 2), dtype=np.int16)
    for i in range(n_samples):
        envelope = math.exp(-i / (n_samples * 0.3))
        if wave_type == 'sine':
            val = int(max_amplitude * math.sin(2 * math.pi * frequency * i / sample_rate) * envelope)
        elif wave_type == 'square':
            val = int(max_amplitude * (1 if math.sin(2 * math.pi * frequency * i / sample_rate) > 0 else -1) * envelope)
        elif wave_type == 'triangle':
            val = int(max_amplitude * (2 * abs(
                2 * (frequency * i / sample_rate - math.floor(frequency * i / sample_rate + 0.5))) - 1) * envelope)
        else:
            val = 0
        buf[i][0] = val
        buf[i][1] = val
    return pygame.sndarray.make_sound(buf)


try:
    snd_miss = create_sound(150, 0.25, 0.5, 'square')
    snd_collect = create_sound(1046, 0.1, 0.4)
    snd_shield = create_sound(1200, 0.2, 0.4, 'triangle')
    snd_hit_ball = create_sound(100, 0.3, 0.6, 'square')
    snd_score_ball = create_sound(800, 0.05, 0.2)
except Exception as e:
    print("音效生成失败:", e)
    snd_miss = snd_collect = snd_shield = snd_hit_ball = snd_score_ball = None


def play_sound(snd):
    if snd: snd.play()


# ================= 小星星旋律 =================
NOTES = {"C4": 261.63, "D4": 293.66, "E4": 329.63, "F4": 349.23, "G4": 392.00, "A4": 440.00, "B4": 493.88, "C5": 523.25}
TWINKLE_MELODY = ["C4", "C4", "G4", "G4", "A4", "A4", "G4", "F4", "F4", "E4", "E4", "D4", "D4", "C4",
                  "G4", "G4", "F4", "F4", "E4", "E4", "D4", "G4", "G4", "F4", "F4", "E4", "E4", "D4",
                  "C4", "C4", "G4", "G4", "A4", "A4", "G4", "F4", "F4", "E4", "E4", "D4", "D4", "C4"]

melody_sounds = {}
for name, freq in NOTES.items():
    try:
        melody_sounds[name] = create_sound(freq, 0.6, 0.6, 'sine')
    except:
        pass

# ================= 字体缓存 =================
_FONT_CACHE = {}


def get_font(size, bold=False):
    key = (size, bold)
    if key in _FONT_CACHE: return _FONT_CACHE[key]
    font_paths = ["C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/simsun.ttc"]
    font = None
    for path in font_paths:
        if os.path.exists(path):
            font = pygame.font.Font(path, size)
            if bold: font.set_bold(True)
            break
    if font is None:
        try:
            font = pygame.font.SysFont("simhei, microsoftyahei, arial", size, bold)
        except:
            font = pygame.font.Font(None, size)
    _FONT_CACHE[key] = font
    return font


_PAUSE_OVERLAY = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
_PAUSE_OVERLAY.fill((0, 0, 0, 150))
_GAMEOVER_OVERLAY = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
_GAMEOVER_OVERLAY.fill((0, 0, 0, 180))

_track_surfaces = []


def rebuild_track_surfaces(tracks):
    global _track_surfaces
    _track_surfaces = []
    for tr in tracks:
        s_flash = pygame.Surface((tr["w"], HEIGHT), pygame.SRCALPHA)
        s_flash.set_alpha(80);
        s_flash.fill(tr["color"])
        s_normal = pygame.Surface((tr["w"], HEIGHT), pygame.SRCALPHA)
        s_normal.set_alpha(40);
        s_normal.fill(BLACK)
        _track_surfaces.append((s_normal, s_flash))


# 状态
STATE_MENU, STATE_PLAY, STATE_PAUSE, STATE_OVER = 0, 1, 2, 3
state = STATE_MENU
mode = 1
score = 0
time_left = 30
lives = 3
combo = 0
max_combo = 0
combo_timer = 0
best_scores = {1: 0, 2: 0, 3: 0}

rhythm_sub_mode = 1
keyboard_target_x = WIDTH // 2

player_rect = pygame.Rect(WIDTH // 2, HEIGHT - 100, 40, 40)
player_shield = 0
items = []
particles = []
floating_texts = []
mouse_x, mouse_y = WIDTH // 2, HEIGHT // 2

# 节奏模式专属
tracks = []
judge_y = HEIGHT - 150
note_speed = 200
spawn_timer = 0
shake_time = 0
snoopy_beat_offset = 0
snoopy_tilt = 0
jump_offset = 0
melody_index = 0
miss_count = 0

# 游戏二专属
dodge_score = 0
ball_count = 0
shield_spawn_timer = 0


class Particle:
    __slots__ = ('x', 'y', 'vx', 'vy', 'life', 'color', 'radius')

    def __init__(self, x, y, color):
        self.x, self.y = x, y
        self.vx, self.vy = random.uniform(-5, 5), random.uniform(-5, 5)
        self.life, self.color, self.radius = 1.0, color, random.randint(2, 6)

    def update(self, dt):
        self.x += self.vx;
        self.y += self.vy;
        self.vy += 0.2
        self.life -= dt * 2.5
        return self.life > 0

    def draw(self, surf):
        if self.life > 0:
            pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), max(1, int(self.radius * self.life)))


class FloatingText:
    __slots__ = ('x', 'y', 'life', 'vy', 'surf', 'width', 'height')

    def __init__(self, x, y, text, color, size=25):
        self.x, self.y = x, y
        self.life, self.vy = 1.0, -2.0
        font = get_font(size, True)
        self.surf = font.render(text, True, color)
        self.width = self.surf.get_width()
        self.height = self.surf.get_height()

    def update(self, dt):
        self.y += self.vy;
        self.life -= dt * 1.5
        return self.life > 0

    def draw(self, surf):
        if self.life > 0:
            surf.blit(self.surf, (int(self.x) - self.width // 2, int(self.y)))


MAX_PARTICLES = 120
MAX_FLOATING = 40


def spawn_particles(x, y, color, count=20):
    for _ in range(count): particles.append(Particle(x, y, color))
    if len(particles) > MAX_PARTICLES: del particles[:len(particles) - MAX_PARTICLES]


def add_floating_text(x, y, text, color, size=25):
    floating_texts.append(FloatingText(x, y, text, color, size))
    if len(floating_texts) > MAX_FLOATING: del floating_texts[:len(floating_texts) - MAX_FLOATING]


def init_rhythm_tracks():
    global tracks
    track_count = 4
    track_width = 90
    total_width = track_count * track_width
    start_x = (WIDTH - total_width) // 2
    tracks = []
    for i in range(track_count):
        tracks.append(
            {"x": start_x + i * track_width, "w": track_width, "flash": 0, "color": [RED, BLUE, YELLOW, PINK][i]})
    rebuild_track_surfaces(tracks)


def start_game(m, sub_mode=1):
    global state, mode, rhythm_sub_mode, score, time_left, lives, combo, max_combo, combo_timer, items, particles, floating_texts, player_shield, spawn_timer, note_speed, shake_time, snoopy_beat_offset, snoopy_tilt, jump_offset, melody_index, dodge_score, ball_count, keyboard_target_x, shield_spawn_timer, miss_count
    state = STATE_PLAY;
    mode = m;
    rhythm_sub_mode = sub_mode
    score = 0;
    time_left = 30 if m != 3 else 40
    lives = 3;
    combo = 0;
    max_combo = 0;
    combo_timer = 0;
    player_shield = 0
    items, particles, floating_texts = [], [], []
    player_rect.centerx = WIDTH // 2;
    player_rect.centery = HEIGHT - 100
    spawn_timer = 0;
    shake_time = 0;
    snoopy_beat_offset = 0;
    snoopy_tilt = 0;
    jump_offset = 0
    melody_index = 0;
    dodge_score = 0;
    ball_count = 0;
    keyboard_target_x = WIDTH // 2;
    shield_spawn_timer = 0
    miss_count = 0

    if m == 3:
        init_rhythm_tracks()
        note_speed = 220


def game_over():
    global state, best_scores
    state = STATE_OVER
    if score > best_scores.get(mode, 0): best_scores[mode] = score


def update_game(dt):
    global score, time_left, lives, combo, max_combo, combo_timer, player_shield, spawn_timer, shake_time, note_speed, snoopy_beat_offset, snoopy_tilt, jump_offset, melody_index, dodge_score, ball_count, keyboard_target_x, shield_spawn_timer, miss_count

    if mode != 3:
        player_rect.centerx += (mouse_x - player_rect.centerx) * 0.2
        player_rect.centery += (mouse_y - player_rect.centery) * 0.2
        player_rect.clamp_ip(pygame.Rect(0, 0, WIDTH, HEIGHT))
    else:
        if rhythm_sub_mode == 1:
            target_x = mouse_x
        else:
            target_x = keyboard_target_x
        player_rect.centerx += (target_x - player_rect.centerx) * 0.2

        if player_rect.centerx < WIDTH // 2 - 50:
            snoopy_tilt += (-15 - snoopy_tilt) * 0.1
        elif player_rect.centerx > WIDTH // 2 + 50:
            snoopy_tilt += (15 - snoopy_tilt) * 0.1
        else:
            snoopy_tilt += (0 - snoopy_tilt) * 0.1

        snoopy_beat_offset = math.sin(pygame.time.get_ticks() * 0.015) * 8
        if jump_offset > 0: jump_offset -= 50 * dt
        if jump_offset < 0: jump_offset = 0

    if shake_time > 0: shake_time -= dt
    time_left -= dt
    if time_left <= 0: time_left = 0; game_over(); return
    if combo_timer > 0:
        combo_timer -= dt
        if combo_timer <= 0: combo = 0

    spawn_timer += dt

    if mode == 1:
        spawn_interval = max(0.25, 0.6 - (30 - time_left) * 0.02)
        if spawn_timer > spawn_interval:
            spawn_timer = 0
            trash_prob = 0.2 + (30 - time_left) * 0.01
            t = "trash" if random.random() < trash_prob else random.choice(["kite", "bone"])
            fall_speed = 200 + (30 - time_left) * 10
            w, h = (40, 40) if t == "kite" else (40, 20) if t == "bone" else (25, 25)
            items.append(
                {"rect": pygame.Rect(random.randint(50, WIDTH - 50), -30, w, h), "type": t, "vy": fall_speed, "rot": 0})

    elif mode == 2:
        if spawn_timer > max(0.15, 0.5 - (30 - time_left) * 0.015):
            spawn_timer = 0
            side = random.randint(0, 3)
            speed = 250 + (30 - time_left) * 8
            if side == 0:
                r = pygame.Rect(random.randint(0, WIDTH), -30, 30, 30); vx, vy = 0, speed
            elif side == 1:
                r = pygame.Rect(WIDTH + 30, random.randint(0, HEIGHT), 30, 30); vx, vy = -speed, 0
            elif side == 2:
                r = pygame.Rect(random.randint(0, WIDTH), HEIGHT + 30, 30, 30); vx, vy = 0, -speed
            else:
                r = pygame.Rect(-30, random.randint(0, HEIGHT), 30, 30); vx, vy = speed, 0
            items.append({"rect": r, "type": "ball", "vx": vx, "vy": vy})
            ball_count += 1

        shield_spawn_timer += dt
        if shield_spawn_timer > random.uniform(4.0, 6.0):
            shield_spawn_timer = 0
            items.append({"rect": pygame.Rect(random.randint(50, WIDTH - 50), -30, 40, 40), "type": "shield", "vy": 120,
                          "vx": 0})

    elif mode == 3:
        # 速度越来越快
        note_speed = 220 + (40 - time_left) * 5
        if spawn_timer > max(0.3, 0.65 - (40 - time_left) * 0.008):
            spawn_timer = 0
            note_name = TWINKLE_MELODY[melody_index % len(TWINKLE_MELODY)]

            # 映射固定轨道
            if note_name in ["C4", "C5", "G4"]:
                track_idx = random.choice([0, 2])
            elif note_name in ["D4", "A4"]:
                track_idx = random.choice([1, 3])
            elif note_name == "E4":
                track_idx = 2
            elif note_name == "F4":
                track_idx = 3
            else:
                track_idx = 0

            tr = tracks[track_idx]
            items.append({
                "type": "rhythm_note",
                "track_idx": track_idx,
                "x": tr["x"] + tr["w"] // 2,
                "y": -30,
                "rect": pygame.Rect(tr["x"] + 10, -30, tr["w"] - 20, 30),
                "hit": False,
                "note_name": note_name
            })
            melody_index += 1

    to_remove = []
    for idx, it in enumerate(items):
        if it.get("_dead"): to_remove.append(idx); continue
        r = it["rect"]
        if mode == 1:
            r.y += it["vy"] * dt; it["rot"] += dt * 2
        elif mode == 2:
            r.x += it["vx"] * dt; r.y += it["vy"] * dt
        elif mode == 3:
            r.y += note_speed * dt;
            it["y"] = r.y
            if r.y > judge_y + 40:
                combo = 0
                miss_count += 1
                add_floating_text(r.centerx, judge_y, "MISS", RED, 30)
                play_sound(snd_miss)
                shake_time = 0.2
                to_remove.append(idx)
                if miss_count >= 3:
                    game_over()
                    return
                continue

        if mode != 3 and r.colliderect(player_rect):
            if mode == 2:
                if it["type"] == "shield":
                    player_shield += 2.0
                    add_floating_text(r.centerx, r.centery, "护盾+2s!", BLUE)
                    spawn_particles(r.centerx, r.centery, BLUE)
                    play_sound(snd_shield)
                    to_remove.append(idx);
                    continue
                if player_shield > 0:
                    spawn_particles(r.centerx, r.centery, BLUE)
                    play_sound(snd_hit_ball)
                    to_remove.append(idx);
                    continue
                lives -= 1
                spawn_particles(r.centerx, r.centery, RED)
                add_floating_text(r.centerx, r.centery, "HP-1", RED)
                play_sound(snd_hit_ball)
                to_remove.append(idx)
                if lives <= 0: game_over(); return
                continue
            elif mode == 1:
                if it["type"] == "trash":
                    score = max(0, score - 5);
                    combo = 0
                    add_floating_text(r.centerx, r.centery, "-5", RED)
                    spawn_particles(r.centerx, r.centery, (150, 150, 150))
                    play_sound(snd_miss)
                else:
                    pts = 20 if it["type"] == "kite" else 10
                    combo += 1;
                    max_combo = max(max_combo, combo);
                    combo_timer = 2
                    bonus = (combo // 3) * 5;
                    score += pts + bonus
                    add_floating_text(r.centerx, r.centery, f"+{pts + bonus}", GREEN)
                    spawn_particles(r.centerx, r.centery, YELLOW)
                    play_sound(snd_collect)
                to_remove.append(idx);
                continue

        if r.y > HEIGHT + 50 or r.y < -100 or r.x > WIDTH + 100 or r.x < -100:
            if mode == 2 and it["type"] == "ball":
                dodge_score += 2;
                score += 2
                play_sound(snd_score_ball)
            to_remove.append(idx)

    for idx in reversed(to_remove): items.pop(idx)

    if player_shield > 0: player_shield -= dt
    if mode == 3:
        for tr in tracks:
            if tr["flash"] > 0: tr["flash"] -= dt


def draw_snoopy(surf, x, y, size=1.0, tilt=0):
    head = pygame.Rect(x - 20 * size, y - 20 * size, 40 * size, 40 * size)
    pygame.draw.ellipse(surf, WHITE, head);
    pygame.draw.ellipse(surf, BLACK, head, 2)
    tilt_x = tilt * size
    ear1 = pygame.Rect(x - 25 * size + tilt_x, y - 30 * size, 15 * size, 25 * size)
    ear2 = pygame.Rect(x + 10 * size + tilt_x, y - 30 * size, 12 * size, 20 * size)
    pygame.draw.ellipse(surf, WHITE, ear1);
    pygame.draw.ellipse(surf, BLACK, ear1, 2)
    pygame.draw.ellipse(surf, WHITE, ear2);
    pygame.draw.ellipse(surf, BLACK, ear2, 2)
    pygame.draw.circle(surf, BLACK, (int(x - 5 * size + tilt_x * 0.5), int(y - 5 * size)), int(3 * size))
    pygame.draw.circle(surf, BLACK, (int(x + 10 * size + tilt_x * 0.5), int(y)), int(4 * size))


def draw_menu(surf):
    surf.fill(SKY_BLUE)
    font = get_font(65)
    title = font.render("Snoopy Joyland", True, BLACK)
    surf.blit(title, (WIDTH // 2 - title.get_width() // 2, 40))
    sub_font = get_font(30)
    sub_title = sub_font.render("史努比欢乐岛", True, (80, 80, 80))
    surf.blit(sub_title, (WIDTH // 2 - sub_title.get_width() // 2, 110))

    house_rect = pygame.Rect(WIDTH // 2 - 40, 160, 80, 60)
    pygame.draw.rect(surf, (200, 50, 50), house_rect)
    pygame.draw.polygon(surf, (150, 30, 30), [(WIDTH // 2 - 55, 160), (WIDTH // 2, 120), (WIDTH // 2 + 55, 160)])
    pygame.draw.circle(surf, BLACK, (WIDTH // 2, 195), 10)
    draw_snoopy(surf, WIDTH // 2, 130, 0.8)

    font_small = get_font(35)
    modes = ["1. 接风筝模式", "2. 棒球躲避模式", "3. 音轨节奏模式"]
    for i, m in enumerate(modes):
        rect = pygame.Rect(WIDTH // 2 - 150, 230 + i * 65, 300, 55)
        color = YELLOW if rect.collidepoint(mouse_x, mouse_y) else WHITE
        pygame.draw.rect(surf, color, rect, border_radius=15)
        pygame.draw.rect(surf, BLACK, rect, 3, border_radius=15)
        text = font_small.render(m, True, BLACK)
        surf.blit(text, (rect.centerx - text.get_width() // 2, rect.centery - text.get_height() // 2))

    rule_font = get_font(18)
    rules = [
        "【规则 1】 鼠标控制史努比。接住风筝(+20分)和骨头(+10分)，避开垃圾正方形(-5分)。",
        "【规则 2】 鼠标控制史努比躲避棒球。碰到扣血，吃护盾无敌2秒，成功躲避每个棒球+2分。",
        "【规则 3】 鼠标或键盘双模式，跟节奏打击音符，漏掉3个直接结束游戏！"
    ]
    for i, rule in enumerate(rules):
        rule_text = rule_font.render(rule, True, BLACK)
        surf.blit(rule_text, (WIDTH // 2 - rule_text.get_width() // 2, HEIGHT - 110 + i * 25))

    best_font = get_font(22)
    best_text = f"最高分: 接风筝 {best_scores[1]} | 躲避 {best_scores[2]} | 节奏 {best_scores[3]}"
    text_surf = best_font.render(best_text, True, (80, 80, 80))
    surf.blit(text_surf, (WIDTH // 2 - text_surf.get_width() // 2, HEIGHT - 25))


def draw_rhythm_mode_select(surf):
    surf.fill(DARK_PURPLE)
    font = get_font(60)
    title = font.render("选择节奏模式", True, WHITE)
    surf.blit(title, (WIDTH // 2 - title.get_width() // 2, 150))

    rect1 = pygame.Rect(WIDTH // 2 - 150, 280, 300, 60)
    color1 = YELLOW if rect1.collidepoint(mouse_x, mouse_y) else WHITE
    pygame.draw.rect(surf, color1, rect1, border_radius=15)
    pygame.draw.rect(surf, BLACK, rect1, 3, border_radius=15)
    text1 = get_font(30).render("鼠标模式 (点击)", True, BLACK)
    surf.blit(text1, (rect1.centerx - text1.get_width() // 2, rect1.centery - text1.get_height() // 2))

    rect2 = pygame.Rect(WIDTH // 2 - 150, 380, 300, 60)
    color2 = YELLOW if rect2.collidepoint(mouse_x, mouse_y) else WHITE
    pygame.draw.rect(surf, color2, rect2, border_radius=15)
    pygame.draw.rect(surf, BLACK, rect2, 3, border_radius=15)
    text2 = get_font(30).render("键盘模式 (A S D F)", True, BLACK)
    surf.blit(text2, (rect2.centerx - text2.get_width() // 2, rect2.centery - text2.get_height() // 2))

    tips = get_font(20).render("键盘模式：按 A S D F 移动史努比，按 空格 打击音符", True, (200, 200, 200))
    surf.blit(tips, (WIDTH // 2 - tips.get_width() // 2, 500))


def draw_hud(surf):
    font = get_font(30)
    surf.blit(font.render(f"得分: {score}", True, WHITE), (20, 20))

    mode_names = {1: "接风筝", 2: "棒球躲避", 3: f"音轨节奏 ({'鼠标' if rhythm_sub_mode == 1 else '键盘'})"}
    m_text = font.render(mode_names[mode], True, WHITE)
    surf.blit(m_text, (WIDTH // 2 - m_text.get_width() // 2, 20))

    surf.blit(font.render(f"时间: {int(time_left)}", True, WHITE), (WIDTH - 150, 20))

    if mode == 2:
        surf.blit(font.render(f"生命: {max(0, lives)}", True, RED), (20, 60))
        small_font = get_font(20)
        surf.blit(small_font.render(f"躲避得分: +{dodge_score}", True, GREEN), (WIDTH - 200, 60))
        if player_shield > 0:
            shield_font = get_font(25, True)
            surf.blit(shield_font.render(f"护盾: {player_shield:.1f}s", True, BLUE), (WIDTH - 200, 85))
    elif mode == 3:
        speed_font = get_font(20)
        surf.blit(speed_font.render(f"Speed: {int(note_speed)}", True, PINK), (WIDTH - 160, 60))
        miss_font = get_font(24, True)
        miss_text = miss_font.render(f"Miss: {miss_count}/3", True, RED if miss_count >= 2 else WHITE)
        surf.blit(miss_text, (20, 60))

    if combo >= 2:
        combo_size = 25 + min(combo, 10)
        combo_color = YELLOW if combo < 10 else PINK
        combo_text = get_font(combo_size, True).render(f"COMBO x{combo}", True, combo_color)
        surf.blit(combo_text, (WIDTH // 2 - combo_text.get_width() // 2, 60))


def hit_note(clicked_track):
    global score, combo, max_combo, combo_timer, jump_offset, shake_time
    closest_note = None
    min_dist = 999
    for it in items:
        if it["type"] == "rhythm_note" and it["track_idx"] == clicked_track and not it.get("_dead"):
            dist = abs(it["y"] - judge_y)
            if dist < min_dist: min_dist = dist; closest_note = it

    if closest_note and min_dist < 55:
        closest_note["_dead"] = True
        tracks[clicked_track]["flash"] = 0.2
        combo += 1;
        max_combo = max(max_combo, combo);
        combo_timer = 2;
        jump_offset = 15

        if min_dist < 15:
            pts = 30;
            text = "PERFECT";
            color = YELLOW;
            shake_time = 0.1
            spawn_particles(closest_note["x"], judge_y, YELLOW, 30)
        elif min_dist < 30:
            pts = 20;
            text = "GOOD";
            color = BLUE
            spawn_particles(closest_note["x"], judge_y, BLUE, 15)
        else:
            pts = 10;
            text = "OK";
            color = WHITE
            spawn_particles(closest_note["x"], judge_y, WHITE, 10)

        score += pts + (combo // 5) * 2
        add_floating_text(closest_note["x"], judge_y - 30, text, color, 30)

        note_name = closest_note.get("note_name")
        if note_name in melody_sounds:
            melody_sounds[note_name].play()


running = True

async def _pygbag_loop():
    global i, it, keyboard_target_x, mouse_x, mouse_y, running, state
    while running:
        dt = min(clock.tick(60) / 1000.0, 0.05)
        await asyncio.sleep(0)
        mouse_x, mouse_y = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE: state = STATE_MENU
                if event.key == pygame.K_r:
                    if state in (STATE_PLAY, STATE_PAUSE, STATE_OVER):
                        if mode == 3:
                            state = 4
                        else:
                            start_game(mode)
                        continue
                if event.key == pygame.K_SPACE:
                    if state == STATE_PLAY:
                        if mode == 3 and rhythm_sub_mode == 2:
                            hit_note(1)
                        else:
                            state = STATE_PAUSE
                    elif state == STATE_PAUSE:
                        state = STATE_PLAY
                    elif state == STATE_MENU:
                        start_game(3)

                if state == STATE_PLAY and mode == 3 and rhythm_sub_mode == 2:
                    if event.key == pygame.K_a:
                        keyboard_target_x = tracks[0]["x"] + tracks[0]["w"] // 2;
                        hit_note(0)
                    elif event.key == pygame.K_s:
                        keyboard_target_x = tracks[1]["x"] + tracks[1]["w"] // 2;
                        hit_note(1)
                    elif event.key == pygame.K_d:
                        keyboard_target_x = tracks[2]["x"] + tracks[2]["w"] // 2;
                        hit_note(2)
                    elif event.key == pygame.K_f:
                        keyboard_target_x = tracks[3]["x"] + tracks[3]["w"] // 2;
                        hit_note(3)

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if state == STATE_MENU:
                    for i in range(3):
                        if pygame.Rect(WIDTH // 2 - 150, 230 + i * 65, 300, 55).collidepoint(mouse_x, mouse_y):
                            if i == 2:
                                state = 4
                            else:
                                start_game(i + 1)
                elif state == 4:
                    if pygame.Rect(WIDTH // 2 - 150, 280, 300, 60).collidepoint(mouse_x, mouse_y):
                        start_game(3, sub_mode=1)
                    elif pygame.Rect(WIDTH // 2 - 150, 380, 300, 60).collidepoint(mouse_x, mouse_y):
                        start_game(3, sub_mode=2)
                elif state == STATE_OVER:
                    if pygame.Rect(WIDTH // 2 - 100, HEIGHT // 2 + 100, 200, 50).collidepoint(mouse_x, mouse_y):
                        if mode == 3:
                            state = 4
                        else:
                            start_game(mode)
                    if pygame.Rect(WIDTH // 2 - 100, HEIGHT // 2 + 160, 200, 50).collidepoint(mouse_x,
                                                                                              mouse_y): state = STATE_MENU
                elif state == STATE_PLAY and mode == 3 and rhythm_sub_mode == 1:
                    clicked_track = -1
                    for i, tr in enumerate(tracks):
                        if tr["x"] <= mouse_x <= tr["x"] + tr["w"]:
                            clicked_track = i;
                            break
                    if clicked_track != -1: hit_note(clicked_track)

        if state == STATE_PLAY: update_game(dt)

        i = 0
        while i < len(particles):
            if particles[i].update(dt):
                i += 1
            else:
                particles.pop(i)
        i = 0
        while i < len(floating_texts):
            if floating_texts[i].update(dt):
                i += 1
            else:
                floating_texts.pop(i)

        if state == STATE_MENU:
            draw_menu(screen)
        elif state == 4:
            draw_rhythm_mode_select(screen)
        else:
            if mode == 1:
                screen.fill(SKY_BLUE)
            elif mode == 2:
                screen.fill(DARK_BLUE)
            else:
                screen.fill(DARK_PURPLE)

            offset_x, offset_y = 0, 0
            if shake_time > 0:
                offset_x = random.randint(-5, 5);
                offset_y = random.randint(-5, 5)

            if mode == 3:
                for i, tr in enumerate(tracks):
                    surf_normal, surf_flash = _track_surfaces[i]
                    screen.blit(surf_flash if tr["flash"] > 0 else surf_normal, (tr["x"] + offset_x, 0))
                    pygame.draw.rect(screen, tr["color"], (tr["x"] + offset_x, 0, tr["w"], HEIGHT), 2)
                pygame.draw.line(screen, WHITE, (tracks[0]["x"] + offset_x, judge_y + offset_y),
                                 (tracks[3]["x"] + tracks[3]["w"] + offset_x, judge_y + offset_y), 4)

            for it in items:
                r = it["rect"]
                if it["type"] == "kite":
                    pygame.draw.polygon(screen, RED, [(r.centerx + offset_x, r.top + offset_y),
                                                      (r.right + offset_x, r.centery + offset_y),
                                                      (r.centerx + offset_x, r.bottom + offset_y),
                                                      (r.left + offset_x, r.centery + offset_y)])
                    pygame.draw.polygon(screen, BLACK, [(r.centerx + offset_x, r.top + offset_y),
                                                        (r.right + offset_x, r.centery + offset_y),
                                                        (r.centerx + offset_x, r.bottom + offset_y),
                                                        (r.left + offset_x, r.centery + offset_y)], 2)
                elif it["type"] == "bone":
                    bx, by = r.x + offset_x, r.y + offset_y
                    pygame.draw.rect(screen, (245, 230, 200), (bx + 5, by + 5, 30, 10))
                    pygame.draw.circle(screen, (245, 230, 200), (bx + 5, by + 5), 6)
                    pygame.draw.circle(screen, (245, 230, 200), (bx + 5, by + 15), 6)
                    pygame.draw.circle(screen, (245, 230, 200), (bx + 35, by + 5), 6)
                    pygame.draw.circle(screen, (245, 230, 200), (bx + 35, by + 15), 6)
                    pygame.draw.rect(screen, BLACK, (bx + 5, by + 5, 30, 10), 2)
                    pygame.draw.circle(screen, BLACK, (bx + 5, by + 5), 6, 2)
                    pygame.draw.circle(screen, BLACK, (bx + 5, by + 15), 6, 2)
                    pygame.draw.circle(screen, BLACK, (bx + 35, by + 5), 6, 2)
                    pygame.draw.circle(screen, BLACK, (bx + 35, by + 15), 6, 2)
                elif it["type"] == "trash":
                    pygame.draw.rect(screen, (150, 150, 150), (r.x + offset_x, r.y + offset_y, r.w, r.h))
                    pygame.draw.rect(screen, BLACK, (r.x + offset_x, r.y + offset_y, r.w, r.h), 2)
                elif it["type"] == "ball":
                    pygame.draw.circle(screen, WHITE, (r.centerx + offset_x, r.centery + offset_y), 15)
                    pygame.draw.circle(screen, RED, (r.centerx + offset_x, r.centery + offset_y), 15, 2)
                elif it["type"] == "shield":
                    pygame.draw.circle(screen, BLUE, (r.centerx + offset_x, r.centery + offset_y), 20, 3)
                elif it["type"] == "rhythm_note":
                    pygame.draw.rect(screen, tracks[it["track_idx"]]["color"], (r.x + offset_x, r.y + offset_y, r.w, r.h),
                                     border_radius=5)
                    pygame.draw.rect(screen, WHITE, (r.x + offset_x, r.y + offset_y, r.w, r.h), 2, border_radius=5)

            for p in particles: p.draw(screen)
            for ft in floating_texts: ft.draw(screen)

            if player_shield > 0:
                pygame.draw.circle(screen, BLUE, (player_rect.centerx + offset_x, player_rect.centery + offset_y),
                                   player_rect.width // 2 + 15, 3)
                shield_num_font = get_font(20, True)
                shield_num = shield_num_font.render(f"{int(player_shield)}", True, BLUE)
                screen.blit(shield_num,
                            (player_rect.centerx - shield_num.get_width() // 2 + offset_x, player_rect.top - 25 + offset_y))

            if mode == 3:
                if rhythm_sub_mode == 2:
                    draw_snoopy(screen, player_rect.centerx + offset_x,
                                HEIGHT - 60 + snoopy_beat_offset - jump_offset + offset_y, 1.2, snoopy_tilt)
            else:
                draw_snoopy(screen, player_rect.centerx + offset_x, player_rect.centery + offset_y, 1.0)

            draw_hud(screen)

            if state == STATE_PAUSE:
                screen.blit(_PAUSE_OVERLAY, (0, 0))
                font = get_font(70)
                text = font.render("暂停中", True, WHITE)
                screen.blit(text, (WIDTH // 2 - text.get_width() // 2, HEIGHT // 2 - 50))
                font_small = get_font(30)
                text2 = font_small.render("空格继续 | R 回菜单", True, WHITE)
                screen.blit(text2, (WIDTH // 2 - text2.get_width() // 2, HEIGHT // 2 + 30))

            elif state == STATE_OVER:
                screen.blit(_GAMEOVER_OVERLAY, (0, 0))
                font = get_font(70)
                text = font.render("游戏结束", True, WHITE)
                screen.blit(text, (WIDTH // 2 - text.get_width() // 2, HEIGHT // 2 - 120))
                font_score = get_font(45)
                score_text = font_score.render(f"得分: {score}", True, YELLOW)
                screen.blit(score_text, (WIDTH // 2 - score_text.get_width() // 2, HEIGHT // 2 - 40))
                font_best = get_font(30)
                best_text = font_best.render(f"最高分: {best_scores[mode]}", True, (200, 200, 200))
                screen.blit(best_text, (WIDTH // 2 - best_text.get_width() // 2, HEIGHT // 2 + 10))

                if mode == 3:
                    combo_text = font_best.render(f"最高连击: {max_combo}", True, PINK)
                    screen.blit(combo_text, (WIDTH // 2 - combo_text.get_width() // 2, HEIGHT // 2 + 50))

                restart_rect = pygame.Rect(WIDTH // 2 - 100, HEIGHT // 2 + 100, 200, 50)
                menu_rect = pygame.Rect(WIDTH // 2 - 100, HEIGHT // 2 + 160, 200, 50)
                pygame.draw.rect(screen, WHITE, restart_rect, border_radius=12)
                pygame.draw.rect(screen, (200, 200, 200), menu_rect, border_radius=12)
                font_btn = get_font(30)
                btn1 = font_btn.render("重玩", True, BLACK)
                btn2 = font_btn.render("菜单 (ESC)", True, BLACK)
                screen.blit(btn1,
                            (restart_rect.centerx - btn1.get_width() // 2, restart_rect.centery - btn1.get_height() // 2))
                screen.blit(btn2, (menu_rect.centerx - btn2.get_width() // 2, menu_rect.centery - btn2.get_height() // 2))

        if state in (STATE_MENU, 4) or (state == STATE_PLAY and mode == 3 and rhythm_sub_mode == 1):
            draw_snoopy(screen, mouse_x - 10, mouse_y - 10, 0.6, 0)

        pygame.display.flip()

    pygame.quit()
    sys.exit()

asyncio.run(_pygbag_loop())
