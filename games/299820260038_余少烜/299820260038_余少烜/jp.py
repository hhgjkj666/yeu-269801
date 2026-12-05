# -*- coding: utf-8 -*-
"""
虚拟键盘 + 虚拟鼠标
------------------------------------------------------------
· 按键常态为淡蓝色，按下时变成深蓝色（文字变白）
· 鼠标点击虚拟按键：高亮一瞬间，颜色立即恢复
· 按下实体键盘 → 按住持续高亮，松开复原
· 支持Shift大小写、CapsLock、退格、回车、空格
· 右侧虚拟鼠标：实体左键→左键变红；实体右键→右键变红；中键滚轮→滚轮变红
运行：python virtual_keyboard.py
"""
import tkinter as tk

# ==================== 键盘配色 ====================
WIN_BG      = "#EAF6FD"   # 窗口背景
KEY_BG      = "#BFE0F5"   # 按键常态：淡蓝色
KEY_BG_DOWN = "#4A90D9"   # 按键按下：深蓝色
KEY_BORDER  = "#93C4E3"   # 按键描边
KEY_FG      = "#12405E"   # 按键文字
KEY_FG_DOWN = "#FFFFFF"   # 按下时文字
TITLE_FG    = "#2E5B7D"
STATUS_FG   = "#7FA8C4"

# ==================== 鼠标配色 ====================
MOUSE_OUTER = "#aaaaaa"
MOUSE_MID   = "#bbbbbb"
MOUSE_TOP   = "#777777"
MOUSE_WHEEL = "#cccccc"
MOUSE_LINE  = "#444444"
MOUSE_RED   = "#ff4444"

# ==================== 键盘尺寸 ====================
UNIT_W, UNIT_H, GAP = 46, 46, 6
MARGIN = 18
RADIUS = 8
FONT_FAMILY = "Microsoft YaHei UI"
FLASH_DELAY = 80  # 鼠标点击高亮持续时长(ms)，越小闪得越快

def make_key(label, w=1, keyid=None, chars=""):
    return {"label": label, "w": w, "id": keyid or label.lower(), "chars": chars}

ROWS = [
    # 第 1 行：数字/符号 + Backspace
    [
        make_key("`", chars="`~"),
        make_key("1", chars="1!"),
        make_key("2", chars="2@"),
        make_key("3", chars="3#"),
        make_key("4", chars="4$"),
        make_key("5", chars="5%"),
        make_key("6", chars="6^"),
        make_key("7", chars="7&"),
        make_key("8", chars="8*"),
        make_key("9", chars="9("),
        make_key("0", chars="0)"),
        make_key("-", chars="-_"),
        make_key("=", chars="=+"),
        make_key("Backspace", 2, "backspace"),
    ],
    # 第 2 行
    [
        make_key("Tab", 1.5, "tab"),
        make_key("Q", chars="qQ"),
        make_key("W", chars="wW"),
        make_key("E", chars="eE"),
        make_key("R", chars="rR"),
        make_key("T", chars="tT"),
        make_key("Y", chars="yY"),
        make_key("U", chars="uU"),
        make_key("I", chars="iI"),
        make_key("O", chars="oO"),
        make_key("P", chars="pP"),
        make_key("[", chars="[{"),
        make_key("]", chars="]}"),
        make_key("\\", 1.5, "backslash", chars="\\|"),
    ],
    # 第 3 行
    [
        make_key("Caps", 1.75, "capslock"),
        make_key("A", chars="aA"),
        make_key("S", chars="sS"),
        make_key("D", chars="dD"),
        make_key("F", chars="fF"),
        make_key("G", chars="gG"),
        make_key("H", chars="hH"),
        make_key("J", chars="jJ"),
        make_key("K", chars="kK"),
        make_key("L", chars="lL"),
        make_key(";", chars=";:"),
        make_key("'", chars="'\'"),
        make_key("Enter", 2.25, "return"),
    ],
    # 第 4 行
    [
        make_key("Shift", 2.25, "shift_l"),
        make_key("Z", chars="zZ"),
        make_key("X", chars="xX"),
        make_key("C", chars="cC"),
        make_key("V", chars="vV"),
        make_key("B", chars="bB"),
        make_key("N", chars="nN"),
        make_key("M", chars="mM"),
        make_key(",", chars=",<"),
        make_key(".", chars=".>"),
        make_key("/", chars="/?"),
        make_key("Shift", 2.75, "shift_r"),
    ],
    # 第 5 行
    [
        make_key("Ctrl", 1.25, "control_l"),
        make_key("Win", 1.25, "win_l"),
        make_key("Alt", 1.25, "alt_l"),
        make_key("Space", 6.25, "space", chars=" "),
        make_key("Alt", 1.25, "alt_r"),
        make_key("Win", 1.25, "win_r"),
        make_key("Menu", 1.25, "menu"),
        make_key("Ctrl", 1.25, "control_r"),
    ],
]

