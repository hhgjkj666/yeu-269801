"""把 pygbag 入口页的包加载分支统一改成 apk（zip）。

背景：pygbag 的 index.html 按宿主域名二选一取包——
  itch.zone -> <bundle>.apk（zip）
  其它      -> <bundle>.tar.gz（tar+gzip）

仓库瘦身时把 media/web/*/ 下的 .tar.gz 删了（61 个 / 86MB，与 .apk 同内容），
于是线上 404，页面永远停在 "Loading, please wait ..."。
.tar.gz 还有一个隐患：任何 CDN 给它加 `Content-Encoding: gzip`，
浏览器会透明解压成裸 tar，pygbag 直接 tarfile.ReadError（2026-11-21 踩过）。

.apk 是同一个归档的 zip 版本，一直在仓库里、线上 200，且 zip 不走 Content-Encoding。
所以把判断改成恒定走 apk 分支，就不必再把 86MB 塞回仓库。

用法：
  python scripts/patch-bundle-zip.py           # 改所有入口页（幂等）
  python scripts/patch-bundle-zip.py --check    # 只看状态，不写
"""

from __future__ import annotations

import sys
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "media" / "web"

OLD = "if platform.window.location.host.find('.itch.zone')>0:"
NEW = "if True:  # 统一走 apk（zip）分支：tar.gz 不再随仓库分发"


def main() -> int:
    check = "--check" in sys.argv

    pages = sorted(WEB.glob("*/index.html"))
    changed = already = 0
    missing: list[str] = []

    for page in pages:
        html = page.read_text(encoding="utf-8", errors="replace")
        name = page.parent.name

        if not (page.parent / f"{name}.apk").exists():
            missing.append(name)

        if NEW in html:
            already += 1
            continue
        if OLD not in html:
            print(f"⚠️  {name}: 没找到分支判断，跳过")
            continue

        changed += 1
        if not check:
            page.write_text(html.replace(OLD, NEW, 1), encoding="utf-8")

    verb = "待改" if check else "已改"
    print(f"入口页 {len(pages)} 个：{verb} {changed}，已是目标状态 {already}")
    if missing:
        print("⚠️ 缺少 apk 的游戏：" + ", ".join(missing))
    return 0 if not missing else 1


if __name__ == "__main__":
    raise SystemExit(main())
