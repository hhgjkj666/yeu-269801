# GameHub 游戏馆

一个开箱即用的**校园游戏展示平台**：打开网页就能看到有哪些游戏、看截图、读介绍、下载试玩。
默认页面不需要登录，游戏由老师/管理员在后台维护，游戏本体是同学用 **Python + Pygame** 写好后打包的 exe
（也支持 pygbag 打出的网页版，点开就能在浏览器里玩）。

![首页](docs/preview-home.png)

## 这个项目解决了什么

参考「类似 4399 的游戏平台」的想法，但把三个现实问题处理掉了：

| 问题 | 这里的做法 |
| --- | --- |
| 浏览器不能原生跑 Pygame | 主路径是 **PyInstaller 打 exe 下载**；需要「点开就玩」时用 **pygbag** 打包成 WebAssembly，同一个详情页能同时挂两种入口 |
| 老师不会写代码也想上架游戏 | 全部操作在 **Django Admin** 里完成：填名字、传封面、传 exe、勾「已发布」就上线 |
| 展示页要好看、要能搜 | 响应式卡片网格 + 分类筛选 + 关键词搜索 + 排序 + 分页 + 深浅色主题，手机电脑都能看 |

## 功能清单

**前台（无需登录）**

- 首页：推荐位大图、分类标签、游戏卡片网格、按「最热 / 最新 / 名称」排序、分页
- 搜索：标题、简介、标签、作者、详细介绍都能命中；`/` 键快速聚焦搜索框
- 详情页：封面、简介、标签、作者/版本/大小/更新时间/人气、截图灯箱、同类推荐
- 下载：一键下载 exe（或跳转网盘），自动记录下载次数
- 源码下载：下载的是**完整源码包**（`.py` + 图片音效等素材 + 自动生成的 `启动.bat`），解压双击即可运行
- 网页试玩：填了 pygbag 地址就出现「开始游戏」按钮，页面内 iframe 直接开玩；有网页版时它排在下载前面
- 投稿：首页顶部「＋ 提交游戏」→ 上传压缩包（只收 zip/7z/rar）→ 老师审核 → 自动进收件区并生成草稿
- 计数：游玩次数通过 `POST /g/<slug>/play/` 记录，下载次数在跳转时记录
- 「随便玩一个」：随机跳转到一款已上架游戏
- 深浅色主题切换（记忆在浏览器本地）、手机端适配
- `/healthz/` 健康检查接口，方便确认服务活着

**后台（老师用）**

- 游戏：新增/编辑/上下架/推荐，封面上传与预览、文件大小自动显示、批量上架和下架
- 分类：名称、图标 emoji、排序，列表里能看到每个分类下已发布的游戏数量
- 截图：在游戏编辑页内联上传多张，自动排序
- 投稿审核：列表筛选、单个或批量「通过 / 退回」，通过后自动复制压缩包到 `games\_压缩包\` 并建草稿
- 权限：只有 `is_staff` 账号能进后台，其余人只能看前台

![详情页](docs/preview-detail.png)

## 快速开始

环境要求：Python 3.10+（本项目在 3.13 上开发），Windows / Linux / macOS 均可。

```powershell
# 1. 安装依赖（项目里已经有 .venv 的话可以跳过创建虚拟环境）
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. 建库 + 填充演示数据（12 款示例游戏、6 个分类）
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo

# 3. 建一个老师账号
.\.venv\Scripts\python.exe manage.py createsuperuser

