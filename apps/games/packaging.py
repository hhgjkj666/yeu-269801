"""源码下载：把老师上传的源码 zip 再加工一次，附上一键启动脚本。

学生下载到的压缩包里是「完整源码 + 素材 + 启动.bat」：

    ├── main.py
    ├── assets/...            （图片、音效、字体等，原样保留）
    ├── 启动.bat               ← 双击运行，里面就是 python main.py
    └── 运行说明.txt

为什么不在网页里直接调用本机 Python：浏览器沙箱不允许网页启动进程，
否则任何网站都能在你电脑上执行任意代码。所以做成「下载 → 双击 bat」。
"""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import PurePosixPath

MAX_ZIP_BYTES = 40 * 1024 * 1024        # 超过 40MB 的源码包不再加工，直接给原文件
MAX_UNCOMPRESSED = 200 * 1024 * 1024    # 解压后总量上限，防 zip 炸弹
MAX_FILES = 2000

LAUNCHER_BAT = "启动.bat"
LAUNCHER_README = "运行说明.txt"
LAUNCHER_FILES = {LAUNCHER_BAT, LAUNCHER_README}

SKIP_DIR_NAMES = {"__macosx", "__pycache__", ".git", ".venv", "venv", "node_modules", ".idea"}
SKIP_SUFFIXES = {".pyc", ".pyo"}
WINDOWS_ILLEGAL = re.compile(r'[<>:"|?*\x00-\x1f]')


class SourceTooLarge(Exception):
    """源码包太大或不是 zip，调用方应回退为直接下载原文件。"""


BAT_TEMPLATE = """@echo off
rem ============================================================
rem  GameHub launcher
rem  entry: __ENTRY__
rem  Double-click this file to start the game.
rem  See 运行说明.txt for details (Chinese).
rem ============================================================
setlocal
cd /d "%~dp0"
__CD_ENTRY__

where python >nul 2>nul
if %errorlevel%==0 (
    python "__ENTRY_FILE__"
    if not errorlevel 1 goto done
)

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 "__ENTRY_FILE__"
    if not errorlevel 1 goto done
)

echo.
echo Python 3 was not found, or the game failed to start with it.
echo Install Python 3 from https://www.python.org/downloads/
echo Tick "Add Python to PATH" during setup, then run this file again.
pause
exit /b 1

:done
exit /b 0
"""

README_TEMPLATE = """「__TITLE__」 源码包
============================================================

这个压缩包里是游戏的完整源代码，以及运行需要的图片、音效等素材。
不需要任何开发工具，按下面做就能玩。

Windows
------------------------------------------------------------
1. 把压缩包整个解压到一个文件夹（不要直接在压缩包里双击）
2. 双击「启动.bat」
   - 脚本会先用 PATH 里的 python，不行再试 py -3，然后运行 __ENTRY__
   - 如果提示没有 Python，按窗口里的网址装一个（勾选 Add Python to PATH）
   - 如果提示 No module named 'xxx'，说明缺依赖，在窗口里执行（把 xxx 换成报错里的名字）：
         python -m pip install xxx

装了多个 Python 怎么办
------------------------------------------------------------
如果电脑上有好几个 Python（比如 3.8 / 3.13），默认那个可能没装游戏依赖。
用「手动运行」的方式指定解释器路径即可，例如：

    C:\\Users\\你\\AppData\\Local\\Programs\\Python\\Python310\\python.exe __ENTRY_REL__

不知道自己装在哪：在开始菜单搜「Python」，右键 →「打开文件所在位置」。

macOS / Linux
------------------------------------------------------------
在终端里进入这个文件夹，执行：

    cd "__ENTRY_DIR__"    （入口在子目录时）
    python3 __ENTRY_FILE__

手动运行（Windows 也一样）
------------------------------------------------------------
在文件夹里按住 Shift 右键 →「在此处打开 PowerShell 窗口」，执行：

    python __ENTRY_REL__

常见问题
------------------------------------------------------------
* 窗口一闪而过：改用上面的「手动运行」，就能看到完整报错。
* 提示「不是有效的 Win32 程序」：压缩包没解压完整，重新解压一次。
* 游戏里没有声音/图片：确认解压时没有漏掉 assets 之类的素材目录。
* 想改代码：用 VS Code / PyCharm 打开这个文件夹即可。

说明：源码由同学投稿，运行前请确认来源可信。
"""


