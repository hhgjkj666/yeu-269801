# 2026-11-24 批次分诊结果

`games/_压缩包/` 新增 21 份投稿（11-24 14:22 那批），每份是一个 7z/rar/zip 压缩包。
本机没有装 7-Zip 到 PATH，用 `E:\tools\7-Zip\7z.exe` 批量解压到 `games/<学号_姓名>/`。

## 结果：21 款全部上架（11 网页版 + 10 桌面版 exe）

| 学生 | 游戏名 | 技术 | 形态 | 说明 |
| --- | --- | --- | --- | --- |
| 余健骅 299820260057 | 天空勇士 | pygame | 🟢 网页版 | def main 改 async |
| 卢婷华 299820260011 | 小鱼海底冒险 | pygame | 🟢 网页版 | 工程里带 `.venv`，复制时排除 |
| 张钰玲 299820260029 | 霓虹追击 | pygame | 🟢 网页版 | 模块级循环包 async |
| 林丹如 299820260010 | 小鱼躲泡泡 | pygame | 🟢 网页版 | def main 改 async |
| 梁心怡 299820260003 | 像素跳跃 | pygame | 🟢 网页版 | 模块级循环包 async |
| 江紫晨 299820260021 | 神庙跑酷 | pygame | 🟢 网页版 | def main 改 async |
| 温昕斓 299820260006 | 键盘漫游 | pygame | 🟢 网页版 | 宽屏 1300×620 |
| 王雨欣 299820260005 | 煤球闯关 | pygame | 🟢 网页版 | def main 改 async |
| 肖思慧 299820260019 | 巨兽派对 | pygame | 🟢 网页版 | def main 改 async |
| 虎香如 299820260022 | 像素猫蛇 | pygame | 🟢 网页版 | def main 改 async |
| 陈晓涓 299820260004 | 打砖块 | pygame | 🟢 网页版 | 模块级循环包 async |
| 余嘉韦 299820260047 | 花之结界 | pygame | 🔵 exe | `mixer.pre_init` 在 `set_mode` 之前，wasm 里拿不到显示设备 |
| 刘宇彤 299820260020 | 星果大冒险 | pygame | 🔵 exe | 用了 pygbag 没打包的 `wave` 模块 |
| 唐伟轩 299820260058 | 天空游侠 | pygame | 🔵 exe | `pathlib` 在 wasm 里拿到 `None` 路径 |
| 张桃桃 299820260008 | 像素小鸟 | pygame | 🔵 exe | 网页版加载卡住（内部还有同步循环） |
| 彭涛 299820260054 | 弓箭手大作战 | pygame | 🔵 exe | 学生代码 bug：精灵组定义在函数里、类方法当全局用 |
| 林清雯 299820260009 | 植物大战僵尸 | pygame | 🔵 exe | 网页版加载卡住；`ASSET_DIR` 用 `__file__` 需改 |
| 翁庭城 299820260061 | 像素猫 | pygame | 🔵 exe | 用 `__file__` 找图，wasm 里失效 |
| 陈宏毅 299820260059 | 深海大鱼 | pygame | 🔵 exe | 素材在上级 `media/`，按裸文件名加载 |
| 林晓婷 299820260007 | 布丁狗键盘 | tkinter | 🔵 exe | 浏览器没有 tkinter 运行时 |
| 赵依婷 299820260012 | 五合一合集 | pygame | 🔵 exe | 五个小游戏各有一套同步循环，逐个改造风险高 |

## 这次踩的坑（重要）

### 1. shim 里提前 `import numpy` 会把 SDL 视频驱动搞坏

之前为了排查「video driver 没 display」，我在字体补丁开头加了 `import numpy`。
结果**所有用新脚本重编的游戏**都报 `pygame.error: The video driver did not add any displays`，
包括原本好好的「精灵大冒险」。19 个新游戏全中才暴露出来 —— 说明是共性故障而非个体问题。

结论：**字体补丁里只能碰 `pygame.font`，不要提前 import numpy / 初始化 mixer**。
它们会触发 wheel 安装或音频初始化，把 SDL 视频驱动重置。

验证方式：拿一个已知能跑的游戏（`games_src/elf`）用当前脚本重编一遍，能跑才继续批量。

### 2. pygbag 不接受 mp3/wav

报错：`Audio file ... has a common unsupported format. Use OGG format instead.`
`build-web.ps1` 已有 `-SkipSoundCheck` 开关（等价 `--disable-sound-format-error`），
批量脚本必须带上，否则带音频的游戏全部编译失败。

### 3. 主循环可能藏在任意函数里

除了常见的「模块级 while / def main / 类方法 run」，还有「def run_game() 里带循环」。
`sync-to-async.py --auto` 覆盖前三种，第四种要手工改（参考彭涛那个项目）。

## 复用命令

```powershell
# 解压（7-Zip 在 E:\tools）
E:\tools\7-Zip\7z.exe x 包 -o目标目录 -y

# 批量转网页版 + 编译（自动判断主循环位置，自带 -SkipSoundCheck）
.\.venv\Scripts\python.exe scripts\batch-web-build.py

# 逐个实测（无头 Chrome，判定画布真的出来了）
.\.venv-web\Scripts\python.exe scripts\verify-web-game.py http://127.0.0.1:8000/media/web/<名字>/index.html

# 转不了网页的 → exe（Python 3.10 的 .venv-build）
.\.venv-build\Scripts\python.exe scripts\build-exe.py <key>

# 登记上架（web 用截图封面，exe 用设计封面并压包）
.\.venv\Scripts\python.exe scripts\publish-new-batch.py
```
