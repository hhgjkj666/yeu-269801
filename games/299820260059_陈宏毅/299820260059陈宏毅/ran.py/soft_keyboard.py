
from __future__ import annotations

import array
import math
import os
import random
import pygame
import sys

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")






MAIN_UNITS = 15.0
NAV_GAP = 0.35
NAV_X = MAIN_UNITS + NAV_GAP
TOTAL_UNITS = NAV_X + 3.0
ROWS = 6
MARGIN = 28
TOP_H = 164
BOTTOM_H = 44

SCALE_MIN = 0.72
SCALE_MAX = 1.30
SCALE_STEP = 0.08

BG_TOP = (246, 248, 252)
BG_BOTTOM = (226, 232, 242)
PANEL = (252, 253, 255)
PANEL_BORDER = (219, 225, 235)
INK = (27, 31, 39)
MUTED = (108, 117, 133)
FAINT = (151, 159, 172)
ACCENT = (79, 102, 241)
ACCENT_SOFT = (231, 235, 255)
PLATE = (215, 222, 233)
PLATE_DARK = (198, 206, 220)

WHITE = (255, 255, 255)
PRESS_FACE = (16, 18, 23)
KEY_SIDE = (203, 210, 222)
KEY_BORDER = (203, 211, 224)

FPS = 60


def clamp(value, low, high):
    return max(low, min(high, value))


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    t = clamp(t, 0.0, 1.0)
    return (
        int(round(lerp(c1[0], c2[0], t))),
        int(round(lerp(c1[1], c2[1], t))),
        int(round(lerp(c1[2], c2[2], t))),
    )


def rounded_shadow(surface, rect, radius, offset=(0, 5), alpha=42, color=(40, 48, 64)):
    """在 surface 上画一个柔和的圆角投影。"""
    x, y = offset
    shadow = pygame.Surface((rect.w + 20, rect.h + 20), pygame.SRCALPHA)
    pygame.draw.rect(
        shadow,
        (*color, alpha),
        pygame.Rect(10 + x, 10 + y, rect.w, rect.h),
        border_radius=radius,
    )
    surface.blit(shadow, (rect.x - 10, rect.y - 10))


# ---------------------------------------------------------------------------
# 字体
# ---------------------------------------------------------------------------

