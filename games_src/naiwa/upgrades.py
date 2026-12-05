# -*- coding: utf-8 -*-
"""升级强化池：每次升级随机抽 3 个不同的选项。

用"数据 + 应用函数"的方式描述强化，避免写一大串 if/elif；
答辩时可以直接说"这是表驱动设计"。
"""

import random

import settings as S


class Upgrade:
    def __init__(self, key, name, desc, color, apply_fn, weight=1.0):
        self.key = key
        self.name = name
        self.desc = desc
        self.color = color
        self.apply_fn = apply_fn
        self.weight = weight

    def apply(self, player, game):
        return self.apply_fn(player, game)


# ---------------------------------------------------------------- 具体效果
def _damage(p, g):
    p.stats["damage"] += 4


def _fire_rate(p, g):
    p.stats["fire_rate"] = max(0.055, p.stats["fire_rate"] * 0.85)


def _pierce(p, g):
    p.stats["pierce"] = min(4, p.stats["pierce"] + 1)


def _multi(p, g):
    p.stats["bullet_count"] = min(6, p.stats["bullet_count"] + 1)


def _speed(p, g):
    p.stats["speed"] *= 1.08


def _hp(p, g):
    p.stats["max_hp"] += 22
    p.heal(22)


def _lifesteal(p, g):
    p.stats["lifesteal"] += 2.0


def _magnet(p, g):
    p.stats["pickup_radius"] += 26


def _dash(p, g):
    p.stats["dash_cd"] = max(0.45, p.stats["dash_cd"] * 0.82)


def _bullet_speed(p, g):
    p.stats["bullet_speed"] *= 1.18


def _core(p, g):
    p.stats["damage"] += 2
    p.stats["max_hp"] += 12
    p.heal(12)


# ---------------------------------------------------------------- 池子
POOL = [
    Upgrade("damage",   "奶球强化", "奶球伤害 +4",             S.YOLK,   _damage),
    Upgrade("rate",     "连射提速", "射击间隔 -15%",            S.BUTTER, _fire_rate),
    Upgrade("pierce",   "穿透射击", "奶球可多穿透 1 个敌人",     (206, 190, 150), _pierce),
    Upgrade("multi",    "三重散射", "每次多发射 1 颗奶球",       (238, 168, 176), _multi),
    Upgrade("speed",    "轻快步伐", "移动速度 +8%",             (126, 196, 132), _speed),
    Upgrade("hp",       "健壮体魄", "生命上限 +22 并立即回复",   (232, 138, 118), _hp),
    Upgrade("lifesteal","生命汲取", "每次击杀回复 2 点生命",     (186, 150, 206), _lifesteal),
    Upgrade("magnet",   "吸力强化", "奶星拾取范围 +26",          (170, 210, 186), _magnet),
    Upgrade("dash",     "疾速冲刺", "冲刺冷却 -18%",             (128, 200, 206), _dash),
    Upgrade("bspeed",   "弹道加速", "奶球飞行速度 +18%",         (186, 204, 176), _bullet_speed),
    Upgrade("core",     "能量爆发", "伤害 +2，生命上限 +12",     (250, 214, 130), _core, weight=0.5),
]


def roll_three(player, game, count=3):
    """按权重抽 count 个互不重复的强化；已达上限的项自动排除。"""
    pool = []
    for up in POOL:
        # 已经点满的项不再出现
        if up.key == "pierce" and player.stats["pierce"] >= 4:
            continue
        if up.key == "multi" and player.stats["bullet_count"] >= 6:
            continue
        if up.key == "rate" and player.stats["fire_rate"] <= 0.056:
            continue
        if up.key == "dash" and player.stats["dash_cd"] <= 0.46:
            continue
        pool.append(up)

    if len(pool) < count:                     # 极端情况兜底
        pool = POOL[:]

    weights = [u.weight for u in pool]
    picked = []
    for _ in range(min(count, len(pool))):
        total = sum(weights)
        r = random.uniform(0, total)
        acc = 0.0
        for i, w in enumerate(weights):
            acc += w
            if r <= acc:
                picked.append(pool.pop(i))
                weights.pop(i)
                break
    return picked