# 4. 启动
.\.venv\Scripts\python.exe manage.py runserver
```

打开 <http://127.0.0.1:8000/> 看展示页，<http://127.0.0.1:8000/admin/> 进后台。

> **仓库里已经建好一个演示管理员**：`teacher` / `gamehub12345`。
> 正式使用前请到后台右上角「修改密码」，或者直接删掉它、用 `createsuperuser` 建自己的账号。

> 想省事也可以直接跑 `scripts\start-dev.ps1`（会自动建虚拟环境、装依赖、迁移数据库）。

演示数据只用于让页面不空着：在后台里可以随意修改或删除，删完剩下的空状态页也会提示「去后台上架」。

## 目录结构

```
platform/
├── manage.py
├── config/                  # 项目配置（settings / urls / wsgi / asgi）
├── apps/games/              # 唯一的业务应用
│   ├── models.py            # Category / Game / Screenshot / Submission
│   ├── views.py             # 列表、详情、计数、随机、投稿、健康检查
│   ├── admin.py             # 后台管理界面（游戏 + 投稿审核）
│   ├── forms.py             # 投稿表单
│   ├── packaging.py         # 源码下载时注入「启动.bat」
│   ├── urls.py
│   ├── tests.py             # 52 个测试
│   ├── management/commands/seed_demo.py
│   ├── templates/games/     # base / index / detail / submit / submit_done / help
│   └── templatetags/game_tags.py
├── static/css/style.css     # 全部样式（无外部 CDN，内网也能用）
├── static/js/app.js         # 主题、排序、计数、灯箱、试玩
├── templates/404.html
├── templates/500.html
├── media/                   # 上传的封面、exe、截图（运行后生成）
├── games/                   # 收件区：同学交上来的压缩包 / 解压后的工程
│   ├── _待审核/              #   网页投稿先落在这里
│   ├── _压缩包/              #   原始压缩包原样存放
│   ├── _问题件/              #   要返工的
│   └── _已上架/              #   上线后归档
├── games_exe/               # 打包出来的 exe，一个游戏一个子目录
├── games_src/neon_snake/    # 示例游戏：Python + Pygame，含逻辑测试
├── scripts/                 # 启动、收件解压、批量打包、备份
└── docs/deploy.md           # 部署手册（Linux / Windows）
```

## 同学自己投稿（网页提交）

首页右上角有「＋ 提交游戏」，同学不用登录就能填表上传，老师审核后才会上架：

```
同学填表（名称/学号-姓名/分类/简介/压缩包） → games\_待审核\<时间>-<名称>-<随机串>.zip
        ↓ 老师后台点「通过」
自动复制到 games\_压缩包\<游戏名>.zip  +  建一条草稿游戏
        ↓ 跑脚本打包
解压 → 打包 exe → 回后台补封面和 exe → 勾「已发布」
```

实现要点：

- **只收压缩包**：`.zip` / `.7z` / `.rar`，单个 100MB 以内；传 `.py`、`.exe` 会被表单直接拒绝；
- **文件落点**：投稿不走 `media/`，而是存进仓库的 `games\_待审核\`（自定义 `FileSystemStorage`），
  这样 `scripts\import-games.ps1` 能直接处理；
- **审核**：后台「投稿」列表，支持单个改状态或批量「通过 / 退回」，退回可填备注；
  通过时自动建草稿（`is_published=False`），老师的活只剩打包和填封面；
- **防刷**：同一 IP 每小时最多 3 个，另有一个隐藏的蜜罐字段挡机器人；
- **可追溯**：投稿记录保留原文件、提交 IP、时间、审核备注，投稿凭证不会被删掉。

![提交页](docs/preview-submit.png)

## 收件目录：同学交上来的游戏放哪

平台本身不读文件夹（内容都在数据库 + `media/` 里），但收件和整理需要一个固定地方，
所以按「压缩包进、工程出、exe 单独放」的流程分了三层：

```
games/
├── _压缩包/                       # 同学发来的 zip，原样丢进来
├── _问题件/                       # 跑不起来、要返工的（旁边写 问题.txt）
├── _已上架/                       # 上线后归档，附一行上架记录
└── 高二3班-林一鸣-霓虹贪吃蛇/       # 解压后的工程，脚本自动生成
    ├── main.py
    ├── assets/
    └── 说明.md

games_exe/
└── 高二3班-林一鸣-霓虹贪吃蛇/
    └── 高二3班-林一鸣-霓虹贪吃蛇.exe
