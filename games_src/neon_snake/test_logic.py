"""逻辑层单元测试（不需要安装 pygame）。

    python test_logic.py
"""

from __future__ import annotations

import unittest

from logic import (
    EVENT_DIED,
    EVENT_EAT,
    EVENT_MOVE,
    EVENT_WON,
    SnakeGame,
)


class SnakeGameTests(unittest.TestCase):
    def setUp(self) -> None:
        self.game = SnakeGame(cols=10, rows=8, seed=1)

    def test_initial_state(self):
        self.assertEqual(self.game.length, 3)
        self.assertEqual(self.game.score, 0)
        self.assertTrue(self.game.alive)
        self.assertNotIn(self.game.food, self.game.occupied)
        self.assertEqual(self.game.level, 1)

    def test_move_keeps_length(self):
        head_before = self.game.head
        event = self.game.step()
        self.assertEqual(event, EVENT_MOVE)
        self.assertEqual(self.game.length, 3)
        self.assertNotEqual(self.game.head, head_before)

    def test_turn_rejects_reverse(self):
        self.assertFalse(self.game.turn("left"))  # 初始向右，不能直接向左
        self.assertTrue(self.game.turn("down"))

    def test_turn_applies_on_next_step(self):
        self.game.turn("down")
        before = self.game.head
        self.game.step()
        self.assertEqual(self.game.head, (before[0], before[1] + 1))

    def test_wall_kills(self):
        game = SnakeGame(cols=10, rows=8, seed=2)
        for _ in range(20):
            if game.step() == EVENT_DIED:
                break
        self.assertFalse(game.alive)
        self.assertEqual(game.step(), EVENT_DIED)

    def test_eating_grows_and_scores(self):
        game = SnakeGame(cols=10, rows=8, seed=3)
        game.food = (game.head[0] + 1, game.head[1])
        event = game.step()
        self.assertEqual(event, EVENT_EAT)
        self.assertEqual(game.score, 1)
        self.assertEqual(game.length, 4)

    def test_level_speeds_up(self):
        game = SnakeGame()
        base = game.moves_per_second
        game.score = 8
        self.assertGreater(game.level, 1)
        self.assertLess(game.moves_per_second, base)

    def test_self_collision_dies(self):
        game = SnakeGame(cols=12, rows=12, seed=4)
        # 绕一个 3x3 的圈，直到撞到自己
        sequence = ["down", "left", "up", "right"]
        died = False
        for _ in range(30):
            if sequence:
                game.turn(sequence.pop(0))
            if game.step() == EVENT_DIED:
                died = True
                break
            game.food = (-1, -1)  # 避免中途吃到食物导致长度变化
        self.assertTrue(died)

    def test_win_when_board_full(self):
        game = SnakeGame(cols=6, rows=6, seed=5)
        # 除了 (5, 0) 之外的所有格子都已被蛇占满，头在 (4, 0)，再吃一口就通关
        cells = [(x, y) for y in range(6) for x in range(6) if (x, y) != (5, 0)]
        cells.remove((4, 0))
        cells.append((4, 0))
        game.body.clear()
        game.body.extend(cells)
        game.direction = "right"
        game.food = (5, 0)
        self.assertEqual(game.step(), EVENT_WON)
        self.assertTrue(game.won)

    def test_reset_restores_state(self):
        self.game.step()
        self.game.reset()
        self.assertEqual(self.game.length, 3)
        self.assertEqual(self.game.score, 0)
        self.assertTrue(self.game.alive)

    def test_invalid_direction(self):
        with self.assertRaises(ValueError):
            self.game.turn("diagonal")


if __name__ == "__main__":
    unittest.main(verbosity=2)