# keysym 与按键 id 名称不一致的，需要手动映射
SPECIAL_KEYSYM = {
    "Caps_Lock": "capslock",
    "Super_L": "win_l",
    "Super_R": "win_r",
    "Return": "return",
    "BackSpace": "backspace",
    "space": "space",
}

def round_rect(canvas, x1, y1, x2, y2, r, **kw):
    """在 Canvas 上画一个圆角矩形"""
    pts = [
        x1 + r, y1, x2 - r, y1, x2, y1,
        x2, y1 + r, x2, y2 - r, x2, y2,
        x2 - r, y2, x1 + r, y2, x1, y2,
        x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(pts, smooth=True, **kw)


class VirtualKeyboard:
    def __init__(self, parent_frame, status_var, input_var):
        self.status = status_var
        self.input_var = input_var
        self.key_items = {}       # keyid -> [(rect_id, text_id), ...]
        self.char_map = {}        # 字符(小写) -> keyid
        self.pressed = set()      # 当前处于按下状态的 keyid（实体键盘用）
        self._mouse_key = None
        self.shift_on = False
        self.caps_on = False

        w = 15 * (UNIT_W + GAP) - GAP + 2 * MARGIN
        h = 5 * (UNIT_H + GAP) - GAP + 2 * MARGIN
        self.canvas = tk.Canvas(parent_frame, width=w, height=h, bg=WIN_BG,
                                highlightthickness=0)
        self.canvas.pack(padx=0, pady=0)
        self._build()

    # ---------- 绘制 ----------
    def _build(self):
        y = MARGIN
        for row in ROWS:
            x = MARGIN
            for key in row:
                kw = key["w"] * (UNIT_W + GAP) - GAP
                self._draw_key(x, y, kw, UNIT_H, key)
                x += key["w"] * (UNIT_W + GAP)
            y += UNIT_H + GAP

    def _draw_key(self, x, y, w, h, key):
        kd = key["id"]
        tag = "k_" + kd
        rect = round_rect(self.canvas, x, y, x + w, y + h, RADIUS,
                          fill=KEY_BG, outline=KEY_BORDER, width=1,
                          tags=("key", tag))
        size = 12 if len(key["label"]) == 1 else 9
        txt = self.canvas.create_text(
            x + w / 2, y + h / 2, text=key["label"], fill=KEY_FG,
            font=(FONT_FAMILY, size, "bold"), tags=("key", tag))
        self.key_items.setdefault(kd, []).append((rect, txt))
        for ch in key["chars"]:
            self.char_map.setdefault(ch.lower(), kd)
        self.canvas.tag_bind(tag, "<ButtonPress-1>",
                             lambda e, k=kd: self._mouse_press(k))
        self.canvas.tag_bind(tag, "<ButtonRelease-1>",
                             lambda e, k=kd: self._mouse_release(k))

    # ---------- 高亮控制 ----------
    def press(self, kd):
        if kd in self.pressed:
            return
        self.pressed.add(kd)
        for rect, txt in self.key_items.get(kd, ()):
            self.canvas.itemconfig(rect, fill=KEY_BG_DOWN, outline=KEY_BG_DOWN)
            self.canvas.itemconfig(txt, fill=KEY_FG_DOWN)

    def release(self, kd):
        self.pressed.discard(kd)
        for rect, txt in self.key_items.get(kd, ()):
            self.canvas.itemconfig(rect, fill=KEY_BG, outline=KEY_BORDER)
            self.canvas.itemconfig(txt, fill=KEY_FG)

    def release_all(self):
        for kd in list(self.pressed):
            self.release(kd)

    # ---------- 鼠标（点击闪一下，立刻恢复）----------
    def _mouse_press(self, kd):
        self._mouse_key = kd
        self.press(kd)
        self.status.set(f"鼠标点击：{self._label(kd)}")
        self.handle_input(kd)
        # 延时自动恢复颜色，实现点击一闪而过
        self.canvas.after(FLASH_DELAY, lambda: self.release(kd))

    def _mouse_release(self, kd):
        self._mouse_key = None

    def _on_canvas_release(self, event):
        self._mouse_key = None

    # ---------- 输入处理核心 ----------
    def handle_input(self, kd):
        text = self.input_var.get()
        # Shift
        if kd in ("shift_l", "shift_r"):
            self.shift_on = True
            return
        # CapsLock
        if kd == "capslock":
            self.caps_on = not self.caps_on
            return
        # Backspace
        if kd == "backspace":
            text = text[:-1]
        # Enter
        elif kd == "return":
            text += "\n"
        # Space
        elif kd == "space":
            text += " "
        # 字母数字符号
        else:
            c = self.get_char_by_keyid(kd)
            if c is not None:
                text += c
        self.input_var.set(text)

    def get_char_by_keyid(self, kd):
        """根据按键id，结合Shift/Caps返回对应字符"""
        for row in ROWS:
            for k in row:
                if k["id"] == kd:
                    char_list = k["chars"]
                    if len(char_list) >= 2:
                        if self.shift_on:
                            ch = char_list[1]
                        else:
                            ch = char_list[0]
                        # 字母 Caps 判断
                        if ch.isalpha():
                            if self.caps_on ^ self.shift_on:
                                ch = ch.upper()
                            else:
                                ch = ch.lower()
                        self.shift_on = False
                        return ch
                    elif len(char_list) == 1:
                        return char_list[0]
        return None

    # ---------- 实体键盘 ----------
    def _resolve(self, event):
        ks = event.keysym
        if ks in SPECIAL_KEYSYM:
            return SPECIAL_KEYSYM[ks]
        low = ks.lower()
        if low in self.key_items:
            return low
        if event.char:
            return self.char_map.get(event.char.lower())
        return None

    def on_key_press(self, event):
        kd = self._resolve(event)
        if kd:
            self.press(kd)
            self.status.set(f"键盘按下：{self._label(kd)}")
            self.handle_input(kd)

    def on_key_release(self, event):
        kd = self._resolve(event)
        if kd:
            self.release(kd)
            # shift松开取消
            if kd in ("shift_l", "shift_r"):
                self.shift_on = False

    # ---------- 工具 ----------
    def _label(self, kd):
        for row in ROWS:
            for key in row:
                if key["id"] == kd:
                    return key["label"]
        return kd


# ===================== 虚拟鼠标组件 =====================
class VirtualMouse:
    def __init__(self, parent):
        self.parent = parent
        self.canvas = tk.Canvas(parent, width=220, height=320, bg=WIN_BG, highlightthickness=0)
        self.canvas.pack()
        self.press_type = None  # None / left / right / wheel
        self.draw()

    def draw(self):
        self.canvas.delete("all")
        left_c = MOUSE_TOP
        right_c = MOUSE_TOP
        wheel_c = MOUSE_WHEEL
        if self.press_type == "left":
            left_c = MOUSE_RED
        elif self.press_type == "right":
            right_c = MOUSE_RED
        elif self.press_type == "wheel":
            wheel_c = MOUSE_RED

        # 外层大椭圆
        self.canvas.create_oval(20, 15, 200, 305, fill=MOUSE_OUTER, outline="")
        # 中间层椭圆
        self.canvas.create_oval(32, 28, 188, 292, fill=MOUSE_MID, outline="")

        # 左按键
        self.canvas.create_polygon(50, 15, 110, 15, 110, 180, 50, 180, fill=left_c, outline="")
        self.canvas.create_arc(50, 110, 110, 180, start=180, extent=180, fill=left_c, outline="")
        # 右按键
        self.canvas.create_polygon(110, 15, 170, 15, 170, 180, 110, 180, fill=right_c, outline="")
        self.canvas.create_arc(110, 110, 170, 180, start=0, extent=180, fill=right_c, outline="")

        # 中间分割竖线
        self.canvas.create_line(110, 15, 110, 195, fill=MOUSE_LINE, width=3)
        # 滚轮
        self.canvas.create_oval(85, 50, 135, 110, outline=MOUSE_LINE, width=3)
        self.canvas.create_oval(90, 55, 130, 105, fill=wheel_c, outline="")

    def set_press(self, ptype):
        self.press_type = ptype
        self.draw()


if __name__ == "__main__":
    root = tk.Tk()
    root.title("虚拟键盘 + 虚拟鼠标")
    root.config(bg=WIN_BG)

    input_var = tk.StringVar()
    status_var = tk.StringVar(value="就绪")

    # 输入框
    entry = tk.Entry(root, textvariable=input_var, font=("Microsoft YaHei UI", 14))
    entry.pack(fill=tk.X, padx=16, pady=10)
    entry.focus()

    # 状态栏
    status_label = tk.Label(root, textvariable=status_var, fg=STATUS_FG, bg=WIN_BG,
                            font=("Microsoft YaHei UI", 10))
    status_label.pack(pady=(0, 8))

    # 主横向布局：左键盘，右鼠标
    main_frame = tk.Frame(root, bg=WIN_BG)
    main_frame.pack()

    frame_kb = tk.Frame(main_frame, bg=WIN_BG)
    frame_kb.grid(row=0, column=0)

    frame_mouse = tk.Frame(main_frame, bg=WIN_BG)
    frame_mouse.grid(row=0, column=1, padx=(30, 0), sticky="n")

    tk.Label(frame_mouse, text="虚拟鼠标", font=("Microsoft YaHei UI", 11), bg=WIN_BG, fg=TITLE_FG).pack(pady=(0,6))

    kb = VirtualKeyboard(frame_kb, status_var, input_var)
    vm = VirtualMouse(frame_mouse)

    # 绑定实体键盘事件
    root.bind("<KeyPress>", kb.on_key_press)
    root.bind("<KeyRelease>", kb.on_key_release)
    kb.canvas.bind("<ButtonRelease-1>", kb._on_canvas_release)
    kb.canvas.bind("<ButtonPress-1>", lambda e: root.focus_set())

    # 绑定实体鼠标按键事件，驱动虚拟鼠标
    def on_real_mouse_down(event):
        t = None
        if event.num == 1:
            t = "left"
        elif event.num == 2:
            t = "wheel"
        elif event.num == 3:
            t = "right"
        if t is not None:
            vm.set_press(t)

    def on_real_mouse_up(event):
        vm.set_press(None)

    root.bind("<ButtonPress-1>", on_real_mouse_down)
    root.bind("<ButtonRelease-1>", on_real_mouse_up)
    root.bind("<ButtonPress-2>", on_real_mouse_down)
    root.bind("<ButtonRelease-2>", on_real_mouse_up)
    root.bind("<ButtonPress-3>", on_real_mouse_down)
    root.bind("<ButtonRelease-3>", on_real_mouse_up)

    root.mainloop()