```

命名统一成 **`学号-姓名-游戏名`**（压缩包、工程目录、exe 目录用同一个名字，脚本靠它对应）。

三条命令走完全流程：

```powershell
# 1) 把 _压缩包/ 里的 zip 解压成 games/<同名>/ 目录
powershell -ExecutionPolicy Bypass -File scripts\import-games.ps1

# 2) 先看一眼会打包哪些（不真的执行）
powershell -ExecutionPolicy Bypass -File scripts\build-all-games.ps1 -DryRun

# 3) 真正打包，产物进 games_exe/<游戏名>/
powershell -ExecutionPolicy Bypass -File scripts\build-all-games.ps1
```

脚本会：自动找入口文件（`main.py`，没有就找第一个 `import pygame` 的 `.py`）、
跳过已存在的 exe（`-Force` 覆盖）、单个失败不影响其它、最后出汇总表。
`.rar` / `.7z` 需要先装 7-Zip 手动解压，脚本只处理 zip。

收件检查清单和更多约定见 [games/README.md](games/README.md)。

## 上架一款游戏

1. **打包**：同学交来的是压缩包时，先跑上一节的两个脚本；只有单个工程想手动打时，才在源码目录执行
   ```powershell
   pip install pyinstaller
   pyinstaller -F -w -n 我的游戏 main.py
   ```
   产物在 `dist/我的游戏.exe`。资源文件用 `--add-data "assets;assets"` 一起打进去。
2. **后台添加**：`/admin/` → 游戏 → 添加。填名称、分类、简介，传封面（16:9）和 exe。
   文件超过 20MB 就传网盘，把链接填到「外部下载链接」，避免占服务器带宽。
3. **发布**：勾「已发布」保存，前台立即可见；想上首页大图就勾「首页推荐」。
4. **打标记**：核对完分类、封面、运行方式后，勾上「已整理」（见下一节）。

### 后台的两个标记（不用再手工归类）

后台游戏列表每行都有两个彩色标记，一眼就能看出这款是怎么给到玩家的：

| 标记 | 含义 | 怎么来的 |
| --- | --- | --- |
| 🟢 网页版 | 点开就在浏览器里玩 | 填了「网页试玩地址」 |
| 🔵 桌面版 exe | 下载 exe 解压即玩 | 填了「可执行文件」或「外部下载链接」 |
| ⚪ 仅源码 | 只能下载源码自己跑 | 只填了「源码包 / 源码地址」 |
| 🔴 待整理 | 三个地址都没填 | 还没处理 |

**「运行形态」是自动推断的**：只要填了对应的地址/文件，保存时就会自己变，不用手选。
优先级是 网页版 > exe > 源码 —— 一款游戏既有网页版又有 exe 时显示「网页版」，因为玩家点开就走这条。

「整理状态」是手动的：核对完勾一下「已整理」，也可以在列表页选中多款用「标记为已整理」批量操作。
下批投稿进来先按 `运行形态 = 待整理` + `已整理 = 否` 筛一遍，就知道还有哪些没处理；
每款还能写一句「整理备注」（例如“pygbag 拿不到显示设备，只能出 exe”），下次看后台就知道当时为什么这么处理。

分类固定为 7 个（动作冒险 / 休闲益智 / 音乐工具 / 射击弹幕 / 模拟养成 / 竞技对战 / 策略经营），
**前台只显示有游戏的分类**，空的留在后台给以后的投稿用。

批量重排分类、补标记的脚本：

```powershell
.\.venv\Scripts\python.exe scripts\tidy-categories.py
```

### 每款游戏都提供「下载源码」

不管是网页版还是 exe，详情页都会有一个「下载源码」按钮 —— 看得到玩法，也拿得到实现。
源码用的是**学生原版代码**（不是我们改造过的网页版），下载时平台会现场加工一次，
往里加一个 `启动.bat`：

```text
.venv\Scripts\python.exe scripts\attach-sources.py    # 批量给库里的游戏补源码包
```

### 顺带提供「下载源码，双击就能跑」

后台的「源码（可选）」里上传一个 zip（`.py` 文件 + `assets/` 素材原样打包即可），
前台详情页就会出现「下载源码」按钮。下载时平台会**现场重新打包**，往里加两个文件：

```
你的源码.zip  →  下载到的 zip
                ├── main.py / assets/...     ← 原样保留
                ├── 启动.bat                  ← 自动生成，内容是 cd + python main.py
                └── 运行说明.txt               ← 自动生成，中文说明书
