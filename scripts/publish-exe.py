"""把 games_exe/ 里打好的桌面版打包成 zip 挂到站点（build_file）。

前台效果：详情页出现「下载并开始游戏」，下载下来解压就是 exe + 素材 + 运行说明。

用法：python scripts/publish-exe.py
"""

from __future__ import annotations

import os
import shutil
import sys
import zipfile
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import django  # noqa: E402

django.setup()

from apps.games.models import Game  # noqa: E402

# slug -> games_exe 下的目录名
EXES = {
    "snoopy-joyland": "史努比乐园",
    "magic-fruit": "梦幻切水果",
    "naiwa-adventure": "奶蛙大冒险",
    "lumen-drift": "荧渊灯尾",
    "virtual-keyboard": "虚拟键盘",
    "nailong-keyboard": "奶龙粉粉键盘",
    "desktop-pet": "桌面宠物",
    "神秘桌宠": "神秘桌宠",
}

DROP = {"debug.log", "运行日志.txt"}  # 试运行留下的日志，别打进包里


def zip_dir(src: Path, dst: Path) -> int:
    dst.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for path in src.rglob("*"):
            if path.is_dir() or path.name in DROP:
                continue
            zf.write(path, path.relative_to(src).as_posix())
    return dst.stat().st_size


def main() -> int:
    for slug, folder in EXES.items():
        src = ROOT / "games_exe" / folder
        game = Game.objects.filter(slug=slug).first()
        if not src.exists() or game is None:
            print(f"跳过 {slug}（目录或记录不存在）")
            continue
        for junk in DROP:
            for p in src.rglob(junk):
                p.unlink(missing_ok=True)

        dst = ROOT / "media" / "builds" / slug / f"{slug}.zip"
        size = zip_dir(src, dst)
        game.build_file.name = dst.relative_to(ROOT / "media").as_posix()
        game.tech = "Python · PyInstaller 桌面版（解压即玩，无需装 Python）"
        game.save(update_fields=["build_file", "tech"])
        print(f"{game.title:<14} {size/1024/1024:6.1f} MB  ->  {game.build_file.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
