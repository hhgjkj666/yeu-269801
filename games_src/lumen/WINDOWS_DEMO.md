# Windows 10 展示指南（VS Code + conda）

目标环境：**Windows 10 + VS Code + conda + Python 3.12 + pygame 2.6.1**。  
游戏是纯 Python / pygame，没有外部图片、字体文件或音频素材，不依赖网络。

U 盘里的项目文件夹通常类似：

```text
E:\python_homework11\
  main.py
  lumen\
  docs\
  .vscode\
  environment.yml
  setup_windows_conda.bat
  run_windows.bat
```

盘符以实际为准。**不要直接在压缩包里运行**，先完整解压/保留文件夹结构。

---

## 1. 最快流程（已准备 conda 环境时）

1. 把 U 盘插到 Windows 10 电脑，记下盘符（例如 `E:`）。
2. 打开 VS Code → `File` → `Open Folder...` → 选择 `E:\python_homework11`。
3. 按 `Ctrl+Shift+P`，输入 `Python: Select Interpreter`，选择已有的 conda 环境（其中要装有 pygame 2.6.1）。
4. 打开 `main.py`，按 `F5`，在启动配置中选择 **Lumen Drift (conda)**。
5. 也可以打开 VS Code 终端，确认提示符前有环境名后执行：

```bat
conda activate lumen-drift
python main.py
```

如果这个环境还没建过，见下一节。

> F5 没有反应或提示 debugpy 问题时，直接用“运行而不调试”（`Ctrl+F5`），或在已激活 conda 的终端运行 `python main.py`。展示不依赖调试器。

---

## 2. 从 environment.yml 建环境

### 方法 A：Anaconda Prompt（推荐，最稳）

在开始菜单打开 **Anaconda Prompt**，执行：

```bat
cd /d E:\python_homework11
conda env create -f environment.yml
conda activate lumen-drift
python -c "import pygame; print(pygame.version.ver)"
python main.py
```

最后一条命令应打印：

```text
2.6.1
```

### 方法 B：双击/在终端运行脚本

在 Anaconda Prompt 或已经能识别 `conda` 的终端里：

```bat
cd /d E:\python_homework11
setup_windows_conda.bat
```

脚本会创建（或更新）`lumen-drift` 环境并验证 pygame。之后用 VS Code 选择该解释器，或者双击 `run_windows.bat`。

### 方法 C：已有 conda 环境

如果电脑上已有带 pygame 的 conda 环境，不一定要新建：

```bat
conda activate 你的环境名
python -c "import pygame; print(pygame.version.ver)"
cd /d E:\python_homework11
python main.py
```

然后在 VS Code 里选择这个环境即可。

> **离线演示提前准备**：`conda env create` 第一次需要联网下载 Python 和 pygame wheel。教室里如果没有网络，请提前在演示电脑上建好环境，并先完整跑一遍。游戏运行本身不需要网络。

---

## 3. 在 VS Code 里选 conda 解释器

1. `Ctrl+Shift+P` → `Python: Select Interpreter`。
2. 选择名称中带 `lumen-drift` 的项；Windows 下路径一般类似
   `C:\Users\<用户名>\miniconda3\envs\lumen-drift\python.exe`。
3. 如果列表中没有，执行 `Developer: Reload Window` 后重试。
4. 看 VS Code 右下角/状态栏确认解释器；再按 `F5`，选择 **Lumen Drift (conda)**。
5. 项目里的 `.vscode/launch.json` 已配置：
   - 工作目录固定为项目文件夹；
   - 使用集成终端；
   - 入口为 `main.py`；
   - 隐藏 pygame 的启动提示。

---

## 4. 演示按键

| 按键 | 作用 |
| --- | --- |
| `1` 或不点击按钮直接点击画面 | 单人下潜（也可以点“单人下潜”） |
| `2` | 双人潮汐 |
| `T` | 第 11 课原版鼠标操控 |
| 鼠标移动 | 单人/1P 控制灯尾 |
| `WASD` / 方向键 | 双人模式 2P 移动 |
| `E` | 双人模式 2P 声呐 |
| 左键 / 右键 / `Space` | 单人/1P 声呐 |
| `P` / `Esc` | 暂停 / 继续 |
| 暂停时 `R` | 单人：提前结算；双人：提前结算本局 |
| 暂停时 `Q` | 双人：放弃对战返回标题 |
| `M` | 静音 |
| `F11` | 全屏 / 窗口 |
| 结算页 `R` / `Enter` / 点击 | 再来一局 |
| 结算页 `Esc` | 返回标题 |

