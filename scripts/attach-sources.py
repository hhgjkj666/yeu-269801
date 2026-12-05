"""给所有游戏补一份源码包，让前台每款都有「下载源码」入口。

源码用的是**学生原版代码**（games/<学号_姓名>/），不是我们改过的网页版 ——
同学下载下来看到的是自己写的代码，双击 启动.bat 就能在本地跑。

用法：python scripts/attach-sources.py
"""

from __future__ import annotations

import os
import sys
import zipfile
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import django  # noqa: E402

django.setup()

from apps.games.models import Game  # noqa: E402

SKIP_DIRS = {"__pycache__", ".venv", "venv", ".git", ".vscode", ".idea", "node_modules"}
SKIP_SUFFIX = {".pyc", ".pyo"}

# slug -> 源码目录（相对项目根）
SOURCES = {
    # 之前几批
    "neon-snake-web": "games_src/neon_snake",
    "召唤神龙": "games/召唤神龙",
    "sanjie-catcher": "games/林锐翔_299820260049",
    "big-fish-eat": "games/陈枫颖_299820260041/299820260041_陈枫颖",
    "cat-truck": "games/俞子韩_299820260040/299820260040_俞子韩",
    "rainbow-piano": "games/杨天杰_299820260042/299820260042_杨天杰",
    "elf-adventure": "games/黄埕智_299820260030/299820260030_黄埕智",
    # 11-24 批次
    "sky-warriors": "games/余健骅_299820260057/299820260057余健骅",
    "undersea-fish": "games/卢婷华_299820260011/299820260011卢婷华",
    "neon-chase": "games/张钰玲_299820260029",
    "bubble-fish": "games/林丹如_299820260010/299820260010林丹如",
    "pixel-jump": "games/梁心怡_299820260003",
    "temple-run": "games/江紫晨_299820260021/299820260021江紫晨",
    "keyboard-toy": "games/温昕斓_299820260006/299820260006温昕斓",
    "meiqi-run": "games/王雨欣_299820260005/煤球",
    "beast-party": "games/肖思慧_299820260019/299820260019_肖思慧",
    "pixel-cat-snake": "games/虎香如_299820260022/299820260022 虎香如",
    "breakout": "games/陈晓涓_299820260004/299820260004_陈晓涓",
    "flower-barrier": "games/余嘉韦_299820260047/299820260047_余嘉韦",
    "star-fruit": "games/刘宇彤_299820260020/299820260020刘宇彤",
    "sky-rogue": "games/唐伟轩_299820260058/299820260058_唐伟轩/SKY ROGUE",
    "pixel-bird": "games/张桃桃_299820260008/299820260008张桃桃",
    "archer-battle": "games/彭涛_299820260054/JAVA作业",
    "plants-vs-zombies": "games/林清雯_299820260009/299820260009林清雯/zwdzjs",
    "pixel-cat": "games/翁庭城_299820260061/demo",
    "deep-sea-fish": "games/陈宏毅_299820260059/299820260059陈宏毅",
    "pudding-keyboard": "games/林晓婷_299820260007",
    "five-in-one": "games/赵依婷_299820260012/299820260012-赵依婷",
}


def make_zip(src: Path, dst: Path) -> tuple[int, int]:
    dst.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for path in src.rglob("*"):
            rel = path.relative_to(src)
            if any(part in SKIP_DIRS for part in rel.parts):
                continue
            if path.is_file() and path.suffix.lower() not in SKIP_SUFFIX:
                zf.write(path, rel.as_posix())
                count += 1
    return count, dst.stat().st_size


def main() -> int:
    done = skipped = 0
    for slug, rel in SOURCES.items():
        game = Game.objects.filter(slug=slug).first()
        if game is None:
            print(f"跳过 {slug}（库里没有）")
            skipped += 1
            continue
        if game.source_file or game.source_url:
            print(f"已有源码，跳过 {game.title}")
            skipped += 1
            continue
        src = ROOT / rel
        if not src.exists():
            print(f"源码目录不存在：{rel}")
            skipped += 1
            continue

        dst = ROOT / "media" / "sources" / slug / f"{slug}.zip"
        count, size = make_zip(src, dst)
        game.source_file.name = dst.relative_to(ROOT / "media").as_posix()
        game.save(update_fields=["source_file"])
        print(f"{game.title:<14} {count:>4} 个文件  {size/1024/1024:5.1f} MB  -> {game.source_file.name}")
        done += 1

    print(f"\n补上源码 {done} 款，跳过 {skipped}")
    missing = [g.title for g in Game.objects.all() if not g.source_file and not g.source_url]
    print("仍缺源码：", "、".join(missing) if missing else "无")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
