import tkinter as tk

# ===== 布丁狗配色 =====
COLOR_BG = "#FFF9E8"
COLOR_KEY_NORMAL = "#FFF2CC"
COLOR_KEY_PRESS = "#FFD98E"
COLOR_TEXT = "#6B4F35"
COLOR_BORDER = "#E8C888"
COLOR_MOUSE_FRAME = "#FFEFC8"

# 键盘键位
KEY_ROWS = [
    ["Esc", "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12"],
    ["`", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "=", "Backspace"],
    ["Tab", "Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P", "[", "]", "\\"],
    ["CapsLock", "A", "S", "D", "F", "G", "H", "J", "K", "L", ";", "'", "Enter"],
    ["Shift", "Z", "X", "C", "V", "B", "N", "M", ",", ".", "/", "Shift"],
    ["Ctrl", "Win", "Alt", "Space", "Alt", "Menu", "Ctrl"]
]

KEY_MAP = {
    "Escape": "Esc",
    "F1":"F1","F2":"F2","F3":"F3","F4":"F4","F5":"F5","F6":"F6",
    "F7":"F7","F8":"F8","F9":"F9","F10":"F11","F12":"F12",
    "BackSpace":"Backspace",
    "Tab":"Tab",
    "Caps_Lock":"CapsLock",
    "Return":"Enter",
    "Shift_L":"Shift","Shift_R":"Shift",
    "Control_L":"Ctrl","Control_R":"Ctrl",
    "Alt_L":"Alt","Alt_R":"Alt",
    "space":"Space",
    "Menu":"Menu",
    "grave":"`",
    "minus":"-","equal":"=",
    "bracketleft":"[","bracketright":"]",
    "backslash":"\\",
    "semicolon":";", "apostrophe":"'",
    "comma":",","period":".","slash":"/",
    "0":"0","1":"1","2":"2","3":"3","4":"4","5":"5","6":"6","7":"7","8":"8","9":"9",
    "a":"A","b":"B","c":"C","d":"D","e":"E","f":"F","g":"G","h":"H","i":"I","j":"J","k":"K","l":"L",
    "m":"M","n":"N","o":"O","p":"P","q":"Q","r":"R","s":"S","t":"T","u":"U","v":"V","w":"W","x":"X","y":"Y","z":"Z"
}