双人模式是**同屏本地对战**：1P 鼠标，2P 键盘，不需要两个鼠标或手柄。

---

## 5. 投影/教室设置建议

1. 进入游戏后按 `F11` 全屏；游戏使用固定 1280×720 逻辑分辨率，等比缩放并加黑边，不会把鱼拉扁。
2. Windows 显示缩放建议 100% 或 125%；即使不是，窗口也会等比适配。
3. 游戏窗口可拖动缩放，按 `F11` 可随时全屏。
4. 先按 `M` 试一下静音开关；教室音响音量建议 30%–50%，游戏内默认环境音已经调低。
5. U 盘必须是**可写**的，否则最高分和珊瑚礁无法保存（游戏仍可运行）。
6. 如果希望每次从零演示，退出游戏后删除项目文件夹里的 `save_data.json` 再启动。打包到 U 盘的这份副本会带上打包时的单人成绩和珊瑚；不想要这份进度就删掉它。

---

## 6. 课堂演示顺序

1. **标题页**：移动鼠标，让鱼跟随、停住后绕光标巡游。
2. **单人下潜**：拾取 3–5 连光 → 在暗刺旁用声呐 → `P` 暂停 → `R` 提前结算，展示珊瑚和最高分。
3. **双人潮汐**：按 `2` 或点击按钮。让 1P 和 2P 分别移动，强调金色 P2 光晕和标签；展示抢星尘、声呐显形、灯焰。
4. **第 11 课原版**：按 `T`，展示相对鼠标转向与左右键前进/后退，`Esc` 释放鼠标。
5. 回到标题，展示持久化珊瑚数量。

完整规则见项目根目录 [GAMEPLAY.md](GAMEPLAY.md)；技术细节见 [README.md](README.md)。

---

## 7. 常见问题

### `conda` 不是内部或外部命令

不要用普通 PowerShell/CMD 硬跑，先打开 **Anaconda Prompt**；或在安装 conda 时勾选把 conda 加入 PATH。

### VS Code 终端无法激活 conda

把 VS Code 默认终端切换成 **Command Prompt**（`Terminal: Select Default Profile` → Command Prompt），重新开终端；或者直接在 Anaconda Prompt 里输入 `code .` 打开项目。

### 提示找不到 pygame

```bat
conda activate lumen-drift
python -m pip install pygame==2.6.1
```

如果仍然失败，确认选中的解释器是 `...\envs\lumen-drift\python.exe`，而不是系统 Python。

### F5 报 debugpy / Python Debugger 错误

安装 VS Code 的 **Python** 扩展；或不用 F5，在已激活环境的终端运行 `python main.py`。

### 画面被拉伸 / 有黑边

这是刻意的 letterbox。按 `F11` 切换全屏/窗口，或把窗口拉成接近 16:9。

### 没有声音

按 `M` 取消静音；检查 Windows 输出设备；游戏启动参数 `--no-sound` 只用于无音频测试，正常演示不要加。

### 字体显示为方框

Windows 10 自带微软雅黑。若系统被精简，安装中文语言包/微软雅黑，或设置环境变量 `LUMEN_UI_FONT` 指向一个中文字体文件。

### `save_data.json` 写入失败

U 盘写保护/空间已满。取消写保护，或在电脑本地复制一份文件夹再运行。

### 想重置成绩和珊瑚

退出游戏，删除（或改名备份）`save_data.json`，重新运行。它会重新生成 7 株初始珊瑚。

---

## 8. 兼容性说明

- 入口 `main.py` 对 Windows 有独立 DPI awareness 处理，避免高 DPI 下窗口模糊。
- 已避免 macOS 专属 API；渲染使用标准 pygame Surface。
- 依赖只有 pygame；图形/音频全部由代码生成。
- 建议 Windows 10 1903 或更高、至少 4 GB 内存。集成显卡即可运行 1280×720。
