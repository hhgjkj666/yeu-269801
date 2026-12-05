import asyncio
import pygame
import random
import sys

pygame.init()
WIDTH, HEIGHT = 600, 500
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("五合一小游戏合集")
clock = pygame.time.Clock()

BG_COLOR = (255, 235, 240)
TEXT_COLOR = (80, 40, 60)
BTN_COLOR = (255, 200, 210)
BTN_HOVER = (255, 170, 190)
BLACK = (0, 0, 0)
RED = (220, 80, 100)
GREEN = (80, 180, 100)

font_big = pygame.font.SysFont("simhei", 36)
font_mid = pygame.font.SysFont("simhei", 24)
font_small = pygame.font.SysFont("simhei", 18)


def draw_button(x, y, w, h, text, hover=False):
    color = BTN_HOVER if hover else BTN_COLOR
    pygame.draw.rect(screen, color, (x, y, w, h), border_radius=10)
    t = font_mid.render(text, True, TEXT_COLOR)
    screen.blit(t, (x + (w - t.get_width())//2, y + (h - t.get_height())//2))
    return pygame.Rect(x, y, w, h)


async def main_menu():
    while True:
        screen.fill(BG_COLOR)
        title = font_big.render("🎮 五合一游戏大厅", True, TEXT_COLOR)
        screen.blit(title, ((WIDTH - title.get_width())//2, 40))

        mx, my = pygame.mouse.get_pos()
        b1 = draw_button(150, 110, 300, 50, "1. 猜数字", (150<mx<450 and 110<my<160))
        b2 = draw_button(150, 180, 300, 50, "2. 石头剪刀布", (150<mx<450 and 180<my<230))
        b3 = draw_button(150, 250, 300, 50, "3. 数字炸弹", (150<mx<450 and 250<my<300))
        b4 = draw_button(150, 320, 300, 50, "4. 猜单词", (150<mx<450 and 320<my<370))
        b5 = draw_button(150, 390, 300, 50, "5. 贪吃蛇", (150<mx<450 and 390<my<440))

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if b1.collidepoint(mx, my):
                    await guess_number()
                elif b2.collidepoint(mx, my):
                    await rps_game()
                elif b3.collidepoint(mx, my):
                    await bomb_game()
                elif b4.collidepoint(mx, my):
                    await guess_word()
                elif b5.collidepoint(mx, my):
                    await snake_game()
        pygame.display.flip()
        clock.tick(60)
        await asyncio.sleep(0)


def back_btn():
    mx, my = pygame.mouse.get_pos()
    rect = pygame.Rect(10, 10, 100, 35)
    hover = rect.collidepoint(mx, my)
    pygame.draw.rect(screen, BTN_HOVER if hover else BTN_COLOR, rect, border_radius=8)
    t = font_small.render("返回菜单", True, TEXT_COLOR)
    screen.blit(t, (15,12))
    return rect


async def guess_number():
    target = random.randint(1,100)
    tip = "请输入1~100数字"
    input_str = ""
    running = True
    while running:
        screen.fill(BG_COLOR)
        bk = back_btn()
        title = font_big.render("🔢 猜数字游戏", True, TEXT_COLOR)
        screen.blit(title, ((WIDTH-title.get_width())//2,60))
        t_tip = font_mid.render(tip,True,RED)
        screen.blit(t_tip, ((WIDTH-t_tip.get_width())//2,130))
        pygame.draw.rect(screen,(255,255,255),(150,180,300,40),border_radius=6)
        t_in = font_mid.render(input_str,True,BLACK)
        screen.blit(t_in,(160,185))

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit();sys.exit()
            if event.type == pygame.MOUSEBUTTONDOWN and event.button==1:
                if bk.collidepoint(*pygame.mouse.get_pos()):
                    return
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_BACKSPACE:
                    input_str = input_str[:-1]
                elif event.key == pygame.K_RETURN:
                    if input_str.isdigit():
                        n = int(input_str)
                        if n == target:
                            tip = f"🎉猜对啦！答案就是{target}"
                        elif n < target:
                            tip = "太小啦，再试试"
                        else:
                            tip = "太大啦，再试试"
                    else:
                        tip = "请输入有效数字！"
                    input_str = ""
                else:
                    if event.unicode.isdigit() and len(input_str)<3:
                        input_str += event.unicode
        pygame.display.flip()
        clock.tick(60)
        await asyncio.sleep(0)


async def rps_game():
    choice_list = ["石头","剪刀","布"]
    res_text = "点击下方按钮出拳！"
    running = True
    while running:
        screen.fill(BG_COLOR)
        bk = back_btn()
        title = font_big.render("✊✌️🖐️石头剪刀布",True,TEXT_COLOR)
        screen.blit(title,((WIDTH-title.get_width())//2,60))
        rt = font_mid.render(res_text,True,RED)
        screen.blit(rt,((WIDTH-rt.get_width())//2,130))
        mx,my = pygame.mouse.get_pos()
        b_stone = draw_button(80,200,120,50,"石头",80<mx<200 and 200<my<250)
        b_scissor = draw_button(240,200,120,50,"剪刀",240<mx<360 and 200<my<250)
        b_paper = draw_button(400,200,120,50,"布",400<mx<520 and 200<my<250)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit();sys.exit()
            if event.type == pygame.MOUSEBUTTONDOWN and event.button==1:
                if bk.collidepoint(mx,my):
                    return
                if b_stone.collidepoint(mx,my):
                    player = "石头"
                elif b_scissor.collidepoint(mx,my):
                    player = "剪刀"
                elif b_paper.collidepoint(mx,my):
                    player = "布"
                else:
                    continue
                cpu = random.choice(choice_list)
                if player == cpu:
                    res_text = f"你：{player}，电脑：{cpu} → 平局"
                elif (player=="石头" and cpu=="剪刀") or (player=="剪刀" and cpu=="布") or (player=="布" and cpu=="石头"):
                    res_text = f"你：{player}，电脑：{cpu} → 你赢啦！"
                else:
                    res_text = f"你：{player}，电脑：{cpu} → 你输了"
        pygame.display.flip()
        clock.tick(60)
        await asyncio.sleep(0)


async def bomb_game():
    bomb = random.randint(1,100)
    low,high = 1,100
    tip = f"范围：{low} ~ {high}，避开炸弹！"
    input_str = ""
    running = True
    while running:
        screen.fill(BG_COLOR)
        bk = back_btn()
        title = font_big.render("💣数字炸弹",True,TEXT_COLOR)
        screen.blit(title,((WIDTH-title.get_width())//2,60))
        t_tip = font_mid.render(tip,True,RED)
        screen.blit(t_tip,((WIDTH-t_tip.get_width())//2,130))
        pygame.draw.rect(screen,(255,255,255),(150,180,300,40),border_radius=6)
        t_in = font_mid.render(input_str,True,BLACK)
        screen.blit(t_in,(160,185))
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit();sys.exit()
            if event.type == pygame.MOUSEBUTTONDOWN and event.button==1:
                if bk.collidepoint(*pygame.mouse.get_pos()):
                    return
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_BACKSPACE:
                    input_str = input_str[:-1]
                elif event.key == pygame.K_RETURN:
                    if input_str.isdigit():
                        n = int(input_str)
                        if n == bomb:
                            tip = f"💥踩到炸弹！炸弹是{bomb}！"
                        elif low < n < bomb:
                            low = n
                            tip = f"新范围：{low} ~ {high}"
                        elif bomb < n < high:
                            high = n
                            tip = f"新范围：{low} ~ {high}"
                        else:
                            tip = f"请输入 {low}~{high} 之间数字！"
                    else:
                        tip = "输入合法数字！"
                    input_str = ""
                else:
                    if event.unicode.isdigit() and len(input_str)<3:
                        input_str += event.unicode
        pygame.display.flip()
        clock.tick(60)
        await asyncio.sleep(0)


async def guess_word():
    word_list = ["apple","banana","flower","sunny","happy","cloud","mouse","piano"]
    word = random.choice(word_list)
    show = ["_"]*len(word)
    tip = "输入一个英文字母猜测（先切英文输入法！）"
    guessed = set()
    input_c = ""
    running = True
    while running:
        screen.fill(BG_COLOR)
        bk = back_btn()
        title = font_big.render("🔤猜单词游戏",True,TEXT_COLOR)
        screen.blit(title,((WIDTH-title.get_width())//2,60))
        word_view = font_mid.render(" ".join(show),True,GREEN)
        screen.blit(word_view,((WIDTH-word_view.get_width())//2,120))
        t_tip = font_mid.render(tip,True,RED)
        screen.blit(t_tip,((WIDTH-t_tip.get_width())//2,170))
        pygame.draw.rect(screen,(255,255,255),(150,210,300,40),border_radius=6)
        t_in = font_mid.render(input_c,True,BLACK)
        screen.blit(t_in,(160,215))
        guess_text = font_small.render(f"已猜字母：{', '.join(guessed)}", True, TEXT_COLOR)
        screen.blit(guess_text, ((WIDTH-guess_text.get_width())//2, 270))

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit();sys.exit()
            if event.type == pygame.MOUSEBUTTONDOWN and event.button==1:
                if bk.collidepoint(*pygame.mouse.get_pos()):
                    return
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_BACKSPACE:
                    input_c = ""
                elif event.key == pygame.K_RETURN:
                    c = input_c.lower().strip()
                    if len(c) != 1 or not c.isalpha():
                        tip = "⚠️请输入单个英文字母！"
                    elif c in guessed:
                        tip = "这个字母你已经猜过啦！"
                    else:
                        guessed.add(c)
                        if c in word:
                            for idx,ch in enumerate(word):
                                if ch == c:
                                    show[idx] = c
                            if "_" not in show:
                                tip = f"✅猜对啦！单词：{word}"
                            else:
                                tip = "猜对一个字母！继续"
                        else:
                            tip = "❌单词里没有这个字母"
                    input_c = ""
                else:
                    char = event.unicode
                    if char.isalpha() and len(input_c) < 1:
                        input_c = char
        pygame.display.flip()
        clock.tick(60)
        await asyncio.sleep(0)


async def snake_game():
    block = 20
    while True:
        head_x = WIDTH // 2
        head_y = HEIGHT // 2
        dx = block
        dy = 0
        snake = [ [head_x, head_y] ]
        food_x = random.randrange(0, WIDTH, block)
        food_y = random.randrange(0, HEIGHT, block)
        score = 0
        game_over = False
        running = True

        while running:
            screen.fill(BG_COLOR)
            bk = back_btn()
            score_text = font_mid.render(f"分数：{score}", True, TEXT_COLOR)
            screen.blit(score_text, (120, 12))
            mx, my = pygame.mouse.get_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if bk.collidepoint(mx, my):
                        return
                    if game_over:
                        restart_btn = pygame.Rect(180, 320, 240, 50)
                        if restart_btn.collidepoint(mx, my):
                            running = False
                if event.type == pygame.KEYDOWN and not game_over:
                    if event.key == pygame.K_UP and dy != block:
                        dx, dy = 0, -block
                    elif event.key == pygame.K_DOWN and dy != -block:
                        dx, dy = 0, block
                    elif event.key == pygame.K_LEFT and dx != block:
                        dx, dy = -block, 0
                    elif event.key == pygame.K_RIGHT and dx != -block:
                        dx, dy = block, 0

            if not game_over:
                new_head_x = snake[0][0] + dx
                new_head_y = snake[0][1] + dy
                # 撞墙
                if new_head_x < 0 or new_head_x >= WIDTH or new_head_y <0 or new_head_y >= HEIGHT:
                    game_over = True
                # 撞自己
                for seg in snake:
                    if new_head_x == seg[0] and new_head_y == seg[1]:
                        game_over = True
                snake.insert(0, [new_head_x, new_head_y])

                # 矩形碰撞判定（核心！）
                head_rect = pygame.Rect(new_head_x, new_head_y, block, block)
                food_rect = pygame.Rect(food_x, food_y, block, block)
                if head_rect.colliderect(food_rect):
                    score += 10
                    # 刷新食物，避开蛇身体
                    while True:
                        food_x = random.randrange(0, WIDTH, block)
                        food_y = random.randrange(0, HEIGHT, block)
                        overlap = False
                        for seg in snake:
                            if seg[0]==food_x and seg[1]==food_y:
                                overlap=True
                                break
                        if not overlap:
                            break
                else:
                    snake.pop()

            # 画蛇
            for seg in snake:
                pygame.draw.rect(screen, GREEN, (seg[0], seg[1], block, block), border_radius=3)
            # 画食物
            pygame.draw.rect(screen, RED, (food_x, food_y, block, block), border_radius=3)

            if game_over:
                over_t = font_big.render("游戏结束！",True,RED)
                screen.blit(over_t,((WIDTH-over_t.get_width())//2,200))
                restart_btn = draw_button(180, 320, 240, 50, "🔄再来一局", 180<mx<420 and 320<my<370)
            pygame.display.flip()
            clock.tick(8)
            await asyncio.sleep(0)


if __name__ == "__main__":
    asyncio.run(main_menu())
