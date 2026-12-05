"""BongoCat 桌宠键盘（网页版重写）

原版（刘孟祥 299820260055）是 PyQt5 + pynput 的 BongoCat：一张半透明置顶窗口里，
两只爪子放在键盘上，按真键盘时爪子跟着按；右手常握鼠标，鼠标垫跟着真实鼠标动。

浏览器里没有 Qt 也没有全局键盘钩子，所以这里把「窗口」换成一块画布：
· 画布内就是键盘 + 鼠标垫 + 猫
· 按键盘时对应键高亮，猫爪落到那顆键上（按住不放就一只压着）
· 鼠标在画布内移动时，虚拟鼠标和猫的右爪一起跟过去
· 鼠标左/右/中键按下时，对应键帽变红

主循环 async，每帧 await asyncio.sleep(0)（pygbag 要求）。
"""

import asyncio
import math
import pygame

# ---------------- 配色（沿用原版：米白底、灰猫、深色键帽） ----------------
BG = (246, 243, 238)
DESK = (232, 226, 216)
CAT = (208, 200, 190)
CAT_DARK = (176, 168, 158)
CAT_LINE = (120, 112, 104)
KEY_BG = (250, 250, 250)
KEY_DOWN = (120, 170, 230)
KEY_BORDER = (206, 206, 206)
KEY_FG = (90, 90, 90)
PAD = (226, 232, 240)
MOUSE = (150, 150, 150)
MOUSE_RED = (235, 90, 90)

WIDTH, HEIGHT = 1000, 620
UNIT_W, UNIT_H, GAP = 44, 40, 4
KEY_X, KEY_Y = 60, 300
RADIUS = 6

ROWS = [
    ["Esc", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "=", "Backspace"],
    ["Tab", "Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P", "[", "]", "\\"],
    ["Caps", "A", "S", "D", "F", "G", "H", "J", "K", "L", ";", "'", "Enter"],
    ["Shift", "Z", "X", "C", "V", "B", "N", "M", ",", ".", "/", "Shift"],
    ["Ctrl", "Win", "Alt", "Space", "Alt", "Fn", "Ctrl"],
]
WIDE = {"Backspace": 2.0, "Tab": 1.6, "Caps": 1.9, "Enter": 2.1,
        "Shift": 2.3, "Space": 6.2, "Ctrl": 1.5, "Win": 1.3, "Alt": 1.3, "Fn": 1.3}

KEYMAP = {
    pygame.K_ESCAPE: "Esc", pygame.K_BACKSPACE: "Backspace", pygame.K_TAB: "Tab",
    pygame.K_CAPSLOCK: "Caps", pygame.K_RETURN: "Enter",
    pygame.K_LSHIFT: "Shift", pygame.K_RSHIFT: "Shift",
    pygame.K_LCTRL: "Ctrl", pygame.K_RCTRL: "Ctrl",
    pygame.K_LALT: "Alt", pygame.K_RALT: "Alt",
    pygame.K_LGUI: "Win", pygame.K_RGUI: "Win", pygame.K_SPACE: "Space",
    pygame.K_MINUS: "-", pygame.K_EQUALS: "=",
    pygame.K_LEFTBRACKET: "[", pygame.K_RIGHTBRACKET: "]", pygame.K_BACKSLASH: "\\",
    pygame.K_SEMICOLON: ";", pygame.K_QUOTE: "'",
    pygame.K_COMMA: ",", pygame.K_PERIOD: ".", pygame.K_SLASH: "/",
}
for i, ch in enumerate("1234567890"):
    KEYMAP[getattr(pygame, f"K_{i}")] = ch


class Key:
    __slots__ = ("label", "rect", "down", "flash")

    def __init__(self, label, rect):
        self.label, self.rect, self.down, self.flash = label, rect, False, 0


def build_keys():
    keys = []
    for i, row in enumerate(ROWS):
        x, y = KEY_X, KEY_Y + i * (UNIT_H + GAP)
        for label in row:
            w = int(UNIT_W * WIDE.get(label, 1.0))
            keys.append(Key(label, pygame.Rect(x, y, w, UNIT_H)))
            x += w + GAP
    return keys


