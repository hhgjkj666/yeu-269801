import pygame
from pygame.locals import *
from sys import exit
import random

# ---------------------- 颜色定义 ----------------------
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (255, 80, 80)
ORANGE = (255, 165, 0)
YELLOW = (255, 255, 80)
GREEN = (80, 255, 80)
CYAN = (0, 220, 220)
BLUE = (80, 80, 255)
PURPLE = (200, 80, 255)
PINK = (255, 120, 180)

# 参考图样式参数
KEYBOARD_PANEL = (48, 52, 60)
KEYBOARD_BG = (30, 34, 42)
KEY_SHADOW = (24, 24, 24)
KEY_HIGHLIGHT = (255, 255, 255)
KEY_TEXT_COLOR = (220, 220, 220)

KEY_W = 50
KEY_H = 50
GAP = 6

# 主键盘布局
row_1 = [
    ('`', PURPLE, 1), ('1', RED, 1), ('2', ORANGE, 1), ('3', YELLOW, 1), ('4', GREEN, 1),
    ('5', CYAN, 1), ('6', BLUE, 1), ('7', PURPLE, 1), ('8', PINK, 1), ('9', RED, 1),
    ('0', ORANGE, 1), ('-', YELLOW, 1), ('=', GREEN, 1), ('BACKSPACE', CYAN, 2)
]
row_2 = [
    ('TAB', ORANGE, 1.5), ('Q', ORANGE, 1), ('W', YELLOW, 1), ('E', GREEN, 1), ('R', CYAN, 1),
    ('T', BLUE, 1), ('Y', PURPLE, 1), ('U', PINK, 1), ('I', RED, 1), ('O', ORANGE, 1),
    ('P', YELLOW, 1), ('[', GREEN, 1), (']', CYAN, 1), ('\\', BLUE, 1)
]
row_3 = [
    ('CAPS', YELLOW, 1.8), ('A', YELLOW, 1), ('S', GREEN, 1), ('D', CYAN, 1), ('F', BLUE, 1),
    ('G', PURPLE, 1), ('H', PINK, 1), ('J', RED, 1), ('K', ORANGE, 1), ('L', YELLOW, 1),
    (';', GREEN, 1), ("'", CYAN, 1), ('ENTER', BLUE, 2.2)
]
row_4 = [
    ('SHIFT', GREEN, 2.2), ('Z', GREEN, 1), ('X', CYAN, 1), ('C', BLUE, 1), ('V', PURPLE, 1),
    ('B', PINK, 1), ('N', RED, 1), ('M', ORANGE, 1), (',', YELLOW, 1), ('.', GREEN, 1),
    ('/', CYAN, 1), ('SHIFT_R', BLUE, 2.2)
]
row_5 = [
    ('CTRL', CYAN, 1.5), ('WIN', BLUE, 1.2), ('ALT', PURPLE, 1.2),
    ('SPACE', PINK, 6.5), ('ALT_R', PINK, 1.2), ('WIN_R', ORANGE, 1.2),
    ('MENU', YELLOW, 1), ('CTRL_R', RED, 1.5)
]
all_rows = [row_1, row_2, row_3, row_4, row_5]

# 右侧小键盘布局
numpad_layout = [
    [('7', PURPLE, 1), ('8', PINK, 1), ('9', RED, 1)],
    [('4', BLUE, 1), ('5', PURPLE, 1), ('6', PINK, 1)],
    [('1', CYAN, 1), ('2', BLUE, 1), ('3', PURPLE, 1)],
    [('0', GREEN, 1), ('.', YELLOW, 1)]
]

WIDTH = 1500
HEIGHT = 420

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("🌈彩虹实体键盘｜带小键盘+粒子特效")

try:
    font_key = pygame.font.SysFont("simhei", 18)
    font_small = pygame.font.SysFont("simhei", 14)
except:
    font_key = pygame.font.SysFont("arial", 18)
    font_small = pygame.font.SysFont("arial", 14)

pressed_keys = set()
key_info = {}


class Particle:
    def __init__(self, x, y, color):
        self.x = x
        self.y = y
        self.color = color
        self.vx = random.randint(-8, 8)
        self.vy = random.randint(-9, 5)
        self.life = 60
        self.size = random.randint(3, 8)

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vy += 0.2
        self.life -= 1
        self.size *= 0.96

    def draw(self, screen):
        if self.life > 0:
            pygame.draw.circle(screen, self.color, (int(self.x), int(self.y)), max(1, int(self.size)))


particle_list = []


def create_particles(pos, color, count=32):
    for _ in range(count):
        particle_list.append(Particle(pos[0], pos[1], color))


def draw_key(start_x, start_y, name, color, width_scale, is_pressed):
    w = int(KEY_W * width_scale)
    rect = pygame.Rect(start_x, start_y, w, KEY_H)
    key_info[name] = (rect, color)

    if is_pressed:
        draw_color = KEY_HIGHLIGHT
        text_color = BLACK
        shadow_off = 0
    else:
        draw_color = color
        text_color = KEY_TEXT_COLOR
        shadow_off = 4

    shadow_rect = rect.move(0, shadow_off)
    pygame.draw.rect(screen, KEY_SHADOW, shadow_rect, border_radius=14)
    pygame.draw.rect(screen, draw_color, rect, border_radius=14)

    if len(name) <= 3:
        text = font_key.render(name, True, text_color)
    else:
        text = font_small.render(name, True, text_color)

    text_rect = text.get_rect(center=rect.center)
    screen.blit(text, text_rect)
    return rect