def _is_safe_name(name: str) -> bool:
    """挡掉 zip 里的路径穿越、绝对路径和 Windows 非法字符。"""
    if not name or name.startswith("/") or name.startswith("\\"):
        return False
    if re.match(r"^[a-zA-Z]:", name):
        return False
    parts = PurePosixPath(name.replace("\\", "/")).parts
    if any(part == ".." for part in parts):
        return False
    return not WINDOWS_ILLEGAL.search(name)


def _should_skip(name: str) -> bool:
    parts = [part.lower() for part in PurePosixPath(name.replace("\\", "/")).parts]
    if not parts:
        return True
    if parts[-1] in {item.lower() for item in LAUNCHER_FILES}:
        return True  # 覆盖作者自己放的旧启动脚本
    if any(part in SKIP_DIR_NAMES for part in parts[:-1]):
        return True
    return PurePosixPath(name).suffix.lower() in SKIP_SUFFIXES


def find_entry(names: list[str], archive: zipfile.ZipFile) -> str:
    """在 zip 的条目里推断入口文件（返回 zip 内路径，找不到返回空串）。"""
    candidates = [
        name for name in names
        if name.lower().endswith(".py") and _is_safe_name(name) and not _should_skip(name)
    ]
    if not candidates:
        return ""

    def depth(name: str) -> int:
        return len(PurePosixPath(name).parts)

    mains = [name for name in candidates if PurePosixPath(name).name.lower() == "main.py"]
    if mains:
        return min(mains, key=depth)

    best, best_score = "", -1
    for name in candidates:
        score = 0
        try:
            with archive.open(name) as handle:
                text = handle.read(200_000).decode("utf-8", "ignore")
        except (KeyError, OSError, zipfile.BadZipFile):
            continue
        if "pygame" in text:
            score += 50
        if "__name__" in text and "__main__" in text:
            score += 10
        score -= depth(name) * 3
        if score > best_score:
            best, best_score = name, score
    return best


def _crlf(text: str) -> str:
    """bat 文件必须是 CRLF，纯 LF 会让 cmd 按错误偏移解析（表现为命令被吃掉几个字符）。"""
    return text.replace("\r\n", "\n").replace("\n", "\r\n")


def _render_bat(title: str, entry: str) -> str:
    """生成启动脚本。文件内容保持纯 ASCII —— cmd 在中文 + 代码页切换时会错位。"""
    entry_path = PurePosixPath(entry)
    entry_dir = str(entry_path.parent)
    if entry_dir in ("", "."):
        cd_line = "rem entry file is in this folder"
    else:
        cd_line = f'cd "{entry_dir}"'
    return (
        BAT_TEMPLATE
        .replace("__ENTRY__", entry)
        .replace("__CD_ENTRY__", cd_line)
        .replace("__ENTRY_FILE__", entry_path.name)
    )


def _render_readme(title: str, entry: str) -> str:
    entry_path = PurePosixPath(entry)
    entry_dir = str(entry_path.parent)
    if entry_dir in ("", "."):
        entry_dir = "."
    return (
        README_TEMPLATE
        .replace("__TITLE__", title)
        .replace("__ENTRY_REL__", entry)
        .replace("__ENTRY_FILE__", entry_path.name)
        .replace("__ENTRY_DIR__", entry_dir)
    )


def build_runnable_zip(source_file, title: str) -> io.BytesIO:
    """读入原始源码包，附上一键启动脚本后返回新的 zip。

    出错（太大、不是 zip、文件太多）时抛 SourceTooLarge，调用方回退到原文件。
    """
    with source_file.open("rb") as handle:
        raw = handle.read(MAX_ZIP_BYTES + 1)
    if len(raw) > MAX_ZIP_BYTES:
        raise SourceTooLarge("源码包超过 40MB")

    try:
        source = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise SourceTooLarge("不是有效的 zip 文件") from exc

    infos = [info for info in source.infolist() if not info.is_dir()]
    if len(infos) > MAX_FILES:
        raise SourceTooLarge("文件数量过多")
    if sum(info.file_size for info in infos) > MAX_UNCOMPRESSED:
        raise SourceTooLarge("解压后体积过大")

    names = [info.filename for info in infos]
    entry = find_entry(names, source)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as target:
        for info in infos:
            name = info.filename
            if not _is_safe_name(name) or _should_skip(name):
                continue
            try:
                payload = source.read(info)
            except (KeyError, OSError, zipfile.BadZipFile):
                continue
            target.writestr(name, payload)

        if entry:
            target.writestr(LAUNCHER_BAT, _crlf(_render_bat(title, entry)))
            target.writestr(LAUNCHER_README, _crlf(_render_readme(title, entry)))

    source.close()
    buffer.seek(0)
    return buffer
