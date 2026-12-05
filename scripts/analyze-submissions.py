"""批量体检学生投稿：判断能不能编译成网页版（WebAssembly）。

输出每个包的：入口文件、依赖、主循环是否 async、素材、字体用法、可行性结论。

用法：
  python scripts/analyze-submissions.py games            # 扫描 games/ 下所有子目录
  python scripts/analyze-submissions.py games --json      # 只输出 JSON
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

SKIP_DIRS = {".venv", ".venv-web", "__pycache__", ".git", "build", "dist", ".idea"}
PY = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w., ]+))", re.M)
ASSET_EXT = {
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp",
    ".wav", ".ogg", ".mp3", ".m4a", ".flac",
    ".ttf", ".otf", ".ttc", ".json", ".csv", ".txt",
}
DESKTOP_ONLY = {"PyQt5", "PyQt6", "PySide2", "PySide6", "tkinter", "wx", "kivy", "PySimpleGUI"}


def read(path: Path) -> str:
    for enc in ("utf-8", "gbk"):
        try:
            return path.read_text(encoding=enc)
        except UnicodeDecodeError:
            continue
    return path.read_text(encoding="utf-8", errors="ignore")


def iter_files(root: Path):
    for p in root.rglob("*"):
        if p.is_file() and not any(part in SKIP_DIRS for part in p.relative_to(root).parts):
            yield p


def analyze(game_dir: Path) -> dict:
    files = list(iter_files(game_dir))
    py_files = [p for p in files if p.suffix == ".py"]
    sources = {p: read(p) for p in py_files}

    imports: set[str] = set()
    for text in sources.values():
        for m in PY.finditer(text):
            mod = m.group(1) or m.group(2) or ""
            for name in re.split(r"[,\s]+", mod):
                top = name.split(".")[0].strip()
                # "pygame as pg" 这种别名写法只留模块名
                if top and top != "as":
                    imports.add(top)

    # 入口：有 pygame.init() 或有 if __name__ 且最长的那份
    def score(path: Path) -> int:
        t = sources[path]
        s = t.count("pygame.init()") * 100 + t.count("if __name__") * 10
        s += 1 if path.name in ("main.py", "__main__.py") else 0
        return s + min(len(t) // 200, 40)

    entry = max(py_files, key=score) if py_files else None
    entry_text = sources.get(entry, "") if entry else ""

    has_pygame = "pygame" in imports
    desktop = sorted(imports & DESKTOP_ONLY)
    async_defs = sum(len(re.findall(r"^\s*async\s+def\s", t, re.M)) for t in sources.values())
    await_sleep = sum(t.count("await asyncio.sleep") for t in sources.values())
    tick = sum(t.count("clock.tick") for t in sources.values())
    time_sleep = sum(len(re.findall(r"time\.sleep\(", t)) for t in sources.values())
    sysfont = sum(t.count("SysFont(") for t in sources.values())
    font_none = sum(len(re.findall(r"Font\(\s*None", t)) for t in sources.values())
    mp3 = sum(1 for p in files if p.suffix.lower() == ".mp3")
    ogg = sum(1 for p in files if p.suffix.lower() in (".ogg", ".wav"))

    assets = {}
    for p in files:
        if p.suffix.lower() in ASSET_EXT:
            assets[p.suffix.lower()] = assets.get(p.suffix.lower(), 0) + 1

    total_mb = sum(p.stat().st_size for p in files) / 1024 / 1024

    # 结论
    if desktop:
        verdict = "不可行"
        reason = "用了桌面 GUI 库：" + "/".join(desktop)
    elif not has_pygame:
        verdict = "存疑"
        reason = "没检测到 pygame，可能是纯脚本/其他框架"
    elif await_sleep > 0 and async_defs > 0:
        verdict = "可直接编译"
        reason = "主循环已经是 async"
    else:
        verdict = "需改造"
        reason = f"同步主循环（clock.tick {tick} 次 / time.sleep {time_sleep} 次）"

    return {
        "game": game_dir.name,
        "entry": str(entry.relative_to(game_dir)) if entry else None,
        "py_files": len(py_files),
        "files": len(files),
        "size_mb": round(total_mb, 1),
        "imports": sorted(imports),
        "pygame": has_pygame,
        "async_defs": async_defs,
        "await_sleep": await_sleep,
        "clock_tick": tick,
        "time_sleep": time_sleep,
        "sysfont": sysfont,
        "font_none": font_none,
        "mp3": mp3,
        "ogg_wav": ogg,
        "assets": dict(sorted(assets.items())),
        "verdict": verdict,
        "reason": reason,
    }


def main() -> int:
    base = Path(sys.argv[1] if len(sys.argv) > 1 else "games")
    as_json = "--json" in sys.argv
    dirs = sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith("_"))
    results = [analyze(d) for d in dirs]

    if as_json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return 0

    for r in results:
        deps = [i for i in r["imports"] if i not in ("os", "sys", "random", "math", "time", "json")]
        print(f"\n=== {r['game']}  [{r['verdict']}] {r['size_mb']} MB / {r['files']} 文件")
        print(f"    入口   : {r['entry']}")
        print(f"    依赖   : {', '.join(deps) or '—'}")
        print(f"    主循环 : async={r['async_defs']} await_sleep={r['await_sleep']} "
              f"clock.tick={r['clock_tick']} time.sleep={r['time_sleep']}")
        print(f"    字体   : SysFont={r['sysfont']} Font(None)={r['font_none']}")
        print(f"    音频   : mp3={r['mp3']} ogg/wav={r['ogg_wav']}")
        print(f"    素材   : {r['assets'] or '—'}")
        print(f"    结论   : {r['reason']}")

    summary = {}
    for r in results:
        summary[r["verdict"]] = summary.get(r["verdict"], 0) + 1
    print("\n汇总：" + "，".join(f"{k} {v} 个" for k, v in summary.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
