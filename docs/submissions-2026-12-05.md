# 2026-12-05 批次：把剩下的桌面版全部改成网页版（wasm）

目标（老师定的）：**站上只留 wasm**。凡是现在只有 exe / 源码的游戏，先看核心玩法，
再决定是「打兼容层修好原码」还是「用等价逻辑重写一版干净 pygame」，编译成网页版后上架，
原来的 exe 记录改成未发布（数据、源码包都不删）。

- 新到投稿 3 份：雷秋忆 299820260027、徐龙志豪 299820260050、戴玮真 299820260051
- 现有只有 exe 的记录 18 款（下表）
- 现状基线：36 款在架 = 18 网页版 + 18 桌面版

> 本轮 23:55 断电，只完成了分诊 + 1 款编译，其余接着做。

## 一、新到 3 份

| 学生 | 核心玩法 | 技术底子 | 方案 | 状态 |
| --- | --- | --- | --- | --- |
| 雷秋忆 299820260027 | 种田（翻土/播种/浇水/收获/买卖，带昼夜雨雪、背包、体力） | pygame + **pytmx**（`data/map.tmx`）、13 个模块、mp3 音效 | 要把 `pytmx` 一起塞进包里（纯 Python，vendored 到工程目录即可被 pygbag 打包）；mp3 靠 `-SkipSoundCheck` | 待做 |
| 徐龙志豪 299820260050 | 鼠标精灵小鱼：鱼跟光标游、吃比自己小的鱼变大，满体型获胜 | 单文件 pygame，模块级 `while` 主循环 | `display.Info()` 拿屏幕分辨率 + `FULLSCREEN` 在浏览器里无效 → 固定 960×600 窗口；`mixer.init()` 挪到 `set_mode` 之后；`sync-to-async --auto` 包成 async | ✅ 已编译并**已实测**：`media/web/shubiao-fish/`（7.9MB），画布 960×600、中文正常 |
| 戴玮真 299820260051 | 太空射击：鼠标控飞船、弹幕、三种敌机 + BOSS、道具（火力/血量/速度） | **tkinter Canvas 纯矢量绘制**，825 行 | tkinter 浏览器没有运行时 → 用 pygame 重写同款（canvas 图元逐个换成 `draw.*` / `Surface`，主循环 async） | 待做 |

## 二、现有 18 款 exe 的分诊

「修」= 保留同学原码，加兼容层/改几行；「重写」= 换 pygame 等价实现。

### A. pygame 原码可救（13 款）

| 记录 | 学生 | 目录（games/ 下） | 入口 | 卡点 | 方案 |
| --- | --- | --- | --- | --- | --- |
| 花之结界 | 余嘉韦 047 | `余嘉韦_299820260047/299820260047_余嘉韦` | `yjw.py` | `mixer.pre_init` 在 `set_mode` 之前，wasm 拿不到显示设备 | 调换初始化顺序：先 `set_mode` 再 mixer |
| 星果大冒险 | 刘宇彤 020 | `刘宇彤_299820260020/299820260020刘宇彤` | `6.py` | 用了 pygbag 没打包的 `wave` 模块 | 给 `wave` 打桩（音效改静音）或剔除该功能 |
| 天空游侠 | 唐伟轩 058 | `唐伟轩_299820260058/299820260058_唐伟轩/SKY ROGUE` | `main.py` | `pathlib` 在 wasm 里拿到 `None` 路径 | 兼容层：`Path.resolve()` 兜回 `abspath` |
| 像素小鸟 | 张桃桃 008 | `张桃桃_299820260008/299820260008张桃桃` | `Game.py` | 内部还有同步循环，页面卡在 Loading | 手工找出内层循环补 `await` |
| 弓箭手大作战 | 彭涛 054 | `彭涛_299820260054/JAVA作业` | `JAVA.py` | 精灵组定义在 `run_game()` 里、类方法当全局用 | 补 `global`；循环在函数里，`--auto` 覆盖不到 |
| 植物大战僵尸 | 林清雯 009 | `林清雯_299820260009/299820260009林清雯/zwdzjs` | `main.py` | `ASSET_DIR` 用 `__file__`；加载卡住 | 路径改 `sys.executable` 同目录；内层循环补 `await` |
| 像素猫 | 翁庭城 061 | `翁庭城_299820260061/demo` | `main.py` | `__file__` 找图，wasm 里失效 | 兼容层：素材目录兜底为包根 |
| 深海大鱼 | 陈宏毅 059 | `陈宏毅_299820260059/299820260059陈宏毅/ran.py` | `main.py` | 素材在上级 `media/`，按裸文件名加载 | 构建暂存时把素材拷到包根 |
| 五合一合集 | 赵依婷 012 | `赵依婷_299820260012/299820260012-赵依婷` | `ting.py` | 五个小游戏各一套同步循环 | 逐个补 `await`；风险高，不行就只挑 2~3 个主玩法 |
| 史努比乐园 | 翁佳芝 028 | `翁佳芝_299820260028` | 待查 | `set_mode` 报 video driver 无 display | 兼容层：尽早 `set_mode`（见下） |
| 梦幻切水果 | 揭丽萍 025 | `揭丽萍_299820260025` | 待查 | 同上 | 同上 |
| 奶蛙大冒险 | 林成恩 046 | `林成恩_299820260046` | 待查 | 同上 + `HERE/media` 路径 | 同上 |
| 荧渊灯尾 | 姚浩 060 | `姚浩_299820260060` | 待查 | 内部同步循环卡死浏览器 | 内层循环补 `await` |

### B. 桌面专属，必须重写（5 款）

