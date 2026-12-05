import os
import tkinter as tk
from tkinter import font as tkfont
import keyboard
import pygame
from PIL import Image, ImageTk
from pynput import mouse  # 引入鼠标监听库

# ============================================================
# ==================== 自定义配置区域 =========================
# ============================================================

# ---------- 1. 背景皮肤自定义 ----------
BACKGROUND_IMAGE = "tupian.jpg"  # 背景图片路径，留空则用纯色
BACKGROUND_COLOR = "#1e1e2e"  # 纯色背景（深色）

# ---------- 2. 按键颜色自定义 ----------
KEY_NORMAL_COLOR = "#313244"  # 按键平时的颜色
KEY_ACTIVE_COLOR = "#f38ba8"  # 按键按下去时的颜色（亮起）
KEY_TEXT_COLOR = "#cdd6f4"  # 按键上的文字颜色

# --- ----------
SOUND_SPACE = "manbaout.wav"  # 空格声音，例如 "sounds/space.wav"
SOUND_ENTER = "wkic.wav"  # 回车声音，例如 "sounds/enter.wav"
SOUND_OTHER = "man(1).wav"  # 其他按键声音 (你目前的配置)
SOUND_MOUSE = "man(1).wav"  # 鼠标点击声音（先借用你的 man.wav，有别的可以改）
SOUND_VOLUME = 1.0  # 音量 0.0 ~ 1.0

# ---------- 4. 窗口自定义 ----------
WINDOW_TITLE = "屏幕可视化键盘+鼠标"
WINDOW_WIDTH = 1000
WINDOW_HEIGHT = 650  # 高度增加了，为了放下鼠标图案
FONT_NAME = "Microsoft YaHei"

# ============================================================
# ==================== 自定义配置区域结束 =====================
# ============================================================

# 键盘布局定义
KEYBOARD_LAYOUT = [
    [("`", 1), ("1", 1), ("2", 1), ("3", 1), ("4", 1), ("5", 1), ("6", 1), ("7", 1), ("8", 1), ("9", 1), ("0", 1),
     ("-", 1), ("=", 1), ("Backspace", 2)],
    [("Tab", 1.5), ("Q", 1), ("W", 1), ("E", 1), ("R", 1), ("T", 1), ("Y", 1), ("U", 1), ("I", 1), ("O", 1), ("P", 1),
     ("[", 1), ("]", 1), ("\\", 1.5)],
    [("Caps Lock", 1.8), ("A", 1), ("S", 1), ("D", 1), ("F", 1), ("G", 1), ("H", 1), ("J", 1), ("K", 1), ("L", 1),
     (";", 1), ("'", 1), ("Enter", 2.2)],
    [("Left Shift", 2.3), ("Z", 1), ("X", 1), ("C", 1), ("V", 1), ("B", 1), ("N", 1), ("M", 1), (",", 1), (".", 1),
     ("/", 1), ("Right Shift", 2.7)],
    [("Ctrl", 1.3), ("Win", 1.2), ("Alt", 1.2), ("Space", 6), ("Alt", 1.2), ("Win", 1.2), ("Ctrl", 1.3)]
]


