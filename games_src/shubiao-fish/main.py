import os
import sys
import pygame
import pygame.color as _pc
import math
import random
import asyncio

# 将脚本所在目录加入系统路径并作为工作目录，保证双击运行也能定位 bgm.mp3
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(SCRIPT_DIR)
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

# ===================== 初始化 =====================
pygame.init()
WIDTH, HEIGHT = 960, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.mixer.init()  # 音频混音器（必须放在 set_mode 之后：浏览器里先初始化 mixer 会抢掉视频驱动）
pygame.display.set_caption("游动的小鱼鼠标精灵")
clock = pygame.time.Clock()

# ===================== 颜色配置 =====================
WATER_BG = (20, 70, 130)       # 背景水色
FISH_BODY = (255, 145, 60)     # 鱼身主色
FISH_BELLY = (255, 230, 180)   # 鱼腹颜色
FISH_FIN = (255, 120, 45)      # 鱼尾鱼鳍色
EYE_WHITE = (255, 255, 255)
EYE_BLACK = (30, 30, 30)
BUBBLE_COLOR = (200, 230, 255) # 气泡颜色

# ===================== 小鱼参数 =====================
fish_x = WIDTH // 2
fish_y = HEIGHT // 2
rotation = 0.0         # 鱼的朝向角度
ease = 0.08            # 缓动系数，越小越丝滑
tail_wag = 0.0         # 摆尾相位
tail_base_speed = 0.3  # 基础摆尾速度
prev_fish_x = fish_x
prev_fish_y = fish_y
fish_size = 1.2        # 鱼的体型缩放（吃鱼后会变大）
min_size = 1.0
max_size = 15.0        # 体型上限，达到即获胜
grow_step = 0.18       # 每吃掉一条鱼增加的体型量
eat_margin = 1.15      # 只有比玩家大 1.15 倍以上的鱼能攻击玩家
max_hp = 5             # 一局总血量（颗心）
hp = max_hp            # 当前血量
hurt_cd = 0            # 受伤后的无敌时间（避免连续掉血）
hurt_frame = 18        # 每掉一滴血的间隔帧数
win = False            # 是否获胜（体型达到上限）
game_over = False      # 是否结束
score = 0              # 吃掉鱼的数量

# ===================== NPC 小鱼数据 =====================
npc_colors = [
    ((120, 200, 255), (220, 245, 255), (90, 180, 250)),  # 蓝
    ((255, 200, 120), (255, 245, 220), (250, 170, 90)),  # 橙黄
    ((200, 160, 255), (245, 235, 255), (170, 120, 240)), # 紫
    ((140, 240, 200), (225, 255, 245), (100, 220, 180)), # 绿
]
npcs = []              # 场上的其他鱼

def spawn_npc():
    # 根据玩家当前体型动态生成，保证场上始终有可吃的小鱼
    p = fish_size
    npc_max = 8.0
    roll = random.random()
    if roll < 0.50:
        # 小鱼：比玩家小，能吃且能造成成长
        hi = max(0.45, min(p * 0.8, npc_max - 0.2))
        s = random.uniform(0.25, max(0.25, hi))
    elif roll < 0.80:
        # 中鱼：与玩家相近，偶尔能吃掉
        lo = max(0.45, p * 0.8)
        hi = min(p * 1.05, npc_max)
        s = random.uniform(min(lo, hi), max(lo, hi))
    else:
        # 大鱼：比玩家大，构成威胁（仅在还有成长空间时出现）
        lo = p * 1.4
        hi = lo + 2.5
        if lo >= npc_max:  # 玩家已接近上限，不再生成更大的鱼
            s = random.uniform(0.25, npc_max - 0.2)
        else:
            s = random.uniform(lo, min(hi, npc_max))
    size = min(npc_max, max(0.25, s))
    return {
        "x": random.randint(50, WIDTH - 50),
        "y": random.randint(50, HEIGHT - 50),
        "dir": random.uniform(0, math.pi * 2),  # 游动方向（弧度）
        "size": size,                           # 随机体型（随玩家动态平衡）
        "speed": random.uniform(1.0, 2.2),      # 游动速度
        "phase": random.uniform(0, math.pi * 2),# 摆尾相位
        "colors": random.choice(npc_colors),
        "turn": random.uniform(-0.03, 0.03),    # 转弯速率
    }