class FontBook:


    UI_REGULAR = [
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\Deng.ttf",
        r"C:\Windows\Fonts\simhei.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ]
    UI_BOLD = [
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\Dengb.ttf",
        r"C:\Windows\Fonts\simhei.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    ]
    KEY_REGULAR = [
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    KEY_BOLD = [
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]

    def __init__(self):
        self.cache = {}

    def _load(self, paths, size, bold):
        for path in paths:
            if os.path.exists(path):
                try:
                    return pygame.font.Font(path, size)
                except Exception:
                    continue
        names = "Microsoft YaHei UI,Segoe UI,Arial,Noto Sans CJK SC,DejaVu Sans"
        return pygame.font.SysFont(names, size, bold=bold)

    def get(self, size, bold=False, ui=False):
        size = max(8, int(size))
        key = (size, bool(bold), bool(ui))
        if key not in self.cache:
            if ui:
                paths = self.UI_BOLD if bold else self.UI_REGULAR
            else:
                paths = self.KEY_BOLD if bold else self.KEY_REGULAR
            self.cache[key] = self._load(paths, size, bold)
        return self.cache[key]

    def fit(self, text, max_width, max_size, bold=False, ui=False, min_size=8):
        for size in range(int(max_size), min_size - 1, -1):
            if self.get(size, bold, ui).size(text)[0] <= max_width:
                return size
        return min_size


class Key:
    def __init__(self, spec, x, row, app):
        self.app = app
        self.id = spec["id"]
        self.label = spec["label"]
        self.w = spec["w"]
        self.row = row
        self.action = spec.get("action", "none")
        self.output = spec.get("output", "")
        self.phys_name = spec.get("phys")
        self.phys = spec.get("phys_key")
        self.shift_label = spec.get("shift_label")
        self.shift_output = spec.get("shift_output")
        self.x = x

        self.default_label = self.label
        self.default_output = self.output
        self.default_phys_name = self.phys_name
        self.default_phys = self.phys
        self.default_shift_label = self.shift_label
        self.default_shift_output = self.shift_output

        self.rect = pygame.Rect(0, 0, 0, 0)
        self.face_rect = pygame.Rect(0, 0, 0, 0)
        self.press = 0.0
        self.font_size = 18
        self.shift_font_size = 10
        self.ui_font = False
        self.hover = False

    @property
    def down(self):
        return self.app.is_key_down(self.id)

    def restore_default(self):
        self.label = self.default_label
        self.output = self.default_output
        self.phys_name = self.default_phys_name
        self.phys = self.default_phys
        self.shift_label = self.default_shift_label
        self.shift_output = self.default_shift_output

    def output_text(self):
        if self.action != "text":
            return ""
        shift = self.app.shift_active()
        if len(self.output) == 1 and self.output.isalpha():
            # Caps Lock 与 Shift 同时按下时恢复小写，和真实键盘一致
            upper = self.app.caps_on != shift
            return self.output.upper() if upper else self.output.lower()
        if shift and self.shift_output:
            return self.shift_output
        return self.output



class TextField:
    def __init__(self, text="", max_len=24):
        self.text = str(text)
        self.cursor = len(self.text)
        self.max_len = max_len

    def set_text(self, text):
        self.text = str(text)[: self.max_len]
        self.cursor = len(self.text)

    def insert(self, s):
        s = "".join(ch for ch in s if ch.isprintable())
        if not s:
            return
        room = self.max_len - len(self.text)
        if room <= 0:
            return
        s = s[:room]
        self.text = self.text[: self.cursor] + s + self.text[self.cursor :]
        self.cursor += len(s)

    def backspace(self):
        if self.cursor > 0:
            self.text = self.text[: self.cursor - 1] + self.text[self.cursor :]
            self.cursor -= 1

    def delete(self):
        if self.cursor < len(self.text):
            self.text = self.text[: self.cursor] + self.text[self.cursor + 1 :]

    def left(self):
        self.cursor = max(0, self.cursor - 1)

    def right(self):
        self.cursor = min(len(self.text), self.cursor + 1)

    def home(self):
        self.cursor = 0

    def end(self):
        self.cursor = len(self.text)



def make_spec(
    key_id,
    label,
    width,
    action="none",
    output="",
    phys=None,
    shift_label=None,
    shift_output=None,
):
    spec = {
        "id": key_id,
        "label": label,
        "w": width,
        "action": action,
        "output": output,
        "phys": phys,
        "shift_label": shift_label,
        "shift_output": shift_output,
    }
    if phys:
        # pygame 的字母常量是小写 K_a，功能键则是 K_ESCAPE / K_F1
        attr = "K_" + (phys if len(phys) == 1 and phys.isalpha() else phys.upper())
        spec["phys_key"] = getattr(pygame, attr, None)
    else:
        spec["phys_key"] = None
    return spec


def gap(width):
    return {"gap": width}


def build_main_rows():
    rows = []

    row = [
        make_spec("esc", "Esc", 1.2, "escape", phys="escape"),
        make_spec("f1", "F1", 1.0, phys="f1"),
        make_spec("f2", "F2", 1.0, phys="f2"),
        make_spec("f3", "F3", 1.0, phys="f3"),
        make_spec("f4", "F4", 1.0, phys="f4"),
        gap(0.3),
        make_spec("f5", "F5", 1.0, phys="f5"),
        make_spec("f6", "F6", 1.0, phys="f6"),
        make_spec("f7", "F7", 1.0, phys="f7"),
        make_spec("f8", "F8", 1.0, phys="f8"),
        gap(0.3),
        make_spec("f9", "F9", 1.0, phys="f9"),
        make_spec("f10", "F10", 1.0, phys="f10"),
        make_spec("f11", "F11", 1.0, phys="f11"),
        make_spec("f12", "F12", 1.0, phys="f12"),
        make_spec("del", "Del", 1.2, "delete", phys="delete"),
    ]
    rows.append(row)

    row = []
    number_keys = [
        ("`", "~"),
        ("1", "!"),
        ("2", "@"),
        ("3", "#"),
        ("4", "$"),
        ("5", "%"),
        ("6", "^"),
        ("7", "&"),
        ("8", "*"),
        ("9", "("),
        ("0", ")"),
        ("-", "_"),
        ("=", "+"),
    ]
    for i, (label, shifted) in enumerate(number_keys):
        key_id = "grave" if i == 0 else ("minus" if label == "-" else ("equal" if label == "=" else label))
        phys = "backquote" if i == 0 else (
            "minus" if label == "-" else ("equals" if label == "=" else label)
        )
        row.append(
            make_spec(
                key_id,
                label,
                1.0,
                "text",
                label,
                phys=phys,
                shift_label=shifted,
                shift_output=shifted,
            )
        )
    row.append(make_spec("backspace", "Backspace", 2.0, "backspace", phys="backspace"))
    rows.append(row)

    # 第三行：Tab + QWERTYUIOP + [ ] \
    row = [make_spec("tab", "Tab", 1.5, "tab", phys="tab")]
    for ch in "qwertyuiop":
        row.append(make_spec(ch, ch.upper(), 1.0, "text", ch, phys=ch))
    row.append(
        make_spec("leftbracket", "[", 1.0, "text", "[", phys="leftbracket", shift_label="{", shift_output="{")
    )
    row.append(
        make_spec("rightbracket", "]", 1.0, "text", "]", phys="rightbracket", shift_label="}", shift_output="}")
    )
    row.append(
        make_spec("backslash", "\\", 1.5, "text", "\\", phys="backslash", shift_label="|", shift_output="|")
    )
    rows.append(row)

    # 第四行：Caps + ASDFGHJKL + ; ' + Enter
    row = [make_spec("caps", "Caps", 1.75, "caps", phys="capslock")]
    for ch in "asdfghjkl":
        row.append(make_spec(ch, ch.upper(), 1.0, "text", ch, phys=ch))
    row.append(
        make_spec("semicolon", ";", 1.0, "text", ";", phys="semicolon", shift_label=":", shift_output=":")
    )
    row.append(
        make_spec("quote", "'", 1.0, "text", "'", phys="quote", shift_label='"', shift_output='"')
    )
    row.append(make_spec("enter", "Enter", 2.25, "enter", phys="return"))
    rows.append(row)

    # 第五行：Shift + ZXCVBNM + , . / + Shift
    row = [make_spec("lshift", "Shift", 2.25, "shift", phys="lshift")]
    for ch in "zxcvbnm":
        row.append(make_spec(ch, ch.upper(), 1.0, "text", ch, phys=ch))
    row.append(
        make_spec("comma", ",", 1.0, "text", ",", phys="comma", shift_label="<", shift_output="<")
    )
    row.append(
        make_spec("period", ".", 1.0, "text", ".", phys="period", shift_label=">", shift_output=">")
    )
    row.append(
        make_spec("slash", "/", 1.0, "text", "/", phys="slash", shift_label="?", shift_output="?")
    )
    row.append(make_spec("rshift", "Shift", 2.75, "shift", phys="rshift"))
    rows.append(row)

    # 第六行：Ctrl / Win / Alt / Space / Alt / Fn / Menu / Ctrl
    row = [
        make_spec("lctrl", "Ctrl", 1.25, "ctrl", phys="lctrl"),
        make_spec("lwin", "Win", 1.25, "win", phys="lgui"),
        make_spec("lalt", "Alt", 1.25, "alt", phys="lalt"),
        make_spec("space", "Space", 6.25, "space", " ", phys="space"),
        make_spec("ralt", "Alt", 1.25, "alt", phys="ralt"),
        make_spec("fn", "Fn", 1.25, "fn"),
        make_spec("menu", "Menu", 1.25, "menu", phys="menu"),
        make_spec("rctrl", "Ctrl", 1.25, "ctrl", phys="rctrl"),
    ]
    rows.append(row)
    return rows


NAV_SPECS = [
    # (column, row, spec)
    (0, 0, make_spec("prtsc", "PrtSc", 1.0, phys="printscreen")),
    (1, 0, make_spec("scrolllock", "ScrLk", 1.0, phys="scrolllock")),
    (2, 0, make_spec("pause", "Pause", 1.0, phys="pause")),
    (0, 1, make_spec("insert", "Ins", 1.0, phys="insert")),
    (1, 1, make_spec("home", "Home", 1.0, phys="home")),
    (2, 1, make_spec("pgup", "PgUp", 1.0, phys="pageup")),
    (0, 2, make_spec("nav_del", "Del", 1.0, "delete", phys="delete")),
    (1, 2, make_spec("end", "End", 1.0, phys="end")),
    (2, 2, make_spec("pgdn", "PgDn", 1.0, phys="pagedown")),
    (1, 4, make_spec("up", "↑", 1.0, phys="up")),
    (0, 5, make_spec("left", "←", 1.0, phys="left")),
    (1, 5, make_spec("down", "↓", 1.0, phys="down")),
    (2, 5, make_spec("right", "→", 1.0, phys="right")),
]



class SoftKeyboard:
    def __init__(self):
        pygame.mixer.pre_init(44100, -16, 1, 512)
        pygame.init()
        pygame.display.set_caption("Pygame 软键盘 · Soft Keyboard")

        self.fonts = FontBook()
        self.clock = pygame.time.Clock()
        self.running = True

        info = pygame.display.Info()
        self.screen_w, self.screen_h = info.current_w, info.current_h
        self.base_unit = self._compute_base_unit()
        self.scale = 1.0
        self.unit = self.base_unit
        self.width = 0
        self.height = 0
        self.screen = None

        self.keys: list[Key] = []
        self.key_by_id: dict[str, Key] = {}
        self.phys_to_key: dict[int, Key] = {}
        self._build_keys()

        self.phys_down: set[str] = set()
        self.mouse_key_id: str | None = None
        self.caps_on = False
        self.sound_enabled = True
        self.sound_ok = False
        self.click_sound = None
        self._init_sound()

        self.lines = [""]
        self.hover_type = None
        self.hover_id = None
        self.modal = None
        self.toast_text = ""
        self.toast_until = 0
        self.background = None
        self.ui_buttons = {}
        self.start_ticks = pygame.time.get_ticks()

        self._apply_layout(resize=True)
        pygame.mouse.set_visible(False)


    def _compute_base_unit(self):
        """根据屏幕大小计算 100% 时 1u 的像素数。"""
        by_width = (self.screen_w * 0.92 - 2 * MARGIN) / TOTAL_UNITS
        by_height = (self.screen_h * 0.90 - TOP_H - BOTTOM_H - 2 * MARGIN) / ROWS
        return max(42.0, min(70.0, by_width, by_height))

    def _build_keys(self):
        self.keys = []
        self.key_by_id = {}
        for row_index, row in enumerate(build_main_rows()):
            x = 0.0
            for spec in row:
                if "gap" in spec:
                    x += spec["gap"]
                    continue
                key = Key(spec, x, row_index, self)
                x += spec["w"]
                self.keys.append(key)
                self.key_by_id[key.id] = key

        for col, row_index, spec in NAV_SPECS:
            key = Key(spec, NAV_X + col, row_index, self)
            self.keys.append(key)
            self.key_by_id[key.id] = key

        self._rebuild_phys_map()

    def _rebuild_phys_map(self):
        self.phys_to_key = {}
        for key in self.keys:
            if key.phys is not None and key.phys not in self.phys_to_key:
                self.phys_to_key[key.phys] = key

    def _apply_layout(self, resize=False):
        max_unit_w = (self.screen_w * 0.96 - 2 * MARGIN) / TOTAL_UNITS
        max_unit_h = (self.screen_h * 0.94 - TOP_H - BOTTOM_H - 2 * MARGIN) / ROWS
        wanted = self.base_unit * self.scale
        self.unit = max(36.0, min(wanted, max_unit_w, max_unit_h))
        self.width = int(round(TOTAL_UNITS * self.unit + 2 * MARGIN))
        self.height = int(round(TOP_H + ROWS * self.unit + BOTTOM_H))
        self.gap = max(4, int(round(self.unit * 0.075)))

        if resize or self.screen is None:
            self.screen = pygame.display.set_mode((self.width, self.height))
            pygame.mouse.set_visible(False)
            self.background = self._make_background()

        self.origin_x = MARGIN
        self.origin_y = TOP_H
        for key in self.keys:
            x = self.origin_x + key.x * self.unit + self.gap / 2
            y = self.origin_y + key.row * self.unit + self.gap / 2
            w = key.w * self.unit - self.gap
            h = self.unit - self.gap
            key.rect = pygame.Rect(int(round(x)), int(round(y)), int(round(w)), int(round(h)))

            max_text_w = max(12, key.rect.w - self.unit * 0.18)
            max_size = self.unit * (0.30 if key.shift_label else 0.38)
            key.ui_font = any(ord(ch) > 127 for ch in key.label)
            key.font_size = self.fonts.fit(
                key.label, max_text_w, max_size, bold=True, ui=key.ui_font, min_size=8
            )
            if key.shift_label:
                key.shift_font_size = max(8, int(self.unit * 0.17))

        self._layout_ui()

    def _layout_ui(self):
        panel = pygame.Rect(MARGIN, 16, self.width - 2 * MARGIN, TOP_H - 30)
        y = panel.y + 16
        sound = pygame.Rect(panel.right - 84, y, 62, 30)
        clear = pygame.Rect(sound.left - 10 - 58, y, 58, 30)
        plus = pygame.Rect(clear.left - 18 - 30, y, 30, 30)
        pct = pygame.Rect(plus.left - 56, y, 50, 30)
        minus = pygame.Rect(pct.left - 30, y, 30, 30)
        self.ui_buttons = {
            "scale_minus": minus,
            "scale_plus": plus,
            "scale_pct": pct,
            "clear": clear,
            "sound": sound,
        }
        self.panel_rect = panel
        self.text_rect = pygame.Rect(panel.x + 22, panel.y + 70, panel.w - 44, 54)
        self.footer_y = self.height - 30

    def _make_background(self):
        surface = pygame.Surface((self.width, self.height)).convert()
        for y in range(self.height):
            t = y / max(1, self.height - 1)
            color = lerp_color(BG_TOP, BG_BOTTOM, t)
            pygame.draw.line(surface, color, (0, y), (self.width, y))
        # 很淡的圆点网格
        dot = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        for x in range(20, self.width, 34):
            for y in range(14, self.height, 34):
                pygame.draw.circle(dot, (60, 78, 110, 12), (x, y), 1)
        surface.blit(dot, (0, 0))
        # 右上角柔和装饰
        glow = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        pygame.draw.circle(glow, (79, 102, 241, 14), (self.width - 100, 80), 190)
        pygame.draw.circle(glow, (255, 255, 255, 80), (140, self.height - 70), 150)
        surface.blit(glow, (0, 0))
        return surface

    # ------------------------------------------------------------------
    # 声音
    # ------------------------------------------------------------------

    def _init_sound(self):
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=1, buffer=512)
            self.click_sound = self._make_click_sound()
            self.sound_ok = True
        except Exception:
            self.sound_ok = False
            self.click_sound = None

    def _make_click_sound(self):
        sample_rate = 44100
        duration = 0.052
        count = int(sample_rate * duration)
        rng = random.Random(20240607)
        samples = array.array("h")
        for i in range(count):
            t = i / sample_rate
            env = math.exp(-t * 78.0)
            noise = rng.uniform(-1.0, 1.0)
            high = math.sin(2 * math.pi * 2100 * t)
            mid = math.sin(2 * math.pi * 760 * t)
            value = (noise * 0.42 + high * 0.38 + mid * 0.20) * env
            value = clamp(value, -1.0, 1.0)
            samples.append(int(value * 32767 * 0.5))
        sound = pygame.mixer.Sound(buffer=samples.tobytes())
        sound.set_volume(0.4)
        return sound

    def play_click(self):
        if self.sound_enabled and self.sound_ok and self.click_sound is not None:
            try:
                self.click_sound.play()
            except Exception:
                pass

    def toggle_sound(self):
        if not self.sound_ok:
            self.show_toast("当前环境没有可用音频设备")
            return
        self.sound_enabled = not self.sound_enabled
        self.show_toast("音效已开启" if self.sound_enabled else "音效已静音")


    def is_key_down(self, key_id):
        return key_id in self.phys_down or key_id == self.mouse_key_id

    def shift_active(self):
        return any(k.down for k in self.keys if k.action == "shift")

    def ctrl_active(self):
        return any(k.down for k in self.keys if k.action == "ctrl")

    def show_toast(self, text, duration=1800):
        self.toast_text = text
        self.toast_until = pygame.time.get_ticks() + duration

    def _activate_key(self, key):
        self.play_click()
        if key.action == "text":
            self.type_text(key.output_text())
        elif key.action == "space":
            self.type_text(" ")
        elif key.action == "tab":
            self.type_text("    ")
        elif key.action == "enter":
            self.type_text("\n")
        elif key.action == "backspace":
            self.backspace()
        elif key.action == "delete":
            self.backspace()
        elif key.action == "caps":
            self.caps_on = not self.caps_on


    def type_text(self, text):
        if not text:
            return
        for ch in text:
            if ch == "\n":
                self.lines.append("")
            elif ch == "\r":
                continue
            else:
                if len(self.lines[-1]) < 160:
                    self.lines[-1] += ch
        if len(self.lines) > 40:
            self.lines = self.lines[-40:]

    def backspace(self):
        if self.lines[-1]:
            self.lines[-1] = self.lines[-1][:-1]
        elif len(self.lines) > 1:
            self.lines.pop()

    def clear_text(self):
        self.lines = [""]


    def _key_at(self, pos):
        for key in reversed(self.keys):
            if key.rect.collidepoint(pos):
                return key
        return None

    def _button_at(self, pos):
        for name, rect in self.ui_buttons.items():
            if rect.collidepoint(pos):
                return name
        return None

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            self.running = False
            return

        if self.modal:
            self._handle_modal_event(event)
            return

        if event.type == pygame.KEYDOWN:
            self._handle_keydown(event)
        elif event.type == pygame.KEYUP:
            key = self.phys_to_key.get(event.key)
            if key:
                self.phys_down.discard(key.id)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                self._handle_left_down(event.pos)
            elif event.button == 3:
                key = self._key_at(event.pos)
                if key:
                    self.open_editor(key)
        elif event.type == pygame.MOUSEBUTTONUP:
            if event.button == 1 and self.mouse_key_id:
                self.mouse_key_id = None
        elif event.type == pygame.MOUSEMOTION:
            self._update_hover(event.pos)
        elif event.type == pygame.MOUSEWHEEL:
            mods = pygame.key.get_mods()
            if mods & pygame.KMOD_CTRL:
                if event.y > 0:
                    self.change_scale(SCALE_STEP)
                elif event.y < 0:
                    self.change_scale(-SCALE_STEP)
        elif event.type == pygame.WINDOWFOCUSLOST:
            self.phys_down.clear()
            self.mouse_key_id = None

    def _handle_keydown(self, event):
        mods = event.mod
        ctrl = bool(mods & pygame.KMOD_CTRL)
        if ctrl and event.key in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
            self.change_scale(SCALE_STEP)
            return
        if ctrl and event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
            self.change_scale(-SCALE_STEP)
            return
        if ctrl and event.key == pygame.K_0:
            self.set_scale(1.0)
            return
        if ctrl and event.key == pygame.K_m:
            self.toggle_sound()
            return
        # Ctrl / Alt 组合键不应把字母输入到文本框里
        if (ctrl or (mods & pygame.KMOD_ALT)) and event.key not in (
            pygame.K_LCTRL,
            pygame.K_RCTRL,
            pygame.K_LALT,
            pygame.K_RALT,
        ):
            return

        key = self.phys_to_key.get(event.key)
        if key is None:
            return
        if getattr(event, "repeat", False):
            return
        if key.id in self.phys_down:
            return
        self.phys_down.add(key.id)
        self._activate_key(key)

    def _handle_left_down(self, pos):
        button = self._button_at(pos)
        if button:
            if button == "scale_minus":
                self.change_scale(-SCALE_STEP)
            elif button == "scale_plus":
                self.change_scale(SCALE_STEP)
            elif button == "scale_pct":
                self.set_scale(1.0)
            elif button == "clear":
                self.clear_text()
                self.play_click()
            elif button == "sound":
                self.toggle_sound()
            return

        key = self._key_at(pos)
        if key:
            self.mouse_key_id = key.id
            self._activate_key(key)

    def _update_hover(self, pos):
        key = self._key_at(pos)
        self.hover_id = key.id if key else None
        for k in self.keys:
            k.hover = k.id == self.hover_id
        if key:
            self.hover_type = "key"
        elif self._button_at(pos):
            self.hover_type = "button"
        else:
            self.hover_type = None


    def set_scale(self, value):
        value = clamp(round(value, 2), SCALE_MIN, SCALE_MAX)
        if abs(value - self.scale) < 0.001:
            return
        self.scale = value
        self._apply_layout(resize=True)
        self.show_toast(f"键盘大小 {self.effective_percent()}%")

    def change_scale(self, delta):
        self.set_scale(self.scale + delta)

    def effective_percent(self):
        return int(round(self.unit / self.base_unit * 100))


    def open_editor(self, key):
        self.phys_down.clear()
        self.mouse_key_id = None
        label_field = TextField(key.label, 12)
        output_field = TextField(key.output if key.action == "text" else "", 24)
        self.modal = {
            "key": key,
            "label": label_field,
            "output": output_field,
            "focus": "label",
            "capture": False,
            "pending_phys": None,
            "bind_rect": pygame.Rect(0, 0, 0, 0),
            "save_rect": pygame.Rect(0, 0, 0, 0),
            "cancel_rect": pygame.Rect(0, 0, 0, 0),
            "reset_rect": pygame.Rect(0, 0, 0, 0),
            "label_rect": pygame.Rect(0, 0, 0, 0),
            "output_rect": pygame.Rect(0, 0, 0, 0),
            "panel": pygame.Rect(0, 0, 0, 0),
        }
        try:
            pygame.key.start_text_input()
        except Exception:
            pass

    def close_editor(self):
        self.modal = None
        try:
            pygame.key.stop_text_input()
        except Exception:
            pass

    def _modal_rects(self):
        m = self.modal
        w, h = 570, 398
        panel = pygame.Rect((self.width - w) // 2, (self.height - h) // 2, w, h)
        m["panel"] = panel
        m["label_rect"] = pygame.Rect(panel.x + 26, panel.y + 96, panel.w - 52, 38)
        m["output_rect"] = pygame.Rect(panel.x + 26, panel.y + 172, panel.w - 52, 38)
        m["bind_rect"] = pygame.Rect(panel.x + 26, panel.y + 248, panel.w - 52, 36)
        m["reset_rect"] = pygame.Rect(panel.x + 26, panel.bottom - 56, 100, 34)
        m["cancel_rect"] = pygame.Rect(panel.right - 26 - 88 - 10 - 88, panel.bottom - 56, 88, 34)
        m["save_rect"] = pygame.Rect(panel.right - 26 - 88, panel.bottom - 56, 88, 34)
        return m

    def _handle_modal_event(self, event):
        m = self.modal
        if event.type == pygame.QUIT:
            self.running = False
            return
        if event.type == pygame.KEYDOWN:
            if m["capture"]:
                if event.key == pygame.K_ESCAPE:
                    m["capture"] = False
                else:
                    m["pending_phys"] = event.key
                    m["capture"] = False
                return
            if event.key == pygame.K_ESCAPE:
                self.close_editor()
            elif event.key == pygame.K_RETURN:
                self.save_editor()
            elif event.key == pygame.K_TAB:
                if m["focus"] == "label" and m["key"].action == "text":
                    m["focus"] = "output"
                else:
                    m["focus"] = "label"
            else:
                field = m["label"] if m["focus"] == "label" else m["output"]
                if event.key == pygame.K_BACKSPACE:
                    field.backspace()
                elif event.key == pygame.K_DELETE:
                    field.delete()
                elif event.key == pygame.K_LEFT:
                    field.left()
                elif event.key == pygame.K_RIGHT:
                    field.right()
                elif event.key == pygame.K_HOME:
                    field.home()
                elif event.key == pygame.K_END:
                    field.end()
            return

        if event.type == pygame.TEXTINPUT:
            if m["focus"] == "label" and not m["capture"]:
                m["label"].insert(event.text)
            elif m["focus"] == "output" and m["key"].action == "text" and not m["capture"]:
                m["output"].insert(event.text)
            return

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._modal_rects()
            pos = event.pos
            if not m["panel"].collidepoint(pos):
                self.close_editor()
                return
            if m["label_rect"].collidepoint(pos):
                m["focus"] = "label"
            elif m["output_rect"].collidepoint(pos) and m["key"].action == "text":
                m["focus"] = "output"
            elif m["bind_rect"].collidepoint(pos):
                m["capture"] = True
                m["focus"] = None
            elif m["save_rect"].collidepoint(pos):
                self.save_editor()
            elif m["cancel_rect"].collidepoint(pos):
                self.close_editor()
            elif m["reset_rect"].collidepoint(pos):
                m["key"].restore_default()
                self._rebuild_phys_map()
                self._apply_layout()
                self.close_editor()
                self.show_toast("已恢复该按键的默认设置")
            return

        if event.type == pygame.MOUSEWHEEL:
            return

    def save_editor(self):
        m = self.modal
        key = m["key"]
        label = m["label"].text.strip()
        if label:
            key.label = label

        if key.action == "text":
            out = m["output"].text
            key.output = out if out else key.default_output

        pending = m["pending_phys"]
        if pending is not None and pending != key.phys:
            other = self.phys_to_key.get(pending)
            if other is not None and other is not key:
                # 交换绑定，避免两个键抢同一个实体键
                other.phys, other.phys_name = key.phys, key.phys_name
            key.phys = pending
            key.phys_name = pygame.key.name(pending)

        self._rebuild_phys_map()
        self._apply_layout()
        self.close_editor()
        self.show_toast(f"已保存「{key.label}」的设置")

    # ------------------------------------------------------------------
    # 更新
    # ------------------------------------------------------------------

    def update(self, dt):
        for key in self.keys:
            target = 1.0 if key.down else 0.0
            rate = 34.0 if target > key.press else 20.0
            key.press += (target - key.press) * min(1.0, rate * dt)
            if abs(target - key.press) < 0.002:
                key.press = target

        if self.toast_text and pygame.time.get_ticks() > self.toast_until:
            self.toast_text = ""

    # ------------------------------------------------------------------
    # 绘制
    # ------------------------------------------------------------------

    def draw(self):
        self.screen.blit(self.background, (0, 0))
        self._draw_top_panel()
        self._draw_keyboard()
        self._draw_footer()
        if self.modal:
            self._draw_modal()
        self._draw_pointer()

    def _draw_top_panel(self):
        panel = self.panel_rect
        rounded_shadow(self.screen, panel, 18, offset=(0, 4), alpha=32)
        pygame.draw.rect(self.screen, PANEL, panel, border_radius=18)
        pygame.draw.rect(self.screen, PANEL_BORDER, panel, width=1, border_radius=18)

        accent = pygame.Rect(panel.x + 22, panel.y + 17, 4, 36)
        pygame.draw.rect(self.screen, ACCENT, accent, border_radius=2)

        title_font = self.fonts.get(24, bold=True, ui=True)
        title = title_font.render("Pygame 软键盘", True, INK)
        self.screen.blit(title, (panel.x + 36, panel.y + 11))

        sub_font = self.fonts.get(10, bold=True, ui=False)
        sub = sub_font.render("WHITE KEYS  ·  PRESS TO BLACK  ·  MOUSE + PHYSICAL KEYBOARD", True, FAINT)
        self.screen.blit(sub, (panel.x + 37, panel.y + 43))

        # 输入显示框
        box = self.text_rect
        pygame.draw.rect(self.screen, (239, 243, 249), box.move(0, 2), border_radius=10)
        pygame.draw.rect(self.screen, (253, 254, 255), box, border_radius=10)
        pygame.draw.rect(self.screen, (216, 223, 234), box, width=1, border_radius=10)

        text_font = self.fonts.get(18, ui=True)
        pad = 12
        max_w = box.w - pad * 2
        display_lines = self.lines[-2:]
        if display_lines == [""]:
            placeholder = text_font.render("在实体键盘上输入，或点击下方软键盘…", True, FAINT)
            self.screen.blit(placeholder, (box.x + pad, box.y + 15))
            if (pygame.time.get_ticks() // 520) % 2 == 0:
                pygame.draw.line(
                    self.screen,
                    INK,
                    (box.x + pad, box.y + 17),
                    (box.x + pad, box.y + 37),
                    2,
                )
        else:
            line_height = 22
            start_y = box.y + 6
            for i, line in enumerate(display_lines):
                shown = line
                while shown and text_font.size(shown)[0] > max_w:
                    shown = shown[1:]
                if not shown and line:
                    shown = "…"
                surf = text_font.render(shown, True, INK)
                self.screen.blit(surf, (box.x + pad, start_y + i * line_height))

            last = display_lines[-1]
            shown_last = last
            while shown_last and text_font.size(shown_last)[0] > max_w:
                shown_last = shown_last[1:]
            caret_x = box.x + pad + text_font.size(shown_last)[0] + 1
            caret_y = start_y + (len(display_lines) - 1) * line_height
            if (pygame.time.get_ticks() // 520) % 2 == 0:
                pygame.draw.line(
                    self.screen, INK, (caret_x, caret_y + 2), (caret_x, caret_y + 23), 2
                )

        self._draw_scale_controls()

    def _draw_scale_controls(self):
        b = self.ui_buttons
        mouse = pygame.mouse.get_pos()

        def button(rect, label, active=False, font_size=16, bold=True):
            hover = rect.collidepoint(mouse)
            shadow = rect.move(0, 2)
            pygame.draw.rect(self.screen, (207, 214, 226), shadow, border_radius=8)
            fill = ACCENT_SOFT if (hover or active) else WHITE
            pygame.draw.rect(self.screen, fill, rect, border_radius=8)
            border = ACCENT if (hover or active) else (205, 213, 226)
            pygame.draw.rect(self.screen, border, rect, width=1, border_radius=8)
            f = self.fonts.get(font_size, bold=bold, ui=True)
            color = ACCENT if (hover or active) else (54, 61, 74)
            surf = f.render(label, True, color)
            self.screen.blit(surf, surf.get_rect(center=rect.center))
            return hover

        button(b["scale_minus"], "−", font_size=20)
        button(b["scale_plus"], "+", font_size=19)

        pct_rect = b["scale_pct"]
        pct_font = self.fonts.get(12, bold=True, ui=False)
        pct = pct_font.render(f"{self.effective_percent()}%", True, MUTED)
        self.screen.blit(pct, pct.get_rect(center=pct_rect.center))

        label_font = self.fonts.get(11, bold=True, ui=True)
        label = label_font.render("大小", True, FAINT)
        self.screen.blit(label, label.get_rect(midright=(b["scale_minus"].x - 7, b["scale_minus"].centery)))

        button(b["clear"], "清空", font_size=12)
        sound_label = "音效 开" if (self.sound_enabled and self.sound_ok) else (
            "音效 关" if self.sound_ok else "无音效"
        )
        button(b["sound"], sound_label, font_size=11)

    def _draw_keyboard(self):
        plate = pygame.Rect(
            self.origin_x - 10,
            self.origin_y - 8,
            int(TOTAL_UNITS * self.unit) + 20,
            int(ROWS * self.unit) + 16,
        )
        rounded_shadow(self.screen, plate, 18, offset=(0, 5), alpha=38)
        pygame.draw.rect(self.screen, PLATE, plate, border_radius=18)
        pygame.draw.rect(self.screen, PLATE_DARK, plate, width=1, border_radius=18)
        # 键区面板内侧高光
        pygame.draw.line(
            self.screen,
            (238, 242, 249),
            (plate.x + 18, plate.y + 1),
            (plate.right - 18, plate.y + 1),
            2,
        )

        for key in self.keys:
            self._draw_key(key)

        # 键盘铭牌
        badge_font = self.fonts.get(9, bold=True, ui=False)
        badge = badge_font.render("PYGAME  ·  SOFT KEYBOARD", True, (150, 159, 174))
        self.screen.blit(badge, (plate.x + 16, plate.bottom - 16))

    def _draw_key(self, key):
        r = key.rect
        p = key.press
        radius = max(5, min(11, int(r.h * 0.16)))
        depth = int(round(p * max(2, self.unit * 0.075)))

        shadow_color = lerp_color((176, 184, 199), (90, 96, 110), p)
        base_color = lerp_color(KEY_SIDE, (24, 26, 32), p)
        face_color = lerp_color(WHITE, PRESS_FACE, p)
        border_color = lerp_color(KEY_BORDER, (52, 56, 65), p)
        hi_color = lerp_color((255, 255, 255), (82, 87, 98), p)
        low_color = lerp_color((222, 227, 236), (0, 0, 0), p)

        # 键帽底部投影
        pygame.draw.rect(
            self.screen,
            shadow_color,
            pygame.Rect(r.x + 1, r.y + 4, r.w - 2, r.h - 3),
            border_radius=radius,
        )
        # 键帽侧壁
        pygame.draw.rect(
            self.screen,
            base_color,
            pygame.Rect(r.x, r.y + 2, r.w, r.h - 2),
            border_radius=radius,
        )
        # 键帽底部边缘
        pygame.draw.line(
            self.screen,
            low_color,
            (r.x + radius, r.bottom - 1),
            (r.right - radius, r.bottom - 1),
            1,
        )

        face_y = r.y + depth
        face_h = max(8, r.h - 4 - depth)
        face = pygame.Rect(r.x, face_y, r.w, face_h)
        key.face_rect = face
        pygame.draw.rect(self.screen, face_color, face, border_radius=radius)
        pygame.draw.rect(self.screen, border_color, face, width=1, border_radius=radius)

        # 顶部高光
        pygame.draw.line(
            self.screen,
            hi_color,
            (face.x + radius, face.y + 1),
            (face.right - radius, face.y + 1),
            1,
        )
        # 左右内高光
        if p < 0.7:
            pygame.draw.line(
                self.screen,
                lerp_color((255, 255, 255), (120, 126, 138), p),
                (face.x + 1, face.y + radius),
                (face.x + 1, face.bottom - radius),
                1,
            )
            pygame.draw.line(
                self.screen,
                lerp_color((238, 241, 247), (40, 44, 52), p),
                (face.right - 2, face.y + radius),
                (face.right - 2, face.bottom - radius),
                1,
            )

        # 按下时顶部内阴影，增强“陷进去”的感觉
        if p > 0.02:
            shade = pygame.Surface((face.w, max(4, int(face.h * 0.42))), pygame.SRCALPHA)
            alpha = int(110 * p)
            for yy in range(shade.get_height()):
                a = int(alpha * (1 - yy / max(1, shade.get_height())))
                pygame.draw.line(shade, (0, 0, 0, a), (0, yy), (shade.get_width(), yy))
            self.screen.blit(shade, (face.x, face.y))

        if key.hover and p < 0.35:
            pygame.draw.rect(self.screen, (130, 148, 255), face, width=1, border_radius=radius)

        # 文字
        light_text = p > 0.52
        label_color = WHITE if light_text else INK
        font = self.fonts.get(key.font_size, bold=True, ui=key.ui_font)
        label = font.render(key.label, True, label_color)
        if key.shift_label:
            # 双字符键：上档符号在上，主字符在下，模仿真实键帽
            sf = self.fonts.get(key.shift_font_size, bold=False, ui=False)
            scolor = WHITE if light_text else (126, 136, 152)
            ss = sf.render(key.shift_label, True, scolor)
            self.screen.blit(ss, ss.get_rect(midtop=(face.centerx, face.y + 4)))
            center_y = face.y + int(face.h * 0.64) + (1 if light_text else 0)
        else:
            center_y = face.centery + (1 if light_text else 0)
        self.screen.blit(label, label.get_rect(center=(face.centerx, center_y)))

        # Caps Lock 指示灯
        if key.id == "caps":
            led = (78, 112, 255) if self.caps_on else (190, 197, 209)
            pygame.draw.circle(self.screen, led, (face.right - 8, face.y + 8), 2)

    def _draw_footer(self):
        f = self.fonts.get(10, bold=False, ui=True)
        compact = self.width < 900
        if self.toast_text:
            left = f.render(self.toast_text, True, ACCENT)
        else:
            hint = (
                "左键/实体键：按下效果    右键：修改功能"
                if compact
                else "左键点击 / 实体键盘敲击：按下效果    右键按键：修改功能"
            )
            left = f.render(hint, True, (116, 125, 141))
        self.screen.blit(left, (MARGIN + 2, self.footer_y))

        right_text = (
            "Ctrl +/− 大小   Ctrl+0 复位   Ctrl+M 静音"
            if compact
            else "Ctrl + +/− 调整大小    Ctrl + 0 复位    Ctrl + M 静音"
        )
        right = f.render(right_text, True, (136, 145, 160))
        self.screen.blit(right, right.get_rect(topright=(self.width - MARGIN - 2, self.footer_y)))

    def _draw_modal(self):
        m = self.modal
        self._modal_rects()
        panel = m["panel"]
        key = m["key"]

        overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        overlay.fill((18, 22, 31, 118))
        self.screen.blit(overlay, (0, 0))

        rounded_shadow(self.screen, panel, 18, offset=(0, 10), alpha=90)
        pygame.draw.rect(self.screen, (252, 253, 255), panel, border_radius=18)
        pygame.draw.rect(self.screen, (214, 221, 233), panel, width=1, border_radius=18)

        title_font = self.fonts.get(20, bold=True, ui=True)
        self.screen.blit(title_font.render("修改按键", True, INK), (panel.x + 26, panel.y + 20))

        badge_font = self.fonts.get(12, bold=True, ui=True)
        badge_text = badge_font.render(key.label, True, ACCENT)
        badge_rect = pygame.Rect(0, 0, badge_text.get_width() + 20, 26)
        badge_rect.topright = (panel.right - 26, panel.y + 20)
        pygame.draw.rect(self.screen, ACCENT_SOFT, badge_rect, border_radius=13)
        self.screen.blit(badge_text, badge_text.get_rect(center=badge_rect.center))

        hint = self.fonts.get(10, ui=True).render(
            "显示文字支持中文；输出内容是按下后实际输入的文字。", True, FAINT
        )
        self.screen.blit(hint, (panel.x + 26, panel.y + 52))

        label_caption = self.fonts.get(11, bold=True, ui=True).render("显示文字", True, MUTED)
        self.screen.blit(label_caption, (panel.x + 26, panel.y + 75))
        self._draw_field(m["label_rect"], m["label"], m["focus"] == "label", True)
        if m["focus"] == "label":
            try:
                pygame.key.set_text_input_rect(m["label_rect"])
            except Exception:
                pass

        output_caption = self.fonts.get(11, bold=True, ui=True).render("输出内容", True, MUTED)
        self.screen.blit(output_caption, (panel.x + 26, panel.y + 151))
        editable_output = key.action == "text"
        self._draw_field(
            m["output_rect"],
            m["output"],
            m["focus"] == "output",
            editable_output,
            "特殊按键：保留原功能" if not editable_output else "",
        )
        if m["focus"] == "output" and editable_output:
            try:
                pygame.key.set_text_input_rect(m["output_rect"])
            except Exception:
                pass

        bind_caption = self.fonts.get(11, bold=True, ui=True).render("实体键绑定", True, MUTED)
        self.screen.blit(bind_caption, (panel.x + 26, panel.y + 227))

        bind = m["bind_rect"]
        hover = bind.collidepoint(pygame.mouse.get_pos())
        pygame.draw.rect(self.screen, (243, 246, 251) if not hover else ACCENT_SOFT, bind, border_radius=8)
        pygame.draw.rect(self.screen, ACCENT if hover else (211, 219, 232), bind, width=1, border_radius=8)

        if m["capture"]:
            bind_text = "请按下新的实体键…  (Esc 取消)"
            bind_color = ACCENT
        elif m["pending_phys"] is not None:
            bind_text = f"{pygame.key.name(m['pending_phys']).upper()}  (点击可重新绑定)"
            bind_color = INK
        elif key.phys is not None:
            bind_text = f"{pygame.key.name(key.phys).upper()}  (点击可重新绑定)"
            bind_color = INK
        else:
            bind_text = "未绑定  (点击后按下实体键)"
            bind_color = MUTED
        bf = self.fonts.get(12, bold=True, ui=True)
        bs = bf.render(bind_text, True, bind_color)
        self.screen.blit(bs, (bind.x + 12, bind.centery - bs.get_height() // 2))

        self._modal_button(m["reset_rect"], "恢复默认", False)
        self._modal_button(m["cancel_rect"], "取消", False)
        self._modal_button(m["save_rect"], "保存", True)

    def _draw_field(self, rect, field, focused, enabled, placeholder=""):
        fill = (255, 255, 255) if enabled else (242, 245, 250)
        pygame.draw.rect(self.screen, fill, rect, border_radius=8)
        border = ACCENT if focused and enabled else (211, 219, 232)
        pygame.draw.rect(self.screen, border, rect, width=2 if focused and enabled else 1, border_radius=8)

        font = self.fonts.get(15, ui=True)
        text = field.text
        if not text and placeholder:
            surf = font.render(placeholder, True, FAINT)
            self.screen.blit(surf, (rect.x + 11, rect.centery - surf.get_height() // 2))
            return

        max_w = rect.w - 22
        start = 0
        while start < field.cursor and font.size(text[start:field.cursor])[0] > max_w - 2:
            start += 1
        shown = text[start:]
        while shown and font.size(shown)[0] > max_w:
            shown = shown[:-1]
        surf = font.render(shown, True, INK if enabled else FAINT)
        self.screen.blit(surf, (rect.x + 11, rect.centery - surf.get_height() // 2))

        if focused and enabled and (pygame.time.get_ticks() // 520) % 2 == 0:
            prefix = text[start : field.cursor]
            cx = rect.x + 11 + font.size(prefix)[0]
            pygame.draw.line(self.screen, INK, (cx, rect.y + 10), (cx, rect.bottom - 10), 2)

    def _modal_button(self, rect, label, primary):
        hover = rect.collidepoint(pygame.mouse.get_pos())
        if primary:
            fill = (68, 90, 235) if hover else ACCENT
            border = fill
            color = WHITE
        else:
            fill = (245, 247, 251) if hover else WHITE
            border = (207, 215, 228)
            color = INK
        pygame.draw.rect(self.screen, fill, rect, border_radius=8)
        pygame.draw.rect(self.screen, border, rect, width=1, border_radius=8)
        f = self.fonts.get(12, bold=True, ui=True)
        text = f.render(label, True, color)
        self.screen.blit(text, text.get_rect(center=rect.center))

    def _draw_pointer(self):
        x, y = pygame.mouse.get_pos()
        if not (0 <= x < self.width and 0 <= y < self.height):
            x = clamp(x, 0, self.width - 1)
            y = clamp(y, 0, self.height - 1)
        down = pygame.mouse.get_pressed()[0]
        if down:
            y += 1

        points = [(0, 0), (0, 20), (5, 15), (8, 23), (11, 21), (8, 14), (15, 14)]
        shadow = [(px + 2, py + 3) for px, py in points]
        shadow_surf = pygame.Surface((24, 30), pygame.SRCALPHA)
        pygame.draw.polygon(shadow_surf, (20, 24, 32, 55), shadow)
        self.screen.blit(shadow_surf, (x - 1, y - 1))

        fill = (225, 230, 240) if down else WHITE
        outline = ACCENT if (self.hover_type in ("key", "button") and not down) else (24, 28, 36)
        pygame.draw.polygon(self.screen, fill, [(x + px, y + py) for px, py in points])
        pygame.draw.polygon(
            self.screen, outline, [(x + px, y + py) for px, py in points], width=2
        )
        pygame.draw.line(self.screen, (255, 255, 255), (x + 3, y + 5), (x + 3, y + 13), 1)

    # ------------------------------------------------------------------
    # 主循环
    # ------------------------------------------------------------------

    def run(self):
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            for event in pygame.event.get():
                self.handle_event(event)
            self.update(dt)
            self.draw()
            pygame.display.flip()

        pygame.mouse.set_visible(True)
        pygame.quit()


def main():
    app = SoftKeyboard()
    app.run()


if __name__ == "__main__":
    main()
