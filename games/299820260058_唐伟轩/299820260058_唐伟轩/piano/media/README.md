# Sixty One · 61 键键盘钢琴

用 **pygame** 做的 61 键机械键盘画面：画面里是一把完整的 60% 配列机械键盘和一只鼠标，按键盘上的任意键都会发出钢琴音。鼠标只负责画面与互动，也可以点击/拖动琴键来演奏。

![预览](preview.png)

## 运行

**其他电脑（推荐）：** 直接双击 `SixtyOne-Piano.exe`。

- 单文件 exe，约 37 MB，已内置 Python、pygame 和 61 个钢琴音色；
- 不需要安装 Python，也不需要联网；
- 适用于 64 位 Windows 10 / 11；
- 建议放在桌面或下载目录等可写位置；
- 首次打开需要解压运行时，可能需要几秒。若 Windows SmartScreen 提示，点“更多信息 → 仍要运行”。

在本机从源码运行：

```powershell
python virtual_piano.py
```

或双击 `run_piano.bat`。源码运行需要 `pygame 2.6.1` 和 `numpy`：

```powershell
python -m pip install -r requirements.txt
```

## 画面与演奏

- 屏幕上的键盘是标准 60% 配列，共 **61 个键**：14 + 14 + 13 + 12 + 8。
- 每个键帽都印着自己的物理按键名和对应的钢琴音名。
- 按从左到右、从上到下的顺序，61 个键依次对应 **C2 — C7** 的 61 个半音。
- 按下实体键盘上对应的 61 个键位，屏幕键帽会下沉发光，同时演奏该键的钢琴音；支持多键同时按下。
- 鼠标悬停键帽会高亮；按住左键拖动可以滑奏。
- 鼠标滚轮调节音量。

| 操作 | 说明 |
| --- | --- |
| 画面中的 61 个键 | 演奏对应的钢琴音 |
| `Esc` | 演奏 C2（它也是 61 键之一） |
| `F11` | 切换全屏 |
| `F12` / 关闭窗口 | 退出 |
| 鼠标左键 | 点击或拖动琴键演奏 |
| 鼠标滚轮 | 音量加减 |

> 程序是一个乐器，所以 `Esc` 不会退出；请用 `F12` 或关闭窗口。

## 声音

音色不是外部采样，而是启动时用 NumPy 合成的：

- 61 个音高，覆盖 C2–C7，44.1 kHz / 16-bit；
- 加性合成 + 轻微非谐性和双弦失谐，带锤击瞬态、琴体早期反射和自然衰减；
- exe 已内置全部音色，打开即可使用；
- 从源码运行时，首次启动会把 61 个音色写入 `assets/piano_cache/`，之后直接加载缓存。

想重新生成音色，删除 `assets/piano_cache/` 后重新从源码运行。

## 文件

```text
SixtyOne-Piano.exe     可直接复制到其他 Windows 电脑运行的单文件 exe
virtual_piano.py       主程序：键盘/鼠标画面、按键交互、钢琴音色
run_piano.bat          源码运行启动脚本
requirements.txt       Python 依赖
preview.png            画面预览
assets/piano_cache/    61 个钢琴音色（WAV）
assets/icon.ico        程序图标
version_info.txt       exe 版本信息
```