for _ in range(14):  # 初始生成鱼群
    npcs.append(spawn_npc())

# ===================== 拖尾数据 =====================
trail = []             # 记录鱼的历史位置，用于拖尾
trail_len = 22         # 拖尾节点数量
hue_offset = 0.0       # 炫彩拖尾的色调偏移

# ===================== 气泡生成 =====================
bubbles = []
for _ in range(35):
    bubbles.append({
        "x": random.randint(0, WIDTH),
        "y": random.randint(0, HEIGHT),
        "size": random.randint(2, 8),
        "speed": random.uniform(0.4, 1.8)
    })

# ===================== 绘制小鱼 =====================
DPR = 2.0  # 像素密度倍率（高分辨率绘制，提升一倍清晰度）
def draw_fish(surface, x, y, rotation_deg, tail_phase, size=1.0,
              body=FISH_BODY, belly=FISH_BELLY, fin=FISH_FIN):
    # 创建高分辨率透明画布，保证旋转无黑边、轮廓更细腻
    fish_surf = pygame.Surface((int(60 * DPR), int(40 * DPR)), pygame.SRCALPHA)
    cx, cy = 30 * DPR, 20 * DPR  # 鱼在画布上的中心点

    # 计算鱼尾摆动偏移（随分辨率放大）
    tail_offset = math.sin(tail_phase) * 8 * DPR

    # 鱼尾
    tail_points = [
        (2 * DPR, cy),
        (12 * DPR, cy - 10 * DPR + tail_offset),
        (12 * DPR, cy + 10 * DPR - tail_offset)
    ]
    pygame.draw.polygon(fish_surf, fin, tail_points)

    # 鱼身
    pygame.draw.ellipse(fish_surf, body,
                        (12 * DPR, 7 * DPR, 36 * DPR, 26 * DPR))
    # 鱼腹
    pygame.draw.ellipse(fish_surf, belly,
                        (15 * DPR, 18 * DPR, 30 * DPR, 12 * DPR))
    # 背鳍
    pygame.draw.polygon(fish_surf, fin,
                        [(22 * DPR, 7 * DPR), (27 * DPR, 1 * DPR), (32 * DPR, 7 * DPR)])
    # 胸鳍（小幅扇动）
    fin_offset = math.sin(tail_phase * 0.7) * 3 * DPR
    pygame.draw.ellipse(fish_surf, body,
                        (24 * DPR, 22 * DPR + fin_offset, 10 * DPR, 6 * DPR))

    # 眼睛
    pygame.draw.circle(fish_surf, EYE_WHITE, (42 * DPR, 14 * DPR), 4 * DPR)
    pygame.draw.circle(fish_surf, EYE_BLACK, (44 * DPR, 14 * DPR), 2 * DPR)

    # 旋转鱼身并对齐中心点
    rotated_surf = pygame.transform.rotate(fish_surf, -rotation_deg)
    # 根据体型缩放（除以 DPR 保持显示尺寸与碰撞逻辑不变）
    scale = size / DPR
    if scale != 1.0:
        rotated_surf = pygame.transform.rotozoom(rotated_surf, 0, scale)
    rect = rotated_surf.get_rect(center=(x, y))
    surface.blit(rotated_surf, rect.topleft)

# ===================== 背景音乐 =====================
try:
    pygame.mixer.music.load("bgm.mp3")
    pygame.mixer.music.play(-1)  # -1 表示循环播放
except pygame.error as e:
    print("背景音乐加载失败(不影响运行):", e)

# ===================== 字体工具 =====================
# 直接加载字体文件，避免 SysFont 扫描系统字体目录时因注册表损坏报错
_font_loaded = False
game_font_path = None
for _fp in ("C:/Windows/Fonts/msyh.ttc",      # 微软雅黑
            "C:/Windows/Fonts/simhei.ttf",    # 黑体
            "C:/Windows/Fonts/simsun.ttc",    # 宋体
            "C:/Windows/Fonts/arial.ttf"):
    if os.path.exists(_fp):
        game_font_path = _fp
        break

