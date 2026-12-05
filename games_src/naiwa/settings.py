# -*- coding: utf-8 -*-
"""全局配置：窗口、配色、数值表。

美术基调是"奶白色的草地"：薄荷绿草地 + 奶白水洼 + 奶黄点缀，
主角奶蛙是亮黄色，所以地面特意压成中绿 —— 黄配绿对比够，人一眼就能找到。
所有颜色集中在这里，改一处就能换整体氛围。
"""

# ---------------------------------------------------------------- 窗口
WIDTH, HEIGHT = 1024, 640
FPS = 60
TITLE = "奶蛙大冒险"

# ---------------------------------------------------------------- 颜色
BUTTER     = (252, 218, 130)     # 奶黄：高亮、经验条
YOLK       = (250, 196, 74)      # 更浓的奶黄：波次横幅、升级卡

# 草地
GRASS_TOP  = (156, 202, 138)
GRASS_MID  = (126, 174, 116)
GRASS_BOT  = (100, 148, 102)
PUDDLE     = (250, 246, 228)     # 奶白水洼

# 敌人（都刻意和黄色拉开）
CURD_C     = (184, 160, 216)     # 酸酪球：淡紫
CURD_HI    = (214, 196, 238)
CURD_LO    = (146, 120, 180)
BUBBLE_C   = (150, 220, 222)     # 泡泡仔：淡青
MOLD_C     = (184, 160, 106)     # 霉斑大块：橄榄
MOLD_HI    = (212, 192, 140)
MOLD_FUZZ  = (156, 190, 118)     # 霉菌

# 敌人子弹：绿草地上蓝色几乎看不见，统一用高对比的红橙
BULLET_BAD = (246, 96, 74)

# ---------------------------------------------------------------- 节奏
WAVE_TIME   = 20.0     # 单波持续时间（秒）
MAX_ENEMIES = 130      # 同屏敌人上限（性能保护）
SPAWN_WARN  = 0.45     # 敌人生成前的预警时间（给玩家反应机会）

# ---------------------------------------------------------------- 玩家
PLAYER_BASE = dict(
    max_hp=110.0,
    speed=238.0,
    damage=14.0,
    fire_rate=0.17,        # 两发之间的间隔（秒）
    bullet_speed=700.0,
    bullet_count=1,
    pierce=1,              # 奶球默认可穿透 1 个敌人
    lifesteal=0.0,
    dash_cd=1.10,
    pickup_radius=70.0,
)

DASH_TIME    = 0.16     # 冲刺持续
DASH_SPEED   = 980.0    # 冲刺速度
DASH_INVULN  = 0.30     # 冲刺附带无敌时间
HURT_INVULN  = 0.55     # 被撞后的短暂无敌，避免连环掉血

# ---------------------------------------------------------------- 敌人
# 三种，各有分工：贴脸 / 远程 / 硬块。hp/speed/damage 随波次成长。
ENEMY_SPECS = {
    "curd":   dict(hp=22,  speed=78,  radius=16, damage=11, xp=3,
                   color=CURD_C,   art="curd"),
    "bubble": dict(hp=30,  speed=60,  radius=15, damage=10, xp=5,
                   color=BUBBLE_C, art="bubble",
                   keep_range=250.0, shoot_cd=2.30),
    "mold":   dict(hp=130, speed=46,  radius=24, damage=20, xp=12,
                   color=MOLD_C,   art="mold"),
}

# 敌人随波次的成长系数
HP_GROWTH     = 0.16   # 每波 +16% 生命
SPEED_GROWTH  = 0.015  # 每波 +1.5% 速度（有上限）
SPEED_CAP     = 1.45
DMG_GROWTH    = 0.07   # 每波 +7% 伤害


def xp_for_level(level: int) -> int:
    """升到下一级所需的经验值曲线。"""
    return int(8 * (level ** 1.28))
