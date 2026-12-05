"""把桌面游戏打包成 exe（Python 3.10 环境：.venv-build）。

和「源码 + 启动.bat」的区别：同学双击就能玩，不用装 Python。

三个约定：
    1. 每个游戏输出到 games_exe/<中文名>/，里面只有 <中文名>.exe + 素材目录 + 运行说明.txt
    2. 素材不塞进 exe：用 --runtime-hook 让程序启动时 chdir 到 exe 所在目录，
       再按游戏自己的习惯找素材（已经分好目录的保持原样，散在根目录的才新建 media/）
    3. 有些游戏用 __file__ 定位素材/存档，冻结后 __file__ 指向临时解包目录，
       这类要打一行小补丁改成 sys.executable 所在目录（见 PATCHES）

用法：
    .venv-build\\Scripts\\python.exe scripts/build-exe.py            # 全部
    .venv-build\\Scripts\\python.exe scripts/build-exe.py naiwa      # 指定一个
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAMES_DIR = ROOT / "games"
OUT_DIR = ROOT / "games_exe"
WORK = ROOT / ".build-exe"
HOOK = WORK / "hook_chdir.py"

CONSOLE = False  # --console 时保留黑窗口，用来查看报错
SKIP_DIRS = {"__pycache__", ".idea", ".vscode", ".git"}
SKIP_NAMES = {".gitignore", "environment.yml", "run_windows.bat", "setup_windows_conda.bat"}

# 每个游戏：入口、中文名、要随 exe 一起放的素材、工作目录（相对 exe）、代码补丁
GAMES = [
    {
        "key": "snoopy", "name": "史努比乐园", "ascii": "SnoopyJoyland",
        "src": "翁佳芝_299820260028/299820260028翁佳芝", "entry": "wjz3.py",
        "assets": [], "workdir": ".",
    },
    {
        "key": "magicfruit", "name": "梦幻切水果", "ascii": "MagicFruit",
        "src": "揭丽萍_299820260025/299820260025揭丽萍", "entry": "gravity_painter_pro.py",
        "assets": [], "workdir": ".",
    },
    {
        "key": "naiwa", "name": "奶蛙大冒险", "ascii": "NaiwaAdventure",
        "src": "林成恩_299820260046/nightfall_naiwa", "entry": "main.py",
        "assets": ["media"], "workdir": ".",
        "patches": [
            ("naiwa.py",
             "HERE = os.path.dirname(os.path.abspath(__file__))",
             "import sys as _sys_frozen  # 冻结后 __file__ 在临时解包目录，改用 exe 所在目录\n"
             "HERE = (os.path.dirname(os.path.abspath(_sys_frozen.executable))\n"
             "        if getattr(_sys_frozen, \"frozen\", False)\n"
             "        else os.path.dirname(os.path.abspath(__file__)))"),
        ],
    },
    {
        "key": "lumen", "name": "荧渊灯尾", "ascii": "LumenDrift",
        "src": "姚浩_299820260060/python_homework11", "entry": "main.py",
        "assets": ["save_data.json"], "workdir": ".",
        "patches": [
            ("lumen/config.py",
             "ROOT = Path(__file__).resolve().parent.parent",
             "import sys as _sys_frozen  # 存档要落在 exe 旁边，不能落在临时解包目录\n"
             "ROOT = (Path(_sys_frozen.executable).resolve().parent\n"
             "        if getattr(_sys_frozen, \"frozen\", False)\n"
             "        else Path(__file__).resolve().parent.parent)"),
        ],
    },
    {
        "key": "vkeyboard", "name": "虚拟键盘", "ascii": "VirtualKeyboard",
        "src": "余少烜_299820260038/299820260038_余少烜", "entry": "jp.py",
        "assets": [], "workdir": ".",
    },
    {
        "key": "nailong", "name": "奶龙粉粉键盘", "ascii": "NailongKeyboard",
        "src": "徐燃_299820260044", "entry": "299820260044徐燃作业2键盘.py",
        "assets": [], "workdir": ".",
    },
    {
        "key": "desktoppet", "name": "桌面宠物", "ascii": "DesktopPet",
        "src": "柯荣斌_299820260048", "entry": "krb1/desktop_pet.py",
        "assets": ["krb1/img"], "workdir": "krb1",
    },
    {
        # 上一批就上架的 PyQt5 桌宠，老 exe 启动会弹 Error，这里按同一套流程重打
        "key": "mysterypet", "name": "神秘桌宠", "ascii": "MysteryPet",
        "src": "神秘桌宠", "entry": "ran.py",
        "assets": ["Ya1.mp3", "Ya2.mp3"], "workdir": ".",
    },
    # ---------------------------------------------------- 11-24 新批次：转网页版失败
    {
        # pygame.mixer.pre_init 在 set_mode 之前，pygbag 里拿不到显示设备
        "key": "huazhijie", "name": "花之结界", "ascii": "FlowerBarrier",
        "src": "余嘉韦_299820260047/299820260047_余嘉韦", "entry": "yjw.py",
        "assets": ["media"], "workdir": ".",
    },
    {
        # 用了 pygbag 没打包的 wave 模块
        "key": "xingguo", "name": "星果大冒险", "ascii": "StarFruit",
        "src": "刘宇彤_299820260020/299820260020刘宇彤", "entry": "6.py",
        "assets": [], "workdir": ".",
    },
    {
        # pathlib 在 wasm 里拿到 None 路径
        "key": "skyrogue", "name": "天空游侠", "ascii": "SkyRogue",
        "src": "唐伟轩_299820260058/299820260058_唐伟轩/SKY ROGUE", "entry": "main.py",
        "assets": ["media"], "workdir": ".",
    },
    {
        # 加载时卡住（内部同步循环）
        "key": "flappy", "name": "像素小鸟", "ascii": "PixelBird",
        "src": "张桃桃_299820260008/299820260008张桃桃", "entry": "Game.py",
        "assets": ["resources"], "workdir": ".",
    },
    {
        # async 化后闭包里的 all_sprites 找不到
        "key": "gongjian", "name": "弓箭手大作战", "ascii": "ArcherBattle",
        "src": "彭涛_299820260054/JAVA作业", "entry": "JAVA.py",
        "assets": [], "workdir": ".",
        "patches": [
            # 学生把一堆精灵组定义在 run_game() 里，但 Enemy.update() 等类方法
            # 当全局用，敌人一放箭就 NameError。加一行 global 让这些组落到模块级。
            ("JAVA.py",
             "def run_game():",
             "def run_game():\n"
             "    global all_sprites, arrow_group, enemy_arrow_group, enemy_group, item_group, particle_group"),
        ],
    },
    {
        # 加载时卡住
        "key": "zwdzjs", "name": "植物大战僵尸", "ascii": "PlantsVsZombies",
        "src": "林清雯_299820260009/299820260009林清雯/zwdzjs", "entry": "main.py",
        "assets": ["assets"], "workdir": ".",
        "patches": [
            ("main.py",
             'ASSET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")',
             'ASSET_DIR = os.path.join(\n'
             '    os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False)\n'
             '    else os.path.dirname(os.path.abspath(__file__)),\n'
             '    "assets")'),
        ],
    },
    {
        # 用 __file__ 找 cat.png，冻结后要指向 exe 目录
        "key": "pixelcat", "name": "像素猫", "ascii": "PixelCat",
        "src": "翁庭城_299820260061/demo", "entry": "main.py",
        "assets": ["299820260061翁庭城"], "workdir": "299820260061翁庭城",
        "patches": [
            ("main.py",
             "path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cat.png')",
             "path = ('cat.png' if os.path.exists('cat.png')\n"
             "            else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cat.png'))"),
        ],
    },
    {
        # 素材在上级 media/，代码按裸文件名加载，所以工作目录设成 media
        "key": "dahai", "name": "深海大鱼", "ascii": "DeepSeaFish",
        "src": "陈宏毅_299820260059/299820260059陈宏毅", "entry": "ran.py/main.py",
        "assets": ["media"], "workdir": "media",
    },
    {
        # 11-24 新批次：tkinter 写的布丁狗配色键盘
        "key": "puding", "name": "布丁狗键盘", "ascii": "PuddingKeyboard",
        "src": "林晓婷_299820260007", "entry": "js.py",
        "assets": [], "workdir": ".",
    },
    {
        # 11-24 新批次：五合一小游戏合集，五个小游戏各有一套同步循环，
        # 逐个 async 化风险高（改坏一个就整包崩），直接出 exe
        "key": "wuheyi", "name": "五合一合集", "ascii": "FiveInOne",
        "src": "赵依婷_299820260012/299820260012-赵依婷", "entry": "ting.py",
        "assets": [], "workdir": ".",
    },
]

README = """「{name}」 桌面版
============================================================

