"""填充演示数据：一套分类 + 12 款示例游戏（含自动生成的渐变封面）。

    python manage.py seed_demo              # 已有数据则更新，不重复创建
    python manage.py seed_demo --reset      # 先删掉示例数据再重建
    python manage.py seed_demo --no-covers  # 不生成 SVG 封面

示例数据纯粹用于演示界面，正式使用前可以在后台里改掉或删掉。
"""

from __future__ import annotations

import io
import zipfile
from html import escape
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.games.models import Category, Game

CATEGORIES = [
    ("休闲益智", "🎯", "上手就能玩，适合课间十分钟", 1),
    ("动作冒险", "⚔️", "反应与操作的较量", 2),
    ("射击弹幕", "🚀", "满屏的子弹与肾上腺素", 3),
    ("策略经营", "🏰", "动动脑子，规划你的帝国", 4),
    ("模拟养成", "🌱", "慢慢来，比较快", 5),
    ("竞技对战", "🏆", "和朋友一较高下", 6),
]

GAMES = [
    {
        "title": "霓虹贪吃蛇",
        "category": "休闲益智",
        "summary": "经典贪吃蛇的赛博朋克重制，越吃越快，越吃越上瘾。",
        "description": (
            "控制一条发光的小蛇在网格里穿行，吃掉光点就会变长。\n"
            "每吃 5 个光点速度提升一档，撞到墙或者自己的身体就结束。\n"
            "\n"
            "游戏特色：\n"
            "- 霓虹光效 + 拖尾粒子，纯代码绘制，不依赖任何图片素材\n"
            "- 三档初始难度，最高分自动保存在本地\n"
            "- 支持方向键 / WASD，空格暂停\n"
        ),
        "developer": "高二(3)班 · 林一鸣",
        "version": "v1.2",
        "tech": "Python 3.13 · Pygame 2.6",
        "tags": "复古,街机,单人,高分挑战",
        "accent": "#2ee6a8",
        "is_featured": True,
        "order": 1,
        "plays": 1284,
        "downloads": 412,
    },
    {
        "title": "像素弹幕",
        "category": "射击弹幕",
        "summary": "在弹幕的缝隙里跳舞，一款写给手残党的温柔弹幕游戏。",
        "description": (
            "驾驶一架小飞机，在越来越密集的弹幕中生存 90 秒。\n"
            "受到伤害不会立刻死亡，而是失去一层护盾，给新手留足容错。\n"
            "\n"
            "玩法：\n"
            "- 方向键移动，自动开火\n"
            "- 拾取紫色方块可以补充护盾\n"
            "- 每 30 秒出一波 BOSS，弹幕图案由数学函数生成\n"
        ),
        "developer": "高三(1)班 · 周子涵",
        "version": "v0.9",
        "tech": "Python 3.12 · Pygame 2.5",
        "tags": "弹幕,飞行,硬核,数学之美",
        "accent": "#ff6b9d",
        "order": 2,
        "plays": 968,
        "downloads": 337,
    },
    {
        "title": "2048 大作战",
        "category": "休闲益智",
        "summary": "合并数字到 2048，这次还加入了倒计时和多倍道具。",
        "description": (
            "和原版 2048 一样的规则，但每一局只有 5 分钟。\n"
            "连续合并会累积连击倍率，用好了能一次冲上五位数分数。\n"
            "\n"
            "操作：方向键滑动方块，R 键重开，U 键撤销一步（每局 3 次）。\n"
        ),
        "developer": "高一(5)班 · 陈亦舟",
        "version": "v1.0",
        "tech": "Python 3.13 · Pygame 2.6",
        "tags": "数字,益智,动脑,单机",
        "accent": "#ffc857",
        "order": 3,
        "plays": 2410,
        "downloads": 806,
    },
    {
        "title": "太空守卫",
        "category": "射击弹幕",
        "summary": "守住最后一颗空间站，用有限的弹药打出最长的连击。",
        "description": (
            "空间站四面受敌，你只有一座可旋转的炮台。\n"
            "炮台能量会随射击消耗，停火 2 秒开始自动回充。\n"
            "\n"
            "小心：陨石可以被击碎，碎片会变成新的威胁。\n"
        ),
        "developer": "高三(2)班 · 赵启明",
        "version": "v1.1",
        "tech": "Python 3.12 · Pygame 2.6",
        "tags": "太空,塔防,射击,连击",
        "accent": "#7aa2ff",
        "order": 4,
        "plays": 741,
        "downloads": 268,
    },
    {
        "title": "农场小管家",
        "category": "模拟养成",
        "summary": "从一块空地开始，种菜、养鸡、赶集，经营属于你的小农场。",
        "description": (
            "一款节奏很慢的模拟经营游戏，没有失败，只有成长。\n"
            "作物会随真实时间生长，关掉游戏再回来，菜还在长。\n"
            "\n"
            "内容：\n"
            "- 12 种作物、6 种动物、3 个季节\n"
            "- 集市价格每天波动，学会低买高卖\n"
            "- 存档自动保存在本地 JSON 文件\n"
        ),
        "developer": "高一(2)班 · 吴念",
        "version": "v2.0",
        "tech": "Python 3.13 · Pygame 2.6 · 自研存档模块",
        "tags": "种田,慢节奏,经营,存档",
        "accent": "#7ddc7d",
        "order": 5,
        "plays": 1520,
        "downloads": 593,
    },
    {
        "title": "迷宫探险家",
        "category": "动作冒险",
        "summary": "随机生成的地牢，每一层都不一样，每一次死亡都算数。",
        "description": (
            "程序生成的肉鸽迷宫，每一层的房间布局、怪物和道具都不同。\n"
            "死亡会清空本局进度，但会保留永久强化的属性点。\n"
            "\n"
            "操作：WASD 移动，J 攻击，K 使用道具，Tab 查看背包。\n"
        ),
        "developer": "高三(4)班 · 孙则",
        "version": "v0.7",
        "tech": "Python 3.12 · Pygame 2.5",
        "tags": "肉鸽,随机地图,地牢,像素",
        "accent": "#c084fc",
        "order": 6,
        "plays": 632,
        "downloads": 210,
    },
    {
        "title": "坦克对决",
        "category": "竞技对战",
        "summary": "同一台电脑，两个人，谁先打中对方三炮谁赢。",
        "description": (
            "本地双人对战：玩家 1 用 WASD + 空格，玩家 2 用方向键 + 回车。\n"
            "地图上有可破坏的砖墙和会反弹的钢墙，把对手逼到角落吧。\n"
            "\n"
            "适合课间来一局，单局通常不超过 2 分钟。\n"
        ),
        "developer": "高二(1)班 · 郑好",
        "version": "v1.3",
        "tech": "Python 3.13 · Pygame 2.6",
        "tags": "双人,同屏,对战,竞技",
        "accent": "#ff9f43",
        "order": 7,
        "plays": 1876,
        "downloads": 702,
    },
    {
        "title": "方块坠落 1984",
        "category": "休闲益智",
        "summary": "致敬 1984 年的俄罗斯方块，只保留最纯粹的部分。",
        "description": (
            "没有皮肤、没有特效、没有广告，只有落下的方块和你的判断。\n"
            "七种方块，标准计分规则，速度随等级提升。\n"
            "\n"
            "方向键移动和旋转，空格直接落底，P 暂停。\n"
        ),
        "developer": "高一(1)班 · 何雨",
        "version": "v1.0",
        "tech": "Python 3.12 · Pygame 2.4",
        "tags": "复古,极简,经典,单人",
        "accent": "#4ecdc4",
        "order": 8,
        "plays": 1102,
        "downloads": 455,
    },
    {
        "title": "城堡防御战",
        "category": "策略经营",
        "summary": "在三条路上布置防御塔，抵御二十波敌人的进攻。",
        "description": (
            "经典的塔防玩法：金币来自击杀，防御塔有四种类型。\n"
            "弓箭塔便宜、法师塔范围大、冰塔减速、炮塔伤害高。\n"
            "\n"
            "每一波之间可以暂停布防，想清楚再开打。\n"
        ),
        "developer": "高二(6)班 · 许嘉",
        "version": "v1.1",
        "tech": "Python 3.13 · Pygame 2.6",
        "tags": "塔防,策略,关卡,经营",
        "accent": "#f4a261",
        "order": 9,
        "plays": 884,
        "downloads": 301,
    },
    {
        "title": "小猫钓鱼",
        "category": "休闲益智",
        "summary": "一只猫、一根鱼竿、一个下午，钓上来的不只是鱼。",
        "description": (
            "放松向钓鱼游戏：抛竿、等待、收线，鱼上钩时按空格拉起。\n"
            "图鉴里收录了 30 种鱼，有些只在雨天出现。\n"
            "\n"
            "没有时间限制，也没有失败，随时可以停下来。\n"
        ),
        "developer": "高一(4)班 · 苏晚",
        "version": "v1.0",
        "tech": "Python 3.13 · Pygame 2.6",
        "tags": "治愈,钓鱼,图鉴,休闲",
        "accent": "#ffb4a2",
        "order": 10,
        "plays": 1333,
        "downloads": 487,
    },
    {
        "title": "极限跑酷",
        "category": "动作冒险",
        "summary": "一键跳跃，躲开障碍，看你能跑多远。",
        "description": (
            "极简跑酷：按空格跳跃，长按跳得更高。\n"
            "速度会随时间加快，障碍物组合越来越刁钻。\n"
            "\n"
            "每 500 米进入一个新场景，共 4 个场景循环。\n"
        ),
        "developer": "高三(5)班 · 罗一",
        "version": "v1.2",
        "tech": "Python 3.12 · Pygame 2.6",
        "tags": "跑酷,反应,高分,单键操作",
        "accent": "#ff5e5b",
        "order": 11,
        "plays": 2044,
        "downloads": 731,
    },
    {
        "title": "打砖块重置版",
        "category": "休闲益智",
        "summary": "会分裂的砖块、会反弹的球，还有一点点运气。",
        "description": (
            "经典打砖块，加入了分裂砖和道具掉落。\n"
            "接住掉落的道具可以加长挡板、分裂球或者直接炸掉一排砖。\n"
            "\n"
            "鼠标或左右方向键控制挡板，共 30 关。\n"
        ),
        "developer": "高二(2)班 · 沈知",
        "version": "v1.0",
        "tech": "Python 3.13 · Pygame 2.6",
        "tags": "打砖块,街机,道具,关卡",
        "accent": "#a0c4ff",
        "order": 12,
        "plays": 1455,
        "downloads": 522,
    },
]

