"""虚拟键盘 + 虚拟鼠标（网页版重写）

原版（林晓婷 299820260007）是 tkinter 画的布丁狗配色键盘 + 虚拟鼠标。
浏览器里没有 tkinter，这里用 pygame 重画：同样的键位、同样的配色、同样的按下高亮，
另外在标题旁画了一颗布丁狗头像当作吉祥物。

· 按键常态浅色，按下变深色、文字变白
· 鼠标点虚拟按键：闪一下；按住实体键：持续高亮到松开
· 支持 Shift 大小写、CapsLock、退格、回车、空格
· 右侧虚拟鼠标：左/右/中键、滚轮分别高亮
· 底部文本区把敲的字符打出来（相当于一个极简记事本）

pygbag 要求主循环 async，每帧 await asyncio.sleep(0)。
"""

import asyncio
import pygame

# ---------------- 配色：沿用原版的浅蓝系 ----------------
WIN_BG = (255, 249, 232)
KEY_BG = (255, 242, 204)
KEY_BG_DOWN = (255, 217, 142)
KEY_BORDER = (232, 200, 136)
KEY_FG = (107, 79, 53)
KEY_FG_DOWN = (255, 252, 240)
TITLE_FG = (140, 100, 55)
STATUS_FG = (196, 168, 120)
MOUSE_OUTER = (170, 170, 170)
MOUSE_MID = (187, 187, 187)
MOUSE_TOP = (119, 119, 119)
MOUSE_WHEEL = (204, 204, 204)
MOUSE_LINE = (68, 68, 68)
MOUSE_RED = (255, 68, 68)

WIDTH, HEIGHT = 1100, 620
UNIT_W, UNIT_H, GAP = 58, 52, 6
KEYBOARD_X, KEYBOARD_Y = 24, 96
RADIUS = 8

# ---------------- 键位：6 行，最后一行为修饰键 ----------------
ROWS = [
    ["Esc", "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12"],
    ["`", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "=", "Backspace"],
    ["Tab", "Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P", "[", "]", "\\"],
    ["CapsLock", "A", "S", "D", "F", "G", "H", "J", "K", "L", ";", "'", "Enter"],
    ["Shift", "Z", "X", "C", "V", "B", "N", "M", ",", ".", "/", "Shift"],
    ["Ctrl", "Win", "Alt", "Space", "Alt", "Menu", "Ctrl"],
]

# 宽度倍数：让长键像真的键盘
WIDE = {"Backspace": 2.0, "Tab": 1.6, "CapsLock": 1.9, "Enter": 2.1,
        "Shift": 2.4, "Space": 6.4, "Ctrl": 1.5, "Win": 1.3, "Alt": 1.3,
        "Menu": 1.3, "Esc": 1.4, "F": 1.0}

# pygame 键名 → 虚拟键名
KEYMAP = {
    pygame.K_ESCAPE: "Esc", pygame.K_BACKSPACE: "Backspace", pygame.K_TAB: "Tab",
    pygame.K_CAPSLOCK: "CapsLock", pygame.K_RETURN: "Enter", pygame.K_KP_ENTER: "Enter",
    pygame.K_LSHIFT: "Shift", pygame.K_RSHIFT: "Shift",
    pygame.K_LCTRL: "Ctrl", pygame.K_RCTRL: "Ctrl",
    pygame.K_LALT: "Alt", pygame.K_RALT: "Alt",
    pygame.K_LGUI: "Win", pygame.K_RGUI: "Win", pygame.K_MENU: "Menu",
    pygame.K_SPACE: "Space", pygame.K_BACKQUOTE: "`", pygame.K_MINUS: "-",
    pygame.K_EQUALS: "=", pygame.K_LEFTBRACKET: "[", pygame.K_RIGHTBRACKET: "]",
    pygame.K_BACKSLASH: "\\", pygame.K_SEMICOLON: ";", pygame.K_QUOTE: "'",
    pygame.K_COMMA: ",", pygame.K_PERIOD: ".", pygame.K_SLASH: "/",
}
for i in range(12):
    KEYMAP[pygame.K_F1 + i] = f"F{i + 1}"
for i, ch in enumerate("1234567890"):
    KEYMAP[getattr(pygame, f"K_{i}")] = ch


class Key:
    __slots__ = ("label", "rect", "down", "flash")

    def __init__(self, label, rect):
        self.label = label
        self.rect = rect
        self.down = False
        self.flash = 0


def build_keys():
    keys = []
    for row_i, row in enumerate(ROWS):
        x = KEYBOARD_X
        y = KEYBOARD_Y + row_i * (UNIT_H + GAP)
        for label in row:
            w = int(UNIT_W * WIDE.get(label, 1.0))
            keys.append(Key(label, pygame.Rect(x, y, w, UNIT_H)))
            x += w + GAP
    return keys


def draw_key(screen, font, key):
    active = key.down or key.flash > 0
    rect = key.rect
    pygame.draw.rect(screen, KEY_BG_DOWN if active else KEY_BG, rect, border_radius=RADIUS)
    pygame.draw.rect(screen, KEY_BORDER, rect, width=2, border_radius=RADIUS)
    color = KEY_FG_DOWN if active else KEY_FG
    text = font.render(key.label, True, color)
    screen.blit(text, text.get_rect(center=rect.center))