| 记录 | 学生 | 原实现 | 浏览器版怎么做（保留核心玩法） |
| --- | --- | --- | --- |
| 虚拟键盘 · 虚拟鼠标 | 余少烜 038 | 桌面键鼠可视化 | 画布内画一套键鼠，按键/点击实时高亮 + 显示按键名 |
| 奶龙粉粉键盘 | 徐燃 044 | 键盘音效玩具 | 同上，加音效与粉色调主题 |
| 布丁狗键盘 | 林晓婷 007 | tkinter 键盘 | 同上，布丁狗配色 |
| 桌面宠物 | 柯荣斌 048 | 窗口宠物（`img/` 相对路径） | 画布内宠物：待机/走动/被点击互动 |
| 神秘桌宠 | （老师代投） | PyQt5 透明置顶窗口 | 画布内桌宠，鼠标互动 + 掉落物 |

## 三、本轮新增/改动的工具

- **`scripts/pyweb.cmd`（新增）**：`.venv-web\Scripts\python.exe` 在本机会静默失败
  （退出码 5、零输出，包本身是好的），这个启动器改成
  `python310 + PYTHONPATH=.venv-web\Lib\site-packages`，行为等价。
  文件必须**纯 ASCII**，中文注释会被 cmd 按 GBK 解析成乱码命令。
- **`scripts/build-web.ps1`**：`Ensure-Pygbag` 里加了探测——venv 的 python 导入不了 pygbag
  就自动切到 `pyweb.cmd`，其它流程不变。
- **`scripts/verify-web-game.py`**：无头 Chrome 报「Chrome 没起来」的根因是
  **`.tmp-cdp/verify` 这个 profile 残留**（同一个目录再起实例就起不来）。已改成启动前
  `rmtree` 掉 profile；另外新增 `CDP_URL` 环境变量，可以复用已经手动起好的 chrome：
  ```powershell
  chrome --headless=new --remote-debugging-port=9341 --user-data-dir=<新目录> about:blank
  $env:CDP_URL="http://127.0.0.1:9341"; scripts\pyweb.cmd scripts\verify-web-game.py <url>
  ```

## 四、明天接着做的事（按顺序）

1. 修好 verify（无头 Chrome），把 `shubiao-fish` 实测一遍再登记。
2. 雷秋忆：把 pytmx 源码 vendor 进工程（`pip download pytmx` 或从 PyPI 拉单文件），
   确认 `util_pygame` 只依赖 pygame，然后编译（mp3 走 `-SkipSoundCheck`）。
3. 戴玮真：tkinter → pygame 重写（825 行，按 `Ship/Enemy/Boss/Star/Bullet` 类逐个搬）。
4. 13 款 pygame：先做「改几行就能好」的 6 款（花之结界、星果、天空游侠、像素鸟、弓箭手、像素猫），
   再做路径类的 2 款（植物大战僵尸、深海大鱼），五合一放最后。
5. 5 款桌面专属：重写成画布版（可复用同一套「键盘可视化」基础模板，省一半工）。
6. 全部过 verify 后统一登记：`web_url = /media/web/<key>/index.html`、
   `delivery` 自动推断为 `web`、原 exe 记录 `is_published = False`、补封面、勾「已整理」。
7. 写 `docs/submissions-2026-12-05.md` 的最终结果表（本文件续写）。

## 五、复用命令

```powershell
# 编译单款（会自动扣中文字体、改成本地运行时）
powershell -ExecutionPolicy Bypass -File scripts\build-web.ps1 -Game games_src\<key> -Name <key> -SkipSoundCheck

# 同步循环转 async（auto 依次试 模块级/def main/类 run）
.\.venv\Scripts\python.exe scripts\sync-to-async.py games_src\<key>\main.py --auto

# 无头实测
scripts\pyweb.cmd scripts\verify-web-game.py http://127.0.0.1:8000/media/web/<key>/index.html --wait 45 --shot .tmp-cdp/shot-<key>.png
```

站点在 `127.0.0.1:8000`（Django dev server 已在跑，`/healthz/` 返回 36 款）。

## 六、目录规范（12-05 深夜补做）

- `games/` 下所有工程统一成 **`学号_姓名`**（34 个目录已重命名，「召唤神龙」按作者归为 `299820260053_郑发元`）。
- 新到三份已并入：`299820260027_雷秋忆/`、`299820260050_徐龙志豪/`、`299820260051_戴玮真/`。
- `scripts/batch-web-build.py` 里 20 条路径已同步改写（旧名 `姓名_学号` 已不存在，别再照第二节表格里的旧路径找）。
- 清理详见 `docs/cleanup-2026-12-05.md`，名单核对见 `docs/roster-2026-12-05.md`。

## 七、12-05 深夜追加

- **055 刘孟祥**已提交：`games/299820260055_刘孟祥/zmcw.py`（376 行，PyQt5 + pynput 的 BongoCat 桌宠）。
  浏览器没有 Qt/pynput → 放进「必须重写」名单（B 类变 6 款）。
- 名单核对随之更新：已交 38 / 未交 19（`docs/roster-2026-12-05.md`）。
- **待办（明天）**：为 19 位未交同学准备 19 种互不重复的游戏玩法并编写上线，
  避让站上已有的题材（大鱼吃小鱼 ×3、跑酷、像素跳跃、打砖块、贪吃蛇 ×2、钢琴、键盘 ×3、
  切水果、植物大战僵尸、弓箭、飞机弹幕 ×3）。老师已定：**不先出清单，明天直接开写**（每写一款顺手记进本文，写完的题材不能和已写/已上架的重复）。
