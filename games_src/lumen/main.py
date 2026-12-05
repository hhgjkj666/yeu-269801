#!/usr/bin/env python3
"""Entry point for Lumen Drift / 荧渊灯尾.

Run from VS Code's integrated terminal after selecting your conda env:

    python main.py

Optional flags:
    python main.py --no-sound          silence everything
    python main.py --no-save           do not touch save_data.json
    python main.py --fullscreen        boot straight into fullscreen
    python main.py --seed 42           deterministic spawns (handy for demos)
"""

from __future__ import annotations

import argparse
import os
import sys
import asyncio


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lumen Drift / 荧渊灯尾")
    parser.add_argument("--no-sound", action="store_true", help="disable procedural audio")
    parser.add_argument("--no-save", action="store_true", help="disable reef/save file writes")
    parser.add_argument("--fullscreen", action="store_true", help="start in borderless fullscreen")
    parser.add_argument("--seed", type=int, default=None, help="fixed random seed")
    return parser.parse_args()


async def main() -> int:
    args = parse_args()
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    os.environ.setdefault("SDL_VIDEO_CENTERED", "1")

    if sys.platform == "win32":
        # Crisp pixels on high-DPI Windows laptops and projectors.
        try:
            import ctypes

            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except Exception:
                ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

    try:
        from lumen.game import LumenGame
    except ModuleNotFoundError as exc:
        if exc.name == "pygame":
            print("pygame is not installed in this Python environment.")
            print("Activate your conda env, then run: pip install -r requirements.txt")
            return 1
        raise

    game = None
    try:
        game = LumenGame(
            audio_enabled=False if sys.platform == "emscripten" else not args.no_sound,
            save_enabled=not args.no_save,
            seed=args.seed,
            fullscreen=args.fullscreen,
        )
        await game.run()
    except KeyboardInterrupt:
        if game is not None:
            try:
                import pygame
                pygame.quit()
            except Exception:
                pass
    return 0


# 网页版：pygbag 只接管模块级的 asyncio.run，包在 if __name__ 里会走真实实现直接卡死
asyncio.run(main())