双击「{exe}」就能玩，不需要安装 Python，也不用联网。

文件说明
------------------------------------------------------------
{exe}
    游戏本体（已包含运行环境）。
{assets_note}
常见问题
------------------------------------------------------------
· 杀毒软件报“未知程序”？
  这是 PyInstaller 打包的程序常见的误报，选择“仍要运行”即可。

· 想发到别的电脑？
  把整个「{name}」文件夹一起复制过去，不要只拷 exe ——
  素材文件在同一个文件夹里，缺了会打不开。

· 窗口一闪就没了？
  说明程序启动时报错了，把报错内容截图给老师。
"""


def log(msg: str) -> None:
    print(msg, flush=True)


def fresh_dir(path: Path) -> Path:
    """拿到一个可以往里写的目录。

    Windows 上偶尔会出现「目录内容已清空但 rmdir 仍报拒绝访问」（杀软/索引器/
    残留句柄都可能）。这时把老目录改个名让路，用新目录继续，别让整次构建卡死。
    """
    if not path.exists():
        path.mkdir(parents=True, exist_ok=True)
        return path
    shutil.rmtree(path, ignore_errors=True)
    if not path.exists():
        path.mkdir(parents=True, exist_ok=True)
        return path
    stale = path.with_name(f"{path.name}-stale-{int(time.time())}")
    try:
        path.rename(stale)
    except OSError:
        stale = path.with_name(f"{path.name}-{int(time.time())}")
    path.mkdir(parents=True, exist_ok=True)
    log(f"    注意：旧目录被占用，已让路到 {stale.name}")
    return path


def stage(item: dict) -> tuple[Path, Path]:
    """把源码复制到暂存目录，并应用补丁。返回 (暂存目录, 入口文件)。"""
    src = GAMES_DIR / item["src"]
    dst = fresh_dir(WORK / item["key"] / "src")
    for old in dst.iterdir():
        if old.is_dir():
            shutil.rmtree(old, ignore_errors=True)
        else:
            old.unlink(missing_ok=True)
    shutil.copytree(
        src, dst,
        ignore=shutil.ignore_patterns(*SKIP_DIRS, *_prefix_patterns()),
        dirs_exist_ok=True,
    )
    for junk in SKIP_NAMES:
        for p in dst.rglob(junk):
            p.unlink(missing_ok=True)

    for rel, old, new in item.get("patches", []):
        path = dst / rel
        text = path.read_text(encoding="utf-8")
        if old not in text:
            raise SystemExit(f"补丁没命中：{item['key']}/{rel} —— 源码可能改过，请人工确认")
        path.write_text(text.replace(old, new, 1), encoding="utf-8")
        log(f"    补丁 {rel}: 冻结后按 exe 所在目录找文件")

    entry = dst / item["entry"]
    if not entry.exists():
        raise SystemExit(f"入口不存在：{entry}")
    return dst, entry


def _prefix_patterns() -> list[str]:
    """macOS 压缩包带出来的 ._xxx 影子文件和资源叉目录。"""
    return ["._*", "__MACOSX"]


def write_hook(workdir: str) -> None:
    HOOK.parent.mkdir(parents=True, exist_ok=True)
    HOOK.write_text(
        "import os, sys\n"
        "if getattr(sys, 'frozen', False):\n"
        "    base = os.path.dirname(os.path.abspath(sys.executable))\n"
        f"    target = os.path.join(base, r'{workdir}')\n"
        "    if os.path.isdir(target):\n"
        "        os.chdir(target)\n",
        encoding="utf-8",
    )


def build(item: dict) -> bool:
    name, ascii_name = item["name"], item["ascii"]
    log(f"\n=== {name}（{ascii_name}）")
    src_dir, entry = stage(item)
    write_hook(item["workdir"])

    dist = WORK / item["key"] / "dist"
    build_dir = WORK / item["key"] / "build"
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onedir",
        "--console" if CONSOLE else "--noconsole",
        "--name", ascii_name,
        "--distpath", str(dist),
        "--workpath", str(build_dir),
        "--specpath", str(build_dir),
        "--runtime-hook", str(HOOK),
        "--paths", str(src_dir),
        str(entry),
    ]
    log("    PyInstaller 打包中…")
    result = subprocess.run(cmd, cwd=str(src_dir), capture_output=True, text=True, encoding="utf-8", errors="replace")
    exe_src = dist / ascii_name / f"{ascii_name}.exe"
    if not exe_src.exists():
        log("    打包失败，最后 20 行输出：")
        tail = (result.stdout or "")[-2000:] + (result.stderr or "")[-2000:]
        for line in tail.splitlines()[-20:]:
            log("      " + line)
        return False

    # onedir：把整个产物目录搬过来（exe + _internal），exe 再改成中文名
    out = fresh_dir(OUT_DIR / name)
    shutil.copytree(dist / ascii_name, out, dirs_exist_ok=True)
    (out / f"{ascii_name}.exe").rename(out / f"{name}.exe")

    for asset in item["assets"]:
        s = GAMES_DIR / item["src"] / asset
        if not s.exists():
            log(f"    素材缺失：{asset}")
            continue
        t = out / asset
        t.parent.mkdir(parents=True, exist_ok=True)
        if s.is_dir():
            shutil.copytree(s, t, ignore=shutil.ignore_patterns(*SKIP_DIRS, *_prefix_patterns()))
        else:
            shutil.copy2(s, t)

    assets_note = (
        "素材文件夹（图片、音效等）\n    和 exe 放在一起，不要删、不要单独挪走。"
        if item["assets"] else "（这个游戏没有外部素材，只有 exe 一个文件。）"
    )
    (out / "运行说明.txt").write_text(
        README.format(name=name, exe=f"{name}.exe", assets_note=assets_note),
        encoding="utf-8",
    )
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file()) / 1024 / 1024
    log(f"    完成：games_exe/{name}/  共 {size:.1f} MB")
    return True


def main() -> int:
    args = sys.argv[1:]
    global CONSOLE
    CONSOLE = "--console" in args
    only = {a for a in args if not a.startswith("--")}
    OUT_DIR.mkdir(exist_ok=True)
    ok, failed = [], []
    for item in GAMES:
        if only and item["key"] not in only:
            continue
        try:
            (ok if build(item) else failed).append(item["name"])
        except SystemExit as exc:
            log(f"    跳过：{exc}")
            failed.append(item["name"])
    log("\n成功：" + ("、".join(ok) or "无"))
    if failed:
        log("失败：" + "、".join(failed))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
