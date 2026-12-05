# -*- coding: utf-8 -*-
"""
Sixty One — a 61-key mechanical keyboard that plays a synthesised piano.

Run:
    python virtual_piano.py

The 60% keyboard on screen has exactly 61 keys.  Reading left to right and
top to bottom, the keys map to the 61 chromatic notes C2 .. C7.  Every key on
the physical keyboard plays its note; the mouse can also click / drag keys.

    F11 : fullscreen
    F12 : quit
    Esc : C2 (the top-left key is part of the instrument)
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Tuple

import numpy as np
import pygame

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

def _app_dir() -> Path:
    """Return the source directory or PyInstaller's extracted bundle dir."""
    if getattr(sys, "frozen", False):
        bundle = getattr(sys, "_MEIPASS", None)
        return Path(bundle) if bundle else Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


APP_DIR = _app_dir()
CACHE_DIR = APP_DIR / "assets" / "piano_cache"
MANIFEST_NAME = "manifest.json"
SYNTH_VERSION = 4
SAMPLE_RATE = 44100

BASE_W, BASE_H = 1600, 900
FPS = 60
MIN_MIDI, MAX_MIDI = 36, 96
NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F",
              "F#", "G", "G#", "A", "A#", "B")

# Colours -------------------------------------------------------------------
INK = (238, 234, 222)
MUTED = (153, 157, 167)
FAINT = (98, 103, 116)
GOLD = (242, 193, 93)
GOLD_LIGHT = (255, 225, 155)
GOLD_DARK = (137, 95, 31)
CREAM = (252, 248, 236)
GREEN = (105, 205, 143)
RED = (205, 105, 91)

# 60% keyboard geometry -------------------------------------------------------
UNIT = 72
KEY_GAP = 6
KEY_X0 = 186
KEY_Y0 = 422
BOARD_X = 162
BOARD_Y = 398
BOARD_W = 15 * UNIT + 48          # 1128
BOARD_H = 5 * UNIT + 48           # 408
BOARD_R = 1290
DESK_RECT = pygame.Rect(70, 320, 1460, 528)
MOUSE_PAD_RECT = pygame.Rect(1328, 462, 184, 236)
MOUSE_BODY = pygame.Rect(1374, 500, 92, 132)


def midi_name(midi: int) -> str:
    return f"{NOTE_NAMES[midi % 12]}{midi // 12 - 1}"


def midi_freq(midi: int) -> float:
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_color(c1: Tuple[int, int, int], c2: Tuple[int, int, int],
               t: float) -> Tuple[int, int, int]:
    return tuple(int(round(lerp(c1[i], c2[i], t))) for i in range(3))


# ---------------------------------------------------------------------------
# Piano sound bank (same synthesis as the first version)
# ---------------------------------------------------------------------------

