"""把「只上架 wasm」这件事落到数据库：网页版填 web_url，原来的 exe 记录下架。

规则（2026-12-06 定）：
- 每款游戏只挂网页版：web_url = /media/web/<key>/index.html，delivery 由 save() 自动推成 web
- 原来的 exe 包（media/builds/*.zip）**文件保留**，只是把 build_file / download_url 清空，
  前台就不再有下载入口；记录本身 is_published=False，后台仍可查
- 封面优先用无头浏览器实拍（.tmp-cdp/shot-<key>.png），没有就生成设计封面
- 新到三份投稿顺手建记录 + 打包源码

用法：
    .\\.venv\\Scripts\\python.exe scripts\\publish-wasm-only.py --dry-run
    .\\.venv\\Scripts\\python.exe scripts\\publish-wasm-only.py
"""

from __future__ import annotations

import os
import shutil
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

# (slug, 标题, 作者, 分类, key, 副标题, 源目录, 备注)
ITEMS = [
    # ---------- 原有记录（原来只有 exe / 源码），改成网页版 ----------
    ("flower-barrier", "花之结界", "余嘉韦", "动作冒险", "huazhijie", "和风庭院塔防",
     "299820260047_余嘉韦", "去掉 numpy 依赖、pygame.init 换成 display/font 初始化后编译通过"),
    ("star-fruit", "星果大冒险", "刘宇彤", "动作冒险", "xingguo", "跳跃吃星果的横版小冒险",
     "299820260020_刘宇彤", "内置极简 wave 写入器 + mixer.Sound 改 buffer，音效逻辑不变"),
    ("sky-rogue", "天空游侠", "唐伟轩", "射击弹幕", "skyrogue", "俯视空战 · 弹幕生存",
     "299820260058_唐伟轩", "pathlib 在 wasm 里拿 None，兜成相对目录"),
    ("pixel-bird", "像素小鸟", "张桃桃", "休闲益智", "flappy", "一按键就扇翅膀的像素小鸟",
     "299820260008_张桃桃", "补齐内层循环的 await"),
    ("archer-battle", "弓箭手大作战", "彭涛", "射击弹幕", "gongjian", "蓄力弓箭 + 粒子特效",
     "299820260054_彭涛", "精灵组提到模块级 + run_game 改 async"),
    ("plants-vs-zombies", "植物大战僵尸", "林清雯", "策略经营", "zwdzjs", "三关塔防 · 种植物挡僵尸",
     "299820260009_林清雯", "素材目录改相对路径 + run 改 async"),
    ("five-in-one", "五合一合集", "赵依婷", "休闲益智", "wuheyi", "猜数字 / 猜拳 / 数字炸弹 / 猜单词 / 贪吃蛇",
     "299820260012_赵依婷", "五个小游戏的循环逐个改 async，菜单里改成 await"),
    ("pixel-cat", "像素猫", "翁庭城", "动作冒险", "pixelcat", "像素猫的横版冒险",
     "299820260061_翁庭城", "__file__ 路径改相对路径 + run 改 async"),
    ("deep-sea-fish", "深海大鱼", "陈宏毅", "休闲益智", "dahai", "从一条小鱼开始吃遍海底",
     "299820260059_陈宏毅", "素材从上级 media/ 拷到包根 + 循环改 async"),
    ("snoopy-joyland", "史努比乐园", "翁佳芝", "休闲益智", "snoopy", "史努比主题的小乐园",
     "299820260028_翁佳芝", "去掉 numpy、只初始化 display/font"),
    ("magic-fruit", "梦幻切水果", "揭丽萍", "休闲益智", "magicfruit", "仙女魔法棒切水果",
     "299820260025_揭丽萍", "去掉 numpy、音效走静音分支"),
    ("naiwa-adventure", "奶蛙大冒险", "林成恩", "动作冒险", "naiwa", "奶蛙的横版闯关",
     "299820260046_林成恩", "工程内素材改相对路径后编译通过"),
    ("lumen-drift", "荧渊灯尾", "姚浩", "动作冒险", "lumen-web", "90 秒退潮前，把星尘捡回来",
     "299820260060_姚浩", "原工程在 wasm 里始终卡在运行前，按 GAMEPLAY.md 的核心循环重写为网页版"),
    # ---------- 桌面专属 → 用等价 pygame 实现重写 ----------
    ("virtual-keyboard", "虚拟键盘 · 虚拟鼠标", "余少烜", "音乐工具", "vkeyboard", "按键盘、点鼠标，键帽会亮",
     "299820260038_余少烜", "原版 tkinter，按同一套配色与键位用 pygame 重写"),
    ("nailong-keyboard", "奶龙粉粉键盘", "徐燃", "音乐工具", "nailong", "62 颗键帽各贴一只小奶龙",
     "299820260044_徐燃", "原版就是 pygame，去掉 ctypes/GetAsyncKeyState，改 async"),
    ("pudding-keyboard", "布丁狗键盘", "林晓婷", "音乐工具", "pudding-keyboard", "布丁狗配色的虚拟键盘",
     "299820260007_林晓婷", "原版 tkinter，按原配色重写并加了布丁狗头像"),
    ("desktop-pet", "桌面宠物", "柯荣斌", "模拟养成", "desktop-pet", "追鼠标、睡觉、陪你学习",
     "299820260048_柯荣斌", "原版 PyQt5 置顶窗口，改用他自己的 5 张 PNG 重写成画布宠物"),
    ("神秘桌宠", "神秘桌宠", "投稿同学", "模拟养成", "mystic-pet", "金色小团子，眼睛盯着你的鼠标",
     "神秘桌宠", "原版 PyQt5 透明窗口，重写成画布版（重力弹跳 + 眼睛跟随）"),
    # ---------- 新到投稿 ----------
    ("sprout-land", "萌芽农场", "雷秋忆", "模拟养成", "farm", "翻土播种浇水，慢慢把农场养起来",
     "299820260027_雷秋忆", "pytmx 内置进包、mp3 转 ogg、补 mixer 兜底"),
    ("sprite-fish", "鼠标精灵小鱼", "徐龙志豪", "休闲益智", "shubiao-fish", "小鱼跟着鼠标游，吃掉更小的鱼变大",
     "299820260050_徐龙志豪", "去掉全屏分辨率依赖、mixer 后置、主循环改 async"),
    ("star-lane", "星际航线", "戴玮真", "射击弹幕", "dai-shooter", "鼠标准星 · 三阶段 BOSS 弹幕",
     "299820260051_戴玮真", "原版 tkinter Canvas 纯矢量，按同样数值用 pygame 重写"),
    # ---------- 12-06 新到 7 位同学 / 9 款 ----------
    ("fish-forage", "小鱼觅食大冒险", "林怡婧", "休闲益智", "xiaoyu-food",
     "吃鱼饵躲红鱼，连击攒分换皮肤", "299820260001_林怡婧",
     "原版同步循环，包成 async；highscore.txt 在 MEMFS 里兜住读写"),
    ("carrot-chase", "兔子和胡萝卜", "黄翠红", "休闲益智", "rabbit-carrot",
     "胡萝卜追着鼠标甩不掉", "299820260002_黄翠红",
     "105 行单文件，主循环包成 async 后直接编译"),
    ("catch-carrot", "小兔接胡萝卜", "卢美霞", "休闲益智", "catch-carrot",
     "接住好胡萝卜，别碰坏掉的", "299820260015_卢美霞",
     "系统字体路径在 wasm 里找不到，自动落到包内中文字体"),
    ("snake-star", "星海贪吃蛇", "曾婧滢", "休闲益智", "snake-neon",
     "星空背景的贪吃蛇", "299820260023_曾婧滢/贪吃蛇",
     "背景图从 media/ 里找；game() 与 main() 都改 async"),
    ("cyber-keyboard", "赛博键盘", "曾婧滢", "音乐工具", "cyber-keyboard",
     "按下键帽亮起霓虹与蛛网光效", "299820260023_曾婧滢/赛博键盘",
     "全局变量 web_alpha 补进 global，避免包裹后 UnboundLocalError"),
    ("dragon-secret", "龙息的秘密", "曾婧滢", "动作冒险", "dragon-secret",
     "对话、探索、打怪的冒险者传说", "299820260023_曾婧滢/龙息的秘密",
     "素材目录从 __file__ 改相对 media/，main 改 async"),
    ("angry-birds", "愤怒的小鸟", "张紫蝶", "休闲益智", "angry-birds",
     "拉弹弓，把木塔上的猪全打掉", "299820260024_张紫蝶",
     "pymunk 在 wasm 里装不了，按原玩法/数值重写小型刚体物理（堆叠、坍塌、撞击判定）"),
    ("dog-pet", "勇者狗狗桌宠", "卓洁", "模拟养成", "dog-pet",
     "会追鼠标、会招手、能拖起来甩的狗狗", "299820260026_卓洁",
     "PySide6 窗口版重写为画布版：13 个 GIF 抽帧成精灵图，保留状态机、拖拽弹跳、飙车狗与 2048"),
    ("neon-breakout", "霓虹打砖块", "林靖凯", "休闲益智", "neon-breakout",
     "纯鼠标打砖块 · 时缓 / 分裂 / 冲击波", "299820260056_林靖凯/鼠标打砖块",
     "去掉 __future__ 导入（pygbag 注入代码在前）、存档改相对路径、run 改 async"),
    # ---------- 12-06 补位：12 位同学各一款，玩法互不重复 ----------
    ("block-storm", "方块风暴", "李彦姗", "休闲益智", "tetris-fall",
     "七袋随机 · 幽灵落点", "299820260014_李彦姗",
     "补位新作：七袋随机 + 矩阵旋转踢墙 + 幽灵块预览，主循环 async"),
    ("memory-garden", "记忆花园", "孙雯茜", "休闲益智", "memory-garden",
     "12 对卡牌 · 连对加成", "299820260016_孙雯茜",
     "补位新作：翻牌缩放动画 + 连对倍率 + 粒子特效"),
    ("number-merge", "数字合成", "陈诗晴", "休闲益智", "merge-2048",
     "同数合并 · 一步悔棋", "299820260017_陈诗晴",
     "补位新作：滑动位移动画 + 合并弹动 + 单步撤销"),
    ("mine-sweeper", "雷区排雷", "林晓莹", "休闲益智", "mine-field",
     "首点安全 · 三档难度", "299820260018_林晓莹",
     "补位新作：首点安全布雷、空白递归展开、连开判定"),
    ("box-home", "箱子回家", "蒋俊宇", "策略经营", "box-home",
     "六关推箱子 · 撤销栈", "299820260031_蒋俊宇",
     "补位新作：六关手工关卡 + 撤销栈 + 推动次数统计"),
    ("bubble-shooter", "泡泡射手", "林宇超", "休闲益智", "bubble-shooter",
     "六边形网格 · 同色三连爆", "299820260032_林宇超",
     "补位新作：六边形吸附、同色连通消除、悬空整串掉落"),
    ("hammer-time", "锤子时间", "李颜兵", "休闲益智", "hammer-time",
     "30 秒打地鼠 · 假货别打", "299820260034_李颜兵",
     "补位新作：冒头状态机 + 假地鼠 + 连击倍率"),
    ("pool-clear", "一杆清台", "王翔", "竞技对战", "pool-clear",
     "圆碰撞台球 · 蓄力出杆", "299820260035_王翔",
     "补位新作：等质量弹性碰撞 + 库边反弹 + 袋口判定（站上首款竞技对战）"),
    ("beat-keys", "四键节拍", "朱俊海", "音乐工具", "beat-keys",
     "BPM 时间轴 · 判定窗口", "299820260036_朱俊海",
     "补位新作：132 BPM 谱面 + Perfect/Good 判定 + 连击倍率"),
    ("maze-path", "迷径", "蒋东山", "动作冒险", "maze-path",
     "随机迷宫 · 一圈视野", "299820260043_蒋东山",
     "补位新作：DFS 回溯生成 + 迷雾视野 + 钥匙开门"),
    ("word-rain", "单词雨", "沈凯烨", "休闲益智", "word-rain",
     "下落单词 · 键盘敲掉", "299820260045_沈凯烨",
     "补位新作：前缀匹配 + WPM 统计 + 三条命"),
    ("pipe-flow", "水管工", "邱富皓", "策略经营", "pipe-flow",
     "旋转管道 · 连通判定", "299820260052_邱富皓",
     "补位新作：90° 旋转 + BFS 连通判定 + 主干保证有解"),
    # ---------- 055 漏登记的一款，补回来 ----------
    ("bongo-cat-desk", "BongoCat 桌宠键盘", "刘孟祥", "音乐工具", "bongocat",
     "会跟着你敲键盘的猫", "299820260055_刘孟祥",
     "原版 PyQt5 置顶窗口，重写成画布版：贝塞尔手臂、虚拟鼠标、44 键高亮"),
]

