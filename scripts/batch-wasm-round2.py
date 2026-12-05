"""第二轮：把 games_src 里那 13 款「现在只有 exe」的 pygame 游戏重编并实测。

顺序：build-web.ps1 编译 → verify-web-game.py 无头实测 → 汇总。
已存在的 media/web/<key> 会被覆盖（build-web.ps1 自己会清目录）。

用法：
    .\\.venv\\Scripts\\python.exe scripts\\batch-wasm-round2.py            # 全部
    .\\.venv\\Scripts\\python.exe scripts\\batch-wasm-round2.py snoopy      # 指定
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PS1 = ROOT / "scripts" / "build-web.ps1"
PYWEB = ROOT / "scripts" / "pyweb.cmd"
VERIFY = ROOT / "scripts" / "verify-web-game.py"
# 8000 被系统 nginx 占用，本地站改在 8010，可用 SITE_URL 覆盖
SITE_URL = os.environ.get("SITE_URL", "http://127.0.0.1:8010")

KEYS = [
    # 新到投稿
    "farm", "dai-shooter", "shubiao-fish",
    # 原 pygame 版、现在只有 exe 的
    "snoopy", "magicfruit", "naiwa", "lumen", "huazhijie", "xingguo", "skyrogue",
    "flappy", "gongjian", "zwdzjs", "pixelcat", "wuheyi", "dahai",
    # 桌面专属 → pygame 重写
    "lumen-web", "vkeyboard", "pudding-keyboard", "bongocat", "desktop-pet", "mystic-pet", "nailong",
    # 12-06 新到投稿
    "xiaoyu-food", "rabbit-carrot", "catch-carrot", "snake-neon", "cyber-keyboard",
    "dragon-secret", "angry-birds", "neon-breakout", "dog-pet",
]


def build(key: str) -> tuple[bool, str]:
    r = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PS1),
         "-Game", f"games_src\\{key}", "-Name", key, "-SkipSoundCheck"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(ROOT),
    )
    out = (r.stdout or "") + (r.stderr or "")
    ok = r.returncode == 0 and (ROOT / "media" / "web" / key / "index.html").exists()
    tail = [ln for ln in out.splitlines() if ln.strip()]
    return ok, (tail[-1][:110] if tail else "no output")


def verify(key: str, wait: int = 45, shot: bool = True) -> tuple[bool, str]:
    env = dict(os.environ, CDP_URL="http://127.0.0.1:9341")
    cmd = [str(PYWEB), str(VERIFY), f"{SITE_URL}/media/web/{key}/index.html",
           "--wait", str(wait)]
    if shot:
        cmd += ["--shot", str(ROOT / ".tmp-cdp" / f"shot-{key}.png")]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", cwd=str(ROOT), env=env, timeout=180)
    out = ((r.stdout or "") + (r.stderr or "")).strip()
    ok = "✅" in out
    return ok, out.replace("\n", " | ")[:300]


def main() -> int:
    only = set(sys.argv[1:])
    todo = [k for k in KEYS if not only or k in only]
    report = []
    for key in todo:
        t0 = time.time()
        bok, bmsg = build(key)
        print(f"[{key}] 编译 {'OK' if bok else '失败'} {bmsg}", flush=True)
        if not bok:
            report.append({"key": key, "build": False, "verify": False, "msg": bmsg})
            continue
        vok, vmsg = verify(key)
        print(f"[{key}] 实测 {'✅' if vok else '❌'} {vmsg}", flush=True)
        report.append({"key": key, "build": True, "verify": vok, "msg": vmsg,
                       "sec": round(time.time() - t0)})
        (ROOT / ".tmp-cdp" / "round2.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    print("\n===== 汇总 =====")
    for r in report:
        print(f"{'✅' if r['verify'] else '❌'} {r['key']}  {r['msg'][:120]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
