"""把游戏库的分类和整理标记一次性理顺。

做三件事：
  1. 固定一套分类（带 emoji 图标和顺序），缺的补上
  2. 每款游戏指定分类 + 一句整理备注 + 勾上「已整理」
  3. 触发一次 save()，让「运行形态」按当前字段自动推断

以后新投稿只要在后台填好地址/文件，运行形态标记会自动更新；
整理完勾一下「已整理」，下次筛「未整理」就知道还有哪些没处理。

用法：python scripts/tidy-categories.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import django  # noqa: E402

django.setup()

from apps.games.models import Category, Game  # noqa: E402

# 分类：名称 -> (emoji, 排序)
CATEGORIES = {
    "动作冒险": ("🗡️", 10),
    "休闲益智": ("🎲", 20),
    "音乐工具": ("🎹", 30),
    "射击弹幕": ("🎯", 40),
    "模拟养成": ("🐾", 50),
    "竞技对战": ("🏁", 60),
    "策略经营": ("🧩", 70),
}

# 游戏 slug -> (分类, 整理备注)
GAMES = {
    "neon-snake-web": ("休闲益智", "示例工程，主循环本来就是 async"),
    "召唤神龙": ("动作冒险", "同步循环另写了 web_main.py，已转网页版"),
    "sanjie-catcher": ("动作冒险", "模块级循环包成 async 后转网页版"),
    "big-fish-eat": ("休闲益智", "素材原来在 media/ 子目录，已挪到根目录"),
    "cat-truck": ("休闲益智", "直接转换通过，作者要求改名为「老吴」"),
    "rainbow-piano": ("音乐工具", "def main 改 async 后转网页版"),
    "elf-adventure": ("动作冒险", "def main 改 async 后转网页版"),
    "snoopy-joyland": ("休闲益智", "set_mode 之前碰了 mixer，pygbag 拿不到显示设备 → exe"),
    "magic-fruit": ("休闲益智", "同上，且用 numpy 合成音效 → exe"),
    "naiwa-adventure": ("射击弹幕", "set_mode 写在 __init__ 里 → exe"),
    "lumen-drift": ("动作冒险", "内部还有同步循环会卡死浏览器 → exe"),
    "virtual-keyboard": ("音乐工具", "tkinter 写的虚拟键盘 → exe"),
    "nailong-keyboard": ("音乐工具", "用 tkinter 做输入法，浏览器跑不了 → exe"),
    "desktop-pet": ("模拟养成", "PyQt5 桌面宠物 → exe"),
    "神秘桌宠": ("模拟养成", "PyQt5 桌宠，老 exe 报错已重打 → exe"),
}


def main() -> int:
    cats: dict[str, Category] = {}
    for name, (icon, order) in CATEGORIES.items():
        cat, _ = Category.objects.get_or_create(name=name, defaults={"slug": name})
        cat.icon, cat.order = icon, order
        cat.save(update_fields=["icon", "order"])
        cats[name] = cat

    changed = 0
    for slug, (cat_name, note) in GAMES.items():
        game = Game.objects.filter(slug=slug).first()
        if game is None:
            print(f"跳过（库里没有）{slug}")
            continue
        game.category = cats[cat_name]
        game.triage_note = note
        game.triaged = True
        game.save()
        changed += 1

    # 兜底：所有记录都跑一次 save()，让「运行形态」按当前字段重新推断
    # （迁移刚加的字段默认是「待整理」，不 save 一遍就永远是待整理）
    for game in Game.objects.all():
        if game.delivery != game.detect_delivery():
            game.save(update_fields=["delivery"])

    # 没在清单里的（以后新收的）先标成未整理，方便筛选
    orphans = Game.objects.exclude(slug__in=list(GAMES)).filter(triaged=False)

    print(f"已整理 {changed} 款；分类 {len(cats)} 个")
    print(f"未整理（需要处理）：{orphans.count()} 款")
    for g in Game.objects.select_related("category").order_by("category__order", "order", "id"):
        print(f"  [{g.get_delivery_display():<10}] {g.title:<14} {g.category.name if g.category else '未分类':<6} "
              f"{'✔' if g.triaged else '○'}  {g.triage_note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
