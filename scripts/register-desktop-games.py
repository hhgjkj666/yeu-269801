"""把编译不了网页版的投稿以「源码下载」形式上架。

这些是 tkinter / PyQt5，或者 pygbag 编译失败的 pygame 项目：
浏览器里跑不了，但打包成「源码 + 启动.bat」让同学下载同样能玩。

做三件事：
  1. 把游戏目录打成 zip 放进 media/sources/<slug>/
  2. 用 scripts/make-cover.py 生成 16:10 封面
  3. 写库（source_file 指向 zip，前台就会出现「下载源码（含启动.bat）」）

用法：python scripts/register-desktop-games.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import zipfile
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import django  # noqa: E402

django.setup()

from apps.games.models import Category, Game  # noqa: E402

SKIP_DIRS = {"__pycache__", ".idea", ".venv", "venv", "build", "dist"}
SKIP_SUFFIX = {".pyc", ".pyo"}

# 为什么要上架：这些转不了 wasm，只能走下载
GAMES = [
    {
        "slug": "virtual-keyboard",
        "title": "虚拟键盘 · 虚拟鼠标",
        "dir": "余少烜_299820260038",
        "author": "余少烜",
        "category": "休闲益智",
        "subtitle": "屏幕上的整套键盘和鼠标 · 跟着实体键盘一起亮",
        "summary": "tkinter 画的虚拟键盘和虚拟鼠标，按实体键时屏幕上的按键会同步高亮。",
        "description": "右侧的虚拟鼠标会跟着真实鼠标变红，左侧键盘支持 Shift 大小写、CapsLock、退格、"
                       "回车、空格。适合用来演示按键位置，也可以当作打字练习的显示窗口。\n\n"
                       "用 tkinter 写成，浏览器里没有 tkinter 运行时，所以提供源码下载：解压后双击「启动.bat」即可运行（无需装额外依赖）。",
        "tags": "tkinter,桌面版,工具",
        "accent": "#5aa9e6",
    },
    {
        "slug": "nailong-keyboard",
        "title": "奶龙粉粉键盘",
        "dir": "徐燃_299820260044",
        "author": "徐燃",
        "category": "休闲益智",
        "subtitle": "62 颗奶龙键帽 · 按下会发光、冒爱心",
        "summary": "每颗键帽上都有一只不一样的奶龙，敲键盘时键帽下沉发光、冒出爱心。",
        "description": "键帽全部由代码实时画出来，不依赖任何图片素材。支持物理键盘和鼠标点击两种输入，"
                       "窗口失焦时按真键盘，屏幕键盘照样同步亮；文本区可以换行、退格、Ctrl+V 粘贴。\n\n"
                       "项目同时用到 pygame 和 tkinter（输入法/剪贴板），浏览器里跑不起来，所以提供源码下载。"
                       "解压后双击「启动.bat」，缺 pygame 时按提示装一下即可。",
        "tags": "键盘,像素风,桌面版",
        "accent": "#f78fb3",
    },
    {
        "slug": "desktop-pet",
        "title": "桌面宠物",
        "dir": "柯荣斌_299820260048",
        "author": "柯荣斌",
        "category": "模拟养成",
        "subtitle": "养在桌面上的小家伙 · 会动，也会叫",
        "summary": "PyQt5 写的桌面宠物，无边框浮在桌面上，点它会有反应和音效。",
        "description": "一只住在桌面上的小宠物：窗口无边框、置顶，可以拖动，点击会播放音效并做出反应，"
                       "适合挂在一旁当陪伴。\n\n"
                       "PyQt5 是桌面 GUI 库，浏览器没有对应运行时，所以提供源码下载。"
                       "解压后先执行 python -m pip install pyqt5，再双击「启动.bat」。",
        "tags": "PyQt5,桌宠,桌面版",
        "accent": "#a78bfa",
    },
    {
        "slug": "snoopy-joyland",
        "title": "史努比乐园",
        "dir": "翁佳芝_299820260028",
        "author": "翁佳芝",
        "category": "休闲益智",
        "subtitle": "接住掉下来的球 · 别漏太多",
        "summary": "史努比主题的接球小游戏，接住得分的球、躲开会扣命的球。",
        "description": "用鼠标或方向键移动角色，接住不断落下的球来得分，接到坏球会掉命；"
                       "游戏里有护盾、连击等道具，音效也是代码实时合成的。\n\n"
                       "它是 pygame 项目，但初始化顺序（先 mixer 后 set_mode）导致 pygbag 编译后拿不到显示设备，"
                       "暂时没能做成网页版，所以提供源码下载。解压后双击「启动.bat」即可运行。",
        "tags": "接球,街机,桌面版",
        "accent": "#3ddc97",
    },
    {
        "slug": "magic-fruit",
        "title": "梦幻切水果",
        "dir": "揭丽萍_299820260025",
        "author": "揭丽萍",
        "category": "休闲益智",
        "subtitle": "挥动魔法棒切水果 · 音效由 numpy 实时合成",
        "summary": "切水果玩法的进阶版：连击、护盾、限时挑战，还有一整套实时合成的音效。",
        "description": "拖动鼠标挥动魔法棒切开飞起的水果，切中会爆出粒子特效，连击越高分数越多；"
                       "时间结束会进入结算界面。全部音效都是用 numpy 现场合成的波形，没有外部音频文件。\n\n"
                       "pygame + numpy 项目，pygbag 编译后在初始化阶段拿不到显示设备，暂未做成网页版，"
                       "所以提供源码下载。解压后双击「启动.bat」，缺 numpy / pygame 时按提示安装。",
        "tags": "切水果,粒子特效,桌面版",
        "accent": "#ff8fab",
    },
    {
        "slug": "naiwa-adventure",
        "title": "奶蛙大冒险",
        "dir": "林成恩_299820260046",
        "author": "林成恩",
        "category": "射击弹幕",
        "subtitle": "键盘走位、鼠标瞄准的俯视生存射击",
        "summary": "2.5D 俯视角的键鼠协同生存射击：WASD 走位，鼠标瞄准射击。",
        "description": "奶蛙始终面向准星，键盘负责走位、鼠标负责攻击方向；地图上会不断涌出敌人，"
                       "打怪掉落经验，升级时从三个强化里选一个，越往后越难。\n\n"
                       "pygame 项目，pygbag 编译后卡在创建窗口（video driver 没有 display），"
                       "暂未做成网页版，所以提供源码下载。解压后双击「启动.bat」即可运行。",
        "tags": "生存,射击,键鼠协同,桌面版",
        "accent": "#6ee7b7",
    },
    {
        "slug": "lumen-drift",
        "title": "荧渊灯尾",
        "dir": "姚浩_299820260060",
        "author": "姚浩",
        "category": "动作冒险",
        "subtitle": "Lumen Drift · 在漆黑的渊里护住那点光",
        "summary": "光与暗主题的动作游戏，带着一盏灯在深渊里穿行、对抗黑暗。",
        "description": "围绕「光」做的一套玩法与视觉：角色带着光源在黑暗中移动，光会影响可见范围与敌人行为，"
                       "有对战、道具和存档系统。项目结构完整（分模块、带文档和 Windows 启动脚本）。\n\n"
                       "pygame 项目，转网页版时浏览器线程会被内部的同步循环卡住，需要逐段改造成 async，"
                       "暂时提供源码下载。解压后双击「启动.bat」，或看包里的 START_HERE.txt。",
        "tags": "光影,动作,分模块,桌面版",
        "accent": "#fbbf24",
    },
]


def make_zip(src: Path, dst: Path) -> int:
    dst.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in src.rglob("*"):
            rel = path.relative_to(src)
            if any(part in SKIP_DIRS for part in rel.parts):
                continue
            if path.is_file() and path.suffix.lower() not in SKIP_SUFFIX:
                zf.write(path, rel.as_posix())
                count += 1
    return count


def main() -> int:
    for item in GAMES:
        src = ROOT / "games" / item["dir"]
        if not src.exists():
            print("跳过（目录不存在）:", item["dir"])
            continue

        zip_path = ROOT / "media" / "sources" / item["slug"] / f"{item['slug']}.zip"
        n = make_zip(src, zip_path)

        cover = ROOT / "media" / "covers" / f"{item['slug']}.png"
        if not cover.exists():
            subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "make-cover.py"),
                 "--title", item["title"], "--subtitle", item["subtitle"],
                 "--author", item["author"], "--out", str(cover)],
                check=False,
            )

        cat, _ = Category.objects.get_or_create(
            name=item["category"], defaults={"slug": item["category"], "order": 10}
        )
        game, created = Game.objects.update_or_create(
            slug=item["slug"],
            defaults={
                "title": item["title"],
                "category": cat,
                "summary": item["summary"],
                "description": item["description"],
                "developer": item["author"],
                "tech": "Python · 桌面版（源码 + 启动.bat）",
                "accent": item["accent"],
                "tags": item["tags"],
                "is_published": True,
                "is_featured": False,
            },
        )
        game.source_file.name = zip_path.relative_to(ROOT / "media").as_posix()
        game.cover.name = f"covers/{item['slug']}.png"
        game.save(update_fields=["source_file", "cover"])
        print(f"{'新建' if created else '更新'} {game.title:<14} 作者 {game.developer:<6} "
              f"{n} 个文件 / {zip_path.stat().st_size/1024:.0f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
