# 2026-11 批次投稿分诊结果

`games/_压缩包/` 里这一批共 **12 份**投稿（另有 `召唤神龙.7z`、`神秘桌宠.7z` 是上一批的）。
全部解包到 `games/<学号_姓名>/`，用 `scripts/analyze-submissions.py` 做的静态体检，
再用无头 Chrome 逐个实测能不能在浏览器里真的跑起来。

## 结论总览

| 学生 | 游戏名 | 类型 | 网页版 | 说明 |
| --- | --- | --- | --- | --- |
| 林锐翔 299820260049 | 三界小捕手 | pygame | ✅ 已上架 | 模块级循环包成 async 即可 |
| 陈枫颖 299820260041 | 大鱼吃小鱼 | pygame | ✅ 已上架 | 素材原本在 `media/` 子目录，已挪到根目录 |
| 俞子韩 299820260040 | 老吴 | pygame | ✅ 已上架 | 直接转换通过 |
| 杨天杰 299820260042 | 彩虹钢琴 | pygame | ✅ 已上架 | `main()` 改 async |
| 黄埕智 299820260030 | 精灵大冒险 | pygame | ✅ 已上架 | `main()` 改 async |
| 翁佳芝 299820260028 | 史努比乐园 | pygame | 🗂 源码下载 | `set_mode` 报 video driver 无 display，转网页版未成功 |
| 揭丽萍 299820260025 | 梦幻切水果 | pygame | 🗂 源码下载 | 同上（用了 numpy 合成音效） |
| 林成恩 299820260046 | 奶蛙大冒险 | pygame | 🗂 源码下载 | 同上（`Game.__init__` 里才 set_mode） |
| 姚浩 299820260060 | 荧渊灯尾 | pygame | 🗂 源码下载 | 转换后浏览器线程被卡死，内部还有别的同步循环 |
| 余少烜 299820260038 | 虚拟键盘 · 虚拟鼠标 | tkinter | 🗂 源码下载 | 桌面 GUI，浏览器无运行时 |
| 徐燃 299820260044 | 奶龙粉粉键盘 | tkinter | 🗂 源码下载 | 同上（还用了 tkinter 做输入法） |
| 柯荣斌 299820260048 | 桌面宠物 | PyQt5 | 🗂 源码下载 | 同上，只能走源码/桌面版 |

## 静态体检脚本

```powershell
.\.venv\Scripts\python.exe scripts\analyze-submissions.py games          # 表格
.\.venv\Scripts\python.exe scripts\analyze-submissions.py games --json   # 机器可读
```

看的是：入口文件、import 的库、主循环是同步还是 async、字体用法、音频格式、
素材构成、总体积，最后给出「可直接编译 / 需改造 / 不可行」的判断。

## 同步循环怎么改成 async

`scripts/sync-to-async.py` 只做行级最小改动，保留原注释，三种开关对应三种写法：

```powershell
.\.venv\Scripts\python.exe scripts\sync-to-async.py 入口.py --wrap-module-loop   # 顶格 while
.\.venv\Scripts\python.exe scripts\sync-to-async.py 入口.py --main-async        # def main() 里
.\.venv\Scripts\python.exe scripts\sync-to-async.py 入口.py --method-async run  # 类方法里
```

踩过的三个坑，脚本里都处理了：

1. **作用域**：把循环包进函数后，原来在循环里赋值的模块级变量会变成局部变量，
   第一帧就 `UnboundLocalError`。所以要给「循环外定义过、循环内赋过值」的变量加 `global`
   （元组赋值 `a, b = 0, 0` 和带类型注解的写法也要识别）。
2. **`asyncio.run` 之后还有代码**：pygbag 把 `asyncio.run` 改成「只调度不阻塞」，
   循环后面的 `pygame.quit()` 会立刻执行，把 display 关掉，表现为
   `pygame.error: video system not initialized`。必须把收尾代码一起吞进协程。
3. **`if __name__ == "__main__": main()`**：`main` 变 async 后，这里要换成
   `asyncio.run(main())`；游戏内部的 `return main()`（重开）要改成 `return await main()`。

## 未能自动跑起来的四种原因