def get_font(size, bold=False):
    try:
        return pygame.font.Font(game_font_path, size)
    except Exception:
        return pygame.font.Font(None, size)

def draw_heart(surface, cx, cy, r, color):
    # 用两个圆形 + 一个多边形绘制爱心形状
    pygame.draw.circle(surface, color, (cx - r // 2, cy - r // 3), r // 2)
    pygame.draw.circle(surface, color, (cx + r // 2, cy - r // 3), r // 2)
    pygame.draw.polygon(
        surface, color,
        [(cx - r, cy - r // 5), (cx + r, cy - r // 5), (cx, cy + r)]
    )

# ===================== 主循环 =====================
running = True

async def _pygbag_loop():
    global fish_size, fish_x, fish_y, game_over, hp, hue_offset, hurt_cd, prev_fish_x, prev_fish_y, rotation, running, score, tail_wag, win
    while running:
        clock.tick(60)  # 锁定60帧
        await asyncio.sleep(0)

        # 事件处理
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False

        # 获取鼠标位置并判断是否仍在游戏
        mouse_x, mouse_y = pygame.mouse.get_pos()

        if not game_over:
            # 1. 直接跟随鼠标（大鱼吃小鱼需要玩家主动控制）
            prev_fish_x, prev_fish_y = fish_x, fish_y
            fish_x += (mouse_x - fish_x) * ease
            fish_y += (mouse_y - fish_y) * ease

        # 2. 计算鱼的朝向（鱼头朝移动方向）
        dx = fish_x - prev_fish_x
        dy = fish_y - prev_fish_y
        if abs(dx) > 0.01 or abs(dy) > 0.01:
            rotation = math.degrees(math.atan2(dy, dx))

        # 4. 摆尾速度随移动速度变化
        speed = math.hypot(dx, dy)
        tail_wag += tail_base_speed * (1 + speed * 0.08)

        # 5. 更新气泡位置
        for bubble in bubbles:
            bubble["y"] -= bubble["speed"]
            if bubble["y"] < -bubble["size"]:
                bubble["y"] = HEIGHT + bubble["size"]
                bubble["x"] = random.randint(0, WIDTH)

        # 6. 记录拖尾位置
        trail.append((fish_x, fish_y, hue_offset))
        hue_offset += 0.04
        if len(trail) > trail_len:
            trail.pop(0)

        # 7. 让 NPC 鱼漫游
        for npc in npcs:
            npc["dir"] += npc["turn"] + random.uniform(-0.005, 0.005)
            npc["x"] += math.cos(npc["dir"]) * npc["speed"]
            npc["y"] += math.sin(npc["dir"]) * npc["speed"]
            npc["phase"] += 0.08
            # 碰到边缘反弹
            margin = 30
            if npc["x"] < margin or npc["x"] > WIDTH - margin:
                npc["dir"] = math.pi - npc["dir"]
                npc["x"] = min(max(npc["x"], margin), WIDTH - margin)
            if npc["y"] < margin or npc["y"] > HEIGHT - margin:
                npc["dir"] = -npc["dir"]
                npc["y"] = min(max(npc["y"], margin), HEIGHT - margin)

        # 8. 大鱼吃小鱼碰撞检测
        if not game_over:
            hurt_cd = max(0, hurt_cd - 1)
            player_reach = 15 * fish_size
            for npc in npcs[:]:
                dist = math.hypot(npc["x"] - fish_x, npc["y"] - fish_y)
                npc_reach = 15 * npc["size"]
                # 碰撞判定（圆形近似）
                if dist < player_reach + npc_reach:
                    if fish_size > npc["size"] * eat_margin:
                        # 玩家更大：吃掉它并变大，被吃掉的鱼会重新生成随机大小
                        npcs.remove(npc)
                        npcs.append(spawn_npc())
                        fish_size = min(max_size, fish_size + grow_step)
                        score += 1
                        if len(trail) > 3:
                            trail.pop(0)
                        # 体型达到上限即获胜
                        if fish_size >= max_size:
                            fish_size = max_size
                            win = True
                            game_over = True
                            break
                    elif npc["size"] > fish_size * eat_margin and hurt_cd == 0:
                        # 对方更大：碰到会掉一滴血（带无敌时间）
                        hp -= 1
                        hurt_cd = hurt_frame
                        # 把这条大鱼推开，避免立刻再次受伤
                        npc["x"] += math.cos(npc["dir"]) * 20
                        npc["y"] += math.sin(npc["dir"]) * 20
                        if hp <= 0:
                            game_over = True
                            break

        # ===================== 绘制 =====================
        screen.fill(WATER_BG)

        # 画气泡
        for bubble in bubbles:
            pygame.draw.circle(
                screen, BUBBLE_COLOR,
                (int(bubble["x"]), int(bubble["y"])),
                bubble["size"], 1
            )

        # 画炫彩拖尾（越靠近尾部越淡越小，颜色呈彩虹渐变）
        for i, (tx, ty, h) in enumerate(trail):
            t = (i + 1) / len(trail)
            alpha = int(90 * t)
            radius = max(2, int(9 * fish_size * t))
            # 用 HSV 生成彩虹色：色调随节点位置 + 全局偏移连续变化
            rgb = _pc.Color(0, 0, 0)
            rgb.hsva = ((h * 25 + i * 12) % 360, 90, 100)
            color = (rgb[0], rgb[1], rgb[2])
            trail_surf = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(trail_surf, (*color, alpha), (radius, radius), radius)
            screen.blit(trail_surf, (tx - radius, ty - radius))

        # 画其他小鱼（NPC 鱼群）
        for npc in npcs:
            body, belly, fin = npc["colors"]
            npc_dir_deg = math.degrees(npc["dir"]) + 90  # 让鱼头朝游动方向
            draw_fish(screen, npc["x"], npc["y"], npc_dir_deg, npc["phase"],
                      npc["size"], body, belly, fin)

        # 画玩家鱼（最后画，保证在上层；无敌期间闪烁）
        if not game_over and not (hurt_cd > 0 and hurt_cd % 4 < 2):
            draw_fish(screen, fish_x, fish_y, rotation, tail_wag, fish_size)

        # 顶部 HUD：血量（红心）+ 计分 + 体型（含目标）
        font = get_font(32)
        score_text = font.render(f"吃掉: {score}   体型: {fish_size:.1f}/{max_size}", True, (255, 255, 255))
        screen.blit(score_text, (170, 20))
        # 绘制红心血量
        heart_r = 14
        for i in range(max_hp):
            hx, hy = 28 + i * (heart_r * 2 + 10), 34
            color = (255, 60, 60) if i < hp else (70, 20, 20)
            draw_heart(screen, hx, hy, heart_r, color)

        # 游戏结束提示（胜利或失败）
        if game_over:
            ov_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            ov_surf.fill((0, 0, 0, 140))
            screen.blit(ov_surf, (0, 0))
            big_font = get_font(72)
            if win:
                over_text = big_font.render("胜利！", True, (120, 255, 120))
                over_text2 = big_font.render("体型已到上限", True, (120, 255, 120))
            else:
                over_text = big_font.render("游戏结束", True, (255, 90, 90))
                over_text2 = big_font.render("血量为零", True, (255, 90, 90))
            screen.blit(over_text, (WIDTH // 2 - over_text.get_width() // 2, HEIGHT // 2 - 130))
            screen.blit(over_text2, (WIDTH // 2 - over_text2.get_width() // 2, HEIGHT // 2 - 40))
            tips_font = get_font(30)
            tip1 = tips_font.render(f"你一共吃掉了 {score} 条鱼", True, (255, 255, 255))
            tip2 = tips_font.render("按 ESC 退出", True, (220, 220, 220))
            screen.blit(tip1, (WIDTH // 2 - tip1.get_width() // 2, HEIGHT // 2 + 20))
            screen.blit(tip2, (WIDTH // 2 - tip2.get_width() // 2, HEIGHT // 2 + 60))

        pygame.display.flip()

    pygame.mixer.music.stop()  # 退出时停止音乐
    pygame.quit()

asyncio.run(_pygbag_loop())
