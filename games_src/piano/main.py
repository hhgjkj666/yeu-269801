#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
彩虹钢琴键盘 + 桌宠
新增：鼠标点击屏幕上虚拟键盘也可以弹奏，计入敲击速度，表情同步变化
"""
import pygame
import pygame.locals as pyl
import math
import asyncio

# ---------------- 主题配色 ----------------
BG_TOP      = (30, 32, 42)
BG_BOTTOM   = (42, 45, 58)
KEY_OUTER   = (52, 56, 70)     # 键帽外框(深)
KEY_INNER   = (76, 81, 98)     # 键帽面(浅)
KEY_BORDER  = (38, 41, 52)     # 键间底色(缝隙)
ACCENT_HOT  = (255, 170, 60)   # 修饰键发热色
TEXT_MAIN   = (215, 222, 235)  # 主字符
TEXT_SUB    = (140, 148, 168)  # 次要符号

WU     = 62      # 单键宽度单位(px)
KEY_H  = 56      # 键高
GAP    = 8       # 键间距
MARGIN = 28      # 四周留白
COLM   = 28      # 主键盘与小键盘之间间隔

# 动画参数(毫秒)
RISE_TIME   = 90     # 按下到全亮
DECAY_TIME  = 320    # 释放后熄灭

# 彩虹颜色表，普通按键循环取这个列表颜色
RAINBOW_COLORS = [
    (255, 60, 60),
    (255, 140, 40),
    (255, 220, 40),
    (80, 255, 80),
    (40, 220, 220),
    (60, 120, 255),
    (180, 80, 255),
    (255, 80, 180),
]

# ---------------- 主键盘布局 ----------------
MAIN_ROWS = [
    [("Esc",      pyl.K_ESCAPE, 1, "Esc", None),
     *[(f"F{i}", eval(f"pyl.K_F{i}"), 1, f"F{i}", None) for i in range(1, 13)],
     ("PrtSc",    pyl.K_PRINTSCREEN, 1, "PrtSc", None),
     ("ScrLk",    pyl.K_SCROLLOCK, 1, "ScrLk", None),
     ("Pause",    pyl.K_PAUSE, 1, "Pause", None)],
    [("`",        pyl.K_BACKQUOTE, 1, "`", "~"),
     ("1", pyl.K_1, 1, "1", "!"), ("2", pyl.K_2, 1, "2", "@"),
     ("3", pyl.K_3, 1, "3", "#"), ("4", pyl.K_4, 1, "4", "$"),
     ("5", pyl.K_5, 1, "5", "%"), ("6", pyl.K_6, 1, "6", "^"),
     ("7", pyl.K_7, 1, "7", "&"), ("8", pyl.K_8, 1, "8", "*"),
     ("9", pyl.K_9, 1, "9", "("), ("0", pyl.K_0, 1, "0", ")"),
     ("-",        pyl.K_MINUS, 1, "-", "_"),
     ("=",        pyl.K_EQUALS, 1, "=", "+"),
     ("Back",     pyl.K_BACKSPACE, 2, "⌫", None)],
    [("Tab",      pyl.K_TAB, 1.5, "Tab", None),
     ("Q", pyl.K_q, 1, "Q", None), ("W", pyl.K_w, 1, "W", None),
     ("E", pyl.K_e, 1, "E", None), ("R", pyl.K_r, 1, "R", None),
     ("T", pyl.K_t, 1, "T", None), ("Y", pyl.K_y, 1, "Y", None),
     ("U", pyl.K_u, 1, "U", None), ("I", pyl.K_i, 1, "I", None),
     ("O", pyl.K_o, 1, "O", None), ("P", pyl.K_p, 1, "P", None),
     ("[",        pyl.K_LEFTBRACKET, 1, "[", "{"),
     ("]",        pyl.K_RIGHTBRACKET, 1, "]", "}"),
     ("\\",       pyl.K_BACKSLASH, 1, "\\", "|")],
    [("Caps",     pyl.K_CAPSLOCK, 1.75, "Caps", None),
     ("A", pyl.K_a, 1, "A", None), ("S", pyl.K_s, 1, "S", None),
     ("D", pyl.K_d, 1, "D", None), ("F", pyl.K_f, 1, "F", None),
     ("G", pyl.K_g, 1, "G", None), ("H", pyl.K_h, 1, "H", None),
     ("J", pyl.K_j, 1, "J", None), ("K", pyl.K_k, 1, "K", None),
     ("L", pyl.K_l, 1, "L", None), (";", pyl.K_SEMICOLON, 1, ";", ":"),
     ("'",        pyl.K_QUOTE, 1, "'", "\""),
     ("Enter",    pyl.K_RETURN, 2.25, "Enter", None)],
    [("Shift",    pyl.K_LSHIFT, 2.25, "Shift", None),
     ("Z", pyl.K_z, 1, "Z", None), ("X", pyl.K_x, 1, "X", None),
     ("C", pyl.K_c, 1, "C", None), ("V", pyl.K_v, 1, "V", None),
     ("B", pyl.K_b, 1, "B", None), ("N", pyl.K_n, 1, "N", None),
     ("M", pyl.K_m, 1, "M", None), (",", pyl.K_COMMA, 1, ",", "<"),
     (".",        pyl.K_PERIOD, 1, ".", ">"),
     ("/",        pyl.K_SLASH, 1, "/", "?"),
     ("Shift",    pyl.K_RSHIFT, 2.75, "Shift", None)],
    [("Ctrl",     pyl.K_LCTRL, 1.5, "Ctrl", None),
     ("Win",      pyl.K_LMETA, 1.25, "Win", None),
     ("Alt",      pyl.K_LALT, 1.25, "Alt", None),
     ("Space",    pyl.K_SPACE, 6.5, "Space", None),
     ("Alt",      pyl.K_RALT, 1.25, "Alt", None),
     ("Win",      pyl.K_RMETA, 1.25, "Win", None),
     ("Menu",     pyl.K_MENU, 1.25, "Menu", None),
     ("Ctrl",     pyl.K_RCTRL, 1.5, "Ctrl", None)],
]

MODIFIERS = {pyl.K_LSHIFT, pyl.K_RSHIFT, pyl.K_LCTRL, pyl.K_RCTRL,
             pyl.K_LALT, pyl.K_RALT, pyl.K_LMETA, pyl.K_RMETA,
             pyl.K_MENU, pyl.K_CAPSLOCK}


def generate_tone(freq, duration=0.35, sample_rate=44100):
    """生成简单钢琴类正弦波音符，返回pygame Sound对象"""
    n_samples = int(sample_rate * duration)
    buf = bytearray()
    for i in range(n_samples):
        t = i / sample_rate
        val = int(120 * (math.sin(2 * math.pi * freq * t)
                         + 0.25 * math.sin(2 * math.pi * freq*2 * t) * 0.4))
        val = max(-127, min(127, val))
        buf.append(val & 0xff)
    sound = pygame.mixer.Sound(buffer=bytes(buf))
    sound.set_volume(0.22)
    return sound


def max_units(rows):
    return max(sum(k[2] for k in r) for r in rows)


def make_key(name, code, rect, label, sub, color_idx, sound, is_mod=False):
    return {"name": name, "code": code, "label": label, "sub": sub,
            "rect": rect, "down": False, "release_t": 0.0,
            "state": 0.0, "is_mod": is_mod,
            "color_idx": color_idx,
            "sound": sound}


def build_keys():
    keys = []
    maxu = max_units(MAIN_ROWS)
    x0 = MARGIN
    color_counter = 0
    base_freq = 220.0  # A3
    freq_step = 2**(1.0/12)

    for r_i, row in enumerate(MAIN_ROWS):
        x = x0
        y = MARGIN + r_i * (KEY_H + GAP)
        for (name, code, wu, label, sub) in row:
            w = int(wu * WU + (wu - 1) * GAP)
            freq = base_freq * (freq_step ** color_counter)
            snd = generate_tone(freq)
            keys.append(make_key(name, code, pygame.Rect(round(x), round(y), w, KEY_H),
                                 label, sub, color_counter % len(RAINBOW_COLORS), snd, code in MODIFIERS))
            x += w + GAP
            if code not in MODIFIERS:
                color_counter += 1

    main_block_w = maxu * WU + (maxu - 1) * GAP
    num_x = MARGIN + main_block_w + COLM
    num_y0 = MARGIN + (6 * (KEY_H + GAP) - GAP - (5 * KEY_H + 4 * GAP)) // 2
    c0, c1, c2, c3 = [num_x + i * (WU + GAP) for i in range(4)]
    r0 = num_y0
    r1 = r0 + KEY_H + GAP
    r2 = r1 + KEY_H + GAP
    r3 = r2 + KEY_H + GAP
    r4 = r3 + KEY_H + GAP
    H2 = 2 * KEY_H + GAP

    def np(name, code, label, rect):
        nonlocal color_counter
        freq = base_freq * (freq_step ** color_counter)
        snd = generate_tone(freq)
        keys.append(make_key(name, code, rect, label, None,
                             color_counter % len(RAINBOW_COLORS), snd, code in MODIFIERS))
        if code not in MODIFIERS:
            color_counter += 1

    np("NumLock", pyl.K_NUMLOCK, "NumLock", pygame.Rect(c0, r0, WU, KEY_H))
    np("/", pyl.K_KP_DIVIDE, "/", pygame.Rect(c1, r0, WU, KEY_H))
    np("*", pyl.K_KP_MULTIPLY, "*", pygame.Rect(c2, r0, WU, KEY_H))
    np("-", pyl.K_KP_MINUS, "-", pygame.Rect(c3, r0, WU, KEY_H))
    np("7", pyl.K_KP7, "7", pygame.Rect(c0, r1, WU, KEY_H))
    np("8", pyl.K_KP8, "8", pygame.Rect(c1, r1, WU, KEY_H))
    np("9", pyl.K_KP9, "9", pygame.Rect(c2, r1, WU, KEY_H))
    np("+", pyl.K_KP_PLUS, "+", pygame.Rect(c3, r1, WU, H2))
    np("4", pyl.K_KP4, "4", pygame.Rect(c0, r2, WU, KEY_H))
    np("5", pyl.K_KP5, "5", pygame.Rect(c1, r2, WU, KEY_H))
    np("6", pyl.K_KP6, "6", pygame.Rect(c2, r2, WU, KEY_H))
    np("1", pyl.K_KP1, "1", pygame.Rect(c0, r3, WU, KEY_H))
    np("2", pyl.K_KP2, "2", pygame.Rect(c1, r3, WU, KEY_H))
    np("3", pyl.K_KP3, "3", pygame.Rect(c2, r3, WU, KEY_H))
    np("Enter", pyl.K_KP_ENTER, "Enter", pygame.Rect(c3, r3, WU, H2))
    np("0", pyl.K_KP0, "0", pygame.Rect(c0, r4, 2 * WU + GAP, KEY_H))
    np(".", pyl.K_KP_PERIOD, ".", pygame.Rect(c2, r4, WU, KEY_H))
    return keys


def make_gradient(w, h):
    surf = pygame.Surface((w, h))
    for yy in range(h):
        t = yy / max(1, h - 1)
        r = int(BG_TOP[0] + (BG_BOTTOM[0] - BG_TOP[0]) * t)
        g = int(BG_TOP[1] + (BG_BOTTOM[1] - BG_TOP[1]) * t)
        b = int(BG_TOP[2] + (BG_BOTTOM[2] - BG_TOP[2]) * t)
        pygame.draw.line(surf, (r, g, b), (0, yy), (w, yy))
    return surf


def _fit_font(label, max_w, fonts):
    for f in fonts:
        if f.size(label)[0] <= max_w:
            return f
    return fonts[-1]


def make_keycap(w, h, label, sub, fonts):
    font_main, font_small, font_tiny = fonts
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    rr = 10
    pygame.draw.rect(surf, KEY_BORDER, (0, 0, w, h), border_radius=rr)
    pygame.draw.rect(surf, KEY_OUTER, (1, 1, w - 2, h - 3), border_radius=rr)
    pygame.draw.rect(surf, KEY_INNER, (2, 2, w - 4, h - 6), border_radius=rr)
    hlt = pygame.Surface((w - 6, 8), pygame.SRCALPHA)
    pygame.draw.rect(hlt, (255, 255, 255, 26), hlt.get_rect(), border_radius=4)
    surf.blit(hlt, (3, 3))
    if sub:
        st = font_small.render(sub, True, TEXT_SUB)
        surf.blit(st, (6, 5))
    lf = _fit_font(label, w - 10, [font_main, font_small, font_tiny])
    tt = lf.render(label, True, TEXT_MAIN)
    surf.blit(tt, tt.get_rect(center=(w // 2, h // 2 + 1)))
    return surf


def make_glow(w, h):
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    return surf


def draw_pet(screen, px, py, shake_offset, face_mode):
    sx = int(px + shake_offset[0])
    sy = int(py + shake_offset[1])
    radius = 32
    pygame.draw.circle(screen, (80,200,255), (sx, sy), radius)
    pygame.draw.circle(screen, (255,255,255), (sx, sy), radius,3)
    if face_mode == 0:
        pygame.draw.circle(screen,(0,0,0),(sx-10,sy-8),4)
        pygame.draw.circle(screen,(0,0,0),(sx+10,sy-8),4)
        pygame.draw.arc(screen,(0,0,0),(sx-12,sy+2,24,12),0,math.pi,2)
    elif face_mode ==1:
        pygame.draw.arc(screen,(0,0,0),(sx-14,sy-12,8,10),0,math.pi,2)
        pygame.draw.arc(screen,(0,0,0),(sx+6,sy-12,8,10),0,math.pi,2)
        pygame.draw.arc(screen,(0,0,0),(sx-14,sy,28,16),math.pi, 2*math.pi,3)
    elif face_mode ==2:
        pygame.draw.circle(screen,(0,0,0),(sx-10,sy-8),6)
        pygame.draw.circle(screen,(0,0,0),(sx+10,sy-8),6)
        pygame.draw.circle(screen,(0,0,0),(sx, sy+8), 6)


async def main():
    pygame.init()
    pygame.mixer.init(frequency=44100, size=-8, channels=1, buffer=1024)
    maxu = max_units(MAIN_ROWS)
    main_block_w = maxu * WU + (maxu - 1) * GAP
    num_block_w = 4 * WU + 3 * GAP
    win_w = int(MARGIN * 2 + main_block_w + COLM + num_block_w)
    win_h = int(MARGIN * 2 + 6 * (KEY_H + GAP) - GAP)
    screen = pygame.display.set_mode((win_w, win_h))
    pygame.display.set_caption("彩虹钢琴｜键盘 + 鼠标点击虚拟按键")
    bg = make_gradient(win_w, win_h)
    fonts = (pygame.font.Font(None, 26),
             pygame.font.Font(None, 20),
             pygame.font.Font(None, 17))
    keys = build_keys()
    for k in keys:
        k["base"] = make_keycap(k["rect"].w, k["rect"].h, k["label"], k["sub"], fonts)
        k["glow"] = make_glow(k["rect"].w, k["rect"].h)

    # 桌宠变量
    pet_x, pet_y = 80, win_h - 100
    pet_radius = 32
    pet_vx, pet_vy = 1.2, 0.8
    dragging = False
    drag_offset_x = 0
    drag_offset_y = 0
    face_mode = 0
    shake_timer = 0
    shake_offset = [0,0]
    last_click_time = 0
    click_cd = 220
    click_start_pos = (0,0)

    # 敲击统计
    key_press_time_list = []
    TIME_WINDOW = 1200
    SLOW_THRESHOLD = 3
    FAST_THRESHOLD = 7
    key_cooldown = {}

    clock = pygame.time.Clock()
    running = True
    while running:
        now = pygame.time.get_ticks()
        has_focus = pygame.display.get_active()

        for e in pygame.event.get():
            if e.type == pyl.QUIT:
                running = False

            elif e.type == pyl.MOUSEBUTTONDOWN and e.button == 1:
                mx, my = e.pos
                # 判断是否点桌宠
                dist = math.hypot(mx - pet_x, my - pet_y)
                if dist < pet_radius:
                    click_start_pos = (mx, my)
                    if now - last_click_time > click_cd:
                        dragging = True
                        drag_offset_x = pet_x - mx
                        drag_offset_y = pet_y - my
                else:
                    # 鼠标点击【虚拟键帽】
                    for k in keys:
                        if k["rect"].collidepoint(mx, my):
                            cd = key_cooldown.get(k["code"],0)
                            if now > cd:
                                k["sound"].play()
                                shake_timer = 180
                                key_press_time_list.append(now)
                                key_cooldown[k["code"]] = now + 120
                                k["down"] = True

            elif e.type == pyl.MOUSEBUTTONUP and e.button ==1:
                # 松开鼠标，抬起所有鼠标按下的键帽
                for k in keys:
                    if k["down"]:
                        k["down"] = False
                        k["release_t"] = now
                if dragging:
                    mx_up, my_up = e.pos
                    dx = abs(mx_up - click_start_pos[0])
                    dy = abs(my_up - click_start_pos[1])
                    if dx < 6 and dy <6:
                        face_mode = (face_mode +1) %3
                        last_click_time = now
                    dragging = False

            elif e.type == pyl.MOUSEMOTION:
                if dragging:
                    mx, my = e.pos
                    pet_x = mx + drag_offset_x
                    pet_y = my + drag_offset_y

        # 物理键盘检测
        keys_state = pygame.key.get_pressed()
        if has_focus:
            for k in keys:
                code = k["code"]
                pressed = keys_state[code]
                if pressed:
                    if not k["down"]:
                        cd = key_cooldown.get(code,0)
                        if now > cd:
                            k["sound"].play()
                            shake_timer = 180
                            key_press_time_list.append(now)
                            key_cooldown[code] = now + 120
                        k["down"] = True
                else:
                    if k["down"]:
                        k["down"] = False
                        k["release_t"] = now

        # 清理过期敲击记录
        valid = []
        for t in key_press_time_list:
            if now - t <= TIME_WINDOW:
                valid.append(t)
        key_press_time_list = valid
        press_count = len(key_press_time_list)

        # 自动表情
        if press_count <= SLOW_THRESHOLD:
            face_mode = 0
        elif press_count >= FAST_THRESHOLD:
            face_mode = 2
        else:
            face_mode = 1

        # 更新按键发光动画
        for k in keys:
            if k["down"]:
                k["state"] = min(1.0, k["state"] + (1000.0 / RISE_TIME) / 60.0)
            else:
                t = now - k["release_t"]
                k["state"] = max(0.0, 1.0 - t / DECAY_TIME) if t < DECAY_TIME else 0.0

        # 桌宠移动反弹
        if not dragging:
            pet_x += pet_vx
            pet_y += pet_vy
            if pet_x - pet_radius < 0:
                pet_x = pet_radius
                pet_vx *= -1
            if pet_x + pet_radius > win_w:
                pet_x = win_w - pet_radius
                pet_vx *= -1
            if pet_y - pet_radius <0:
                pet_y = pet_radius
                pet_vy *= -1
            if pet_y + pet_radius > win_h:
                pet_y = win_h - pet_radius
                pet_vy *= -1

        # 抖动
        if shake_timer >0:
            shake_timer -=1
            shake_offset[0] = (pygame.time.get_ticks() % 8) -4
            shake_offset[1] = (pygame.time.get_ticks() %8) -4
        else:
            shake_offset[0]=0
            shake_offset[1]=0

        screen.blit(bg, (0, 0))
        for k in keys:
            screen.blit(k["base"], k["rect"].topleft)
            if k["state"] > 0.01:
                glow = k["glow"].copy()
                if k["is_mod"]:
                    color = ACCENT_HOT
                else:
                    color = RAINBOW_COLORS[k["color_idx"]]
                pygame.draw.rect(glow, (*color, 210),
                                 (1, 1, k["rect"].w - 2, k["rect"].h - 2),
                                 border_radius=10)
                glow.set_alpha(int(255 * k["state"]))
                screen.blit(glow, k["rect"].topleft)

        draw_pet(screen, pet_x, pet_y, shake_offset, face_mode)

        pygame.display.flip()
        clock.tick(60)
        await asyncio.sleep(0)
    pygame.quit()


if __name__ == "__main__":
    asyncio.run(main())
