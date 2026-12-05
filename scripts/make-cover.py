"""给没有美术素材的游戏生成一张封面（16:10，和站点卡片比例一致）。

用法：
  python scripts/make-cover.py --title "神秘桌宠" --subtitle "桌面小宠物 · 点一下它会叫" \
      --author "投稿同学" --out media/covers/mystery-pet.png

设计说明：
  站点是深色主题（--bg #0a0e1a / 强调色 #6ea8ff、#a78bfa），这里用同样的配色画一张
  渐变底 + 柔光 + 网格的封面，标题用系统里的黑体（simhei），不会出现豆腐块。
  只依赖 Pillow，不联网。
"""

from __future__ import annotations

import argparse
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1280, 800
BG = (10, 14, 26)
ACCENT = (110, 168, 255)
ACCENT2 = (167, 139, 250)
TEXT = (233, 238, 252)
MUTED = (142, 155, 189)

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\Deng.ttf",
]


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def gradient(top: tuple, bottom: tuple) -> Image.Image:
    img = Image.new("RGB", (1, H))
    px = img.load()
    for y in range(H):
        t = y / max(H - 1, 1)
        px[0, y] = tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
    return img.resize((W, H))


def glow(base: Image.Image, center: tuple, radius: int, color: tuple, alpha: int) -> None:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = center
    d.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=color + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(radius // 2))
    base.alpha_composite(layer)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", required=True)
    ap.add_argument("--subtitle", default="")
    ap.add_argument("--author", default="")
    ap.add_argument("--badge", default="校园游戏库")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    img = gradient((16, 22, 44), BG).convert("RGBA")
    glow(img, (int(W * 0.78), int(H * 0.18)), 420, ACCENT, 70)
    glow(img, (int(W * 0.15), int(H * 0.92)), 380, ACCENT2, 55)

    # 细网格，压一点氛围
    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    for x in range(0, W, 40):
        gd.line([(x, 0), (x, H)], fill=(255, 255, 255, 12))
    for y in range(0, H, 40):
        gd.line([(0, y), (W, y)], fill=(255, 255, 255, 12))
    img.alpha_composite(grid)

    # 右侧装饰：随机散布的小方块，像像素星点
    rnd = random.Random(7)
    dots = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dots)
    for _ in range(90):
        x = rnd.randint(0, W)
        y = rnd.randint(0, H)
        s = rnd.choice([3, 4, 6])
        c = rnd.choice([ACCENT, ACCENT2, TEXT])
        dd.rectangle([x, y, x + s, y + s], fill=c + (rnd.randint(28, 90),))
    img.alpha_composite(dots)

    d = ImageDraw.Draw(img)

    # 顶部徽章（单独一层再合成，PIL 的 ImageDraw 不会自己混 alpha）
    badge_font = load_font(26)
    bx, by = 76, 84
    tw = d.textlength(args.badge, font=badge_font)
    badge = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(badge)
    bd.rounded_rectangle([bx, by, bx + tw + 44, by + 52], radius=26,
                         fill=(110, 168, 255, 42), outline=(110, 168, 255, 120), width=2)
    img.alpha_composite(badge)
    d.text((bx + 22, by + 11), args.badge, font=badge_font, fill=(200, 220, 255))

    # 标题：卡片本身就会显示游戏名，所以这里不做成硬标题，而是当成很大的水印字，
    # 避免「封面写一遍、卡片再写一遍」的重复感
    size = 420
    while size > 200:
        f = load_font(size)
        if d.textlength(args.title[0], font=f) <= H * 0.9:
            break
        size -= 20
    mark_font = load_font(size)
    mark = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    md = ImageDraw.Draw(mark)
    first = args.title[0]
    tw = md.textlength(first, font=mark_font)
    md.text((W - tw - 90, H * 0.5 - size * 0.62), first, font=mark_font, fill=ACCENT + (46,))
    img.alpha_composite(mark)

    # 底部：标语 + 作者，字号小，不抢戏
    if args.subtitle:
        sub_font = load_font(34)
        d.text((76, H - 150), args.subtitle, font=sub_font, fill=(190, 202, 232))

    if args.author:
        au_font = load_font(26)
        d.text((76, H - 92), f"作者 {args.author}", font=au_font, fill=MUTED)

    # 左下角一道强调色短线，压住视觉重心
    d.rounded_rectangle([76, H - 186, 76 + 96, H - 178], radius=4, fill=ACCENT2)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out, quality=92)
    print(f"封面已生成：{out}  {W}x{H}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