COVER_TEMPLATE = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{accent}"/>
      <stop offset="1" stop-color="#0b1020"/>
    </linearGradient>
    <radialGradient id="glow" cx="0.2" cy="0.1" r="0.9">
      <stop offset="0" stop-color="{accent}" stop-opacity="0.55"/>
      <stop offset="1" stop-color="{accent}" stop-opacity="0"/>
    </radialGradient>
    <pattern id="grid" width="48" height="48" patternUnits="userSpaceOnUse">
      <path d="M48 0H0V48" fill="none" stroke="#ffffff" stroke-opacity="0.06" stroke-width="2"/>
    </pattern>
  </defs>
  <rect width="1280" height="720" fill="url(#bg)"/>
  <rect width="1280" height="720" fill="url(#glow)"/>
  <rect width="1280" height="720" fill="url(#grid)"/>
  <text x="76" y="404" font-family="'PingFang SC','Microsoft YaHei',sans-serif"
        font-size="108" font-weight="800" fill="#ffffff" fill-opacity="0.96">{title}</text>
  <text x="80" y="478" font-family="'PingFang SC','Microsoft YaHei',sans-serif"
        font-size="34" fill="#ffffff" fill-opacity="0.72">{category} · {developer}</text>
  <text x="80" y="648" font-family="'JetBrains Mono',Consolas,monospace"
        font-size="24" fill="#ffffff" fill-opacity="0.45">PYTHON · PYGAME · {version}</text>