def draw_main_keyboard(start_x, start_y):
    x = start_x
    y = start_y
    for key_name, key_color, scale in all_rows[0]:
        draw_key(x, y, key_name, key_color, scale, key_name in pressed_keys)
        x += int(KEY_W * scale) + GAP
    x = start_x
    y += KEY_H + GAP
    for key_name, key_color, scale in all_rows[1]:
        draw_key(x, y, key_name, key_color, scale, key_name in pressed_keys)
        x += int(KEY_W * scale) + GAP
    x = start_x
    y += KEY_H + GAP
    for key_name, key_color, scale in all_rows[2]:
        draw_key(x, y, key_name, key_color, scale, key_name in pressed_keys)
        x += int(KEY_W * scale) + GAP
    x = start_x
    y += KEY_H + GAP
    for key_name, key_color, scale in all_rows[3]:
        draw_key(x, y, key_name, key_color, scale, key_name in pressed_keys)
        x += int(KEY_W * scale) + GAP
    x = start_x
    y += KEY_H + GAP
    for key_name, key_color, scale in all_rows[4]:
        draw_key(x, y, key_name, key_color, scale, key_name in pressed_keys)
        x += int(KEY_W * scale) + GAP


def draw_numpad(start_x, start_y):
    y = start_y
    for row in numpad_layout:
        x = start_x
        for key_name, key_color, scale in row:
            draw_key(x, y, key_name, key_color, scale, key_name in pressed_keys)
            x += int(KEY_W * scale) + GAP
        y += KEY_H + GAP


key_map = {
    K_BACKSPACE: 'BACKSPACE',
    K_TAB: 'TAB',
    K_CAPSLOCK: 'CAPS',
    K_RETURN: 'ENTER',
    K_LSHIFT: 'SHIFT',
    K_RSHIFT: 'SHIFT_R',
    K_LCTRL: 'CTRL',
    K_RCTRL: 'CTRL_R',
    K_LALT: 'ALT',
    K_RALT: 'ALT_R',
    K_LSUPER: 'WIN',
    K_RSUPER: 'WIN_R',
    K_MENU: 'MENU',
    K_SPACE: 'SPACE',
    K_1: '1', K_2: '2', K_3: '3', K_4: '4', K_5: '5',
    K_6: '6', K_7: '7', K_8: '8', K_9: '9', K_0: '0',
    K_MINUS: '-', K_EQUALS: '=',
    K_LEFTBRACKET: '[', K_RIGHTBRACKET: ']', K_BACKSLASH: '\\',
    K_SEMICOLON: ';', K_QUOTE: "'",
    K_COMMA: ',', K_PERIOD: '.', K_SLASH: '/',
    K_q: 'Q', K_w: 'W', K_e: 'E', K_r: 'R', K_t: 'T',
    K_y: 'Y', K_u: 'U', K_i: 'I', K_o: 'O', K_p: 'P',
    K_a: 'A', K_s: 'S', K_d: 'D', K_f: 'F', K_g: 'G',
    K_h: 'H', K_j: 'J', K_k: 'K', K_l: 'L',
    K_z: 'Z', K_x: 'X', K_c: 'C', K_v: 'V', K_b: 'B',
    K_n: 'N', K_m: 'M',
    K_KP0: '0',
    K_KP1: '1',
    K_KP2: '2',
    K_KP3: '3',
    K_KP4: '4',
    K_KP5: '5',
    K_KP6: '6',
    K_KP7: '7',
    K_KP8: '8',
    K_KP9: '9',
    K_KP_PERIOD: '.'
}

while True:
    screen.fill(KEYBOARD_BG)
    key_info.clear()

    panel_rect = pygame.Rect(30, 20, WIDTH - 60, HEIGHT - 40)
    pygame.draw.rect(screen, KEYBOARD_PANEL, panel_rect, border_radius=24)

    draw_main_keyboard(60, 50)
    draw_numpad(1240, 50)

    for event in pygame.event.get():
        if event.type == QUIT:
            exit()

        if event.type == KEYDOWN and event.key in key_map:
            name = key_map[event.key]
            if name not in pressed_keys:
                pressed_keys.add(name)
                r, c = key_info[name]
                create_particles(r.center, c)

        if event.type == KEYUP and event.key in key_map:
            name = key_map[event.key]
            if name in pressed_keys:
                pressed_keys.remove(name)

        if event.type == MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos
            for name, (rect, color) in key_info.items():
                if rect.collidepoint(mx, my):
                    if name not in pressed_keys:
                        pressed_keys.add(name)
                        create_particles(rect.center, color)

        if event.type == MOUSEBUTTONUP and event.button == 1:
            pressed_keys.clear()

    for p in particle_list[:]:
        p.update()
        p.draw(screen)
        if p.life <= 0:
            particle_list.remove(p)

    pygame.display.update()
