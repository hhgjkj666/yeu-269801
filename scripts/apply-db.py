"""把本地 SQLite 的数据灌进 Vercel/Neon 的生产库。

从 .vercel/.env.production.local 里读 DATABASE_URL，跑 migrate + loaddata。
本脚本只在部署时用一次，不进生产代码路径。
"""

from __future__ import annotations

import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".vercel" / ".env.production.local"


def load_env() -> dict[str, str]:
    env: dict[str, str] = {}
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        env[key.strip()] = val.strip().strip('"').strip("'")
    return env


def main() -> int:
    env = load_env()
    if not env.get("DATABASE_URL"):
        print("没有 DATABASE_URL，先 vercel pull")
        return 1
    os.environ.update(env)
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    sys.path.insert(0, str(ROOT))

    import django

    django.setup()

    from django.conf import settings
    from django.core.management import call_command

    db = settings.DATABASES["default"]
    print(f"目标库: {db['ENGINE']} {db.get('HOST')}:{db.get('PORT')}/{db.get('NAME')}")

    call_command("migrate", interactive=False, verbosity=1)

    fixture = ROOT / ".tmp-cdp" / "data.json"
    if fixture.exists() and "--with-data" in sys.argv:
        call_command("loaddata", str(fixture), verbosity=2)

    from apps.games.models import Category, Game

    print(f"分类 {Category.objects.count()} 个，游戏 {Game.objects.count()} 个")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
