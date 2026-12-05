# 霓虹贪吃蛇 · Neon Snake

用 Python + Pygame 写的示例游戏，也是这个游戏馆的「样板工程」：
界面漂亮、没有外部素材、可以直接打包成 exe 或网页版。

## 目录

```
neon_snake/
├── main.py         # 渲染 + 主循环（pygame）
├── logic.py        # 纯逻辑（不依赖 pygame，可单独测试）
├── test_logic.py   # 单元测试
└── README.md
```

## 在电脑上运行

```powershell
pip install pygame-ce
python main.py
```

> `pygame-ce` 是 pygame 的社区维护版，接口完全兼容，安装更快、更新更勤。
> 也可以直接 `pip install pygame`。

操作：方向键 / WASD 移动，空格暂停，R 重开，Esc 退出。

## 打包成 Windows exe

```powershell
pip install pyinstaller
pyinstaller -F -w -n 霓虹贪吃蛇 main.py
```

产物在 `dist/霓虹贪吃蛇.exe`，大约 12MB，双击即可运行。
因为游戏里没有任何图片/音乐素材，所以不需要 `--add-data`，这是刻意的设计。

## 打包成网页版（浏览器里直接玩）

```powershell
pip install pygbag
pygbag --build main.py
```

产物在 `build/web/`，把整个目录放到静态服务器（或本项目的 `media/web/neon-snake/`），
然后在后台把「网页试玩地址」填成 `index.html` 的完整 URL 即可。

pygbag 的要求都已在 `main.py` 里满足：

- 主循环是 `async def run(self)`，每帧 `await asyncio.sleep(0)`；
- 通过 `asyncio.run()` 启动，桌面端同样能跑；
- 不读取本地资源文件，写文件的操作都包在 `try/except` 里。

## 跑测试

```powershell
python test_logic.py
```

逻辑层和渲染层分开写的好处：改玩法不用开窗口，CI 里也能跑。
