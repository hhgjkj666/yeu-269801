#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pygame 640x480 窗口 + 海底背景 + 自定义光标 + 点击小黄鸭音效
============================================================

流程：pygame 初始化 -> 创建 640x480 窗口 -> 加载背景图 / 光标图 / 点击音效 ->
进入无限循环（持续监听退出事件 / 绘制背景 / 绘制跟随鼠标的光标 /
鼠标左键按下时播放小黄鸭 / 刷新屏幕）。

运行
----
    # 本机的 pygame-ce 装在 .pylibs（见 install_pygame_ce.py），先设置 PYTHONPATH：
    $env:PYTHONPATH = "D:\\dsh workspace\\.pylibs"
    python pygame_cursor_demo.py

    python pygame_cursor_demo.py --selftest      # 无窗口自检：dummy 驱动跑几帧并校验像素/音效
    python pygame_cursor_demo.py --bg 别的图.png --cursor 别的图.png
    python pygame_cursor_demo.py --fps 120 --cursor-size 80
    python pygame_cursor_demo.py --click-sound 别的音效.mp3 --volume 0.5
    python pygame_cursor_demo.py --no-sound      # 关掉点击音效

退出：点窗口的关闭按钮，或按 Esc / Q。

说明
----
* 光标用 pygame.mouse.set_visible(False) 隐藏系统指针，再把光标图居中绘制在
  鼠标坐标处，所以看起来就是"自定义光标"。
* 背景图用 fit_cover 等比缩放后居中裁剪铺满 640x480，避免拉伸变形。
* 音效：pygame.mixer 播放 素材\\小黄鸭.mp3，每次鼠标按下（左/中/右键都算）响一次，
  可多个同时叠放（pygame 默认 8 个声道）。
* 背景图或光标图缺失时不会静默降级，而是打印清楚的原因和可选图片后退出（返回码 2）；
  音效文件缺失或声卡不可用时打印 [警告] 并继续静音运行，画面功能不受影响。
* 光标图会依次在 cursor.png / 素材\\DSniang1.png / .repo 原始素材里找第一个存在的，
  所以整套目录拷到别的盘也能直接跑（E:\\pygame_demo 里放的就是 cursor.png）。
