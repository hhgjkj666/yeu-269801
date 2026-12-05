"""Headless smoke tests for Lumen Drift.

Run from the project root:
    python -m unittest discover -s tests -v

The tests use SDL's dummy video/audio backends, so they do not open a window
or write into your real save file.
"""

from __future__ import annotations

import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

from lumen.entities import Mote, PLAY_BOUNDS, Predator  # noqa: E402
from lumen.game import DUEL, LESSON, PAUSED, PLAYING, RESULT, TITLE, LumenGame  # noqa: E402
from lumen.persistence import SaveStore  # noqa: E402


class LumenGameTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.game = LumenGame(
            audio_enabled=False,
            save_enabled=False,
            seed=2026,
            capture_mode=True,
        )

    @classmethod
    def tearDownClass(cls) -> None:
        pygame.quit()

    def test_01_title_draws_and_starts(self) -> None:
        game = self.game
        game.draw()
        self.assertEqual(game.canvas.get_size(), (1280, 720))
        self.assertIn(game.state, {TITLE, PLAYING})
        if game.state == TITLE:
            game._start_run()
        self.assertEqual(game.state, PLAYING)
        self.assertGreaterEqual(len(game.reef_specs), 1)
        self.assertEqual(game.health, 3)

    def test_02_play_update_and_draw(self) -> None:
        game = self.game
        game.fade_alpha = 0.0
        game.invulnerable = 5.0
        for i in range(360):
            game.mouse_pos.update(
                640 + 300 * math.sin(i / 37),
                360 + 130 * math.sin(i / 53),
            )
            game.mouse_idle = 0.0
            if i == 100:
                game.sonar_energy = 3.0
                game._emit_sonar()
            game.update(1 / 60)
            if i % 90 == 0:
                game.draw()
        self.assertEqual(game.state, PLAYING)
        self.assertGreater(game.game_time, 5.0)
        self.assertGreater(game.sonar_energy, 0.0)
        self.assertTrue(all(-200 < m.pos.x < 1480 for m in game.motes))

    def test_03_sonar_reveals_and_stuns(self) -> None:
        game = self.game
        game.state = PLAYING
        game.sonar_energy = 3.0
        game.sonar_cooldown = 0.0
        game.player.pos.update(640, 380)
        game.urchins = []
        game.pearls = []
        from lumen.entities import Urchin

        hazard = Urchin(game.player.pos + pygame.Vector2(150, 0), 44)
        game.urchins = [hazard]
        game.predator.active = True
        game.predator.pos = game.player.pos + pygame.Vector2(130, 20)
        game.predator.state = "stalk"
        game.predator.timer = 2.0
        game._emit_sonar()
        self.assertGreater(hazard.reveal, 2.0)
        self.assertAlmostEqual(game.sonar_energy, 2.0, places=2)
        self.assertEqual(game.predator.state, "stunned")

    def test_04_pause_result_and_restart(self) -> None:
        game = self.game
        game.state = PLAYING
        game._handle_key(pygame.K_p)
        self.assertEqual(game.state, PAUSED)
        game.draw()
        game._handle_key(pygame.K_p)
        self.assertEqual(game.state, PLAYING)
        game.health = 1
        game.invulnerable = 0.0
        game.state = PLAYING
        game._damage(pygame.Vector2(0, 0), "test")
        self.assertEqual(game.state, RESULT)
        game.draw()
        game.update(0.5)
        game._handle_key(pygame.K_ESCAPE)
        self.assertEqual(game.state, TITLE)
        game.draw()

    def test_05_player_stays_in_play_bounds(self) -> None:
        game = self.game
        game._start_run()
        game.invulnerable = 999
        game.mouse_pos.update(1, 1)
        for _ in range(240):
            game.mouse_idle = 0
            game.update(1 / 60)
        self.assertGreaterEqual(game.player.pos.x, PLAY_BOUNDS.left - 0.01)
        self.assertLessEqual(game.player.pos.x, PLAY_BOUNDS.right + 0.01)
        self.assertGreaterEqual(game.player.pos.y, PLAY_BOUNDS.top - 0.01)
        self.assertLessEqual(game.player.pos.y, PLAY_BOUNDS.bottom + 0.01)

    def test_06_lesson_11_original_mouse_mechanics(self) -> None:
        game = self.game
        game.state = TITLE
        game._populate_title()
        game.draw()
        self.assertIsNotNone(game._lesson_button_rect)
        game.mouse_pos = pygame.Vector2(game._lesson_button_rect.center)
        game._handle_click(1)
        self.assertEqual(game.state, LESSON)
        game.draw()

        start_heading = game.lesson_heading_deg
        start_pos = game.lesson_fish.pos.copy()
        game._apply_lesson_input(1 / 60, 100, (True, False, False))
        self.assertNotAlmostEqual(game.lesson_heading_deg, start_heading)
        self.assertGreater(game.lesson_fish.pos.distance_to(start_pos), 0.1)
        self.assertEqual(game.lesson_move, 1)
        self.assertEqual(game.lesson_speed, 300)

        game._handle_key(pygame.K_ESCAPE)
        self.assertEqual(game.state, TITLE)
        game.draw()

    def test_07_damage_effect_never_covers_the_interface(self) -> None:
        game = self.game
        game._start_run()
        game.fade_alpha = 0.0
        game.state = PLAYING
        game.damage_flash = 0.9
        game.health = 2
        game.invulnerable = 4.0
        game.draw()
        # The red flash is a rim only: the play-field centre is transparent,
        # while the edge still carries the hit feedback.
        vignette = game.damage_vignette
        self.assertEqual(vignette.get_at((game.canvas.get_width() // 2, game.canvas.get_height() // 2)).a, 0)
        self.assertGreater(vignette.get_at((1, game.canvas.get_height() // 2)).a, 0)

    def test_08_render_target_is_explicitly_opaque(self) -> None:
        # macOS Cocoa display formats carry an alpha mask.  A plain
        # convert() canvas inherited it and turned transparent after the
        # background blit, corrupting the real window.  Keep this regression
        # guard: the XRGB canvas must have no alpha mask.
        game = self.game
        self.assertEqual(game.canvas.get_masks()[3], 0)
        game._start_run()
        game.fade_alpha = 0.0
        game.draw()
        self.assertEqual(game.canvas.get_at((8, 8))[3], 255)

    def test_09_predator_learns_and_dashes(self) -> None:
        predator = Predator()
        player_pos = pygame.Vector2(600, 360)
        player_vel = pygame.Vector2(300, 0)
        predator.activate(player_pos)
        states = set()
        predator.pos = player_pos + pygame.Vector2(-130, 0)
        for i in range(600):
            event = predator.update(1 / 60, i / 60, player_pos, player_vel)
            states.add(predator.state)
            if predator.state == "telegraph" and event == "telegraph":
                self.assertGreater(predator.locked_target.x, player_pos.x)
            if predator.state == "dash":
                break
        self.assertIn("telegraph", states)
        self.assertIn("dash", states)
        self.assertGreater(predator.hunts, 0)


    def test_10_duel_mode_flow(self) -> None:
        game = self.game
        game.state = TITLE
        game._populate_title()
        game.draw()
        self.assertIsNotNone(game._duel_button_rect)
        game.mouse_pos = pygame.Vector2(game._duel_button_rect.center)
        game._handle_click(1)
        self.assertEqual(game.state, DUEL)
        self.assertIsNotNone(game.duel)
        self.assertEqual(len(game.duel.players), 2)
        game.fade_alpha = 0.0
        game.duel.phase = "playing"
        game.draw()

        # Keyboard locomotion and separate sonar are available to 2P.
        start = game.duel.p2.fish.pos.copy()
        game.duel.p2.fish.update_keyboard(1 / 60, pygame.Vector2(1, 0), game.anim_time)
        self.assertGreater(game.duel.p2.fish.pos.distance_to(start), 0.0)
        energy = game.duel.p2.sonar_energy
        game.duel._ping(game.duel.p2)
        self.assertLess(game.duel.p2.sonar_energy, energy)
        self.assertTrue(game.duel.pulses)

        # Pause and early finish flow stays inside the duel mode.
        game.duel.pause()
        self.assertEqual(game.duel.phase, "paused")
        game.draw()
        game.duel.p2.score = 400
        game.duel.p1.score = 50
        game.duel.handle_key(pygame.K_r)
        self.assertEqual(game.duel.phase, "result")
        self.assertEqual(game.duel.winner, 2)
        game.draw()
        for _ in range(45):
            game.update(1 / 60)
        game.duel.handle_key(pygame.K_r)
        self.assertEqual(game.state, DUEL)
        self.assertEqual(game.duel.phase, "playing")

        # Pause -> Q returns to the title cleanly.
        game.duel.pause()
        game.duel.handle_key(pygame.K_q)
        self.assertEqual(game.state, TITLE)
        self.assertIsNone(game.duel)
        game.draw()


class SaveStoreTest(unittest.TestCase):
    def test_save_roundtrip_and_best(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "garden.json"
            store = SaveStore(enabled=True, path=path)
            self.assertGreaterEqual(len(store.reef()), 1)
            store.add_coral({"kind": "fan", "seed": 9, "x": 0.4, "hue": 2})
            new_best = store.record_run(1234, 6, 22)
            self.assertTrue(new_best)
            loaded = SaveStore(enabled=True, path=path)
            self.assertEqual(loaded.best_score, 1234)
            self.assertEqual(loaded.best_combo, 6)
            self.assertEqual(loaded.total_lumens, 22)
            self.assertEqual(len(loaded.reef()), len(store.reef()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
