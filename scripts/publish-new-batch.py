"""把 11-24 这批新投稿登记上架（21 款：11 个网页版 + 10 个 exe）。

封面规则：
    网页版 → 用 .tmp-cdp/<key>.png（无头浏览器实拍），裁成 16:10
    exe    → 没有可用画面，用 scripts/make-cover.py 生成

exe 会把 games_exe/<中文名>/ 压成 media/builds/<slug>.zip 并写进 build_file，
前台就是「下载并开始游戏」；网页版填 web_url，点开即玩。

用法：python scripts/publish-new-batch.py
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
from PIL import Image  # noqa: E402

django.setup()

from apps.games.models import Category, Game  # noqa: E402

# (slug, 标题, 作者, 分类, 形态, key/目录, 备注)
ITEMS = [
    # ---------------- 网页版（pygbag 编译 + 浏览器实测通过） ----------------
    ("sky-warriors", "天空勇士", "余健骅", "动作冒险", "web", "yujianhua",
     "def main 改 async 后直接编译通过"),
    ("undersea-fish", "小鱼海底冒险", "卢婷华", "休闲益智", "web", "haidi",
     "模块级循环包 async；工程里带 .venv，打包时已排除"),
    ("neon-chase", "霓虹追击", "张钰玲", "动作冒险", "web", "nihong",
     "模块级循环包 async"),
    ("bubble-fish", "小鱼躲泡泡", "林丹如", "休闲益智", "web", "xiaoyu",
     "def main 改 async"),
    ("pixel-jump", "像素跳跃", "梁心怡", "休闲益智", "web", "tiaoyue",
     "模块级循环包 async"),
    ("temple-run", "神庙跑酷", "江紫晨", "动作冒险", "web", "temple",
     "def main 改 async"),
    ("keyboard-toy", "键盘漫游", "温昕斓", "音乐工具", "web", "jianpan",
     "模块级循环包 async；宽屏 1300x620"),
    ("meiqi-run", "煤球闯关", "王雨欣", "动作冒险", "web", "meiqi",
     "def main 改 async"),
    ("beast-party", "巨兽派对", "肖思慧", "动作冒险", "web", "jushou",
     "def main 改 async"),
    ("pixel-cat-snake", "像素猫蛇", "虎香如", "休闲益智", "web", "catsnake",
     "def main 改 async"),
    ("breakout", "打砖块", "陈晓涓", "休闲益智", "web", "breakout",
     "模块级循环包 async"),
    # ---------------- 桌面版 exe ----------------
    ("flower-barrier", "花之结界", "余嘉韦", "动作冒险", "exe", "花之结界",
     "mixer.pre_init 写在 set_mode 之前，pygbag 拿不到显示设备 → exe"),
    ("star-fruit", "星果大冒险", "刘宇彤", "动作冒险", "exe", "星果大冒险",
     "用了 pygbag 没打包的 wave 模块 → exe"),
    ("sky-rogue", "天空游侠", "唐伟轩", "射击弹幕", "exe", "天空游侠",
     "pathlib 在 wasm 里拿到 None 路径 → exe"),
    ("pixel-bird", "像素小鸟", "张桃桃", "休闲益智", "exe", "像素小鸟",
     "网页版加载卡住（内部还有同步循环）→ exe"),
    ("archer-battle", "弓箭手大作战", "彭涛", "射击弹幕", "exe", "弓箭手大作战",
     "async 化后闭包里的 all_sprites 找不到 → exe"),
    ("plants-vs-zombies", "植物大战僵尸", "林清雯", "策略经营", "exe", "植物大战僵尸",
     "网页版加载卡住 → exe"),
    ("pixel-cat", "像素猫", "翁庭城", "动作冒险", "exe", "像素猫",
     "用 __file__ 找图，wasm 里路径失效 → exe"),
    ("deep-sea-fish", "深海大鱼", "陈宏毅", "休闲益智", "exe", "深海大鱼",
     "素材在上级 media/ 且按裸文件名加载 → exe"),
    ("pudding-keyboard", "布丁狗键盘", "林晓婷", "音乐工具", "exe", "布丁狗键盘",
     "tkinter 写的，浏览器没有运行时 → exe"),
    ("five-in-one", "五合一合集", "赵依婷", "休闲益智", "exe", "五合一合集",
     "五个小游戏各有一套同步循环，逐个改造风险高 → exe"),
]

SUBTITLES = {
    "flower-barrier": "关卡选择 + 花瓣弹幕",
    "star-fruit": "跳跃吃星果的横版小冒险",
    "sky-rogue": "俯视空战 · 弹幕生存",
    "pixel-bird": "一按键就扇翅膀的像素小鸟",
    "archer-battle": "蓄力弓箭 + 粒子特效",
    "plants-vs-zombies": "三关塔防 · 种植物挡僵尸",
    "pixel-cat": "像素猫的横版冒险",
    "deep-sea-fish": "从一条小鱼开始吃遍海底",
    "pudding-keyboard": "布丁狗配色的虚拟键盘",
    "five-in-one": "猜数字 / 猜拳 / 扫雷 / 猜词 / 贪吃蛇",
}


def crop_16_10(src: Path, dst: Path) -> bool:
    if not src.exists() or src.stat().st_size < 5000:
        return False
    im = Image.open(src).convert("RGB")
    w, h = im.size
    target = 16 / 10
    if w / h > target:
        nw = int(h * target)
        im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:
        nh = int(w / target)
        im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.resize((1280, 800), Image.LANCZOS).save(dst, quality=92)
    return True


def zip_exe(folder: str, slug: str) -> Path | None:
    src = ROOT / "games_exe" / folder
    if not src.exists():
        return None
    for junk in ("debug.log", "运行日志.txt"):
        for p in src.rglob(junk):
            p.unlink(missing_ok=True)
    dst = ROOT / "media" / "builds" / slug / f"{slug}.zip"
    dst.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in src.rglob("*"):
            if p.is_file():
                zf.write(p, p.relative_to(src).as_posix())
    return dst


def main() -> int:
    for slug, title, author, cat_name, mode, key, note in ITEMS:
        cat, _ = Category.objects.get_or_create(
            name=cat_name, defaults={"slug": cat_name, "order": 50}
        )
        cover = ROOT / "media" / "covers" / f"{slug}.png"
        defaults = {
            "title": title,
            "category": cat,
            "developer": author,
            "summary": SUBTITLES.get(slug, ""),
            "triaged": True,
            "triage_note": note,
            "is_published": True,
            "is_featured": False,
            "tags": "学生作品,2026-11",
        }

        if mode == "web":
            defaults["web_url"] = f"/media/web/{key}/index.html"
            defaults["tech"] = "Python · Pygame · WebAssembly"
            defaults["is_published"] = True
            if not crop_16_10(ROOT / ".tmp-cdp" / f"{key}.png", cover):
                print(f"  ! {title} 没有截图，改用设计封面")
                subprocess.run([sys.executable, str(ROOT / "scripts" / "make-cover.py"),
                                "--title", title, "--subtitle", SUBTITLES.get(slug, ""),
                                "--author", author, "--out", str(cover)], check=False)
        else:
            defaults["tech"] = "Python · PyInstaller 桌面版（解压即玩，无需装 Python）"
            zipped = zip_exe(key, slug)
            if zipped is None:
                print(f"  ! {title} 的 exe 目录不存在：games_exe/{key}")
                continue
            defaults["build_file"] = zipped.relative_to(ROOT / "media").as_posix()
            subprocess.run([sys.executable, str(ROOT / "scripts" / "make-cover.py"),
                            "--title", title, "--subtitle", SUBTITLES.get(slug, ""),
                            "--author", author, "--out", str(cover)], check=False)

        game, created = Game.objects.update_or_create(slug=slug, defaults=defaults)
        game.cover.name = f"covers/{slug}.png"
        game.save(update_fields=["cover"])
        size = ""
        if mode == "exe" and game.build_file:
            size = f" {(ROOT / 'media' / game.build_file.name).stat().st_size / 1024 / 1024:.1f}MB"
        print(f"{'新建' if created else '更新'} {game.title:<14} {author:<6} "
              f"{game.get_delivery_display():<10}{size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
