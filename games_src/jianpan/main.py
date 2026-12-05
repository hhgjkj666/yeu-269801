import pygame
import sys
import asyncio

pygame.init()

WIDTH, HEIGHT = 1300, 620
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("键盘")
pygame.mouse.set_visible(False)

# 颜色
BG_COLOR = (245, 247, 250)
PANEL_COLOR = (255, 255, 255)
PANEL_BORDER_COLOR = (170, 175, 185)
KEY_COLOR = (255, 255, 255)
KEY_HOVER_COLOR = (220, 230, 245)
KEY_CLICK_COLOR = (195, 215, 240)
TEXT_COLOR = (40, 40, 40)
BORDER_COLOR = (190, 195, 205)
INPUT_BG = (255,255,255)
INPUT_BORDER = (160,165,175)
CURSOR_COLOR = (20,20,20) #鼠标箭头颜色

# 字体
font_normal = pygame.font.SysFont("consolas", 24)
font_hover = pygame.font.SysFont("consolas", 36)
font_input = pygame.font.SysFont("consolas",32)

unit = 50
key_height = 50
gap = 6
row_gap = 6

# 键盘按键定义
key_rows = [
    [('`', 1), ('1', 1), ('2', 1), ('3', 1), ('4', 1), ('5', 1), ('6', 1), ('7', 1), ('8', 1), ('9', 1), ('0', 1), ('-', 1), ('=', 1), ('back', 1.6)],
    [('tab', 1.6), ('q', 1), ('w', 1), ('e', 1), ('r', 1), ('t', 1), ('y', 1), ('u', 1), ('i', 1), ('o', 1), ('p', 1), ('[', 1), (']', 1), ('\\', 1)],
    [('caps', 1.8), ('a', 1), ('s', 1), ('d', 1), ('f', 1), ('g', 1), ('h', 1), ('j', 1), ('k', 1), ('l', 1), (';', 1), ("'", 1), ('enter', 1.8)],
    [('lshift', 2.4), ('z', 1), ('x', 1), ('c', 1), ('v', 1), ('b', 1), ('n', 1), ('m', 1), (',', 1), ('.', 1), ('/', 1), ('rshift', 2.4)],
    [('lctrl', 2.0), ('lalt', 1.3), ('lwin', 1.2), ('space', 5.2), ('rwin', 1.2), ('menu', 1.2), ('ralt', 1.3), ('rctrl', 2.0)]
]

row_widths = []
for row in key_rows:
    total_w = sum(unit * ratio for _, ratio in row) + gap * (len(row) - 1)
    row_widths.append(total_w)

max_width = max(row_widths)
total_height = key_height * len(key_rows) + row_gap * (len(key_rows) - 1)

panel_padding_x = 30
panel_padding_y = 20
panel_width = max_width + panel_padding_x * 2
panel_height = total_height + panel_padding_y * 2

# 输入框位置（键盘上方）
input_box_height = 60
input_box_x = (WIDTH - panel_width)//2
input_box_y = 30
input_box_rect = pygame.Rect(input_box_x, input_box_y, panel_width, input_box_height)

# 键盘面板位置（输入框下方）
panel_x = input_box_x
panel_y = input_box_y + input_box_height + 20

keys = []
for row_idx, row in enumerate(key_rows):
    row_width = row_widths[row_idx]
    row_x = panel_x + panel_padding_x
    row_y = panel_y + panel_padding_y + row_idx * (key_height + row_gap)
    current_x = row_x
    if row_width < max_width:
        current_x += (max_width - row_width) // 2

    for label_text, ratio in row:
        w = unit * ratio
        rect = pygame.Rect(current_x, row_y, w, key_height)
        display_label = ""
        key_char = ""
        if label_text == 'lctrl' or label_text == 'rctrl':
            display_label = 'Ctrl'
        elif label_text == 'lalt' or label_text == 'ralt':
            display_label = 'Alt'
        elif label_text == 'lwin' or label_text == 'rwin':
            display_label = 'Win'
        elif label_text == 'lshift' or label_text == 'rshift':
            display_label = 'Shift'
        elif label_text == 'back':
            display_label = 'Back'
            key_char = "BACK"
        elif label_text == 'enter':
            display_label = 'Enter'
            key_char = "\n"
        elif label_text == 'space':
            display_label = 'Space'
            key_char = " "
        elif label_text == 'tab':
            display_label = 'Tab'
        elif label_text == 'caps':
            display_label = 'Caps'
        elif label_text == 'menu':
            display_label = 'Menu'
        else:
            display_label = label_text
            key_char = label_text
        keys.append({
            'label': display_label,
            'char': key_char,
            'rect': rect,
            'hover': False,
            'pressed': False
        })
        current_x += w + gap