def _synthesize_note(midi: int) -> np.ndarray:
    """Create one mono float sample of a warm, slightly detuned piano note."""
    rng = np.random.default_rng(0x51A7 + midi)

    f0 = midi_freq(midi)
    octave = (midi - MIN_MIDI) / 12.0
    duration = 4.25 * (0.75 ** octave) + 0.30
    n = int(SAMPLE_RATE * (duration + 0.10))
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    signal = np.zeros(n, dtype=np.float64)

    inharmonicity = 0.00022 + 0.00010 * (1.0 - min(octave / 5.0, 1.0))
    detune = 1.0 + 0.00045
    max_partial = 20

    for h in range(1, max_partial + 1):
        freq = f0 * h * math.sqrt(1.0 + inharmonicity * h * h)
        if freq > SAMPLE_RATE * 0.44:
            break

        amplitude = (h ** -1.08) * math.exp(-h * 0.045)
        decay = 0.78 + 0.15 * h + f0 / 1150.0
        env = np.exp(-decay * t)

        phase = rng.uniform(0.0, math.tau)
        signal += amplitude * env * (
            0.64 * np.sin(math.tau * freq * t + phase)
            + 0.36 * np.sin(math.tau * freq * detune * t + phase * 0.73)
        )

    noise = rng.normal(0.0, 1.0, n)
    noise = np.diff(noise, prepend=0.0)
    signal += 0.022 * noise * np.exp(-t * 145.0)

    signal += (0.06 * np.exp(-t * 0.8)
               * np.sin(math.tau * f0 * 0.5 * t + 0.4))

    signal *= (1.0 - np.exp(-t * 260.0))
    signal *= np.exp(-t * 0.16)
    fade = min(int(SAMPLE_RATE * 0.07), n // 4)
    if fade:
        signal[-fade:] *= np.linspace(1.0, 0.0, fade)

    for delay_ms, gain in ((11.0, 0.065), (19.0, 0.048),
                           (31.0, 0.032), (47.0, 0.020)):
        d = int(SAMPLE_RATE * delay_ms / 1000.0)
        if d < n:
            signal[d:] += signal[:-d] * gain

    peak = float(np.max(np.abs(signal)))
    if peak > 1e-9:
        signal *= 0.62 / peak
    signal = np.clip(signal, -1.0, 1.0)
    return (signal * 32767.0).astype(np.int16)


def _manifest_is_valid() -> bool:
    manifest_path = CACHE_DIR / MANIFEST_NAME
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if data.get("version") != SYNTH_VERSION:
        return False
    if data.get("sample_rate") != SAMPLE_RATE:
        return False
    if data.get("count") != (MAX_MIDI - MIN_MIDI + 1):
        return False
    for midi in range(MIN_MIDI, MAX_MIDI + 1):
        if not (CACHE_DIR / f"note_{midi}.wav").is_file():
            return False
    return True


def _write_wav(path: Path, samples: np.ndarray) -> None:
    with wave.open(str(path), "wb") as fh:
        fh.setnchannels(1)
        fh.setsampwidth(2)
        fh.setframerate(SAMPLE_RATE)
        fh.writeframes(samples.tobytes())


def ensure_sound_bank(
    progress: Optional[Callable[[float, str], None]] = None,
) -> None:
    """Generate the WAV bank once, then reuse the cached files."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if _manifest_is_valid():
        if progress:
            progress(1.0, "正在载入琴音")
        return

    total = MAX_MIDI - MIN_MIDI + 1
    for index, midi in enumerate(range(MIN_MIDI, MAX_MIDI + 1)):
        if progress:
            progress(index / total, f"正在合成钢琴音色  {index + 1} / {total}")
        samples = _synthesize_note(midi)
        _write_wav(CACHE_DIR / f"note_{midi}.wav", samples)

    manifest = {
        "version": SYNTH_VERSION,
        "sample_rate": SAMPLE_RATE,
        "count": total,
        "description": "Additive + inharmonic synthesised piano, mono 16-bit",
    }
    (CACHE_DIR / MANIFEST_NAME).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if progress:
        progress(1.0, "钢琴音色准备完成")


# ---------------------------------------------------------------------------
# The 61-key 60% keyboard definition
# ---------------------------------------------------------------------------

@dataclass
class Keycap:
    index: int
    note: int
    legend: str
    code: int
    row: int
    x_units: float
    units: float
    style: str
    rect: pygame.Rect

    @property
    def note_name(self) -> str:
        return midi_name(self.note)


# (legend, units, style, pygame key) — exactly 61 keys, rows sum to 15 units.
KEY_ROWS: Tuple[Tuple[Tuple[str, float, str, int], ...], ...] = (
    (
        ("Esc", 1.0, "accent", pygame.K_ESCAPE),
        ("1", 1.0, "alpha", pygame.K_1),
        ("2", 1.0, "alpha", pygame.K_2),
        ("3", 1.0, "alpha", pygame.K_3),
        ("4", 1.0, "alpha", pygame.K_4),
        ("5", 1.0, "alpha", pygame.K_5),
        ("6", 1.0, "alpha", pygame.K_6),
        ("7", 1.0, "alpha", pygame.K_7),
        ("8", 1.0, "alpha", pygame.K_8),
        ("9", 1.0, "alpha", pygame.K_9),
        ("0", 1.0, "alpha", pygame.K_0),
        ("−", 1.0, "alpha", pygame.K_MINUS),
        ("=", 1.0, "alpha", pygame.K_EQUALS),
        ("Bksp", 2.0, "mod", pygame.K_BACKSPACE),
    ),
    (
        ("Tab", 1.5, "mod", pygame.K_TAB),
        ("Q", 1.0, "alpha", pygame.K_q),
        ("W", 1.0, "alpha", pygame.K_w),
        ("E", 1.0, "alpha", pygame.K_e),
        ("R", 1.0, "alpha", pygame.K_r),
        ("T", 1.0, "alpha", pygame.K_t),
        ("Y", 1.0, "alpha", pygame.K_y),
        ("U", 1.0, "alpha", pygame.K_u),
        ("I", 1.0, "alpha", pygame.K_i),
        ("O", 1.0, "alpha", pygame.K_o),
        ("P", 1.0, "alpha", pygame.K_p),
        ("[", 1.0, "alpha", pygame.K_LEFTBRACKET),
        ("]", 1.0, "alpha", pygame.K_RIGHTBRACKET),
        ("\\", 1.5, "mod", pygame.K_BACKSLASH),
    ),
    (
        ("Caps", 1.75, "mod", pygame.K_CAPSLOCK),
        ("A", 1.0, "alpha", pygame.K_a),
        ("S", 1.0, "alpha", pygame.K_s),
        ("D", 1.0, "alpha", pygame.K_d),
        ("F", 1.0, "alpha", pygame.K_f),
        ("G", 1.0, "alpha", pygame.K_g),
        ("H", 1.0, "alpha", pygame.K_h),
        ("J", 1.0, "alpha", pygame.K_j),
        ("K", 1.0, "alpha", pygame.K_k),
        ("L", 1.0, "alpha", pygame.K_l),
        (";", 1.0, "alpha", pygame.K_SEMICOLON),
        ("'", 1.0, "alpha", pygame.K_QUOTE),
        ("Enter", 2.25, "accent", pygame.K_RETURN),
    ),
    (
        ("Shift", 2.25, "mod", pygame.K_LSHIFT),
        ("Z", 1.0, "alpha", pygame.K_z),
        ("X", 1.0, "alpha", pygame.K_x),
        ("C", 1.0, "alpha", pygame.K_c),
        ("V", 1.0, "alpha", pygame.K_v),
        ("B", 1.0, "alpha", pygame.K_b),
        ("N", 1.0, "alpha", pygame.K_n),
        ("M", 1.0, "alpha", pygame.K_m),
        (",", 1.0, "alpha", pygame.K_COMMA),
        (".", 1.0, "alpha", pygame.K_PERIOD),
        ("/", 1.0, "alpha", pygame.K_SLASH),
        ("Shift", 2.75, "mod", pygame.K_RSHIFT),
    ),
    (
        ("Ctrl", 1.25, "mod", pygame.K_LCTRL),
        ("Win", 1.25, "mod", pygame.K_LGUI),
        ("Alt", 1.25, "mod", pygame.K_LALT),
        ("Space", 6.25, "mod", pygame.K_SPACE),
        ("Alt", 1.25, "mod", pygame.K_RALT),
        ("Win", 1.25, "mod", pygame.K_RGUI),
        ("Menu", 1.25, "mod", pygame.K_MENU),
        ("Ctrl", 1.25, "mod", pygame.K_RCTRL),
    ),
)


def build_keycaps() -> List[Keycap]:
    keys: List[Keycap] = []
    note = MIN_MIDI
    for row_index, row in enumerate(KEY_ROWS):
        x_units = 0.0
        for legend, units, style, code in row:
            x = round(KEY_X0 + x_units * UNIT + KEY_GAP / 2)
            y = round(KEY_Y0 + row_index * UNIT + KEY_GAP / 2)
            w = round(units * UNIT - KEY_GAP)
            h = round(UNIT - KEY_GAP)
            keys.append(Keycap(
                index=len(keys), note=note, legend=legend, code=code,
                row=row_index, x_units=x_units, units=units, style=style,
                rect=pygame.Rect(x, y, w, h),
            ))
            note += 1
            x_units += units
    if len(keys) != 61 or note != MAX_MIDI + 1:
        raise RuntimeError(f"keyboard layout must be 61 keys, got {len(keys)}")
    return keys


# ---------------------------------------------------------------------------
# Drawing utilities
# ---------------------------------------------------------------------------

def vertical_gradient(
    width: int,
    height: int,
    top: Tuple[int, int, int],
    bottom: Tuple[int, int, int],
    radius: int = 5,
    border: Optional[Tuple[int, int, int]] = None,
) -> pygame.Surface:
    width = max(1, int(width))
    height = max(1, int(height))
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    for y in range(height):
        t = y / max(1, height - 1)
        color = lerp_color(top, bottom, t)
        pygame.draw.line(surf, (*color, 255), (0, y), (width, y))

    mask = pygame.Surface((width, height), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255),
                     (0, 0, width, height), border_radius=radius)
    surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

    if border:
        pygame.draw.rect(surf, (*border, 255),
                         (0, 0, width - 1, height - 1),
                         width=1, border_radius=radius)
    return surf


def rounded_panel(
    size: Tuple[int, int],
    radius: int,
    fill: Tuple[int, int, int, int] = (255, 255, 255, 8),
    border: Tuple[int, int, int, int] = (255, 255, 255, 24),
    top_highlight: bool = True,
) -> pygame.Surface:
    w, h = int(size[0]), int(size[1])
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(surf, fill, (0, 0, w, h), border_radius=radius)
    pygame.draw.rect(surf, border, (0, 0, w - 1, h - 1),
                     width=1, border_radius=radius)
    if top_highlight:
        line = pygame.Surface((max(1, w - 32), 1), pygame.SRCALPHA)
        line.fill((255, 255, 255, 44))
        surf.blit(line, (16, 1))
    return surf


class TextPainter:
    """Cached text rendering, including simple letterspaced labels."""

    def __init__(self) -> None:
        self._cache: Dict[Tuple[int, str, Tuple[int, int, int], int],
                          pygame.Surface] = {}

    def surface(self, text: str, font: pygame.font.Font,
                color: Tuple[int, int, int], spacing: int = 0) -> pygame.Surface:
        key = (id(font), text, color, spacing)
        cached = self._cache.get(key)
        if cached is not None:
            return cached

        if spacing <= 0:
            surf = font.render(text, True, color)
        else:
            glyphs = [font.render(ch, True, color) for ch in text]
            width = sum(g.get_width() for g in glyphs)
            width += spacing * max(0, len(glyphs) - 1)
            height = max((g.get_height() for g in glyphs), default=1)
            surf = pygame.Surface((max(1, width), max(1, height)),
                                  pygame.SRCALPHA)
            x = 0
            for glyph in glyphs:
                surf.blit(glyph, (x, 0))
                x += glyph.get_width() + spacing
        self._cache[key] = surf
        return surf

    def draw(self, dest: pygame.Surface, text: str, font: pygame.font.Font,
             color: Tuple[int, int, int], pos: Tuple[float, float],
             anchor: str = "topleft", spacing: int = 0,
             shadow: Optional[Tuple[int, int, int, int]] = None,
             shadow_offset: Tuple[int, int] = (1, 2)) -> pygame.Rect:
        surf = self.surface(text, font, color, spacing)
        if shadow is not None:
            sh = self.surface(text, font, shadow[:3], spacing)
            sh_rect = sh.get_rect(**{anchor: (pos[0] + shadow_offset[0],
                                              pos[1] + shadow_offset[1])})
            dest.blit(sh, sh_rect)
        rect = surf.get_rect(**{anchor: pos})
        dest.blit(surf, rect)
        return rect

    def draw_alpha(self, dest: pygame.Surface, text: str,
                   font: pygame.font.Font, color: Tuple[int, int, int],
                   pos: Tuple[float, float], anchor: str = "topleft",
                   spacing: int = 0, alpha: int = 255) -> pygame.Rect:
        surf = self.surface(text, font, color, spacing).copy()
        surf.set_alpha(alpha)
        rect = surf.get_rect(**{anchor: pos})
        dest.blit(surf, rect)
        return rect


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------

class KeyboardPianoApp:
    def __init__(self, audio: bool = True, demo: bool = False) -> None:
        self.demo = demo
        self.time = 0.0
        self.running = True
        self.fullscreen = False
        self.windowed_size = (1600, 900)

        pygame.display.init()
        pygame.font.init()
        pygame.key.set_repeat(0)

        info = pygame.display.Info()
        max_w = max(900, info.current_w - 80) if info.current_w else 1440
        max_h = max(600, info.current_h - 100) if info.current_h else 860
        win_scale = min(max_w / BASE_W, max_h / BASE_H, 1.12)
        self.windowed_size = (max(960, int(BASE_W * win_scale)),
                              max(540, int(BASE_H * win_scale)))

        self.window = pygame.display.set_mode(
            self.windowed_size, pygame.RESIZABLE
        )
        pygame.display.set_caption("Sixty One · 61-Key Piano Keyboard")
        self._set_icon()

        self.canvas = pygame.Surface((BASE_W, BASE_H)).convert()
        self.view = (0, 0, 1.0)
        self.text = TextPainter()
        self._load_fonts()
        self.bg = self._make_background()

        self.audio_ready = False
        self.sounds: Dict[int, pygame.mixer.Sound] = {}
        if audio:
            self._init_audio()
            self._load_sounds()

        self.keycaps = build_keycaps()
        self.key_by_code: Dict[int, Keycap] = {
            key.code: key for key in self.keycaps
        }
        self.key_by_note: Dict[int, Keycap] = {
            key.note: key for key in self.keycaps
        }

        # State -----------------------------------------------------------------
        self.keyboard_notes: set[int] = set()
        self.held_keys: Dict[int, int] = {}
        self.mouse_note: Optional[int] = None
        self.mouse_left_down = False
        self.mouse_dragging = False
        self.hover_note: Optional[int] = None
        self.last_note: Optional[int] = None
        self.last_note_time = -100.0
        self.level = 0.0
        self.pulse = 0.0
        self.toast = ""
        self.toast_time = -100.0
        self.pointer = (760.0, 580.0)
        self.freeze_pointer = demo
        self._cursor_is_hand = False
        self.volume = 0.70
        self.wheel_flash = -100.0
        self.last_hit: Dict[int, float] = {}

        self.key_faces: Dict[Tuple[int, int, str, bool], pygame.Surface] = {}
        self.key_glows: Dict[Tuple[int, int], pygame.Surface] = {}
        self.case_glow = self._make_case_glow()
        self.keyboard_surface = self._make_keyboard()
        self.desk = self._make_desk()
        self.mouse_pad = self._make_mouse_pad()

        self.header = self._make_header()
        self.footer = self._make_footer()
        self.glass_left = rounded_panel((488, 112), 18)
        self.glass_mid = rounded_panel((524, 112), 18)
        self.glass_right = rounded_panel((452, 112), 18)
        self.glass_stats = rounded_panel((312, 134), 20)

        if audio and not self.audio_ready:
            self.show_toast("未检测到音频设备，请检查系统扬声器")

        if demo:
            self.keyboard_notes = {65, 66, 67, 68, 69}
            self.last_note = 69
            self.last_note_time = self.time
            self.hover_note = 84
            pointer_key = self.key_by_note.get(84)
            if pointer_key:
                self.pointer = (pointer_key.rect.centerx - 24,
                                pointer_key.rect.centery + 2)
            self.level = 0.85
            self.pulse = 1.0

    # ------------------------------------------------------------------ setup
    def _set_icon(self) -> None:
        icon = pygame.Surface((64, 64), pygame.SRCALPHA)
        pygame.draw.rect(icon, (14, 16, 23), (0, 0, 64, 64), border_radius=14)
        for row in range(4):
            for col in range(5):
                color = GOLD if (row, col) in ((0, 0), (3, 4)) else (
                    CREAM if row < 2 else (92, 96, 108)
                )
                pygame.draw.rect(icon, color,
                                 (9 + col * 10, 12 + row * 10, 8, 8),
                                 border_radius=2)
        pygame.display.set_icon(icon)

    def _font_path(self, names: Iterable[str]) -> Optional[str]:
        for name in names:
            path = Path("C:/Windows/Fonts") / name
            if path.exists():
                return str(path)
        return None

    def _font(self, size: int, bold: bool = False,
              kind: str = "ui") -> pygame.font.Font:
        if kind == "serif":
            path = self._font_path(("georgiai.ttf", "georgia.ttf",
                                    "times.ttf"))
        elif kind == "mono":
            path = self._font_path(("consola.ttf", "cour.ttf"))
        elif bold:
            path = self._font_path(("msyhbd.ttc", "seguisb.ttf",
                                    "segoeuib.ttf"))
        else:
            path = self._font_path(("msyh.ttc", "segoeui.ttf",
                                    "arial.ttf"))
        try:
            if path:
                return pygame.font.Font(path, size)
        except pygame.error:
            pass
        return pygame.font.SysFont(
            "microsoftyahei" if kind == "ui" else "georgia", size, bold=bold
        )

    def _load_fonts(self) -> None:
        self.f_label = self._font(10, bold=True)
        self.f_tiny = self._font(11)
        self.f_small = self._font(12)
        self.f_body = self._font(14)
        self.f_body_b = self._font(14, bold=True)
        self.f_medium = self._font(17)
        self.f_medium_b = self._font(17, bold=True)
        self.f_sub = self._font(19)
        self.f_sub_b = self._font(19, bold=True)
        self.f_h2 = self._font(25, bold=True)
        self.f_h1 = self._font(31, bold=True)
        self.f_note_big = self._font(48, kind="serif")
        self.f_note_name = self._font(51, bold=True)
        self.f_big_range = self._font(29, bold=True)
        self.f_title = self._font(67, kind="serif")
        self.f_keycap = self._font(12, bold=True, kind="mono")
        self.f_key_legend = self._font(15, bold=True, kind="mono")
        self.f_key_legend_small = self._font(12, bold=True, kind="mono")
        self.f_key_note = self._font(10, bold=True, kind="mono")
        self.f_coords = self._font(11, kind="mono")
        self.f_mouse = self._font(16, bold=True)
        self.f_huge = self._font(60, kind="serif")
        self.f_watermark = self._font(132, kind="serif")

    def _init_audio(self) -> None:
        try:
            pygame.mixer.pre_init(SAMPLE_RATE, -16, 1, 512)
            pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=1,
                              buffer=512)
            pygame.mixer.set_num_channels(64)
            self.audio_ready = True
        except pygame.error as exc:
            print(f"[audio] mixer unavailable: {exc}", file=sys.stderr)
            self.audio_ready = False

    def _load_sounds(self) -> None:
        ensure_sound_bank(self._draw_loading)
        if not self.audio_ready:
            return
        try:
            for midi in range(MIN_MIDI, MAX_MIDI + 1):
                path = CACHE_DIR / f"note_{midi}.wav"
                self.sounds[midi] = pygame.mixer.Sound(str(path))
            for sound in self.sounds.values():
                sound.set_volume(1.0)
        except pygame.error as exc:
            print(f"[audio] could not load bank: {exc}", file=sys.stderr)
            self.audio_ready = False
            self.sounds.clear()

    # ------------------------------------------------------------------ loading
    def _draw_loading(self, progress: float, message: str) -> None:
        self.canvas.blit(self.bg, (0, 0))
        self.text.draw(self.canvas, "PYGAME  /  61-KEY INSTRUMENT",
                       self.f_label, GOLD, (BASE_W / 2, 324),
                       anchor="center", spacing=4)
        self.text.draw(self.canvas, "Sixty One", self.f_title, CREAM,
                       (BASE_W / 2, 360), anchor="midtop",
                       shadow=(0, 0, 0, 140), shadow_offset=(2, 4))
        self.text.draw(self.canvas, "正在准备键盘与钢琴音色",
                       self.f_sub, MUTED, (BASE_W / 2, 465),
                       anchor="center")

        bar = pygame.Rect(BASE_W // 2 - 260, 510, 520, 6)
        pygame.draw.rect(self.canvas, (255, 255, 255, 18), bar,
                         border_radius=3)
        fill_bar = bar.copy()
        fill_bar.width = max(0, int(bar.width * clamp(progress, 0.0, 1.0)))
        pygame.draw.rect(self.canvas, GOLD, fill_bar, border_radius=3)
        self.text.draw(self.canvas, message, self.f_small, FAINT,
                       (BASE_W / 2, 534), anchor="center")
        self.text.draw(self.canvas, "首次启动会合成 61 个钢琴音色，通常只需几秒",
                       self.f_small, (108, 113, 126),
                       (BASE_W / 2, 592), anchor="center")
        self.present()
        pygame.event.pump()
        for event in pygame.event.get(pygame.QUIT):
            self.running = False
            raise SystemExit

    # ------------------------------------------------------------------ visual
    def _make_background(self) -> pygame.Surface:
        w, h = BASE_W, BASE_H
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
        yn = yy / (h - 1)

        top = np.array([8, 10, 15], dtype=np.float64)
        bottom = np.array([20, 23, 30], dtype=np.float64)
        rgb = top[None, None, :] + (bottom - top)[None, None, :] * (yn ** 0.85)[..., None]

        glow = np.exp(-(((xx - 760) / 780) ** 2 + ((yy - 420) / 410) ** 2) * 2.4)
        rgb += glow[..., None] * np.array([35, 27, 12])
        glow2 = np.exp(-(((xx - 1400) / 280) ** 2 + ((yy - 110) / 250) ** 2) * 3.0)
        rgb += glow2[..., None] * np.array([26, 21, 11])

        vig = 1.0 - 0.34 * (((xx - w / 2) / (w * 0.76)) ** 2
                            + ((yy - h / 2) / (h * 0.86)) ** 2)
        rgb *= np.clip(vig, 0.48, 1.0)[..., None]

        rng = np.random.default_rng(2026)
        rgb += rng.normal(0, 1.2, (h, w, 1))
        rgb = np.clip(rgb, 0, 255).astype(np.uint8)
        surf = pygame.image.frombuffer(rgb.tobytes(), (w, h), "RGB").copy()

        overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.line(overlay, (255, 255, 255, 8), (0, 188), (w, 188))
        for x in range(0, w, 80):
            pygame.draw.line(overlay, (255, 255, 255, 4),
                             (x, 0), (x, 180))
        surf.blit(overlay, (0, 0))
        return surf.convert()

    def _make_desk(self) -> pygame.Surface:
        surf = pygame.Surface(DESK_RECT.size, pygame.SRCALPHA)
        w, h = surf.get_size()
        base = vertical_gradient(w, h, (19, 23, 31), (10, 12, 17),
                                 radius=30, border=(70, 65, 54))
        surf.blit(base, (0, 0))

        tex = pygame.Surface((w, h), pygame.SRCALPHA)
        for x in range(24, w, 26):
            for y in range(22, h, 26):
                if (x // 26 + y // 26) % 3 == 0:
                    pygame.draw.circle(tex, (255, 255, 255, 5), (x, y), 1)
        for x in range(0, w, 8):
            pygame.draw.line(tex, (255, 255, 255, 3),
                             (x, 0), (x - 80, h))
        surf.blit(tex, (0, 0))

        stitch = (120, 100, 65, 34)
        pygame.draw.rect(surf, stitch, (14, 14, w - 29, h - 29),
                         width=1, border_radius=21)
        self.text.draw_alpha(surf, "61", self.f_watermark, (202, 171, 108),
                             (w - 42, h - 34), anchor="bottomright",
                             alpha=11)
        self.text.draw_alpha(surf, "SIXTY ONE  /  DESK 61", self.f_label,
                             (145, 125, 86), (32, 26), spacing=2, alpha=70)
        return surf

    def _make_mouse_pad(self) -> pygame.Surface:
        surf = pygame.Surface(MOUSE_PAD_RECT.size, pygame.SRCALPHA)
        w, h = surf.get_size()
        pad = vertical_gradient(w, h, (26, 30, 38), (12, 14, 19),
                                radius=22, border=(81, 70, 51))
        surf.blit(pad, (0, 0))
        pygame.draw.rect(surf, (93, 82, 61), (10, 10, w - 20, h - 20),
                         width=1, border_radius=15)
        for x in range(0, w, 12):
            pygame.draw.line(surf, (255, 255, 255, 5),
                             (x, 0), (x - 60, h))
        self.text.draw_alpha(surf, "61", self.f_h2, GOLD,
                             (w // 2, h - 30), anchor="center", alpha=40)
        return surf

    def _make_header(self) -> pygame.Surface:
        surf = pygame.Surface((BASE_W, 190), pygame.SRCALPHA)
        self.text.draw(surf, "PYGAME  /  61-KEY MECHANICAL INSTRUMENT",
                       self.f_label, GOLD, (52, 34), spacing=3)
        pygame.draw.line(surf, (*GOLD, 150), (52, 56), (92, 56), 1)
        self.text.draw(surf, "Sixty One", self.f_title, CREAM,
                       (50, 64), shadow=(0, 0, 0, 180),
                       shadow_offset=(2, 4))
        self.text.draw(surf, "61 键机械键盘  ·  每个键都是一个钢琴音",
                       self.f_sub, MUTED, (54, 146))
        return surf

    def _make_footer(self) -> pygame.Surface:
        surf = pygame.Surface((BASE_W, 46), pygame.SRCALPHA)
        pygame.draw.line(surf, (255, 255, 255, 12), (52, 0), (1548, 0))
        self.text.draw(surf, "60% LAYOUT  ·  61 KEYS  ·  C2 — C7",
                       self.f_tiny, FAINT, (52, 14), spacing=1)
        self.text.draw(surf, "按下任意键弹奏     ·     鼠标点击或拖动琴键     ·     F11 全屏     ·     F12 退出",
                       self.f_tiny, FAINT, (BASE_W / 2, 14), anchor="midtop")
        self.text.draw(surf, "SYNTH PIANO  ·  44.1 kHz", self.f_tiny, FAINT,
                       (1548, 14), anchor="topright", spacing=1)
        return surf

    def _make_case_glow(self) -> pygame.Surface:
        pad = 80
        surf = pygame.Surface((BOARD_W + pad * 2, BOARD_H + pad * 2),
                              pygame.SRCALPHA)
        for i in range(18, 0, -1):
            alpha = int(2 + (18 - i) * 1.5)
            rect = pygame.Rect(pad - i * 3, pad - i * 2,
                               BOARD_W + i * 6, BOARD_H + i * 4)
            pygame.draw.rect(surf, (*GOLD, alpha), rect,
                             width=12, border_radius=34 + i * 2)
        return surf

    def _get_key_face(self, width: int, height: int, style: str,
                      active: bool) -> pygame.Surface:
        cache_key = (width, height, style, active)
        cached = self.key_faces.get(cache_key)
        if cached is not None:
            return cached

        if active:
            outer_top, outer_bottom = (255, 232, 172), (217, 151, 46)
            inner_top, inner_bottom = (255, 246, 213), (247, 194, 94)
            border = (255, 225, 155)
        elif style == "alpha":
            outer_top, outer_bottom = (248, 243, 231), (203, 195, 180)
            inner_top, inner_bottom = (255, 252, 244), (227, 220, 207)
            border = (255, 255, 255)
        elif style == "accent":
            outer_top, outer_bottom = (220, 167, 86), (138, 88, 29)
            inner_top, inner_bottom = (237, 190, 111), (173, 115, 42)
            border = (255, 217, 143)
        else:
            outer_top, outer_bottom = (52, 56, 67), (21, 24, 31)
            inner_top, inner_bottom = (63, 68, 80), (36, 39, 48)
            border = (91, 95, 107)

        surf = pygame.Surface((width, height), pygame.SRCALPHA)
        outer = vertical_gradient(width, height, outer_top, outer_bottom,
                                  radius=9, border=border)
        surf.blit(outer, (0, 0))

        inset_x, top_in, bottom_cut = 4, 4, 7
        inner = vertical_gradient(width - inset_x * 2,
                                  height - top_in - bottom_cut,
                                  inner_top, inner_bottom, radius=6)
        surf.blit(inner, (inset_x, top_in))

        # Soft bevel highlight along the upper inner edge.
        bevel = pygame.Surface((width - 12, 2), pygame.SRCALPHA)
        bevel.fill((255, 255, 255, 65 if not active else 90))
        surf.blit(bevel, (6, 3))

        # A darker bottom lip sells the mechanical keycap profile.
        lip = pygame.Surface((width - 14, 3), pygame.SRCALPHA)
        lip.fill((0, 0, 0, 45))
        surf.blit(lip, (7, height - 7))
        self.key_faces[cache_key] = surf
        return surf

    def _get_key_glow(self, width: int, height: int) -> pygame.Surface:
        key = (width, height)
        cached = self.key_glows.get(key)
        if cached is not None:
            return cached
        pad = 26
        surf = pygame.Surface((width + pad * 2, height + pad * 2),
                              pygame.SRCALPHA)
        for i in range(12, 0, -1):
            alpha = int(4 + (12 - i) * 2.0)
            rect = pygame.Rect(pad - i * 2, pad - i * 2,
                               width + i * 4, height + i * 4)
            pygame.draw.rect(surf, (*GOLD_LIGHT, alpha), rect,
                             border_radius=9 + i * 2)
        self.key_glows[key] = surf
        return surf

    def _draw_key_legends(self, dest: pygame.Surface, key: Keycap,
                          active: bool) -> None:
        if active:
            main_color = (49, 35, 8)
            note_color = (92, 62, 12)
        elif key.style == "alpha":
            main_color = (38, 40, 46)
            note_color = (137, 99, 38)
        elif key.style == "accent":
            main_color = (35, 26, 13)
            note_color = (72, 48, 15)
        else:
            main_color = (219, 214, 201)
            note_color = (168, 143, 96)

        r = key.rect
        if key.units <= 1.1:
            legend_font = (self.f_key_legend if len(key.legend) <= 2
                           else self.f_key_legend_small)
            self.text.draw(dest, key.legend, legend_font, main_color,
                           (r.centerx, r.y + 24), anchor="center")
            self.text.draw(dest, key.note_name, self.f_key_note, note_color,
                           (r.centerx, r.y + 46), anchor="center")
        else:
            legend_font = (self.f_key_legend_small if key.units < 2.0
                           else self.f_key_legend)
            self.text.draw(dest, key.legend, legend_font, main_color,
                           (r.x + 12, r.y + 20))
            self.text.draw(dest, key.note_name, self.f_key_note, note_color,
                           (r.right - 12, r.bottom - 12), anchor="bottomright")

    def _draw_static_key(self, dest: pygame.Surface, key: Keycap) -> None:
        r = key.rect
        shadow = pygame.Surface((r.w + 8, r.h + 12), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 100), (4, 8, r.w, r.h),
                         border_radius=10)
        dest.blit(shadow, (r.x - 4, r.y - 4))
        face = self._get_key_face(r.w, r.h, key.style, False)
        dest.blit(face, r.topleft)
        self._draw_key_legends(dest, key, False)

    def _make_keyboard(self) -> pygame.Surface:
        surf = pygame.Surface((BASE_W, BASE_H), pygame.SRCALPHA)
        board = pygame.Rect(BOARD_X, BOARD_Y, BOARD_W, BOARD_H)

        shadow = pygame.Surface((BOARD_W + 40, BOARD_H + 56), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 130), (20, 26, BOARD_W, BOARD_H),
                         border_radius=28)
        surf.blit(shadow, (BOARD_X - 20, BOARD_Y - 20))

        case = vertical_gradient(BOARD_W, BOARD_H, (37, 41, 51), (12, 14, 19),
                                 radius=26, border=(91, 77, 55))
        surf.blit(case, board.topleft)
        pygame.draw.line(surf, (137, 103, 50),
                         (board.x + 22, board.y + 1),
                         (board.right - 22, board.y + 1), 1)

        plate = pygame.Rect(KEY_X0 - 10, KEY_Y0 - 10,
                            15 * UNIT + 20, 5 * UNIT + 20)
        pygame.draw.rect(surf, (7, 8, 12), plate, border_radius=12)
        pygame.draw.rect(surf, (36, 39, 47), plate, width=1,
                         border_radius=12)

        # Top bezel branding and LEDs.
        self.text.draw(surf, "AURELIA", self.f_label, (176, 146, 91),
                       (KEY_X0, BOARD_Y + 11), spacing=3)
        self.text.draw(surf, "61", self.f_label, GOLD,
                       (KEY_X0 + 100, BOARD_Y + 11), spacing=2)
        self.text.draw(surf, "MECHANICAL  /  PIANO", self.f_tiny,
                       (126, 119, 104), (1266, BOARD_Y + 13),
                       anchor="topright", spacing=1)
        pygame.draw.circle(surf, (110, 198, 133), (1280, BOARD_Y + 18), 2)

        self.text.draw(surf, "SIXTY ONE", self.f_label, (118, 108, 88),
                       (BOARD_X + 24, BOARD_Y + BOARD_H - 19), spacing=3)
        self.text.draw(surf, "60%  ·  SYNTH", self.f_tiny, (87, 84, 77),
                       (BOARD_R - 24, BOARD_Y + BOARD_H - 20),
                       anchor="topright", spacing=1)

        for sx, sy in ((BOARD_X + 13, BOARD_Y + 13),
                       (BOARD_R - 13, BOARD_Y + 13),
                       (BOARD_X + 13, BOARD_Y + BOARD_H - 13),
                       (BOARD_R - 13, BOARD_Y + BOARD_H - 13)):
            pygame.draw.circle(surf, (111, 96, 66), (sx, sy), 3)
            pygame.draw.circle(surf, (35, 32, 27), (sx, sy), 1)

        for key in self.keycaps:
            self._draw_static_key(surf, key)
        return surf

    def _make_header_stats(self, dest: pygame.Surface) -> None:
        x, y = 1236, 34
        dest.blit(self.glass_stats, (x, y))
        self.text.draw(dest, "MECHANICAL", self.f_label, GOLD,
                       (x + 24, y + 15), spacing=2)
        self.text.draw(dest, "61", self.f_huge, GOLD_LIGHT,
                       (x + 20, y + 27), shadow=(0, 0, 0, 90),
                       shadow_offset=(1, 2))
        self.text.draw(dest, "KEYS", self.f_label, MUTED,
                       (x + 26, y + 94), spacing=4)
        pygame.draw.line(dest, (255, 255, 255, 24), (x + 132, y + 30),
                         (x + 132, y + 105), 1)
        self.text.draw(dest, "61 NOTES", self.f_label, GOLD,
                       (x + 152, y + 21), spacing=2)
        self.text.draw(dest, "C2 — C7", self.f_big_range, CREAM,
                       (x + 149, y + 36))
        self.text.draw(dest, "44.1 kHz  ·  16-bit", self.f_tiny, FAINT,
                       (x + 152, y + 75))
        pygame.draw.circle(dest, GREEN if self.audio_ready else RED,
                           (x + 157, y + 112), 3)
        self.text.draw(dest, "PIANO READY" if self.audio_ready else "AUDIO OFF",
                       self.f_tiny, MUTED if self.audio_ready else RED,
                       (x + 168, y + 103), spacing=1)

    def draw_waveform(self, dest: pygame.Surface) -> None:
        x0, x1 = 664, 1192
        base_y = 112
        width = x1 - x0
        points_low: List[Tuple[float, float]] = []
        points_high: List[Tuple[float, float]] = []
        active = self._active()
        energy = clamp(self.level, 0.0, 1.0)
        freq = midi_freq(max(active)) / 500.0 if active else 1.1

        for i in range(0, width + 1, 3):
            x = x0 + i
            phase = i / width
            envelope = math.sin(math.pi * phase) ** 1.35
            wave = (math.sin(phase * 18.0 + self.time * 2.2 + freq) * 0.58
                    + math.sin(phase * 37.0 - self.time * 1.4) * 0.28
                    + math.sin(phase * 71.0 + self.time * 3.0) * 0.14)
            amp = (2.0 + 30.0 * energy) * envelope
            points_low.append((x, base_y + wave * amp))
            points_high.append((x, base_y + wave * amp * 0.60))

        pygame.draw.line(dest, (255, 255, 255, 13), (x0, base_y),
                         (x1, base_y), 1)
        glow = pygame.Surface((width + 40, 100), pygame.SRCALPHA)
        local = [(x - x0 + 20, y - base_y + 50) for x, y in points_low]
        if len(local) > 1:
            pygame.draw.lines(glow, (*GOLD, 28), False, local, 7)
            dest.blit(glow, (x0 - 20, base_y - 50))
            pygame.draw.lines(dest, (*GOLD, 120) if energy > 0.04
                              else (255, 255, 255, 25), False,
                              points_low, 1)
            pygame.draw.lines(dest, (*GOLD_LIGHT, 30), False,
                              points_high, 1)
        self.text.draw(dest, "LIVE SIGNAL", self.f_label, FAINT,
                       (x0, base_y - 34), spacing=2)
        self.text.draw(dest, f"{len(active):02d} VOICES" if active else "IDLE",
                       self.f_tiny,
                       (145, 121, 76) if active else (80, 84, 94),
                       (x1, base_y - 34), anchor="topright", spacing=1)

    def draw_playing_card(self, dest: pygame.Surface) -> None:
        x, y = 52, 200
        dest.blit(self.glass_left, (x, y))
        self.text.draw(dest, "NOW PLAYING", self.f_label, GOLD,
                       (x + 24, y + 15), spacing=2)

        active = self._active()
        if active:
            note = self.last_note if self.last_note in active else max(active)
        elif self.hover_note is not None:
            note = self.hover_note
        else:
            note = self.last_note

        key = self.key_by_note.get(note) if note is not None else None
        if note is None:
            name = "—"
            freq_text = "按下任意键开始"
            sub = "READY TO PLAY"
            accent = FAINT
        else:
            name = midi_name(note)
            freq_text = f"{midi_freq(note):.2f} Hz"
            if active:
                sub = f"KEY  {key.legend}  ·  NOW SOUNDING"
            elif self.hover_note == note:
                sub = f"KEY  {key.legend}  ·  HOVER PREVIEW"
            else:
                sub = f"KEY  {key.legend}  ·  LAST NOTE"
            accent = GOLD_LIGHT if active else (197, 186, 163)

        self.text.draw(dest, name, self.f_note_name, accent,
                       (x + 22, y + 34),
                       shadow=(0, 0, 0, 80), shadow_offset=(1, 2))
        self.text.draw(dest, freq_text, self.f_body_b,
                       (214, 210, 198) if note is not None else FAINT,
                       (x + 186, y + 42))
        self.text.draw(dest, sub, self.f_tiny,
                       (141, 144, 153) if note is not None else (90, 94, 103),
                       (x + 186, y + 64))

        eq_x = x + 438
        for i in range(7):
            h = 5 + int((math.sin(self.time * (2.4 + i * 0.25) + i * 1.7)
                         * 0.5 + 0.5) * (8 + self.level * 40))
            rect = pygame.Rect(eq_x + i * 6, y + 88 - h, 3, h)
            pygame.draw.rect(dest, GOLD if active else (70, 74, 84), rect,
                             border_radius=2)

    def draw_keyboard_card(self, dest: pygame.Surface) -> None:
        x, y = 556, 200
        dest.blit(self.glass_mid, (x, y))
        self.text.draw(dest, "KEYBOARD = INSTRUMENT", self.f_label, GOLD,
                       (x + 22, y + 15), spacing=2)
        self.text.draw(dest, "61 个键，61 个音", self.f_sub_b, CREAM,
                       (x + 22, y + 31))

        ruler_x = x + 22
        ruler_y = y + 70
        tick_gap = 7.5
        for i in range(61):
            is_active = self.last_note is not None and (
                i == self.last_note - MIN_MIDI
            ) and bool(self._active() or self.hover_note is not None)
            height = 17 if is_active else 9
            color = GOLD_LIGHT if is_active else (95, 91, 80)
            rect = pygame.Rect(round(ruler_x + i * tick_gap),
                               ruler_y + 18 - height, 4, height)
            pygame.draw.rect(dest, color, rect, border_radius=2)
        self.text.draw(dest, "C2", self.f_tiny, FAINT,
                       (ruler_x, y + 91))
        self.text.draw(dest, "每个键升高一个半音",
                       self.f_tiny, FAINT, (x + 262, y + 90),
                       anchor="midtop")
        self.text.draw(dest, "C7", self.f_tiny, FAINT,
                       (ruler_x + 60 * tick_gap + 4, y + 91),
                       anchor="topright")

    def draw_sound_card(self, dest: pygame.Surface) -> None:
        x, y = 1096, 200
        dest.blit(self.glass_right, (x, y))
        self.text.draw(dest, "SOUND ENGINE  /  声音", self.f_label, GOLD,
                       (x + 22, y + 15), spacing=2)
        self.text.draw(dest, "SYNTH PIANO", self.f_h2, CREAM,
                       (x + 20, y + 31))
        self.text.draw(dest, "61 voices  ·  44.1 kHz  ·  16-bit",
                       self.f_tiny, FAINT, (x + 22, y + 63))
        self.text.draw(dest, "鼠标点击或拖动琴键也能演奏",
                       self.f_small, MUTED, (x + 22, y + 80))
        self.text.draw(dest, "F11 全屏   ·   F12 退出", self.f_tiny, FAINT,
                       (x + 22, y + 96))

        bar = pygame.Rect(x + 330, y + 99, 94, 4)
        pygame.draw.rect(dest, (255, 255, 255, 20), bar, border_radius=2)
        fill = bar.copy()
        fill.width = max(1, int(bar.width * self.volume))
        pygame.draw.rect(dest, GOLD, fill, border_radius=2)
        self.text.draw(dest, f"VOL {int(round(self.volume * 100)):02d}",
                       self.f_tiny, (153, 135, 97),
                       (x + 424, y + 78), anchor="topright", spacing=1)

    def _active(self) -> set[int]:
        notes = set(self.keyboard_notes)
        if self.mouse_note is not None:
            notes.add(self.mouse_note)
        return notes

    # ------------------------------------------------------------------ mouse picture
    def draw_mouse(self, dest: pygame.Surface) -> None:
        dest.blit(self.mouse_pad, MOUSE_PAD_RECT.topleft)
        px, py = MOUSE_PAD_RECT.centerx, MOUSE_PAD_RECT.y - 24
        self.text.draw(dest, "MOUSE  /  鼠标", self.f_label, GOLD,
                       (px, py), anchor="center", spacing=2)
        self.text.draw(dest, "点击 · 拖动", self.f_tiny, (126, 121, 110),
                       (px, py + 16), anchor="center")

        body = MOUSE_BODY
        # Cable behind the mouse.
        cable = [(body.centerx, body.y + 8),
                 (body.centerx + 6, body.y - 40),
                 (body.centerx + 44, body.y - 95),
                 (body.centerx + 44, body.y - 140)]
        for width, color in ((7, (9, 10, 13)), (4, (51, 54, 61)),
                             (2, (91, 90, 84))):
            pygame.draw.lines(dest, color, False, cable, width)
        for point in cable[1:-1]:
            pygame.draw.circle(dest, (42, 45, 51), point, 4)
        pygame.draw.rect(dest, (31, 33, 38), (cable[-1][0] - 10, cable[-1][1],
                                              20, 18), border_radius=5)

        shadow = pygame.Surface((body.w + 28, body.h + 26), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 120),
                            (14, 16, body.w, body.h))
        dest.blit(shadow, (body.x - 14, body.y - 10))

        shell = vertical_gradient(body.w, body.h, (241, 237, 226),
                                  (185, 180, 169), radius=44,
                                  border=(106, 104, 99))
        dest.blit(shell, body.topleft)

        # Split buttons and scroll wheel.
        pygame.draw.line(dest, (148, 144, 136),
                         (body.centerx, body.y + 12),
                         (body.centerx, body.y + 51), 1)
        pygame.draw.line(dest, (165, 160, 151),
                         (body.x + 15, body.y + 51),
                         (body.right - 15, body.y + 51), 1)
        left_button = pygame.Rect(body.x + 5, body.y + 5,
                                  body.w // 2 - 6, 43)
        if self.mouse_left_down:
            pygame.draw.rect(dest, (*GOLD, 255), left_button,
                             border_top_left_radius=39,
                             border_bottom_right_radius=10)
            pygame.draw.rect(dest, GOLD_LIGHT, left_button, width=1,
                             border_top_left_radius=39,
                             border_bottom_right_radius=10)
        wheel = pygame.Rect(body.centerx - 5, body.y + 22, 10, 22)
        pygame.draw.rect(dest, (50, 51, 56), wheel, border_radius=5)
        glow_alpha = 220 if self.time - self.wheel_flash < 0.25 else 130
        pygame.draw.rect(dest, (*GOLD_LIGHT, glow_alpha), wheel, width=1,
                         border_radius=5)
        pygame.draw.line(dest, GOLD, (wheel.centerx, wheel.y + 5),
                         (wheel.centerx, wheel.y + 12), 1)

        # Side thumb buttons and a small logo.
        for i in range(2):
            rect = pygame.Rect(body.x - 1, body.y + 58 + i * 14, 5, 10)
            pygame.draw.rect(dest, (55, 57, 63), rect, border_radius=2)
        self.text.draw(dest, "A", self.f_key_legend_small, (127, 119, 104),
                       (body.centerx, body.y + 78), anchor="center")
        pygame.draw.ellipse(dest, (255, 255, 255, 55),
                            (body.x + 16, body.y + 8, 16, 31), 1)

        # Live pointer readout under the pad.
        px_v = int(clamp(self.pointer[0], 0, BASE_W))
        py_v = int(clamp(self.pointer[1], 0, BASE_H))
        self.text.draw(dest, f"X {px_v:04d}   Y {py_v:04d}", self.f_coords,
                       (103, 106, 116), (MOUSE_PAD_RECT.centerx,
                                         MOUSE_PAD_RECT.bottom + 12),
                       anchor="midtop")
        hover = (f"指向  {midi_name(self.hover_note)}  ·  {self.key_by_note[self.hover_note].legend}"
                 if self.hover_note is not None else "指向  —")
        self.text.draw(dest, hover, self.f_tiny,
                       (165, 141, 95) if self.hover_note is not None else FAINT,
                       (MOUSE_PAD_RECT.centerx, MOUSE_PAD_RECT.bottom + 28),
                       anchor="midtop")

    # ------------------------------------------------------------------ actions
    def show_toast(self, message: str) -> None:
        self.toast = message
        self.toast_time = self.time

    def play_sound(self, midi: int) -> None:
        if not self.audio_ready:
            return
        sound = self.sounds.get(midi)
        if sound is None:
            return
        channel = sound.play()
        if channel is not None:
            channel.set_volume(0.8 * self.volume)

    def press_note(self, midi: int, source: str) -> None:
        if not (MIN_MIDI <= midi <= MAX_MIDI):
            return
        was_active = midi in self._active()
        if source == "keyboard":
            self.keyboard_notes.add(midi)
        else:
            self.mouse_note = midi
        self.last_hit[midi] = self.time
        if not was_active:
            self.last_note = midi
            self.last_note_time = self.time
            self.pulse = 1.0
            self.play_sound(midi)

    def release_note(self, midi: int, source: str) -> None:
        if source == "keyboard":
            self.keyboard_notes.discard(midi)
        elif self.mouse_note == midi:
            self.mouse_note = None

    def release_all(self) -> None:
        self.keyboard_notes.clear()
        self.mouse_note = None
        self.held_keys.clear()
        self.mouse_dragging = False
        self.mouse_left_down = False

    def mouse_press_key(self, point: Tuple[float, float]) -> None:
        key = self._key_at(point)
        if key is None:
            if self.mouse_note is not None:
                self.release_note(self.mouse_note, "mouse")
            return
        if self.mouse_note is not None and self.mouse_note != key.note:
            self.release_note(self.mouse_note, "mouse")
        if key.note != self.mouse_note:
            self.press_note(key.note, "mouse")

    def _key_at(self, point: Tuple[float, float]) -> Optional[Keycap]:
        x, y = point
        for key in self.keycaps:
            if key.rect.collidepoint(x, y):
                return key
        return None

    def _change_volume(self, delta: float) -> None:
        old = self.volume
        self.volume = clamp(self.volume + delta, 0.0, 1.0)
        self.wheel_flash = self.time
        if abs(old - self.volume) < 0.0001:
            return
        if self.audio_ready:
            for index in range(64):
                pygame.mixer.Channel(index).set_volume(0.8 * self.volume)
        self.show_toast(f"音量  {int(round(self.volume * 100))}%")

    # ------------------------------------------------------------------ events
    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.VIDEORESIZE:
            if not self.fullscreen:
                width = max(900, event.w)
                height = max(560, event.h)
                self.windowed_size = (width, height)
                self.window = pygame.display.set_mode(
                    (width, height), pygame.RESIZABLE
                )
        elif event.type == pygame.KEYDOWN:
            self.handle_key_down(event)
        elif event.type == pygame.KEYUP:
            self.handle_key_up(event)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            self.handle_mouse_down(event)
        elif event.type == pygame.MOUSEBUTTONUP:
            self.handle_mouse_up(event)
        elif event.type == pygame.MOUSEMOTION:
            self.pointer = self.to_virtual(event.pos)
            hovered = self._key_at(self.pointer)
            self.hover_note = hovered.note if hovered else None
            if self.mouse_dragging:
                self.mouse_press_key(self.pointer)
        elif event.type == pygame.MOUSEWHEEL:
            if event.y:
                self._change_volume(0.05 * event.y)
        elif event.type == pygame.WINDOWFOCUSLOST:
            self.release_all()
            self.hover_note = None
            self._set_hand_cursor(False)

    def handle_key_down(self, event: pygame.event.Event) -> None:
        if event.key == pygame.K_F11:
            self.toggle_fullscreen()
            return
        if event.key == pygame.K_F12:
            self.running = False
            return
        if event.key == pygame.K_q and (pygame.key.get_mods() & pygame.KMOD_CTRL):
            self.running = False
            return
        if event.key in self.held_keys:
            return
        key = self.key_by_code.get(event.key)
        if key is None:
            return
        self.held_keys[event.key] = key.note
        self.press_note(key.note, "keyboard")

    def handle_key_up(self, event: pygame.event.Event) -> None:
        midi = self.held_keys.pop(event.key, None)
        if midi is not None:
            self.release_note(midi, "keyboard")

    def handle_mouse_down(self, event: pygame.event.Event) -> None:
        if event.button != 1:
            return
        self.mouse_left_down = True
        self.pointer = self.to_virtual(event.pos)
        key = self._key_at(self.pointer)
        if key is not None:
            self.mouse_dragging = True
            self.mouse_press_key(self.pointer)

    def handle_mouse_up(self, event: pygame.event.Event) -> None:
        if event.button != 1:
            return
        self.mouse_left_down = False
        self.mouse_dragging = False
        if self.mouse_note is not None:
            self.release_note(self.mouse_note, "mouse")

    def toggle_fullscreen(self) -> None:
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.window = pygame.display.set_mode(
                self.windowed_size, pygame.RESIZABLE
            )

    # ------------------------------------------------------------------ update
    def update(self, dt: float) -> None:
        self.time += dt
        active = self._active()
        target = min(1.0, len(active) / 3.0)
        self.level += (target - self.level) * min(1.0, dt * 12.0)
        if not active:
            self.level *= math.exp(-dt * 3.2)
        self.pulse *= math.exp(-dt * 4.5)

        if not self.freeze_pointer and not self.mouse_dragging and not self.mouse_left_down:
            self.pointer = self.to_virtual(pygame.mouse.get_pos())
            hovered = self._key_at(self.pointer)
            self.hover_note = hovered.note if hovered else None
        self._set_hand_cursor(self.hover_note is not None)

    def _set_hand_cursor(self, hand: bool) -> None:
        if hand == self._cursor_is_hand:
            return
        try:
            cursor = (pygame.SYSTEM_CURSOR_HAND if hand
                      else pygame.SYSTEM_CURSOR_ARROW)
            pygame.mouse.set_cursor(cursor)
            self._cursor_is_hand = hand
        except (pygame.error, AttributeError):
            pass

    # ------------------------------------------------------------------ drawing
    def draw_keys(self, dest: pygame.Surface) -> None:
        dest.blit(self.keyboard_surface, (0, 0))
        active = self._active()
        hovered = None
        if self.hover_note is not None and self.hover_note not in active:
            hovered = self.key_by_note.get(self.hover_note)

        if hovered is not None:
            pygame.draw.rect(dest, (225, 190, 119), hovered.rect.inflate(-1, -1),
                             width=2, border_radius=9)

        for note in sorted(active):
            key = self.key_by_note.get(note)
            if key is None:
                continue
            glow = self._get_key_glow(key.rect.w, key.rect.h).copy()
            glow.set_alpha(int(70 + 90 * clamp(self.pulse, 0, 1)))
            dest.blit(glow, glow.get_rect(center=key.rect.center))
            face = self._get_key_face(key.rect.w, key.rect.h, key.style, True)
            dest.blit(face, key.rect.topleft)
            self._draw_key_legends(dest, key, True)

    def draw_toast(self, dest: pygame.Surface) -> None:
        if not self.toast or self.time - self.toast_time > 2.0:
            return
        age = self.time - self.toast_time
        alpha = int(255 * min(1.0, (2.0 - age) / 0.45, age / 0.12))
        surf = self.text.surface(self.toast, self.f_body_b, CREAM, 0).copy()
        pad_x, pad_y = 18, 9
        panel = pygame.Surface((surf.get_width() + pad_x * 2,
                                surf.get_height() + pad_y * 2),
                               pygame.SRCALPHA)
        pygame.draw.rect(panel, (16, 18, 24, 225), panel.get_rect(),
                         border_radius=10)
        pygame.draw.rect(panel, (*GOLD, 72), panel.get_rect(), width=1,
                         border_radius=10)
        surf.set_alpha(alpha)
        panel.blit(surf, (pad_x, pad_y))
        panel.set_alpha(alpha)
        dest.blit(panel, panel.get_rect(
            midbottom=(BASE_W // 2, BOARD_Y - 30)
        ))

    def draw(self) -> None:
        dest = self.canvas
        dest.blit(self.bg, (0, 0))
        dest.blit(self.header, (0, 0))
        self._make_header_stats(dest)
        self.draw_waveform(dest)
        self.draw_playing_card(dest)
        self.draw_keyboard_card(dest)
        self.draw_sound_card(dest)

        dest.blit(self.desk, DESK_RECT.topleft)

        # Ambient RGB underglow beneath the case.
        glow = self.case_glow.copy()
        glow.set_alpha(int(46 + 80 * clamp(self.level, 0, 1)
                           + 16 * math.sin(self.time * 1.6)))
        dest.blit(glow, (BOARD_X - 80, BOARD_Y - 80))

        self.draw_keys(dest)
        self.draw_mouse(dest)
        dest.blit(self.footer, (0, BASE_H - 46))
        self.draw_toast(dest)

    # ------------------------------------------------------------------ window
    def to_virtual(self, pos: Tuple[float, float]) -> Tuple[float, float]:
        ox, oy, scale = self.view
        if scale <= 0:
            return pos
        return ((pos[0] - ox) / scale, (pos[1] - oy) / scale)

    def present(self) -> None:
        win_w, win_h = self.window.get_size()
        scale = min(win_w / BASE_W, win_h / BASE_H)
        draw_w = max(1, int(BASE_W * scale))
        draw_h = max(1, int(BASE_H * scale))
        ox = (win_w - draw_w) // 2
        oy = (win_h - draw_h) // 2
        self.view = (ox, oy, scale)
        self.window.fill((4, 5, 8))
        if draw_w == BASE_W and draw_h == BASE_H:
            self.window.blit(self.canvas, (ox, oy))
        else:
            scaled = pygame.transform.smoothscale(self.canvas,
                                                  (draw_w, draw_h))
            self.window.blit(scaled, (ox, oy))
        pygame.display.flip()

    def save_screenshot(self, path: Path) -> None:
        self.draw()
        path.parent.mkdir(parents=True, exist_ok=True)
        pygame.image.save(self.canvas, str(path))

    # ------------------------------------------------------------------ loop
    def run(self) -> None:
        clock = pygame.time.Clock()
        while self.running:
            dt = min(clock.tick(FPS) / 1000.0, 0.05)
            for event in pygame.event.get():
                self.handle_event(event)
            self.update(dt)
            self.draw()
            self.present()
        pygame.quit()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="61-key mechanical keyboard piano built with pygame"
    )
    parser.add_argument("--screenshot", metavar="PATH",
                        help="render a preview PNG and exit")
    parser.add_argument("--no-audio", action="store_true",
                        help="run without initialising the audio device")
    parser.add_argument("--demo", action="store_true",
                        help="show a few active keys (useful for screenshots)")
    args = parser.parse_args()

    if args.screenshot:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

    try:
        app = KeyboardPianoApp(audio=not args.no_audio, demo=args.demo)
    except SystemExit:
        return

    if args.screenshot:
        app.update(0.016)
        app.draw()
        app.save_screenshot(Path(args.screenshot))
        pygame.quit()
        print(f"Saved {args.screenshot}")
        return

    app.run()


if __name__ == "__main__":
    main()