```

`启动.bat` 会按顺序尝试 `py -3` → `python`，把入口文件和所在目录都写死进去
（比如源码在 `贪吃蛇/main.py`，bat 里就是 `cd "贪吃蛇"` + `python "main.py"`），
所以带素材的游戏也不会因为工作目录不对而找不到图片。
没装 Python 时它会打开官网下载页；缺 pygame 时提示执行 `python -m pip install pygame-ce`。

几个实现上的细节（踩过的坑）：

- bat 内容保持**纯 ASCII**：中文 + `chcp 65001` 会让 cmd 按字节错位，把 `python` 吃成 `ython`；
- bat 用 **CRLF** 换行：纯 LF 的批处理同样会被 cmd 解析错位；
- 中文说明放在 `运行说明.txt`（UTF-8），双击用记事本打开不会乱码；
- 再加工时会丢掉 `__pycache__`、`__MACOSX`、`.pyc` 和路径穿越条目（`../x.py`），
  源码包超过 40MB 则跳过加工、直接给原文件。

> 为什么不干脆在网页里点一下就用本机 Python 启动游戏？
> 浏览器沙箱不允许网页启动本地进程——否则任何网站都能在你电脑上执行任意代码。
> 「下载 zip → 双击 bat」是唯一既安全又简单的做法。

站点内也有这份说明的可点击版本：`/help/`。

## 关于「Pygame 怎么让玩家玩到」

浏览器不能直接执行 Python，所以只有两条落地路径，本项目两条都支持：

- **打包 exe 下载（推荐、最稳）**：性能就是原生桌面性能，适合动作、弹幕类游戏。
  缺点是玩家要下载，Windows 首次运行会提示「未知发布者」。
- **pygbag 打包成网页版**：真正的「点开就玩」，但需要把主循环改成 `async`，性能有折损，
  复杂游戏在低配电脑上会掉帧。

### 网页版（WASM）怎么做

```powershell
# 1. 编译：pygame 工程 → build\web\ → 复制到 media\web\<名字>\
powershell -ExecutionPolicy Bypass -File scripts\build-web.ps1 -Game games_src\neon_snake

# 2. 后台把输出里的 Url（/media/web/neon_snake/index.html）填到「网页试玩地址」
```

脚本会自动建 `.venv-web` 并装 `pygbag`，产物落在 `media\web\<游戏目录名>\`，
打印出来的 Url 填进后台即可，详情页就会把「开始游戏」放到第一位。

三条硬性限制，投稿前必须知道：

1. **只支持 pygame / pygame-ce**。PyQt5、tkinter、OpenCV 窗口这类桌面库编译不了，
   提交上来也只能走 exe 下载；
2. 主循环要写成 `async`，每帧 `await asyncio.sleep(0)`（`games_src/neon_snake/main.py` 是模板）；
3. **运行时默认从公共 CDN 拉**，断网机房会卡在启动画面。本项目已经把运行时下载到
   `media/web/_runtime/` 自托管，构建脚本会自动改写路径，**不需要额外操作**（见下一节）。

### 同学交的游戏是同步循环怎么办

大多数投稿都是 `while running: ... clock.tick(FPS)` 的同步写法，pygbag 直接编译会在浏览器里卡死。
不用改他的原代码，**在旁边加一个 `web_main.py`**，把主循环换成 async 版本、逻辑全复用：

```python
import asyncio, pygame
from assets import init_assets
from game import Game
from settings import FPS, SCREEN_WIDTH, SCREEN_HEIGHT