"""

from __future__ import annotations

import argparse
import os
import sys

import pygame

HERE = os.path.dirname(os.path.abspath(__file__))
WINDOW_SIZE = (640, 480)

# 素材（工作区里的 素材/ 目录）：
#   海底.jpg      1000x505 的海底光柱 -> 背景
#   小黄鸭.mp3    点击时播放的音效
# 光标图按下面的顺序找第一个存在的，这样把程序拷到别的盘/机器也能自包含运行：
#   cursor.png                                  随程序一起拷走的光标图
#   素材/DSniang1.png                           若把光标图放进 素材/
#   .repo/whale029/assets/DSniang1.png          工作区里的原始素材
ASSET_DIR = os.path.join(HERE, "素材")
DEFAULT_BG = os.path.join(ASSET_DIR, "海底.jpg")
DEFAULT_CLICK_SOUND = os.path.join(ASSET_DIR, "小黄鸭.mp3")
CURSOR_CANDIDATES = (
    os.path.join(HERE, "cursor.png"),
    os.path.join(ASSET_DIR, "DSniang1.png"),
    os.path.join(HERE, ".repo", "whale029", "assets", "DSniang1.png"),
)
DEFAULT_CURSOR = next((p for p in CURSOR_CANDIDATES if os.path.isfile(p)), CURSOR_CANDIDATES[-1])

IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp")
SOUND_EXTS = (".mp3", ".ogg", ".wav", ".flac")


# ---------------------------------------------------------------------------
# 加载素材
# ---------------------------------------------------------------------------
def find_candidate_images() -> list[str]:
    """缺图时列出手边能用的图片，方便直接用 --bg / --cursor 指定。"""
    found: list[str] = []
    for root, dirs, files in os.walk(HERE):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for name in files:
            if name.lower().endswith(IMAGE_EXTS):
                found.append(os.path.relpath(os.path.join(root, name), HERE))
    return sorted(found)[:20]


def load_image(path: str, *, alpha: bool) -> pygame.Surface:
    """加载图片；文件不存在或格式不支持时明确报错退出，不做静默兜底。"""
    if not os.path.isfile(path):
        print(f"[错误] 找不到图片：{path}", file=sys.stderr)
        candidates = find_candidate_images()
        if candidates:
            print("[可用图片] 用 --bg / --cursor 指定其中之一：", file=sys.stderr)
            for item in candidates:
                print(f"    {item}", file=sys.stderr)
        return None  # type: ignore[return-value]
    try:
        image = pygame.image.load(path)
    except pygame.error as exc:
        print(f"[错误] 无法解码图片 {path}：{exc}", file=sys.stderr)
        return None  # type: ignore[return-value]
    # convert / convert_alpha 需要已经 set_mode 过，能显著加快每帧 blit
    return image.convert_alpha() if alpha else image.convert()


def fit_cover(surface: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    """等比缩放到刚好盖住 size，再居中裁剪，铺满窗口且不变形。"""
    src_w, src_h = surface.get_size()
    dst_w, dst_h = size
    scale = max(dst_w / src_w, dst_h / src_h)
    scaled = pygame.transform.smoothscale(
        surface, (max(dst_w, round(src_w * scale)), max(dst_h, round(src_h * scale)))
    )
    out = pygame.Surface(size).convert()
    out.blit(scaled, ((dst_w - scaled.get_width()) // 2,
                      (dst_h - scaled.get_height()) // 2))
    return out


# ---------------------------------------------------------------------------
# 加载点击音效
# ---------------------------------------------------------------------------
def find_candidate_sounds() -> list[str]:
    """缺音效时列出手边能用的音频文件。"""
    found: list[str] = []
    for root, dirs, files in os.walk(HERE):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for name in files:
            if name.lower().endswith(SOUND_EXTS):
                found.append(os.path.relpath(os.path.join(root, name), HERE))
    return sorted(found)[:20]


def load_click_sound(path: str, volume: float) -> pygame.mixer.Sound | None:
    """加载点击音效。

    与图片不同，音效失败不终止程序：没有声音时画面照常跑，
    但一定打印 [警告] 说明原因，不做静默降级。返回 None 表示本次静音运行。
    """
    if pygame.mixer.get_init() is None:
        print("[警告] 音频设备不可用（pygame.mixer 未初始化），本次静音运行。", file=sys.stderr)
        return None
    if not os.path.isfile(path):
        print(f"[警告] 找不到音效文件：{path}，本次静音运行。", file=sys.stderr)
        candidates = find_candidate_sounds()
        if candidates:
            print("[可用音效] 用 --click-sound 指定其中之一：", file=sys.stderr)
            for item in candidates:
                print(f"    {item}", file=sys.stderr)
        return None
    try:
        sound = pygame.mixer.Sound(path)
    except pygame.error as exc:
        print(f"[警告] 无法解码音效 {path}：{exc}，本次静音运行。", file=sys.stderr)
        return None
    sound.set_volume(max(0.0, min(1.0, volume)))
    return sound


# ---------------------------------------------------------------------------
# 每一帧的绘制
# ---------------------------------------------------------------------------
def draw_frame(
    screen: pygame.Surface,
    background: pygame.Surface,
    cursor: pygame.Surface,
    mouse_pos: tuple[int, int],
) -> pygame.Rect:
    """把背景画到窗口上，再把自定义光标居中画在鼠标位置。"""
    screen.blit(background, (0, 0))
    cursor_rect = cursor.get_rect(center=mouse_pos)
    screen.blit(cursor, cursor_rect)
    return cursor_rect


# ---------------------------------------------------------------------------
# 主循环
# ---------------------------------------------------------------------------
def run_event_loop(
    screen: pygame.Surface,
    background: pygame.Surface,
    cursor: pygame.Surface,
    fps: int,
    click_sound: pygame.mixer.Sound | None = None,
    max_frames: int | None = None,
) -> int:
    """标准的 pygame 无限循环；max_frames 仅供无窗口自检使用。"""
    clock = pygame.time.Clock()
    frames = 0
    while True:
        # 1) 持续监听退出事件 + 鼠标点击（播放小黄鸭）
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return frames
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_q):
                return frames
            if event.type == pygame.MOUSEBUTTONDOWN and click_sound is not None:
                click_sound.play()  # 每次按下都响一次，多次点击可叠放

        # 2) 画背景 + 让自定义光标跟随鼠标
        draw_frame(screen, background, cursor, pygame.mouse.get_pos())

        # 3) 每次循环都刷新屏幕显示
        pygame.display.update()

        frames += 1
        if max_frames is not None and frames >= max_frames:
            return frames
        clock.tick(fps)  # 限制到 fps，避免死循环把一个 CPU 核跑满


def build_scene(
    args: argparse.Namespace,
) -> tuple[pygame.Surface, pygame.Surface, pygame.Surface, pygame.mixer.Sound | None]:
    """开窗口、加载并准备好两张图，再加载点击音效。"""
    screen = pygame.display.set_mode(WINDOW_SIZE)
    pygame.display.set_caption("Pygame 640x480 · 海底背景 + 自定义光标 + 小黄鸭音效")

    raw_bg = load_image(args.bg, alpha=False)
    raw_cursor = load_image(args.cursor, alpha=True)
    if raw_bg is None or raw_cursor is None:
        raise SystemExit(2)

    background = fit_cover(raw_bg, WINDOW_SIZE)
    cursor = pygame.transform.smoothscale(raw_cursor, (args.cursor_size, args.cursor_size))
    click_sound = None if args.no_sound else load_click_sound(args.click_sound, args.volume)
    return screen, background, cursor, click_sound


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pygame 640x480 窗口 + 海底背景 + 自定义光标 + 点击小黄鸭")
    parser.add_argument("--bg", default=DEFAULT_BG, help="背景图片路径（默认 素材/海底.jpg）")
    parser.add_argument("--cursor", default=DEFAULT_CURSOR, help="光标图片路径")
    parser.add_argument("--click-sound", default=DEFAULT_CLICK_SOUND, help="点击音效路径（默认 素材/小黄鸭.mp3）")
    parser.add_argument("--volume", type=float, default=1.0, help="音效音量 0.0~1.0（默认 1.0）")
    parser.add_argument("--no-sound", action="store_true", help="关闭点击音效")
    parser.add_argument("--fps", type=int, default=60, help="帧率上限（默认 60）")
    parser.add_argument("--cursor-size", type=int, default=64, help="光标绘制边长（默认 64）")
    parser.add_argument("--selftest", action="store_true", help="无窗口自检后退出")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest(args)

    pygame.mixer.pre_init(44100, -16, 2, 512)  # 缓冲调小，点击音效响应更快
    pygame.init()
    try:
        screen, background, cursor, click_sound = build_scene(args)
        try:
            pygame.mouse.set_visible(False)  # 隐藏系统光标，只显示自定义光标
        except pygame.error:
            pass
        duck = "已就绪" if click_sound is not None else "未加载（静音运行）"
        print(f"窗口已打开：移动鼠标看自定义光标，点击鼠标听小黄鸭（{duck}）。")
        print("关闭窗口或按 Esc/Q 退出。")
        run_event_loop(screen, background, cursor, args.fps, click_sound)
        return 0
    finally:
        pygame.quit()


# ---------------------------------------------------------------------------
# 无窗口自检：用 dummy 驱动真跑几帧，校验像素与退出事件
# ---------------------------------------------------------------------------
def selftest(args: argparse.Namespace) -> int:
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    pygame.mixer.pre_init(44100, -16, 2, 512)
    pygame.init()
    problems: list[str] = []
    sound_length: float | None = None  # pygame.quit() 后 mixer 失效，时长必须提前取好
    try:
        screen, background, cursor, click_sound = build_scene(args)

        if screen.get_size() != WINDOW_SIZE:
            problems.append(f"窗口尺寸应为 {WINDOW_SIZE}，实际 {screen.get_size()}")
        if background.get_size() != WINDOW_SIZE:
            problems.append(f"背景未铺满窗口：{background.get_size()}")

        # 逐帧绘制：光标居中在 (320, 240)
        pos = (320, 240)
        rect = draw_frame(screen, background, cursor, pos)

        far = (10, 10)
        if screen.get_at(far)[:3] != background.get_at(far)[:3]:
            problems.append("背景没有被绘制到窗口上")

        cx, cy = cursor.get_width() // 2, cursor.get_height() // 2
        top = cursor.get_at((cx, cy))
        under = background.get_at(pos)
        alpha = top[3] / 255.0
        expected = tuple(round(top[i] * alpha + under[i] * (1 - alpha)) for i in range(3))
        actual = screen.get_at(pos)[:3]
        if max(abs(a - b) for a, b in zip(actual, expected)) > 2:
            problems.append(f"光标未画在鼠标位置：期望 {expected}，实际 {actual}")
        if not rect.collidepoint(pos):
            problems.append("光标矩形没有覆盖鼠标坐标")

        # 点击音效：能加载、长度正常、点击后声道真的在放
        if args.no_sound:
            if click_sound is not None:
                problems.append("--no-sound 指定了静音，音效却被加载了")
        elif click_sound is None:
            problems.append(f"点击音效未加载：{args.click_sound}")
        else:
            sound_length = click_sound.get_length()
            if sound_length <= 0:
                problems.append("点击音效长度为 0，文件可能损坏")
            pygame.mixer.stop()
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(100, 100)))
            run_event_loop(screen, background, cursor, args.fps, click_sound, max_frames=1)
            if not pygame.mixer.get_busy():
                problems.append("按下鼠标后小黄鸭没有播放（声道未激活）")
            pygame.mixer.stop()

        # 退出事件：先投递 QUIT，主循环应当立刻返回（0 帧，不会卡在无限循环里）
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        frames_after_quit = run_event_loop(screen, background, cursor, args.fps, click_sound, max_frames=3)
        if frames_after_quit != 0:
            problems.append(f"QUIT 事件未生效，多跑了 {frames_after_quit} 帧")

        # 再投递一次 Esc，确认键盘退出同样有效
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        frames_after_esc = run_event_loop(screen, background, cursor, args.fps, click_sound, max_frames=3)
        if frames_after_esc != 0:
            problems.append(f"Esc 事件未生效，多跑了 {frames_after_esc} 帧")
    finally:
        pygame.quit()

    print(f"[自检] pygame {pygame.version.ver} · 窗口 {WINDOW_SIZE}")
    print(f"[自检] 背景 {args.bg}")
    print(f"[自检] 光标 {args.cursor}")
    if sound_length is not None:
        print(f"[自检] 音效 {args.click_sound}（时长 {sound_length:.2f} 秒）")
    else:
        print(f"[自检] 音效 未加载（静音运行）· {args.click_sound}")
    for item in problems:
        print(f"[自检失败] {item}")
    if problems:
        return 1
    print("[自检通过] 初始化 / 加载图片 / 绘制背景 / 光标跟随 / 点击音效 / 刷新屏幕 / 退出事件 全部正常")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
