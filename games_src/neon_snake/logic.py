"""霓虹贪吃蛇 · 纯逻辑层（不依赖 pygame，方便单独测试）。

坐标采用网格坐标：(col, row)，左上角是 (0, 0)。
这个文件可以被单元测试直接 import，也可以被别的渲染层复用（比如 pygame / 终端 / 网页）。
"""

from __future__ import annotations

import random
from collections import deque

DIRECTIONS: dict[str, tuple[int, int]] = {
    "up": (0, -1),
    "down": (0, 1),
    "left": (-1, 0),
    "right": (1, 0),
}

OPPOSITE = {"up": "down", "down": "up", "left": "right", "right": "left"}

EVENT_MOVE = "move"
EVENT_EAT = "eat"
EVENT_DIED = "died"
EVENT_WON = "won"


class SnakeGame:
    """一局贪吃蛇的全部规则。

    用法：
        game = SnakeGame()
        game.turn("down")
        event = game.step()      # "move" / "eat" / "died" / "won"
    """

    def __init__(self, cols: int = 24, rows: int = 18, seed: int | None = None) -> None:
        if cols < 6 or rows < 6:
            raise ValueError("棋盘至少要 6x6")
        self.cols = cols
        self.rows = rows
        self._rng = random.Random(seed)
        self.best = 0
        self.reset()

    # ------------------------------------------------------------ 生命周期
    def reset(self) -> None:
        cx, cy = self.cols // 2, self.rows // 2
        self.body: deque[tuple[int, int]] = deque(
            [(cx - 1, cy), (cx, cy), (cx + 1, cy)]  # 头部在右，向右出发
        )
        self.direction = "right"
        self._pending: list[str] = []
        self.score = 0
        self.alive = True
        self.won = False
        self.food = self._spawn_food()

    @property
    def head(self) -> tuple[int, int]:
        return self.body[-1]

    @property
    def occupied(self) -> set[tuple[int, int]]:
        return set(self.body)

    @property
    def length(self) -> int:
        return len(self.body)

    @property
    def level(self) -> int:
        """每吃 4 个升一级，渲染层可以据此加速。"""
        return self.score // 4 + 1

    @property
    def moves_per_second(self) -> float:
        return max(4.0, 9.0 - (self.level - 1) * 0.7)

    # ------------------------------------------------------------ 操作
    def turn(self, direction: str) -> bool:
        """转向。不能 180 度掉头，也不允许同一帧内连转两次反向。

        返回是否真的转成功了。
        """
        if direction not in DIRECTIONS:
            raise ValueError(f"未知方向：{direction}")
        if not self.alive:
            return False
        current = self._pending[-1] if self._pending else self.direction
        if direction == current or direction == OPPOSITE[current]:
            return False
        if len(self._pending) >= 2:
            return False
        self._pending.append(direction)
        return True

    def step(self) -> str:
        """前进一格，返回本步发生的事件。"""
        if not self.alive:
            return EVENT_DIED
        if self._pending:
            self.direction = self._pending.pop(0)

        dx, dy = DIRECTIONS[self.direction]
        hx, hy = self.head
        nx, ny = hx + dx, hy + dy

        if not (0 <= nx < self.cols and 0 <= ny < self.rows):
            self.alive = False
            return EVENT_DIED

        eating = (nx, ny) == self.food
        # 不吃东西时尾巴会让位，所以允许移动到尾巴当前所在的格子
        blocked = self.occupied
        if not eating:
            blocked.discard(self.body[0])

        if (nx, ny) in blocked:
            self.alive = False
            return EVENT_DIED

        self.body.append((nx, ny))
        if not eating:
            self.body.popleft()

        if eating:
            self.score += 1
            if len(self.body) >= self.cols * self.rows:
                self.alive = False
                self.won = True
                return EVENT_WON
            self.food = self._spawn_food()
            return EVENT_EAT
        return EVENT_MOVE

    # ------------------------------------------------------------ 内部
    def _spawn_food(self) -> tuple[int, int]:
        free = [
            (x, y)
            for y in range(self.rows)
            for x in range(self.cols)
            if (x, y) not in self.occupied
        ]
        if not free:
            return (-1, -1)
        return self._rng.choice(free)