def draw_cat(screen, clock_t, paw_left, paw_right, mouse_pos):
    """一只趴着敲键盘的猫：脑袋 + 身体 + 两只爪子 + 尾巴。"""
    body = pygame.Rect(KEY_X + 120, KEY_Y - 210, 420, 190)
    pygame.draw.ellipse(screen, CAT, body)
    pygame.draw.ellipse(screen, CAT_LINE, body, 2)

    # 尾巴（慢慢摆）
    wag = math.sin(clock_t * 2.2) * 18
    pygame.draw.lines(screen, CAT_LINE, False, [
        (body.right - 30, body.centery + 30),
        (body.right + 40, body.centery + 50 + wag),
        (body.right + 90, body.centery + 10 + wag * 1.4),
    ], 7)

    # 脑袋
    head = pygame.Rect(body.centerx - 82, body.y - 58, 164, 132)
    pygame.draw.ellipse(screen, CAT, head)
    pygame.draw.ellipse(screen, CAT_LINE, head, 2)
    for ex in (-34, 34):
        pygame.draw.circle(screen, CAT_LINE, (head.centerx + ex, head.centery - 12), 12)
        pygame.draw.circle(screen, (255, 255, 255), (head.centerx + ex, head.centery - 12), 5)
    pygame.draw.polygon(screen, (240, 170, 170),
                        [(head.centerx - 9, head.centery + 18),
                         (head.centerx + 9, head.centery + 18),
                         (head.centerx, head.centery + 30)])
    pygame.draw.line(screen, CAT_LINE, (head.centerx, head.bottom - 6),
                     (head.centerx, head.bottom + 10), 2)

    # 耳朵
    pygame.draw.polygon(screen, CAT_DARK, [
        (head.left + 14, head.y + 12), (head.left + 52, head.y - 26), (head.left + 64, head.y + 22)])
    pygame.draw.polygon(screen, CAT_DARK, [
        (head.right - 14, head.y + 12), (head.right - 52, head.y - 26), (head.right - 64, head.y + 22)])

    # 两只爪子：按住时往下压一点，落在对应键上
    for target, other in ((paw_left, paw_right), (paw_right, paw_left)):
        if target:
            cx, cy = target.rect.centerx, target.rect.top - 6
        elif other:
            mirror = other.rect.centerx + (other.rect.centerx - KEY_X)
            cx, cy = KEY_X + (KEY_X - other.rect.centerx) + 140, KEY_Y - 26
            cx = max(KEY_X + 40, min(cx, KEY_X + 520))
        else:
            cx, cy = KEY_X + (150 if target is paw_left else 430), KEY_Y - 22
        pygame.draw.ellipse(screen, CAT, (cx - 30, cy - 20, 60, 40))
        pygame.draw.ellipse(screen, CAT_LINE, (cx - 30, cy - 20, 60, 40), 2)
        for dx in (-14, 0, 14):
            pygame.draw.line(screen, CAT_DARK, (cx + dx, cy + 6), (cx + dx, cy + 16), 2)

    # 鼠标垫
    pad = pygame.Rect(WIDTH - 330, KEY_Y - 86, 300, 180)
    pygame.draw.rect(screen, PAD, pad, border_radius=16)
    pygame.draw.rect(screen, (200, 206, 214), pad, width=2, border_radius=16)


def draw_mouse(screen, pos, buttons):
    x = max(WIDTH - 320, min(pos[0], WIDTH - 60))
    y = max(KEY_Y - 70, min(pos[1], KEY_Y + 76))
    body = pygame.Rect(x - 20, y - 30, 40, 60)
    pygame.draw.rect(screen, MOUSE, body, border_radius=20)
    pygame.draw.rect(screen, (255, 255, 255), (x - 16, y - 26, 32, 24), border_radius=12)
    pygame.draw.line(screen, (110, 110, 110), (x, y - 26), (x, y + 2), 2)
    if buttons[0]:
        pygame.draw.rect(screen, MOUSE_RED, (x - 16, y - 26, 16, 24), border_radius=8)
    if buttons[2]:
        pygame.draw.rect(screen, MOUSE_RED, (x, y - 26, 16, 24), border_radius=8)
    if buttons[1]:
        pygame.draw.circle(screen, MOUSE_RED, (x, y - 8), 5)


async def main():
    pygame.display.init()
    pygame.font.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("BongoCat 桌宠键盘")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("simhei", 14)
    font_big = pygame.font.SysFont("simhei", 24)
    keys = build_keys()
    buttons = [False, False, False]
    mouse_pos = (WIDTH - 180, KEY_Y)
    down_keys = []
    t = 0.0

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                    continue
                label = KEYMAP.get(event.key)
                if label:
                    for k in keys:
                        if k.label == label:
                            k.down = True
                            if k not in down_keys:
                                down_keys.append(k)
            elif event.type == pygame.KEYUP:
                label = KEYMAP.get(event.key)
                for k in keys:
                    if k.label == label:
                        k.down = False
                        if k in down_keys:
                            down_keys.remove(k)
            elif event.type == pygame.MOUSEMOTION:
                mouse_pos = event.pos
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button in (1, 2, 3):
                    buttons[{1: 0, 2: 1, 3: 2}[event.button]] = True
            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button in (1, 2, 3):
                    buttons[{1: 0, 2: 1, 3: 2}[event.button]] = False

        t += 1 / 60
        screen.fill(BG)
        pygame.draw.rect(screen, DESK, (0, KEY_Y - 60, WIDTH, HEIGHT - KEY_Y + 60))

        paw_left = down_keys[0] if down_keys else None
        paw_right = down_keys[-1] if len(down_keys) > 1 else None
        draw_cat(screen, t, paw_left, paw_right, mouse_pos)

        for k in keys:
            rect = k.rect
            pygame.draw.rect(screen, KEY_DOWN if k.down else KEY_BG, rect, border_radius=RADIUS)
            pygame.draw.rect(screen, KEY_BORDER, rect, width=2, border_radius=RADIUS)
            color = (255, 255, 255) if k.down else KEY_FG
            screen.blit(font.render(k.label, True, color),
                        font.render(k.label, True, color).get_rect(center=rect.center))

        draw_mouse(screen, mouse_pos, buttons)
        screen.blit(font_big.render("BongoCat 桌宠键盘", True, (90, 86, 80)), (KEY_X, KEY_Y - 250))
        screen.blit(font.render("按键盘看猫爪落键 · 鼠标在画布里移动 · Esc 退出", True, (140, 134, 126)),
                    (KEY_X, KEY_Y - 218))

        pygame.display.flip()
        await asyncio.sleep(0)
        clock.tick(60)

    pygame.quit()


asyncio.run(main())
