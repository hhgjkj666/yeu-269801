"""把 pygame 的同步主循环改成 pygbag 能跑的 async 版本。

为什么必须改：浏览器里只有一个线程，同步的 `while ...: clock.tick(60)` 会一直占着
JS 主线程，页面直接卡死。pygbag 要求每帧 `await asyncio.sleep(0)` 把控制权还给浏览器。

三种常见写法，对应三个开关：

  1) 模块级循环（顶格的 while）        --wrap-module-loop
  2) 循环在 def main() 里              --main-async        （默认）
  3) 循环在类方法里（如 Game.run）      --method-async run  （可写多个）

共同动作：在 `clock.tick(...)` 那一行后面插一行 `await asyncio.sleep(0)`，
并保证文件顶部有 `import asyncio`。

只做最小的行级改动，不重排代码、不删注释；改了哪些行会打印出来。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

TICK = re.compile(r"^(\s*)(.*\bclock\.tick\s*\(.*)$")
WHILE_TOP = re.compile(r"^while\b")
MAIN_DEF = re.compile(r"^def\s+main\s*\(")
AWAKEN = "await asyncio.sleep(0)"


def ensure_import(lines: list[str]) -> list[str]:
    text = "".join(lines)
    if re.search(r"^import\s+asyncio\b", text, re.M) or re.search(r"^import\s+.*\basyncio\b", text, re.M):
        return lines
    # 插在最后一个顶层 import 后面，保证前面的 shebang/注释不动
    last = -1
    for i, line in enumerate(lines[:120]):
        if re.match(r"^(import|from)\s", line):
            last = i
    insert_at = last + 1 if last >= 0 else 0
    return lines[:insert_at] + ["import asyncio\n"] + lines[insert_at:]


def assigned_names(text: str, only_top_level: bool = False) -> set[str]:
    """收集一段代码里被赋值的变量名，支持 a, b = 0, 0 这种元组赋值。"""
    names: set[str] = set()
    # 注意：这里不能用 \s（会把换行也吃进去，导致跨行匹配、漏掉变量）
    pattern = re.compile(
        r"^([ \t]*)([A-Za-z_][\w \t,]*?)\s*(?::[^=\n]+)?\s*(?:\+=|-=|\*=|//=|=(?!=))", re.M
    )
    for m in pattern.finditer(text):
        if only_top_level and m.group(1) != "":
            continue
        for part in m.group(2).split(","):
            name = part.strip()
            if re.fullmatch(r"[A-Za-z_]\w*", name):
                names.add(name)
    for m in re.finditer(r"^\s*for\s+([A-Za-z_]\w*)\s+in", text, re.M):
        names.add(m.group(1))
    return names


def add_await_after_tick(lines: list[str], only_indent: str | None = None) -> tuple[list[str], int]:
    out, hits = [], 0
    for line in lines:
        out.append(line)
        m = TICK.match(line)
        if not m:
            continue
        indent = m.group(1)
        if only_indent is not None and indent != only_indent:
            continue
        # 已经有 await 就不再重复插入
        if out and AWAKEN in out[-1]:
            continue
        out.append(f"{indent}{AWAKEN}\n")
        hits += 1
    return out, hits


def wrap_module_loop(lines: list[str]) -> tuple[list[str], str | None]:
    """把顶格的 while 循环（连同它后面的收尾代码）包进 async def，最后 asyncio.run 它。

    注意：pygbag 会把 asyncio.run 改成「只调度、不阻塞」，所以 asyncio.run 之后的
    任何模块级语句都会立刻执行。游戏循环后面常见的 pygame.quit() 如果留在外面，
    会马上把 display 关掉，循环第一帧就 pygame.error: video system not initialized。
    因此这里把循环到文件末尾整段都吞进协程。
    """
    start = None
    for i, line in enumerate(lines):
        if WHILE_TOP.match(line):
            start = i
            break
    if start is None:
        return lines, None

    end = len(lines)
    body = lines[start:end]
    # 循环里改了外面定义的变量（比如 running = False、mouse_x 只在 if 分支里赋值）时，
    # 包成函数后它们会变成局部变量，第一帧读就 UnboundLocalError。
    # 所以：只要这个名字在循环之前是模块级变量、循环体内任何缩进层级赋过值，就声明 global，
    # 这样写和原来是等价的语义。
    before = "".join(lines[:start])
    inside = "".join(body)
    outer_names = assigned_names(before, only_top_level=True)
    inner_names = assigned_names(inside)
    shared = sorted(outer_names & inner_names)

    wrapped = ["\nasync def _pygbag_loop():\n"]
    if shared:
        wrapped.append("    global " + ", ".join(shared) + "\n")
    wrapped += ["    " + ln if ln.strip() else ln for ln in body]
    wrapped.append("\n\nasyncio.run(_pygbag_loop())\n")
    result = lines[:start] + wrapped + lines[end:]
    result, hits = add_await_after_tick(result)
    return result, f"模块级 while（第 {start + 1} 行起）包成 async，插入 {hits} 处 await"


def main_async(lines: list[str]) -> tuple[list[str], str | None]:
    info = None
    for i, line in enumerate(lines):
        if MAIN_DEF.match(line):
            lines[i] = line.replace("def main(", "async def main(", 1)
            info = f"第 {i + 1} 行 def main -> async def main"
            break
    if info is None:
        return lines, None

    # 顶层调用 main() 改成 asyncio.run(main())，并挪到文件末尾：
    # pygbag 的 asyncio.run 只调度不阻塞，留在原地的话后面的语句会立刻执行
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        # 干掉 if __name__ == "__main__": 块里的 main()（块本身留着，里面换掉）
        if re.match(r"^\s*main\(\s*\)\s*$", line):
            indent = len(line) - len(line.lstrip())
            if indent:
                out.append(" " * indent + "asyncio.run(main())\n")
                info += f"；第 {i + 1} 行 main() -> asyncio.run(main())"
            i += 1
            continue
        # async 化之后游戏里常见的「重开」写法 return main() 要改成 await
        if re.match(r"^\s*return\s+main\(\s*\)\s*$", line):
            out.append(line.replace("return main()", "return await main()"))
            info += f"；第 {i + 1} 行 return main() -> return await main()"
            i += 1
            continue
        out.append(line)
        i += 1
    lines = out
    if "asyncio.run(main())" not in "".join(lines):
        lines.append("\nasyncio.run(main())\n")

    lines, hits = add_await_after_tick(lines)
    return lines, info + f"；插入 {hits} 处 await"


def method_async(lines: list[str], name: str) -> tuple[list[str], str | None]:
    info = None
    for i, line in enumerate(lines):
        if re.match(rf"^\s*def\s+{re.escape(name)}\s*\(", line):
            lines[i] = re.sub(rf"def\s+{re.escape(name)}\s*\(", f"async def {name}(", line, count=1)
            info = f"第 {i + 1} 行 def {name} -> async def {name}"
            break
    if info is None:
        return lines, None

    # 调用点：X().run() / self.game.run() 之类，在模块级就包 asyncio.run
    for i, line in enumerate(lines):
        if re.match(rf"^\S.*\.{re.escape(name)}\(\s*\)\s*$", line):
            lines[i] = f"asyncio.run({line.strip()})\n"
            info += f"；第 {i + 1} 行调用点包 asyncio.run"
            break

    lines, hits = add_await_after_tick(lines)
    return lines, info + f"；插入 {hits} 处 await"


def run(path: Path, mode: str, method: str | None) -> int:
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    if any("asyncio.run(" in ln for ln in lines):
        print(f"  跳过（已经 async 化）：{path.name}")
        return 0

    if mode == "auto":
        # 自动判断主循环写在哪：顶格 while → def main → 类方法 run
        for cand in ("wrap", "main", "method"):
            trial = list(lines)
            if cand == "wrap":
                out, info = wrap_module_loop(trial)
            elif cand == "main":
                out, info = main_async(trial)
            else:
                out, info = method_async(trial, "run")
            if info:
                lines, info = out, f"[auto:{cand}] " + info
                break
        else:
            info = None
    elif mode == "wrap":
        lines, info = wrap_module_loop(lines)
    elif mode == "method" and method:
        lines, info = method_async(lines, method)
    else:
        lines, info = main_async(lines)

    if not info:
        print(f"  没找到可改的主循环：{path.name}")
        return 1

    lines = ensure_import(lines)
    path.write_text("".join(lines), encoding="utf-8", newline="")
    print(f"  {path.name}: {info}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("用法: sync-to-async.py <文件> --auto | --wrap-module-loop | --main-async | --method-async <名字>")
        sys.exit(1)
    target, flag = Path(sys.argv[1]), sys.argv[2]
    method = sys.argv[3] if len(sys.argv) > 3 else None
    mode = {"--wrap-module-loop": "wrap", "--main-async": "main",
            "--method-async": "method", "--auto": "auto"}[flag]
    sys.exit(run(target, mode, method))
