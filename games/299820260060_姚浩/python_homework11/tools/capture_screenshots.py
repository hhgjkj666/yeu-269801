#!/usr/bin/env python3
"""Regenerate the README screenshots without opening a window.

Usage:
    python tools/capture_screenshots.py

The capture state is hand-composed so that the screenshots show the systems
(predator prediction, sonar reveal, combo, persistent garden) reliably.  It
writes no save file.
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

from lumen.config import MOTE_COLORS  # noqa: E402
from lumen.duel import P1_COLOR, P2_ACCENT, P2_COLOR  # noqa: E402
from lumen.entities import FloatingText, Mote, Pearl, SonarPulse, Urchin  # noqa: E402
from lumen.game import LumenGame  # noqa: E402

DOCS = ROOT / "docs"


def add_demo_coral(g: LumenGame, count: int = 6) -> None:
    kinds = ["fan", "kelp", "tubes", "anemone", "fan", "kelp"]
    base = len(g.reef_specs)
    for i in range(count):
        g.reef_specs.append(
            {
                "kind": kinds[i % len(kinds)],
                "seed": 771 + i * 37,
                "x": 0.13 + i * 0.135,
                "hue": i % 5,
            }
        )
    g.world.set_reef(g.reef_specs)


def capture_title(g: LumenGame) -> None:
    g.state = "title"
    g._populate_title()
    g.save.data["best_score"] = 5920
    g.reef_specs = list(g.save.reef())
    add_demo_coral(g)
    g.world.set_reef(g.reef_specs)
    g.fade_alpha = 0.0
    g.menu_time = 0.0
    g.anim_time = 0.0
    g.mouse_pos.update(1000, 380)
    g._last_pointer = g.mouse_pos.copy()
    g.mouse_idle = 0.0
    for _ in range(150):
        g.update(1 / 60.0)
    g.fade_alpha = 0.0
    g.draw()
    pygame.image.save(g.canvas, DOCS / "title.png")


def capture_gameplay(g: LumenGame) -> None:
    g._start_run()
    g.fade_alpha = 0.0
    g.invulnerable = 0.0
    g.anim_time = 15.0
    g.game_time = 41.0
    g.time_left = 49.0
    g.score = 3280
    g.combo = 6
    g.combo_timer = 2.9
    g.max_combo = 8
    g.health = 2
    g.sonar_energy = 1.55
    g.used_sonar = True
    g.collected = 23
    g.pearls_collected = 1
    g.best_score = 5920
    add_demo_coral(g)

    g.mouse_pos.update(712, 302)
    g.mouse_idle = 0.15
    g.player.pos.update(630, 354)
    g.player.vel.update(125, -38)
    g.player.heading = -0.18
    g.player.trail.clear()
    for i in range(30):
        u = i / 29
        x = 440 + 178 * u + math.sin(u * 5.5) * 11
        y = 446 - 86 * u + math.sin(u * 8) * 3
        g.player.trail.append((pygame.Vector2(x, y), 14.12 + i * 0.031))

    g.motes = []
    positions = [
        (780, 193, MOTE_COLORS[0]),
        (853, 310, MOTE_COLORS[1]),
        (552, 238, MOTE_COLORS[3]),
        (1006, 347, MOTE_COLORS[4]),
        (452, 352, MOTE_COLORS[2]),
        (703, 470, MOTE_COLORS[1]),
        (974, 470, MOTE_COLORS[0]),
        (1140, 260, MOTE_COLORS[3]),
        (388, 220, MOTE_COLORS[4]),
        (858, 540, MOTE_COLORS[2]),
        (1080, 543, MOTE_COLORS[1]),
    ]
    for i, (x, y, color) in enumerate(positions):
        mote = Mote(pygame.Vector2(x, y), color, 100 + i)
        mote.age = 2.3
        g.motes.append(mote)

    g.urchins = [
        Urchin(pygame.Vector2(514, 493), 91),
        Urchin(pygame.Vector2(952, 405), 92),
        Urchin(pygame.Vector2(1116, 210), 93),
    ]
    for urchin in g.urchins:
        urchin.reveal = 2.8
    pearl = Pearl(pygame.Vector2(788, 520))
    pearl.reveal = 2.8
    g.pearls = [pearl]

    g.predator.activate(g.player.pos)
    g.predator.pos.update(320, 282)
    g.predator.state = "telegraph"
    g.predator.timer = 0.55
    g.predator.hunts = 4
    g.predator.locked_target.update(763, 246)
    g.predator.heading = -0.14
    g.predator.activation_flash = 0.2
    g.predator_spawned = True

    g.pulses = [SonarPulse(pygame.Vector2(630, 354))]
    g.pulses[0].age = 0.28
    for i, color in enumerate([(255, 212, 132), (118, 247, 216), (255, 147, 180)]):
        g.particles.burst(pygame.Vector2(675 + i * 24, 342 - i * 6), color, 12, (20, 120), (1.3, 3.2), (0.3, 0.8))
    for particle in g.particles.items:
        particle.pos += particle.vel * 0.14
        particle.life -= 0.14
    g.floating_texts = [
        FloatingText("+60", pygame.Vector2(735, 318), (255, 214, 138), 1.2, 1.2, 21, True)
    ]
    g.draw()
    pygame.image.save(g.canvas, DOCS / "gameplay.png")


def capture_lesson(g: LumenGame) -> None:
    g._return_to_title()
    g.save.data["best_score"] = 5920
    g.reef_specs = list(g.save.reef())
    add_demo_coral(g)
    g._enter_lesson()
    g.lesson_time = 3.2
    g.lesson_heading_deg = -22.0
    g.lesson_dx = 7.2
    g.lesson_dx_smooth = 5.4
    g.lesson_speed = 300
    g.lesson_move = 1
    g.lesson_last_pressed = (True, False, False)
    g.lesson_fish.pos.update(718, 366)
    g.lesson_fish.heading = math.radians(g.lesson_heading_deg)
    direction = pygame.Vector2(math.cos(g.lesson_fish.heading), math.sin(g.lesson_fish.heading))
    g.lesson_fish.vel = direction * 300
    g.lesson_fish.trail.clear()
    for i in range(26):
        u = i / 25
        point = pygame.Vector2(590, 313) + direction * (42 * u) + pygame.Vector2(
            math.sin(u * 6) * 8, math.cos(u * 7) * 4
        )
        g.lesson_fish.trail.append((point, 3.0 + i * 0.032))
    g.anim_time = 4.0
    for i in range(10):
        angle = i * math.tau / 10
        pos = g.lesson_fish.pos + pygame.Vector2(math.cos(angle), math.sin(angle)) * 58
        g.particles.burst(pos, MOTE_COLORS[i % len(MOTE_COLORS)], 2, (15, 70), (1.2, 2.4), (0.5, 0.9))
    g.draw()
    pygame.image.save(g.canvas, DOCS / "lesson11.png")
    g._leave_lesson()


def capture_duel(g: LumenGame) -> None:
    g._return_to_title()
    g.save.data["best_score"] = 5920
    g.reef_specs = list(g.save.reef())
    add_demo_coral(g)
    g._start_duel()
    g.fade_alpha = 0.0
    g.anim_time = 24.0
    d = g.duel
    if d is None:
        return
    d.phase = "playing"
    d.time_left = 36.4
    d.banner_timer = 0.0
    d.damage_flash = 0.0
    d.p1.score = 1280
    d.p1.combo = 5
    d.p1.combo_timer = 2.4
    d.p1.max_combo = 6
    d.p1.health = 2
    d.p1.sonar_energy = 1.9
    d.p1.collected = 28
    d.p1.invulnerable = 0.0
    d.p2.score = 1480
    d.p2.combo = 4
    d.p2.combo_timer = 2.0
    d.p2.max_combo = 5
    d.p2.health = 3
    d.p2.sonar_energy = 2.3
    d.p2.collected = 21
    d.p2.invulnerable = 0.0

    d.p1.fish.pos.update(540, 365)
    d.p1.fish.heading = 0.10
    d.p1.fish.vel.update(160, -20)
    d.p1.fish.trail.clear()
    for i in range(27):
        u = i / 26
        d.p1.fish.trail.append(
            (pygame.Vector2(410 + 130 * u, 390 - 25 * u + math.sin(u * 5) * 8), 23.1 + i * 0.033)
        )
    d.p2.fish.pos.update(824, 390)
    d.p2.fish.heading = -0.15
    d.p2.fish.vel.update(180, 18)
    d.p2.fish.trail.clear()
    for i in range(27):
        u = i / 26
        d.p2.fish.trail.append(
            (pygame.Vector2(932 + 90 * u, 358 + 36 * u + math.sin(u * 5.5) * 7), 23.1 + i * 0.033)
        )

    d.motes = []
    for i, (x, y, color) in enumerate(
        [
            (690, 205, MOTE_COLORS[0]),
            (780, 300, MOTE_COLORS[1]),
            (1010, 245, MOTE_COLORS[2]),
            (1080, 380, MOTE_COLORS[3]),
            (450, 500, MOTE_COLORS[4]),
            (670, 495, MOTE_COLORS[1]),
            (940, 520, MOTE_COLORS[0]),
            (1160, 470, MOTE_COLORS[2]),
            (360, 230, MOTE_COLORS[3]),
        ]
    ):
        mote = Mote(pygame.Vector2(x, y), color, 300 + i)
        mote.age = 2.0
        d.motes.append(mote)

    d.urchins = [Urchin(pygame.Vector2(470, 225), 41), Urchin(pygame.Vector2(1112, 325), 42)]
    for hazard in d.urchins:
        hazard.reveal = 2.5
    d.pearls = [Pearl(pygame.Vector2(905, 500))]
    d.pearls[0].reveal = 2.5

    d.predator.activate(d.p2.fish.pos)
    d.predator.pos.update(280, 270)
    d.predator.state = "telegraph"
    d.predator.timer = 0.6
    d.predator.hunts = 4
    d.predator.locked_target.update(820, 330)
    d.predator.heading = 0.05
    d.predator_spawned = True
    d.predator_focus = 2
    d.pulses = [SonarPulse(d.p2.fish.pos, 0.42, color=P2_COLOR, accent=P2_ACCENT)]
    d.pulses[0].age = 0.22
    for i in range(8):
        angle = i * math.tau / 12
        d.particles.burst(
            d.p2.fish.pos + pygame.Vector2(math.cos(angle), math.sin(angle)) * 24,
            (255, 198, 118),
            2,
            (8, 45),
            (1.0, 2.2),
            (0.35, 0.75),
        )
    g.draw()
    pygame.image.save(g.canvas, DOCS / "duel.png")
    g._return_to_title()


def capture_result(g: LumenGame) -> None:
    # The gameplay frame is already the blurred backdrop.
    g._last_frame = g.canvas.copy()
    g.score = 6480
    g.health = 3
    g.max_combo = 9
    g.collected = 47
    g.pearls_collected = 2
    g.new_corals = 6
    g._finish_run(True)
    g.result_time = 1.7
    g.anim_time = 3.2
    g.mouse_pos.update(1218, 691)
    g.draw()
    pygame.image.save(g.canvas, DOCS / "result.png")


def main() -> int:
    DOCS.mkdir(parents=True, exist_ok=True)
    game = LumenGame(
        audio_enabled=False,
        save_enabled=False,
        seed=4,
        capture_mode=True,
    )
    capture_title(game)
    # A fresh scene for gameplay so the title's particles don't leak in.
    game._populate_title()
    game.save.data["best_score"] = 5920
    game.reef_specs = list(game.save.reef())
    add_demo_coral(game)
    capture_gameplay(game)
    capture_result(game)
    capture_lesson(game)
    capture_duel(game)
    print(f"Wrote screenshots to {DOCS}")
    pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
