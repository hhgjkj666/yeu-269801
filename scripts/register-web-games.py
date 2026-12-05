"""把这一批网页版游戏登记到站点（一次性脚本）。

每个游戏的封面用无头浏览器截的实拍图，web_url 指向 media/web/<目录>/index.html。
重复执行会按 slug 更新，不会产生重复条目。
"""

import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import django  # noqa: E402

django.setup()

from apps.games.models import Category, Game  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / ".tmp-cdp"
COVERS = ROOT / "media" / "covers"

GAMES = [
    {
        "slug": "sanjie-catcher",
        "title": "三界小捕手",
        "category": "动作冒险",
        "developer": "林锐翔",
        "shot": "wx-zy.png",
        "web": "wx-zy",
        "summary": "一只小人在天空、陆地、水下三个世界之间穿梭，追着猫狗和鱼跑。",
        "description": "鼠标移动到哪，小人就跟到哪。画面上散布着鸟、猫狗和鱼，靠近就能把它们抓住，"
                       "抓到的瞬间会有攻击特效。场景会在天空、陆地、水下之间切换，每个场景的元素都不一样。",
        "tags": "鼠标操作,三场景,像素风",
        "accent": "#7fc97f",
    },
    {
        "slug": "big-fish-eat",
        "title": "大鱼吃小鱼",
        "category": "休闲益智",
        "developer": "陈枫颖",
        "shot": "ctfish.png",
        "web": "ctfish",
        "summary": "从小鱼开始，吃掉比自己小的鱼慢慢长大，最后成为这片海域最强的存在。",
        "description": "经典的大鱼吃小鱼玩法：撞上比自己小的鱼就能把它吃掉、体积变大；"
                       "碰到比自己大的鱼会掉一条命。生命耗尽游戏结束，吃够分数就能通关。",
        "tags": "成长,躲避,单人",
        "accent": "#4a90d9",
    },
    {
        "slug": "cat-truck",
        "title": "老吴",
        "category": "休闲益智",
        "developer": "俞子韩",
        "shot": "cattruck.png",
        "web": "cattruck",
        "summary": "俯视角小游戏：操控草地上的小猫，躲开一辆辆冲过来的红色卡车。",
        "description": "用方向键控制小猫在草地上移动，避开不断出现的红色卡车。"
                       "左上角能看到分数、剩余生命和卡车数量，撞车会掉血。",
        "tags": "躲避,俯视角,街机",
        "accent": "#c0392b",
    },
    {
        "slug": "rainbow-piano",
        "title": "彩虹钢琴",
        "category": "休闲益智",
        "developer": "杨天杰",
        "shot": "piano.png",
        "web": "piano",
        "summary": "键盘和鼠标都能弹的虚拟钢琴，按键跟着节奏亮起来。",
        "description": "一整个彩虹配色的虚拟键盘，用电脑键盘敲击或用鼠标点击琴键都能发声，"
                       "旁边还有会跟着表情变化的桌宠。",
        "tags": "音乐,键盘,鼠标",
        "accent": "#e67e22",
    },
    {
        "slug": "elf-adventure",
        "title": "精灵大冒险",
        "category": "动作冒险",
        "developer": "黄埕智",
        "shot": "elf.png",
        "web": "elf",
        "summary": "带着小精灵闯关：躲障碍、捡道具，还能去换装商店打扮自己。",
        "description": "主菜单里有「开始游戏」和「换装商店」两个入口。游戏中控制精灵在地图上移动，"
                       "收集道具、避开危险，攒下的东西可以在商店里换装。进度会自动存档。",
        "tags": "闯关,换装,存档",
        "accent": "#8e44ad",
    },
]


def main() -> int:
    COVERS.mkdir(parents=True, exist_ok=True)
    for item in GAMES:
        cat, _ = Category.objects.get_or_create(
            name=item["category"], defaults={"slug": item["category"], "order": 10}
        )
        shot = SHOTS / item["shot"]
        cover_name = ""
        if shot.exists():
            target = COVERS / f"{item['slug']}.png"
            shutil.copyfile(shot, target)
            cover_name = f"covers/{item['slug']}.png"

        game, created = Game.objects.update_or_create(
            slug=item["slug"],
            defaults={
                "title": item["title"],
                "category": cat,
                "summary": item["summary"],
                "description": item["description"],
                "developer": item["developer"],
                "tech": "Python · Pygame · WebAssembly",
                "accent": item["accent"],
                "web_url": f"/media/web/{item['web']}/index.html",
                "tags": item["tags"],
                "is_published": True,
                "is_featured": False,
            },
        )
        if cover_name:
            game.cover.name = cover_name
            game.save(update_fields=["cover"])
        print(f"{'新建' if created else '更新'} {game.title}  作者 {game.developer}  →  {game.web_url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