SKIP_DIRS = {"__pycache__", ".venv", "venv", ".git", ".idea", "__MACOSX", "build", "dist"}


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


def zip_source(src_dir: Path, slug: str) -> Path | None:
    if not src_dir.exists():
        return None
    dst = ROOT / "media" / "sources" / slug / f"{slug}.zip"
    dst.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in src_dir.rglob("*"):
            if any(part in SKIP_DIRS for part in p.parts):
                continue
            if p.is_file():
                zf.write(p, p.relative_to(src_dir).as_posix())
    return dst


def main() -> int:
    dry = "--dry-run" in sys.argv
    # ONLY=tetris-fall,box-home 可以只处理指定的几个 key，避免顺手重刷已有的 30 款封面
    only = {s.strip() for s in os.environ.get("ONLY", "").split(",") if s.strip()}
    done, skipped = [], []
    for slug, title, author, cat_name, key, subtitle, src_name, note in ITEMS:
        if only and key not in only:
            continue
        if key == "lumen" and not os.environ.get("ALLOW_LUMEN"):
            skipped.append((title, "网页版还没跑通，暂时保持原状"))
            continue
        if not (ROOT / "media" / "web" / key / "index.html").exists():
            skipped.append((title, f"没有 media/web/{key}"))
            continue

        cat, _ = Category.objects.get_or_create(name=cat_name,
                                                defaults={"slug": cat_name, "order": 50})
        game = Game.objects.filter(slug=slug).first()
        created = game is None
        if dry:
            print(f"[dry] {'新建' if created else '更新'} {title:<14} web={key}")
            done.append(title)
            continue

        if created:
            game = Game(slug=slug, title=title)

        # 只留网页版入口；原来的 exe 记录不再发布
        game.title = title
        game.category = cat
        game.developer = author
        game.summary = subtitle
        game.web_url = f"/media/web/{key}/index.html"
        game.tech = "Python · Pygame · WebAssembly"
        game.build_file = ""
        game.download_url = ""
        game.is_published = True
        game.triaged = True
        game.triage_note = note
        if not game.tags:
            game.tags = "学生作品,2026-12"

        cover = ROOT / "media" / "covers" / f"{slug}.png"
        if not crop_16_10(ROOT / ".tmp-cdp" / f"shot-{key}.png", cover):
            subprocess.run([sys.executable, str(ROOT / "scripts" / "make-cover.py"),
                            "--title", title, "--subtitle", subtitle, "--author", author,
                            "--out", str(cover)], check=False)
        if cover.exists():
            game.cover.name = f"covers/{slug}.png"

        if not game.source_file:
            zipped = zip_source(ROOT / "games" / src_name, slug)
            if zipped:
                game.source_file.name = zipped.relative_to(ROOT / "media").as_posix()

        game.save()
        done.append(title)
        print(f"{'新建' if created else '更新'} {title:<14} {author:<6} {game.get_delivery_display()}")

    for title, why in skipped:
        print(f"跳过 {title}：{why}")
    print(f"\n完成 {len(done)} 款，跳过 {len(skipped)} 款")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
