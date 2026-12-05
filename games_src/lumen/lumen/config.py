"""Shared constants for Lumen Drift / 荧渊灯尾."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

GAME_W = 1280
GAME_H = 720
FPS = 60
RUN_SECONDS = 90.0
MAX_HEALTH = 3
MAX_SONAR = 3.0
SONAR_COST = 1.0
SONAR_RADIUS = 660.0
CAPTION = "Lumen Drift · 荧渊灯尾"

# The palette is deliberately small and deep-sea-like; entity colours are
# picked from these so the whole scene feels colour-graded.
INK = (2, 6, 12)
DEEP = (4, 17, 29)
TEAL = (96, 238, 214)
AQUA = (124, 228, 255)
LILAC = (184, 169, 255)
GOLD = (255, 206, 118)
CORAL = (255, 130, 154)
ROSE = (255, 166, 202)
WHITE = (231, 255, 252)
MUTED = (119, 154, 166)

MOTE_COLORS = (
    (255, 214, 131),
    (116, 250, 219),
    (255, 153, 185),
    (162, 220, 255),
    (194, 170, 255),
)

CORAL_COLORS = (
    (91, 239, 211),
    (255, 143, 168),
    (255, 198, 116),
    (148, 176, 255),
    (189, 143, 255),
)

# Important gameplay thresholds are kept here so that the README and the
# in-game hints cannot drift apart.
CORAL_EVERY = 7
PREDATOR_TIME = 24.0
REVEAL_SECONDS = 3.2
COMBO_WINDOW = 3.8
COMBO_MAX = 9