def draw_mouse(screen, font, mx, my, buttons):
    """虚拟鼠标：左/右/中键 + 滚轮，按下变红。"""
    body = pygame.Rect(mx, my, 86, 132)
    pygame.draw.rect(screen, MOUSE_OUTER, body, border_radius=42)
    pygame.draw.rect(screen, MOUSE_MID, body.inflate(-8, -8), border_radius=38)
    left = pygame.Rect(mx + 8, my + 10, 33, 44)
    right = pygame.Rect(mx + 45, my + 10, 33, 44)
    pygame.draw.rect(screen, MOUSE_RED if buttons[0] else MOUSE_TOP, left, border_radius=14)
    pygame.draw.rect(screen, MOUSE_RED if buttons[2] else MOUSE_TOP, right, border_radius=14)
    wheel = pygame.Rect(mx + 36, my + 16, 14, 30)
    pygame.draw.rect(screen, MOUSE_RED if buttons[1] else MOUSE_WHEEL, wheel, border_radius=7)
    pygame.draw.rect(screen, MOUSE_LINE, body, width=2, border_radius=42)
    pygame.draw.line(screen, MOUSE_LINE, (mx + 43, my + 8), (mx + 43, my + 56), 2)
    pygame.draw.line(screen, MOUSE_LINE, (mx + 6, my + 56), (mx + 80, my + 56), 2)
    for label, rect in (("左", left), ("右", right), ("滚", wheel)):
        t = font.render(label, True, (255, 255, 255))
        screen.blit(t, t.get_rect(center=rect.center))


def draw_pudding_dog(screen, cx, cy):
    """布丁狗头像：奶油色圆脸、两只垂下的大耳朵、棕色鼻子。"""
    cream, brown, dark = (255, 246, 214), (196, 150, 88), (110, 78, 48)
    pygame.draw.ellipse(screen, cream, (cx - 34, cy - 16, 26, 54))   # 左耳
    pygame.draw.ellipse(screen, cream, (cx + 8, cy - 16, 26, 54))    # 右耳
    pygame.draw.circle(screen, cream, (cx, cy), 30)                  # 脸
    pygame.draw.circle(screen, brown, (cx - 11, cy - 4), 4)
    pygame.draw.circle(screen, brown, (cx + 11, cy - 4), 4)
    pygame.draw.ellipse(screen, dark, (cx - 7, cy + 6, 14, 10))      # 鼻子
    pygame.draw.circle(screen, (255, 190, 200), (cx - 20, cy + 10), 5)
    pygame.draw.circle(screen, (255, 190, 200), (cx + 20, cy + 10), 5)


async def main():
    pygame.display.init()
    pygame.font.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("布丁狗键盘")
    clock = pygame.time.Clock()

    font_big = pygame.font.SysFont("simhei", 26)
    font_small = pygame.font.SysFont("simhei", 15)
    keys = build_keys()
    typed = []
    caps = False
    mouse_pressed = (False, False, False)

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                    continue
                if event.key == pygame.K_CAPSLOCK:
                    caps = not caps
                label = KEYMAP.get(event.key)
                for k in keys:
                    if k.label == label:
                        k.down = True
                # 文本区：把可打印字符记下来
                if event.unicode and event.unicode.isprintable():
                    typed.append(event.unicode)
                elif event.key == pygame.K_BACKSPACE and typed:
                    typed.pop()
                elif event.key == pygame.K_RETURN:
                    typed.append("\n")
            elif event.type == pygame.KEYUP:
                label = KEYMAP.get(event.key)
                for k in keys:
                    if k.label == label:
                        k.down = False
            elif event.type == pygame.MOUSEBUTTONDOWN:
                pos = event.pos
                # 点虚拟键帽：闪一下并输入
                for k in keys:
                    if k.rect.collidepoint(pos):
                        k.flash = 8
                        if len(k.label) == 1:
                            typed.append(k.label.lower() if not caps else k.label)
                        elif k.label == "Space":
                            typed.append(" ")
                        elif k.label == "Backspace" and typed:
                            typed.pop()
                if event.button in (1, 2, 3):
                    idx = {1: 0, 2: 1, 3: 2}[event.button]
                    mouse_pressed = tuple(True if i == idx else v
                                          for i, v in enumerate(mouse_pressed))
            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button in (1, 2, 3):
                    idx = {1: 0, 2: 1, 3: 2}[event.button]
                    mouse_pressed = tuple(False if i == idx else v
                                          for i, v in enumerate(mouse_pressed))
            elif event.type == pygame.MOUSEWHEEL:
                for k in keys:
                    if k.label == "Space":
                        k.flash = 4

        for k in keys:
            if k.flash > 0:
                k.flash -= 1

        screen.fill(WIN_BG)
        title = font_big.render("布丁狗键盘", True, TITLE_FG)
        screen.blit(title, (KEYBOARD_X, 26))
        hint = font_small.render("按下键盘，布丁狗的键帽会亮起来；CapsLock 切大小写；Esc 退出", True, STATUS_FG)
        screen.blit(hint, (KEYBOARD_X + title.get_width() + 18, 36))
        draw_pudding_dog(screen, WIDTH - 196, 46)

        for k in keys:
            draw_key(screen, font_small, k)
        draw_mouse(screen, font_small, WIDTH - 150, 150, mouse_pressed)

        # 底部文本区
        box = pygame.Rect(KEYBOARD_X, HEIGHT - 92, WIDTH - KEYBOARD_X * 2, 68)
        pygame.draw.rect(screen, (255, 255, 255), box, border_radius=10)
        pygame.draw.rect(screen, KEY_BORDER, box, width=2, border_radius=10)
        line = "".join(typed).replace("\n", " ⏎ ")[-70:]
        screen.blit(font_small.render(line or "在这里打字…", True, KEY_FG), (box.x + 14, box.y + 22))

        pygame.display.flip()
        await asyncio.sleep(0)
        clock.tick(60)

    pygame.quit()


asyncio.run(main())
