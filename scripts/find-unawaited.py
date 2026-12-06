"""静态体检：找出「定义了 async 函数、却当普通函数直接调用」的入口。

背景：pygbag 要求主循环是协程。批量把同步循环改成 async 时，如果只把
`def run` 改成 `async def run`，而调用处还是 `game.run()`，就会得到一个
从未 await 的协程对象——pygame 一帧都不会画，页面永远黑屏，控制台只留一句
`RuntimeWarning: coroutine 'Game.run' was never awaited`。

用法：
  python scripts/find-unawaited.py            # 扫 media/web/*.apk 里的 assets/*.py
  python scripts/find-unawaited.py --fix      # 顺手改成 asyncio.run(...)
"""

from __future__ import annotations

import ast
import io
import sys
import zipfile
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "media" / "web"

MODULE_LEVEL_MAIN = "__main__"


def async_names(tree: ast.AST):
    """收集模块里所有 async 函数名 / async 方法名（小写比较用）。"""
    funcs, methods = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.AsyncFunctionDef):
            funcs.add(node.name)
        elif isinstance(node, ast.FunctionDef):
            pass
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, ast.AsyncFunctionDef):
                    methods.add(item.name)
    return funcs, methods


class Finder(ast.NodeVisitor):
    # 会「消费掉」一个协程的调用：参数里的协程不需要 await
    CONSUMERS = {"ensure_future", "create_task", "gather", "wait_for", "run_until_complete"}

    def __init__(self, funcs: set[str], methods: set[str]):
        self.funcs = funcs
        self.methods = methods
        self.hits: list[tuple[int, str]] = []
        self._in_await = 0

    def visit_Await(self, node: ast.Await):
        self._in_await += 1
        self.generic_visit(node)
        self._in_await -= 1

    @staticmethod
    def _is_asyncio_run(fn: ast.expr) -> bool:
        """asyncio.run(main()) / anyio.run(main()) 这种才算消费协程。"""
        return (
            isinstance(fn, ast.Attribute)
            and fn.attr == "run"
            and isinstance(fn.value, ast.Name)
            and fn.value.id in {"asyncio", "anyio", "uvloop"}
        )

    def visit_Call(self, node: ast.Call):
        fn = node.func
        if self._is_asyncio_run(fn) or (
            isinstance(fn, ast.Attribute) and fn.attr in self.CONSUMERS
        ):
            self._in_await += 1
            for arg in node.args:
                self.visit(arg)
            self._in_await -= 1
            for kw in node.keywords:
                self.visit(kw.value)
            return

        if not self._in_await:
            name = None
            if isinstance(fn, ast.Name) and fn.id in self.funcs:
                name = fn.id
            elif isinstance(fn, ast.Attribute) and fn.attr in self.methods:
                name = "." + fn.attr
            if name:
                self.hits.append((node.lineno, name))
        self.generic_visit(node)


def check_source(text: str) -> list[tuple[int, str]]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    funcs, methods = async_names(tree)
    if not funcs and not methods:
        return []
    finder = Finder(funcs, methods)
    finder.visit(tree)
    return finder.hits


def fix_source(text: str, hits: list[tuple[int, str]]) -> str:
    """把最靠后的那次「丢协程」调用包进 asyncio.run(...)。

    只处理最简单也最常见的形态：`<expr>.run()` 独占一行。
    """
    lines = text.splitlines(keepends=True)
    changed = False
    for lineno, name in sorted(hits, reverse=True):
        raw = lines[lineno - 1]
        stripped = raw.strip()
        if name.startswith(".") and stripped.endswith(name + "()"):
            indent = raw[: len(raw) - len(raw.lstrip())]
            call = stripped  # 已经是完整的 "x.run()"
            lines[lineno - 1] = f"{indent}asyncio.run({call})\n"
            changed = True
    return "".join(lines) if changed else text


def main() -> int:
    fix = "--fix" in sys.argv
    apks = sorted(WEB.glob("*/*.apk"))
    problems = 0
    pending: list[tuple[Path, str, str]] = []

    # 先把所有要改的内容算出来，关掉 zip 句柄之后再落盘。
    # 边读边替换会让已打开的包句柄读到新文件的不同偏移，报 BadZipFile（CRC 错）。
    for apk in apks:
        name = apk.parent.name
        with zipfile.ZipFile(apk) as zf:
            for entry in [n for n in zf.namelist() if re_py(n)]:
                text = zf.read(entry).decode("utf-8", errors="replace")
                hits = check_source(text)
                if not hits:
                    continue
                problems += 1
                where = ", ".join(f"L{ln}:{fn}" for ln, fn in hits)
                print(f"⚠️  {name}:{entry}  可能丢协程 -> {where}")
                if not fix:
                    continue
                new = fix_source(text, hits)
                if new == text:
                    print("    自动修不了，需要手工看")
                    continue
                pending.append((apk, entry, new))

    for apk, entry, new in pending:
        rewrite(apk, entry, new)
        print(f"✅ {apk.parent.name}:{entry} 已改为 asyncio.run(...)")

    print(f"\n扫描 {len(apks)} 个包，可疑 {problems} 处，修复 {len(pending)} 处")
    return 0


def re_py(n: str) -> bool:
    return n.endswith(".py") and "/assets/" in "/" + n


def rewrite(apk: Path, entry: str, new_text: str) -> None:
    """重写 zip 里的单个条目（保留其它条目不动）。

    注意：Windows 上 `os.replace` 偶尔会因为杀软/索引器短暂占用返回 WinError 5，
    所以退化成「原地覆盖 + 删临时文件」，而不是直接依赖原子替换。
    """
    import shutil
    import time

    tmp = apk.with_suffix(".tmp")
    with zipfile.ZipFile(apk) as src, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == entry:
                data = new_text.encode("utf-8")
            dst.writestr(item, data)

    for attempt in range(6):
        try:
            tmp.replace(apk)
            return
        except PermissionError:
            time.sleep(0.5 * (attempt + 1))

    shutil.copyfile(tmp, apk)
    tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
