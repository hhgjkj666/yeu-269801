# 12-06 第二批投稿：7 位同学 / 9 款全部转 wasm 并上架

到货位置：`platform/games/_压缩包/`（001、002、015、023、024、026、056）
结果：**9 款全部编译成网页版、逐个无头实测通过、已登记上架**。站上从 39 款变 **48 款**，仍然全是 `web`，带 exe 下载入口 0 款。

| 学号 | 作者 | 游戏 | key | 原型 | 改造要点 |
| --- | --- | --- | --- | --- | --- |
| 001 | 林怡婧 | 小鱼觅食大冒险 | `xiaoyu-food` | pygame 680 行，吃鱼饵/道具/连击 | 初始化拆成 display+font；模块级主循环包成 async；`highscore.txt` 读写全兜住 |
| 002 | 黄翠红 | 兔子和胡萝卜 | `rabbit-carrot` | pygame 105 行，胡萝卜追鼠标 | 只改初始化 + 包 async，一次过 |
| 015 | 卢美霞 | 小兔接胡萝卜 | `catch-carrot` | pygame 333 行 + 4 张图 | 系统字体路径在 wasm 里全 miss，自动落到平台注入的包内中文字体 |
| 023 | 曾婧滢 | 星海贪吃蛇 | `snake-neon` | pygame，星空背景 + 背景图 | 背景图实际在 `media/`，加了 media/ 兜底；`game()`/`main()` 两层循环都 async |
| 023 | 曾婧滢 | 赛博键盘 | `cyber-keyboard` | pygame 1350×650 键帽光效 | 包裹后 `web_alpha` 变局部变量（另一函数里有 `global`），补进 global |
| 023 | 曾婧滢 | 龙息的秘密 | `dragon-secret` | pygame 563 行，对话+探索+打怪 | `BASE_DIR` 从 `__file__` 改 `media`；main 改 async |
| 024 | 张紫蝶 | 愤怒的小鸟 | `angry-birds` | pymunk 刚体物理 442 行 | **重写**：pymunk 在 wasm 里装不了，自写小型刚体（重力/堆叠/坍塌/撞击判定），保留弹弓、3 猪、4 鸟、500/5000 计分 |
| 026 | 卓洁 | 勇者狗狗桌宠 | `dog-pet` | PySide6 桌面宠物 925 行 | **重写**：13 个 GIF 抽帧成精灵图（2.6MB）、wav→ogg、保留状态机/拖拽弹跳/飙车狗/2048 |
| 056 | 林靖凯 | 霓虹打砖块 | `neon-breakout` | pygame 994 行，三类技能 | 删 `from __future__`（pygbag 注入代码在前会 SyntaxError）、存档改相对路径、run 改 async |

## 本轮踩到的新坑（都已写进代码注释）

1. **`from __future__ import annotations` 会让 pygbag 直接起不来**：它在文件最前面注入一段补丁，
   再遇到 `from __future__` 就报 `SyntaxError: from __future__ imports must occur at the beginning of the file`（霓虹打砖块）。
2. **包裹模块级循环会恶化作用域**：别的函数里写了 `global web_alpha`，循环里只做 `web_alpha -= 5`，
   包进 `_pygbag_loop` 后它就是局部变量 → `UnboundLocalError`（赛博键盘）。要把这类名字补进 global 行。
3. **`asyncio.run` 必须留在模块级**（老坑，本轮又一次验证）。
4. **桌面宠物类必须重画**：Qt/PySide6 的透明置顶窗口在浏览器里没有对应物，
   能保留的是 GIF 帧、行为状态机和内置小游戏。
5. 端口变化：8000 被系统 nginx 占用，本地站改在 **8010**；`batch-wasm-round2.py` 与
   `dump-web-console.py` 已默认 8010（可用 `SITE_URL` 覆盖）。

## 附带事项

- 目录：7 位同学都按 `学号_姓名` 归档；曾婧滢一个目录下三个子目录（贪吃蛇/赛博键盘/龙息的秘密）。
- 清理：6 个压缩包 + 015 的未压缩目录已删，临时解压目录也删了，释放约 56MB（`docs/cleanup-2026-12-06.md`）。
- 名单：**已交 45 / 未交 12**（`docs/roster-2026-12-06.md`）。
- 解压工具：这台机器没装 7-Zip 到 PATH，用的是 `E:/tools/7-Zip/7z.exe`（rar/7z 都能解）。

## 待确认

- `games/神秘桌宠/` 仍无学号归属。
- `勇者狗狗桌宠` 的 2048 与飙车狗都能在画布内进（按 1 / 2），但没有做原版的右键菜单动画，若需要可以补。