async def main():
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    clock = pygame.time.Clock()
    init_assets()
    game = Game()
    running = True
    while running:
        running = game.handle_events()
        game.update()
        game.draw(screen)
        pygame.display.flip()
        clock.tick(FPS)
        await asyncio.sleep(0)      # 关键
    pygame.quit()

asyncio.run(main())
```

然后带上额外参数编译：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build-web.ps1 `
  -Game games\召唤神龙 -Entry web_main.py -Name dragon-spawn `
  -Exclude laoda.mp3,see_you_again_Wiz_Khalifa.m4a -SkipSoundCheck
```

| 参数 | 作用 |
| --- | --- |
| `-Entry` | 网页版入口文件；pygbag 只认 `main.py`，脚本会在**暂存副本**里改名，原目录不动 |
| `-Name` | 输出目录名（建议英文，URL 干净），默认用工程目录名 |
| `-Exclude` | 编译时剔除的文件，逗号分隔（没用上的大素材、不支持的音频） |
| `-SkipSoundCheck` | 关掉 pygbag 的音频格式检查（它只认 ogg/wav，mp3 会直接报错） |
| `-NoCjkFont` | 不注入中文字体（默认会把中文字体裁小后打进包里，并给字体入口打补丁） |

### 网页版能离线跑，靠的是三件事

pygbag 的产物只有一个 `index.html` + `*.tar.gz`，其余全靠运行时。要让内网/断网机房也能玩，
必须把下面三层都堵上，缺一个就永远停在 `Loading, please wait ...`：

| # | 缺什么 | 现象 | 本项目怎么处理 |
| --- | --- | --- | --- |
| 1 | CPython 运行时（`main.js/data/wasm`、`pythons.js`、`vtx.js`、`vt/`） | 白屏或极慢 | `scripts\fetch-web-runtime.ps1` 下到 `media\web\_runtime\0.9.3\`，`build-web.ps1` 改写 `index.html` 里的 CDN 前缀 |
| 2 | 包清单 `index-0.9.3-cp312.json` + `cp312/pygame_ce-*.whl` | 卡在 Loading，控制台停在 `Begin.cross_file.fetch` | 清单和 wheel 一起镜像；清单里的 `-CDN-` 改成本站路径 |
| 3 | `index.html` 里硬编码的远程清单地址（写在 wasm 里，改不动） | 同上，且断网必然超时 | 在页面最前面插一段 `fetch` 拦截，把 `pygame-web.github.io/cdn/` 全部重写到本地镜像 |

```powershell
# 换机器 / 首次部署时，先把运行时拉全（约 33 MB，15 个文件）
powershell -ExecutionPolicy Bypass -File scripts\fetch-web-runtime.ps1
```

还有一个**不在 pygbag 身上、而在 Django 身上**的坑：

> `.tar.gz` 经 `django.views.static.serve` 返回时，Django 会用 mimetypes 猜出
> `(application/x-tar, gzip)` 并自动加上 `Content-Encoding: gzip`，浏览器于是**透明解压**，
> Python 拿到裸 tar，`tarfile` 按 gzip 解析直接抛 `not a gzip file`，
> 引导代码中断 → 画面永远停在 Loading。
> 解决：`config/urls.py` 里的 `serve_media` 把 `.tar.gz` 明确标成 `application/gzip`
> 并去掉 `Content-Encoding`。**换成 nginx / IIS 部署时也要注意别让服务器加这个头。**

### 编译时容易踩的坑

- **音频**：pygbag 的 WASM 运行时只可靠支持 **ogg/wav**，遇到 mp3 直接报错；换成 ogg 或剔除；
- **中文字体**：浏览器里没有系统字体，`SysFont("simhei")` 和 `Font(None)` 都只有 ASCII，
  中文全变 ▯。构建脚本现在会按游戏源码里出现过的汉字裁一个 `_cjk.ttf`（通常 70~90 KB）
  打进包，并在入口最前面注入补丁，接管 `SysFont` / `match_font` / `Font(None)` 三个入口——
  **同学的代码一行都不用改**。裁字体需要 `pip install fonttools`（`.venv-web` 里已经装了）；
- **入口**：pygbag 只接受名为 `main.py` 的入口，脚本已用暂存目录规避；
- **体积**：没用的素材（图片/音频）会在编译前被剔除，否则 `.apk` 会白白大出几十 MB。

> 踩过的坑：`pip` 如果配了国内镜像（本项目环境里是 USTC），装 pygbag 会长时间卡住，
> 加 `-i https://pypi.org/simple` 走官方源即可；pygbag 读源码用系统默认编码，
> 中文注释会报 `gbk codec can't decode`，构建时必须 `PYTHONUTF8=1`（脚本里已设）。

