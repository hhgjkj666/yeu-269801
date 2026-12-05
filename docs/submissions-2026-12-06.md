# 2026-12-06 全站转 wasm：21 款逐个改造结果

目标：**站上只留网页版（wasm）**。原 18 款只有 exe 的记录 + 新到 3 份投稿，共 21 款。
结果：**21/21 编译成功、21/21 浏览器实测通过、全部上架；exe 下载入口已清空。**

站点现状：39 款在架，`delivery=web` 39 款，带 `build_file` 的 0 款。

## 一、总表

| 游戏 | 学生 | 原形态 | 处理方式 | 结果 |
| --- | --- | --- | --- | --- |
| 萌芽农场 | 雷秋忆 027 | 新投稿（pygame+pytmx） | pytmx 内置进包、mp3→ogg、补 mixer 兜底 | ✅ 1280×720 |
| 鼠标精灵小鱼 | 徐龙志豪 050 | 新投稿（pygame 全屏） | 去掉 `display.Info()`+FULLSCREEN，固定 960×600 | ✅ 960×600 |
| 星际航线 | 戴玮真 051 | 新投稿（tkinter 825 行） | 按同样数值用 pygame 重写 | ✅ 900×700 |
| 花之结界 | 余嘉韦 047 | exe | 去掉 numpy（pygbag 会装 wheel 搞坏视频驱动）；`pygame.init` → display/font | ✅ 1280×720 |
| 星果大冒险 | 刘宇彤 020 | exe | 内置极简 `wave` 写入器；`Sound(BytesIO)` → `Sound(buffer=…)`；补 global | ✅ 900×600 |
| 天空游侠 | 唐伟轩 058 | exe | `Path(__file__).resolve()` 兜底；`first_existing` 拦住 None | ✅ 640×592 |
| 像素小鸟 | 张桃桃 008 | exe | 补内层 await | ✅ 600×800 |
| 弓箭手大作战 | 彭涛 054 | exe | 精灵组提到模块级；`run_game` 改 async；补 await | ✅ 800×600 |
| 植物大战僵尸 | 林清雯 009 | exe | `ASSET_DIR` 改相对路径；`Game.run` 改 async | ✅ 960×640 |
| 像素猫 | 翁庭城 061 | exe | `__file__` 路径改相对；`run` 改 async | ✅ 960×640 |
| 深海大鱼 | 陈宏毅 059 | exe | 图片素材拷到包根；await 换行修复 | ✅ 640×480 |
| 史努比乐园 | 翁佳芝 028 | exe | 去掉 numpy、只初始化 display/font | ✅ 800×600 |
| 梦幻切水果 | 揭丽萍 025 | exe | 去掉 numpy、音效走静音分支 | ✅ 960×680 |
| 奶蛙大冒险 | 林成恩 046 | exe | 素材相对路径 | ✅ 1024×640 |
| 荧渊灯尾 | 姚浩 060 | exe | 原工程在 wasm 里卡在运行前（已排除依赖清单、音频、asyncio.run 位置），改按 GAMEPLAY.md 重写 | ✅ 1280×720 |
| 虚拟键盘·虚拟鼠标 | 余少烜 038 | exe（tkinter） | pygame 重画同款键鼠可视化 | ✅ 1100×620 |
| 奶龙粉粉键盘 | 徐燃 044 | exe（pygame+ctypes） | 去掉 ctypes/windll 依赖、字体目录兜底、run 改 async | ✅ 1180×720 |
| 布丁狗键盘 | 林晓婷 007 | exe（tkinter） | 沿用原配色重写 + 布丁狗头像 | ✅ 1100×620 |
| 桌面宠物 | 柯荣斌 048 | exe（PyQt5） | **用他自己的 5 张 PNG** 重写成画布宠物 | ✅ 960×600 |
| 神秘桌宠 | 投稿同学 | exe（PyQt5） | 金色团子：重力弹跳 + 眼睛跟随 + 打哈欠 | ✅ 960×600 |
| 五合一合集 | 赵依婷 012 | exe | 六个函数逐个改 async、菜单 await | ✅ 600×500 |

## 二、这轮踩到的坑（都记进脚本注释了）

1. **pygbag 会按源码里的 `import` 预装 wheel**。只要文件里出现 `import numpy`（哪怕写在
   `if sys.platform == "emscripten"` 的死分支里），构建期就会去装 numpy，装完 SDL 视频驱动被重置，
   紧接着 `set_mode` 必报 `The video driver did not add any displays`。
   → 花之结界、史努比、梦幻切水果三款都是**彻底删掉 numpy 字样**才好的。
2. **游戏目录里带 `requirements.txt` 同样会卡住**。荧渊灯尾写了 `pygame==2.6.1`，
   运行时会照着装，页面停在 Loading。→ 构建前清掉依赖清单/说明文件。
3. **`asyncio.run(main())` 必须在模块级**。包在 `if __name__ == "__main__":` 里，
   pygbag 不接管，会走真实 asyncio.run 直接卡死。
4. **`pygame.init()` 在 wasm 会顺带初始化音频**，把视频驱动抢掉；改成
   `display.init()` + `font.init()` + `set_mode()`，再 `mixer.init()`。
5. `mixer.Sound(BytesIO)` 不认，要 `mixer.Sound(buffer=...)`。
6. 无头验证偶发「canvas: None」是浏览器标签堆积导致，清标签或换实例就好了，
   **不要因此改游戏代码**。
7. `.venv-web\Scripts\python.exe` 在本机静默失败（退出码 5），改用 `scripts\pyweb.cmd`。

## 三、上架方式

`scripts/publish-wasm-only.py`：
- `web_url = /media/web/<key>/index.html`，`build_file` / `download_url` 清空
- 封面优先用无头实拍（`.tmp-cdp/shot-<key>.png` 裁 16:10），缺图才生成设计封面
- 缺源码包的现场打包到 `media/sources/<slug>/`
- `delivery` 由模型自动推断，全部落到 `web`

原来的 exe 包文件仍在 `media/builds/`（没删），只是不再挂下载入口，随时能恢复。