class BuDingKeyboard:
    def __init__(self, root):
        self.root = root
        self.root.title("🐶 布丁狗 104键虚拟键盘 + 立体仿真鼠标")
        self.root.configure(bg=COLOR_BG)
        self.btn_dict = {}

        # ========== 显示屏 ==========
        frame_screen = tk.Frame(root, bg="#dddddd", bd=3, relief="solid")
        frame_screen.grid(row=0, column=0, columnspan=2, padx=12, pady=8, sticky="we")

        self.input_text = tk.StringVar()
        screen_entry = tk.Entry(
            frame_screen,
            textvariable=self.input_text,
            font=("Consolas", 16),
            bg="white",
            fg="#222",
            width=50
        )
        screen_entry.pack(padx=6, pady=6, fill="x")

        # ========== 标题 ==========
        title_label = tk.Label(
            root,
            text="🐶 布丁狗虚拟键盘 + 立体仿真鼠标 🦴",
            bg=COLOR_BG,
            fg=COLOR_TEXT,
            font=("微软雅黑", 14, "bold")
        )
        title_label.grid(row=1, column=0, columnspan=2, pady=4)

        # ========== 键盘区域 ==========
        frame_keyboard = tk.Frame(root, bg=COLOR_BG)
        frame_keyboard.grid(row=2, column=0, padx=10, pady=5, sticky="nw")

        decoration_label = tk.Label(
            frame_keyboard,
            text="🐶 布丁狗键盘 🦴  ✨",
            bg=COLOR_BG,
            fg=COLOR_TEXT,
            font=("微软雅黑", 10, "bold")
        )
        decoration_label.pack(anchor="w", pady=(0, 4))

        for row in KEY_ROWS:
            row_frame = tk.Frame(frame_keyboard, bg=COLOR_BG)
            row_frame.pack()
            for k in row:
                w, h = 46, 38
                if k == "Space":
                    w = 210
                elif k in ["Backspace", "Enter", "Tab"]:
                    w = 74
                elif k == "CapsLock":
                    w = 68
                elif k == "Shift":
                    w = 78

                btn = tk.Button(
                    row_frame,
                    text=k,
                    bg=COLOR_KEY_NORMAL,
                    fg=COLOR_TEXT,
                    font=("微软雅黑", 8, "bold"),
                    relief="solid",
                    bd=2,
                    command=lambda t=k: self.press_btn(t)
                )
                btn.config(width=max(3, w // 9), height=max(2, h // 18))
                btn.pack(side="left", padx=1, pady=1)
                self.btn_dict[k] = btn

        # 布丁狗贴纸装饰区
        sticker_frame = tk.Frame(frame_keyboard, bg=COLOR_BG)
        sticker_frame.pack(fill="x", pady=6)

        stickers = [
            "🐾", "🍮", "🦴", "🐶", "布丁狗", "✨", "🎀", "🐾"
        ]
        for s in stickers:
            tk.Label(
                sticker_frame,
                text=s,
                bg=COLOR_BG,
                fg=COLOR_TEXT,
                font=("微软雅黑", 12 if len(s) == 1 else 10, "bold")
            ).pack(side="left", padx=6)

        # ========== 立体仿真鼠标区域（Canvas手绘） ==========
        frame_mouse = tk.Frame(root, bg=COLOR_MOUSE_FRAME, bd=3, relief="solid")
        frame_mouse.grid(row=2, column=1, padx=10, pady=5, sticky="nw")

        mouse_title = tk.Label(
            frame_mouse,
            text="🖱️ 虚拟鼠标",
            bg=COLOR_MOUSE_FRAME,
            fg=COLOR_TEXT,
            font=("微软雅黑", 12, "bold")
        )
        mouse_title.pack(pady=6)

        # 画布，用来画立体鼠标
        self.mouse_canvas = tk.Canvas(frame_mouse, width=200, height=260, bg=COLOR_MOUSE_FRAME, highlightthickness=0)
        self.mouse_canvas.pack(padx=4, pady=4)

        # 绘制奶油白立体鼠标，分层阴影+高光
        self.draw_3d_mouse()

        # 绑定画布点击区域
        self.mouse_canvas.bind("<Button-1>", self.on_mouse_click)

        # 信息提示文字
        self.mouse_info = tk.Label(
            frame_mouse,
            text="🖱️ 点击：鼠标左键",
            bg=COLOR_MOUSE_FRAME,
            fg=COLOR_TEXT,
            font=("微软雅黑", 10)
        )
        self.mouse_info.pack(pady=4)

        # 滚轮前后按钮
        wheel_btn_frame = tk.Frame(frame_mouse, bg=COLOR_MOUSE_FRAME)
        wheel_btn_frame.pack(pady=6)
        tk.Button(
            wheel_btn_frame,
            text="滚轮向前",
            bg=COLOR_KEY_NORMAL,
            fg=COLOR_TEXT,
            font=("微软雅黑", 9, "bold"),
            width=10,
            command=lambda: self.mouse_info.config(text="🖱️ 滚轮向前滚动")
        ).grid(row=0, column=0, padx=4)
        tk.Button(
            wheel_btn_frame,
            text="滚轮向后",
            bg=COLOR_KEY_NORMAL,
            fg=COLOR_TEXT,
            font=("微软雅黑", 9, "bold"),
            width=10,
            command=lambda: self.mouse_info.config(text="🖱️ 滚轮向后滚动")
        ).grid(row=0, column=1, padx=4)

        # 鼠标区底部贴纸
        bottom_sticker_frame = tk.Frame(frame_mouse, bg=COLOR_MOUSE_FRAME)
        bottom_sticker_frame.pack(pady=4)
        for s in ["🐾", "🦴", "🐶", "✨"]:
            tk.Label(
                bottom_sticker_frame,
                text=s,
                bg=COLOR_MOUSE_FRAME,
                fg=COLOR_TEXT,
                font=("微软雅黑", 12, "bold")
            ).pack(side="left", padx=4)

        # 键盘、滚轮事件绑定
        root.bind("<Key>", self.on_key_down)
        root.bind("<MouseWheel>", self.on_wheel)

    def draw_3d_mouse(self):
        c = self.mouse_canvas
        # 鼠标外轮廓，圆润仿真造型，奶油白色系
        # 底层阴影
        c.create_oval(22, 22, 178, 232, fill="#e6d9bc", outline="#c9b494", width=2)
        # 鼠标主体外壳（奶油米白）
        c.create_oval(20, 20, 176, 230, fill="#fff6e6", outline="#ddc7a1", width=2)
        # 顶部高光，营造曲面立体
        c.create_oval(32, 28, 164, 110, fill="#fffbf4", outline="")
        # 分割线：左键右键分界线
        c.create_line(98, 34, 98, 102, fill="#d6bc96", width=2)
        # 滚轮（中间凸起的滚轮）
        c.create_oval(84, 52, 116, 84, fill="#f0ddbf", outline="#b89f7b", width=2)
        c.create_line(100, 54, 100, 82, fill="#c9b08e", width=1)
        # 文字标注
        c.create_text(58, 140, text="鼠标左键", fill=COLOR_TEXT, font=("微软雅黑", 11, "bold"))
        c.create_text(100, 164, text="滚轮", fill=COLOR_TEXT, font=("微软雅黑", 11, "bold"))
        c.create_text(142, 140, text="鼠标右键", fill=COLOR_TEXT, font=("微软雅黑", 11, "bold"))

    def on_mouse_click(self, event):
        x, y = event.x, event.y
        # 判断点击区域
        if 84 < x < 116 and 52 < y < 84:
            self.mouse_info.config(text="🖱️ 按下鼠标滚轮")
        elif x < 98:
            self.mouse_info.config(text="🖱️ 点击：鼠标左键")
        else:
            self.mouse_info.config(text="🖱️ 点击：鼠标右键")

    def press_btn(self, key_name):
        btn = self.btn_dict.get(key_name)
        if btn:
            btn.config(bg=COLOR_KEY_PRESS)
            self.root.after(250, lambda: btn.config(bg=COLOR_KEY_NORMAL))

        current = self.input_text.get()
        if key_name == "Backspace":
            self.input_text.set(current[:-1])
        elif key_name == "Space":
            self.input_text.set(current + " ")
        elif key_name == "Enter":
            self.input_text.set(current + "\n")
        elif key_name in ["Esc", "Tab", "CapsLock", "Shift", "Ctrl", "Alt", "Win", "Menu"]:
            pass
        else:
            self.input_text.set(current + key_name)

    def on_key_down(self, event):
        tk_name = event.keysym
        show_name = KEY_MAP.get(tk_name)
        if show_name and show_name in self.btn_dict:
            self.press_btn(show_name)

    def on_wheel(self, event):
        if event.delta > 0:
            self.mouse_info.config(text="🖱️ 滚轮向前滚动")
        else:
            self.mouse_info.config(text="🖱️ 滚轮向后滚动")


if __name__ == "__main__":
    main_root = tk.Tk()
    app = BuDingKeyboard(main_root)
    main_root.mainloop()