class VirtualKeyboardMouse:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(WINDOW_TITLE)
        self.root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.root.resizable(False, False)

        # 窗口置顶，方便在桌面一直看
        self.root.attributes("-topmost", True)

        # 初始化音效
        self.sounds = {}
        try:
            pygame.mixer.init()
            self._load_sound("space", SOUND_SPACE)
            self._load_sound("enter", SOUND_ENTER)
            self._load_sound("other", SOUND_OTHER)
            self._load_sound("mouse", SOUND_MOUSE)
        except Exception as e:
            print(f"[警告] 音频初始化失败：{e}")

        # 背景 Canvas
        self.canvas = tk.Canvas(root, bg=BACKGROUND_COLOR, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        # 加载背景图
        self.bg_image_original = None
        if BACKGROUND_IMAGE and os.path.isfile(BACKGROUND_IMAGE):
            try:
                self.bg_image_original = Image.open(BACKGROUND_IMAGE).convert("RGB")
                self.bg_image_tk = ImageTk.PhotoImage(
                    self.bg_image_original.resize((WINDOW_WIDTH, WINDOW_HEIGHT), Image.LANCZOS))
                self.canvas.create_image(0, 0, image=self.bg_image_tk, anchor="nw", tags="bg")
                self.canvas.tag_lower("bg")
            except Exception as e:
                print(f"[警告] 背景图加载失败：{e}")

        # 字体设置
        self.key_font = tkfont.Font(family=FONT_NAME, size=11, weight="bold")
        self.mouse_font = tkfont.Font(family=FONT_NAME, size=14, weight="bold")

        # 存储按键 UI：{ "键名": rect_id }
        self.keys_ui = {}
        # 存储鼠标 UI：{ "left": rect_id, ... }
        self.mouse_ui = {}

        # 绘制键盘和鼠标
        self._draw_keyboard()
        self._draw_mouse()

        # 启动监听
        self._hook_keyboard = keyboard.hook(self._on_key_event)
        # pynput 监听鼠标
        self._hook_mouse = mouse.Listener(on_click=self._on_mouse_click)
        self._hook_mouse.start()

        root.bind("<Escape>", lambda e: self.close())

    def _load_sound(self, name: str, path: str):
        if path and os.path.isfile(path):
            try:
                self.sounds[name] = pygame.mixer.Sound(path)
                self.sounds[name].set_volume(SOUND_VOLUME)
            except Exception as e:
                print(f"[警告] 音效加载失败 {path}: {e}")

    def _play_sound(self, name: str):
        snd = self.sounds.get(name)
        if snd:
            try:
                snd.play()
            except Exception:
                pass

    def _draw_keyboard(self):
        start_x, start_y = 30, 40
        key_w, key_h = 55, 55
        gap = 8

        y = start_y
        for row in KEYBOARD_LAYOUT:
            x = start_x
            for key_name, width_scale in row:
                w = key_w * width_scale + gap * (width_scale - 1)

                rect_id = self.canvas.create_rectangle(x, y, x + w, y + key_h, fill=KEY_NORMAL_COLOR, outline="#45475a",
                                                       width=2)
                display_text = key_name.upper() if len(key_name) == 1 else key_name
                self.canvas.create_text(x + w / 2, y + key_h / 2, text=display_text, font=self.key_font,
                                        fill=KEY_TEXT_COLOR)

                self.canvas.tag_bind(rect_id, "<ButtonPress-1>", lambda e, k=key_name: self._flash_key(k))
                self.keys_ui[key_name.lower()] = rect_id
                x += w + gap
            y += key_h + gap

    def _draw_mouse(self):
        # 在键盘下方画鼠标
        mouse_x, mouse_y = 30, 400
        m_w, m_h = 80, 200
        gap = 4

        # 左键
        left_rect = self.canvas.create_rectangle(mouse_x, mouse_y, mouse_x + m_w / 2 - gap, mouse_y + m_h / 2,
                                                 fill=KEY_NORMAL_COLOR, outline="#45475a", width=2)
        self.canvas.create_text(mouse_x + m_w / 4, mouse_y + m_h / 4, text="左键", font=self.mouse_font,
                                fill=KEY_TEXT_COLOR)

        # 右键
        right_rect = self.canvas.create_rectangle(mouse_x + m_w / 2 + gap, mouse_y, mouse_x + m_w, mouse_y + m_h / 2,
                                                  fill=KEY_NORMAL_COLOR, outline="#45475a", width=2)
        self.canvas.create_text(mouse_x + m_w * 3 / 4, mouse_y + m_h / 4, text="右键", font=self.mouse_font,
                                fill=KEY_TEXT_COLOR)

        # 滚轮/中键
        mid_rect = self.canvas.create_rectangle(mouse_x + m_w / 3, mouse_y - 30, mouse_x + m_w * 2 / 3, mouse_y + 20,
                                                fill=KEY_NORMAL_COLOR, outline="#45475a", width=2)
        self.canvas.create_text(mouse_x + m_w / 2, mouse_y - 5, text="中键", font=self.mouse_font, fill=KEY_TEXT_COLOR)

        # 鼠标底座（下半部分）
        self.canvas.create_rectangle(mouse_x, mouse_y + m_h / 2 + gap, mouse_x + m_w, mouse_y + m_h,
                                     fill=KEY_NORMAL_COLOR, outline="#45475a", width=2)

        self.mouse_ui["left"] = left_rect
        self.mouse_ui["right"] = right_rect
        self.mouse_ui["middle"] = mid_rect

        # 绑定鼠标点击UI的事件
        for btn in ["left", "right", "middle"]:
            self.canvas.tag_bind(self.mouse_ui[btn], "<ButtonPress-1>", lambda e, b=btn: self._flash_mouse(b))

    def _on_key_event(self, event):
        if event.event_type != "down":
            return
        key_name = event.name.lower()
        mapping = {
            "space": "space", "enter": "enter", "backspace": "backspace",
            "tab": "tab", "caps lock": "caps lock", "left shift": "left shift",
            "right shift": "right shift", "left ctrl": "ctrl", "right ctrl": "ctrl",
            "left alt": "alt", "right alt": "alt", "left windows": "win"
        }
        mapped_key = mapping.get(key_name, key_name)
        self.root.after(0, self._flash_key, mapped_key)

    def _on_mouse_click(self, x, y, button, pressed):
        if pressed:
            btn_name = str(button).replace("Button.", "")  # left, right, middle
            self.root.after(0, self._flash_mouse, btn_name)

    def _flash_key(self, key_name):
        if key_name in self.keys_ui:
            self._play_sound("space" if key_name == "space" else "enter" if key_name == "enter" else "other")
            self.canvas.itemconfig(self.keys_ui[key_name], fill=KEY_ACTIVE_COLOR)
            self.root.after(50, lambda: self.canvas.itemconfig(self.keys_ui[key_name], fill=KEY_NORMAL_COLOR))

    def _flash_mouse(self, btn_name):
        if btn_name in self.mouse_ui:
            self._play_sound("mouse")
            self.canvas.itemconfig(self.mouse_ui[btn_name], fill=KEY_ACTIVE_COLOR)
            self.root.after(50, lambda: self.canvas.itemconfig(self.mouse_ui[btn_name], fill=KEY_NORMAL_COLOR))

    def close(self):
        try:
            keyboard.unhook(self._hook_keyboard)
            self._hook_mouse.stop()
            pygame.mixer.quit()
        except:
            pass
        self.root.destroy()


def main():
    root = tk.Tk()
    app = VirtualKeyboardMouse(root)
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()


if __name__ == "__main__":
    main()