input_text = ""
clock = pygame.time.Clock()


async def _pygbag_loop():
    global input_text
    while True:
        mouse_pos = pygame.mouse.get_pos()
        mouse_down = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mouse_down = True
                # 点击按键逻辑
                for k in keys:
                    if k['rect'].collidepoint(mouse_pos):
                        k['pressed'] = True
                        if k['char'] == "BACK":
                            input_text = input_text[:-1]
                        elif k['char']:
                            input_text += k['char']
            if event.type == pygame.MOUSEBUTTONUP:
                for k in keys:
                    k['pressed'] = False

        # 更新hover状态
        for k in keys:
            k['hover'] = k['rect'].collidepoint(mouse_pos)

        screen.fill(BG_COLOR)
        # 绘制输入框
        pygame.draw.rect(screen, INPUT_BG, input_box_rect, border_radius=10)
        pygame.draw.rect(screen, INPUT_BORDER, input_box_rect, width=2, border_radius=10)
        text_surf = font_input.render(input_text, True, TEXT_COLOR)
        screen.blit(text_surf, (input_box_rect.x+15, input_box_rect.y+10))

        # 绘制键盘面板
        panel_rect = pygame.Rect(panel_x, panel_y, panel_width, panel_height)
        pygame.draw.rect(screen, PANEL_COLOR, panel_rect, border_radius=14)
        pygame.draw.rect(screen, PANEL_BORDER_COLOR, panel_rect, width=2, border_radius=14)

        for k in keys:
            draw_rect = k['rect']
            if k['pressed']:
                color = KEY_CLICK_COLOR
            elif k['hover']:
                color = KEY_HOVER_COLOR
                draw_rect = pygame.Rect(k['rect'].x, k['rect'].y - 3, k['rect'].width, k['rect'].height)
            else:
                color = KEY_COLOR
        
            if draw_rect.right > panel_x + panel_width - panel_padding_x:
                draw_rect = pygame.Rect(draw_rect.x, draw_rect.y, panel_x + panel_width - panel_padding_x - draw_rect.x, draw_rect.height)
            pygame.draw.rect(screen, color, draw_rect, border_radius=9)
            pygame.draw.rect(screen, BORDER_COLOR, draw_rect, width=1, border_radius=9)
            if k['label']:
                if k['hover']:
                    text_surf_k = font_hover.render(k['label'], True, TEXT_COLOR)
                else:
                    text_surf_k = font_normal.render(k['label'], True, TEXT_COLOR)
                text_rect_k = text_surf_k.get_rect(center=draw_rect.center)
                margin = 4
                if text_rect_k.width > draw_rect.width - margin:
                    scale = (draw_rect.width - margin) / text_rect_k.width
                    new_w = max(1, int(text_rect_k.width * scale))
                    new_h = max(1, int(text_rect_k.height * scale))
                    text_surf_k = pygame.transform.smoothscale(text_surf_k, (new_w, new_h))
                    text_rect_k = text_surf_k.get_rect(center=draw_rect.center)
                screen.blit(text_surf_k, text_rect_k)

        # ========== 绘制自制鼠标箭头 ==========
        mx, my = mouse_pos
        cursor_points = [
            (mx, my),
            (mx + 14, my + 4),
            (mx + 4, my +14)
        ]
        pygame.draw.polygon(screen, CURSOR_COLOR, cursor_points)
        pygame.draw.polygon(screen, (255,255,255), cursor_points, width=1)

        pygame.display.flip()
        clock.tick(60)
        await asyncio.sleep(0)


asyncio.run(_pygbag_loop())
