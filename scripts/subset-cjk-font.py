"""把中文字体裁成一个只有游戏真正用到的那几百个字的小字体。

为什么需要：
  浏览器里的 pygame 没有系统字体，`pygame.font.SysFont("simhei", 48)` 找不到
  字体就退回一个只有 ASCII 的内置字体，中文全部显示成方块（▯▯▯）。
  解决办法只能是「把字体文件打进包里 + 用 pygame.font.Font("字体.ttf")」。

  直接塞 simhei.ttf 是 9.4MB，每个游戏都带一份太重；这里按游戏源码里实际
  出现过的汉字做子集，通常只剩几十 KB。

用法（由 build-web.ps1 调用）：
  python scripts/subset-cjk-font.py <源字体.ttf> <暂存目录> <输出.ttf>
"""

import pathlib
import sys

try:
    from fontTools import subset
    from fontTools.ttLib import TTFont
except ImportError:
    print("SKIP: 没装 fonttools，先执行 pip install fonttools")
    sys.exit(2)

# 数字/字母/标点：界面里的分数、HP、按键提示都要用
ALWAYS = (
    "0123456789"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    " !\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~"
    "，。！？：；、（）《》〈〉【】「」『』“”‘’…—·～￥％°×÷←↑→↓★☆●○■□▲▼◆"
)


def collect_chars(folder: pathlib.Path) -> set[str]:
    chars: set[str] = set()
    for path in folder.rglob("*.py"):
        try:
            chars.update(path.read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            continue
    return chars


def main() -> int:
    if len(sys.argv) < 4:
        print("用法: subset-cjk-font.py <源字体> <暂存目录> <输出>")
        return 1
    source, stage, out = (pathlib.Path(a) for a in sys.argv[1:4])

    chars = collect_chars(stage)
    cjk = {c for c in chars if "\u4e00" <= c <= "\u9fff"} | {
        c for c in chars if "\u3000" <= c <= "\u303f" or "\uff00" <= c <= "\uffef"
    }
    text = "".join(sorted(cjk | set(ALWAYS)))
    if len(cjk) < 5:
        print(f"SKIP: 源码里只找到 {len(cjk)} 个汉字，可能是纯英文游戏")
        return 0

    font = TTFont(str(source))
    options = subset.Options()
    options.layout_features = ["*"]
    options.name_IDs = ["*"]
    options.notdef_outline = True
    options.drop_tables += ["DSIG"]

    subsetter = subset.Subsetter(options=options)
    subsetter.populate(text=text)
    subsetter.subset(font)
    font.flavor = None
    font.save(str(out))
    print(f"字体子集: {len(cjk)} 个汉字 -> {out.stat().st_size / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