- **`pygame.error: The video driver did not add any displays`**（3 个）
  这些游戏在 `set_mode` 之前做了重活（numpy 导入、mixer 初始化、合成音效），
  pygbag 的 SDL 视频驱动在那一刻拿不到 display。已验证的规避顺序是：
  `import pygame` → `pygame.init()` → `pygame.display.set_mode()` 要**尽量靠前**，
  `mixer.init` / 大面积素材加载放在后面。人工调整这几行即可。
- **浏览器线程被卡死**（1 个）：除了主循环，游戏里还有别的同步 `while`（菜单、过场），
  需要逐个改成 async。

## 已上架的游戏

**12 份投稿全部在架**，其中 5 款是网页版（点开就玩），7 款是「源码下载 + 启动.bat」。

### 网页版（5 + 2 款示例）

`scripts/register-web-games.py`，封面直接用无头浏览器截的游戏画面：

| 页面地址 | 游戏 |
| --- | --- |
| `/g/sanjie-catcher/` | 三界小捕手 |
| `/g/big-fish-eat/` | 大鱼吃小鱼 |
| `/g/cat-truck/` | 老吴 |
| `/g/rainbow-piano/` | 彩虹钢琴 |
| `/g/elf-adventure/` | 精灵大冒险 |

对应的网页版源码在 `games_src/<英文名>/`，产物在 `media/web/<英文名>/`。

### 桌面版（exe，8 款）

转不了 wasm 的（tkinter / PyQt5 / 转换失败的 pygame）打成 **Windows exe**，解压即玩、不用装 Python。

打包用的是独立的 `.venv-build`（Python 3.10），不污染跑站点的 `.venv`：

```powershell
# 一次性准备
E:\code\origian\python310\python.exe -m venv .venv-build
.venv-build\Scripts\python.exe -m pip install pyinstaller pygame-ce numpy pyqt5 -i https://pypi.org/simple

# 打包 → games_exe\<中文名>\ ，再压缩发布到 media/builds/
.venv-build\Scripts\python.exe scripts\build-exe.py
.venv\Scripts\python.exe scripts\publish-exe.py
```

产物结构：`<中文名>.exe` + `_internal/`（运行库）+ 素材目录（`media/`、`krb1/img/` 等）+ `运行说明.txt`。

| 页面地址 | 游戏 | 为什么不能网页版 |
| --- | --- | --- |
| `/g/snoopy-joyland/` | 史努比乐园 | pygbag 编译后拿不到显示设备 |
| `/g/magic-fruit/` | 梦幻切水果 | 同上（numpy 合成音效） |
| `/g/naiwa-adventure/` | 奶蛙大冒险 | 同上（set_mode 在 `__init__` 里） |
| `/g/lumen-drift/` | 荧渊灯尾 | 内部还有同步循环，浏览器线程被卡死 |
| `/g/virtual-keyboard/` | 虚拟键盘 · 虚拟鼠标 | tkinter，浏览器无运行时 |
| `/g/nailong-keyboard/` | 奶龙粉粉键盘 | 用到 tkinter 做输入法 |
| `/g/desktop-pet/` | 桌面宠物 | PyQt5，浏览器无运行时 |
| `/g/神秘桌宠/` | 神秘桌宠 | PyQt5，浏览器无运行时 |

打包时踩到的两个坑（`build-exe.py` 里已处理）：

1. **素材路径**：有的游戏用 `__file__` 找素材（奶蛙 `HERE/media`、荧渊灯尾 `ROOT/save_data.json`），
   冻结后 `__file__` 指向临时解包目录，必须在暂存副本里打一行补丁改成 `sys.executable` 所在目录。
2. **工作目录**：用 `--runtime-hook` 让程序启动时 `chdir` 到 exe 所在目录，
   这样 `img/xxx.png` 这类相对路径才对得上；桌面宠物的入口在 `krb1/` 下，所以 chdir 到 `krb1/`。

用 `--onedir` 而不是 `--onefile`：onefile 每次启动都要往 `%TEMP%` 解包，容易被杀毒软件拦、启动也慢；
onedir 直接跑，代价是多一个 `_internal/` 目录。

这些游戏的封面没有真实截图可用，用 `scripts/make-cover.py` 生成：
深色渐变 + 大号水印字 + 一句标语，配色沿用站点变量，不会出现方块字。