## 测试

```powershell
# 平台：52 个用例，覆盖页面、搜索、筛选、计数、权限、投稿与审核、模型
.\.venv\Scripts\python.exe manage.py test apps.games

# 示例游戏：11 个逻辑用例，不需要 pygame
.\.venv\Scripts\python.exe games_src\neon_snake\test_logic.py
```

## 部署

生产环境别用 `runserver`。完整步骤见 [docs/deploy.md](docs/deploy.md)，包括：

- Linux：gunicorn + Nginx（含静态文件和 media 的配置、systemd 服务）
- Windows：waitress + 计划任务 / NSSM（老师最常问的一种）
- 环境变量、`collectstatic`、备份与升级、安全清单

**Vercel（公网托管）**：见 [docs/deploy-vercel.md](docs/deploy-vercel.md)。
仓库控制在 460MB，游戏产物走 CDN，Python 函数包不到 10MB。
注意 Vercel 上必须挂外部 Postgres（Storage → Neon），SQLite 在那边写不了。

最少需要设置这三个环境变量：

```powershell
$env:DJANGO_SECRET_KEY = "一串随机字符"
$env:DJANGO_DEBUG = "0"
$env:DJANGO_ALLOWED_HOSTS = "game.example.com"
```

Vercel 上额外需要 `DATABASE_URL`（Neon 自动注入）和 `DJANGO_CSRF_TRUSTED_ORIGINS`。

## 常见问题

**Q：为什么下载按钮是灰的，写着「游戏包整理中」？**
A：这条记录既没上传文件也没填外部下载链接。到后台补一个就好。

**Q：能改成需要登录才能看吗？**
A：可以，但没必要。展示页公开是这类平台的核心；如果要限制，给 `apps/games/views.py`
的 `index` / `detail` 加上 `@login_required` 即可。

**Q：想加「按年级 / 班级」筛选？**
A：给 `Game` 加一个字段（比如 `grade`），在 `admin.py` 的 `list_filter` 里加进去，
再在 `views.index` 里多一个 `Q` 条件，模板加一排 chip 就行，改动很小。

**Q：数据怎么备份？**
A：`scripts\backup.ps1` 会把 `db.sqlite3` 和 `media/` 打成 zip。另外记得单独保存
`DJANGO_SECRET_KEY`。

## 后续可以加的东西

- 评论 / 点赞（需要登录体系，Django 自带 auth 直接可用）
- 按「游玩次数」「下载次数」生成周榜、月榜
- 学生上传入口（把 exe 上传权限单独开给某个账号组）
- 游戏截图自动压缩（装 Pillow 后给 `Screenshot.image` 换 `ImageField`）
- 用 `django-sitemap` + 结构化数据提升搜索收录

---

样式与文案都可以直接改：站点名称、标语、描述在 `config/settings.py` 顶部的 `SITE_*` 变量里，
颜色在 `static/css/style.css` 的 `:root` 变量里。
