"""把一批新投稿批量转网页版：复制 → 入口改 main.py → 自动 async 化 → pygbag 编译。

只负责「编译出 media/web/<页面名>/index.html」，能不能真跑得用
`scripts/verify-web-game.py` 一个个验证；跑不起来的再退回 exe（build-exe.py）。

用法：
    python scripts/batch-web-build.py            # 全部
    python scripts/batch-web-build.py yujianhua  # 指定几个
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAMES = ROOT / "games"
SRC_OUT = ROOT / "games_src"
BUILD_PS1 = ROOT / "scripts" / "build-web.ps1"

SKIP = {"__pycache__", ".venv", "venv", ".git", ".vscode", ".idea", "node_modules", "build", "dist"}

# key(页面名) -> 源目录 / 入口文件
ITEMS = [
    ("yujianhua", "299820260057_余健骅/299820260057余健骅", "yujianhua.py"),
    ("huazhijie", "299820260047_余嘉韦/299820260047_余嘉韦", "yjw.py"),
    ("xingguo", "299820260020_刘宇彤/299820260020刘宇彤", "6.py"),
    ("haidi", "299820260011_卢婷华/299820260011卢婷华", "xiaoyu.py"),
    ("skyrogue", "299820260058_唐伟轩/299820260058_唐伟轩/SKY ROGUE", "main.py"),
    ("flappy", "299820260008_张桃桃/299820260008张桃桃", "Game.py"),
    ("nihong", "299820260029_张钰玲", "霓虹追击.py"),
    ("gongjian", "299820260054_彭涛/JAVA作业", "JAVA.py"),
    ("xiaoyu", "299820260010_林丹如/299820260010林丹如", "fish_game.py"),
    ("zwdzjs", "299820260009_林清雯/299820260009林清雯/zwdzjs", "main.py"),
    ("tiaoyue", "299820260003_梁心怡", "game.py"),
    ("temple", "299820260021_江紫晨/299820260021江紫晨", "299820260021jzc.py"),
    ("jianpan", "299820260006_温昕斓/299820260006温昕斓", "006.py"),
    ("meiqi", "299820260005_王雨欣/煤球", "煤球.py"),
    ("pixelcat", "299820260061_翁庭城/demo", "main.py"),
    ("jushou", "299820260019_肖思慧/299820260019_肖思慧", "shubiao.py"),
    ("catsnake", "299820260022_虎香如/299820260022 虎香如", "hxr.py"),
    ("wuheyi", "299820260012_赵依婷/299820260012-赵依婷", "ting.py"),
    ("dahai", "299820260059_陈宏毅/299820260059陈宏毅/ran.py", "main.py"),
    ("breakout", "299820260004_陈晓涓/299820260004_陈晓涓", "level_game.py"),
]


def prepare(key: str, rel_src: str, entry: str) -> tuple[bool, str]:
    src = GAMES / rel_src
    dst = SRC_OUT / key
    if not src.exists():
        return False, f"源目录不存在：{rel_src}"
    if not (src / entry).exists():
        # 入口名不对时，兜一下：目录里唯一的 .py 就直接用
        pys = [p for p in src.glob("*.py")]
        if len(pys) == 1:
            entry = pys[0].name
        else:
            return False, f"入口不存在：{entry}（目录里有 {len(pys)} 个 py）"

    if dst.exists():
        shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(*SKIP), dirs_exist_ok=True)
    # 入口统一叫 main.py，pygbag 默认找它
    if entry != "main.py":
        (dst / entry).rename(dst / "main.py")

    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "sync-to-async.py"), str(dst / "main.py"), "--auto"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    info = (r.stdout or r.stderr).strip().replace("\n", " ")
    return (r.returncode == 0), info


def build(key: str) -> tuple[bool, str]:
    r = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(BUILD_PS1),
         "-Game", f"games_src\\{key}", "-Name", key, "-SkipSoundCheck"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(ROOT),
    )
    out = (r.stdout or "") + (r.stderr or "")
    ok = r.returncode == 0 and (ROOT / "media" / "web" / key / "index.html").exists()
    return ok, out.strip().splitlines()[-1] if out.strip() else ""


def main() -> int:
    only = set(sys.argv[1:])
    todo = [i for i in ITEMS if not only or i[0] in only]
    ok, bad = [], []
    for key, rel_src, entry in todo:
        print(f"\n=== {key}  ({rel_src})", flush=True)
        prepared, info = prepare(key, rel_src, entry)
        print(f"    准备: {'OK' if prepared else '失败'}  {info[:110]}", flush=True)
        if not prepared:
            bad.append((key, info)); continue
        built, msg = build(key)
        print(f"    编译: {'OK' if built else '失败'}  {msg[:90]}", flush=True)
        (ok if built else bad).append((key, msg))

    print("\n编译成功 %d：" % len(ok) + "、".join(k for k, _ in ok))
    if bad:
        print("需要另想办法 %d：" % len(bad) + "、".join(k for k, _ in bad))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