</svg>
"""


class Command(BaseCommand):
    help = "填充演示用的分类与游戏数据"

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="先删除内置的示例游戏")
        parser.add_argument("--no-covers", action="store_true", help="不生成渐变封面图")

    @transaction.atomic
    def handle(self, *args, **options):
        category_map = {}
        for name, icon, description, order in CATEGORIES:
            category, _ = Category.objects.update_or_create(
                name=name,
                defaults={"icon": icon, "description": description, "order": order},
            )
            category_map[name] = category

        if options["reset"]:
            slugs = [slug_for(item["title"]) for item in GAMES]
            deleted, _ = Game.objects.filter(slug__in=slugs).delete()
            self.stdout.write(f"已清理 {deleted} 条旧记录")

        created = updated = 0
        for item in GAMES:
            slug = slug_for(item["title"])
            defaults = {
                "title": item["title"],
                "category": category_map[item["category"]],
                "summary": item["summary"],
                "description": item["description"],
                "developer": item["developer"],
                "version": item["version"],
                "tech": item["tech"],
                "tags": item["tags"],
                "accent": item["accent"],
                "is_published": True,
                "is_featured": item.get("is_featured", False),
                "order": item["order"],
                "plays": item["plays"],
                "downloads": item["downloads"],
            }
            game, is_new = Game.objects.update_or_create(slug=slug, defaults=defaults)
            created += int(is_new)
            updated += int(not is_new)

            if not options["no_covers"] and not game.cover:
                svg = COVER_TEMPLATE.format(
                    accent=escape(item["accent"]),
                    title=escape(item["title"]),
                    category=escape(item["category"]),
                    developer=escape(item["developer"]),
                    version=escape(item["version"]),
                )
                game.cover.save(f"{slug}.svg", ContentFile(svg.encode("utf-8")), save=True)

            if slug == "neon-snake" and not game.source_file:
                payload = _demo_source_zip()
                if payload:
                    game.source_file.save("neon-snake-source.zip", ContentFile(payload), save=True)

        self.stdout.write(self.style.SUCCESS(
            f"完成：新增 {created} 款，更新 {updated} 款，分类 {len(category_map)} 个。"
        ))
        self.stdout.write(
            "提示：这些是演示数据，可直接在后台修改或删除；"
            "真实游戏包请在 /admin/ 里上传 exe 或填写网盘链接。"
        )


def _demo_source_zip() -> bytes | None:
    """把仓库里自带的示例游戏打包成源码包，让演示数据也有「下载源码并运行」可点。"""
    source_dir = Path(settings.BASE_DIR) / "games_src" / "neon_snake"
    if not (source_dir / "main.py").exists():
        return None

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(source_dir.rglob("*")):
            if not path.is_file():
                continue
            if any(part in {"__pycache__", ".git"} for part in path.parts):
                continue
            archive.write(path, Path("neon_snake") / path.relative_to(source_dir))
    return buffer.getvalue()


def slug_for(title: str) -> str:
    """与模型保持一致的 slug 规则（中文转拼音会失真，这里直接用固定的英文映射）。"""
    from django.utils.text import slugify

    mapping = {
        "霓虹贪吃蛇": "neon-snake",
        "像素弹幕": "pixel-danmaku",
        "2048 大作战": "2048-battle",
        "太空守卫": "space-guard",
        "农场小管家": "tiny-farm",
        "迷宫探险家": "maze-explorer",
        "坦克对决": "tank-duel",
        "方块坠落 1984": "block-drop-1984",
        "城堡防御战": "castle-defense",
        "小猫钓鱼": "kitty-fishing",
        "极限跑酷": "endless-runner",
        "打砖块重置版": "breakout-remake",
    }
    if title in mapping:
        return mapping[title]
    return slugify(title, allow_unicode=True) or "game"
