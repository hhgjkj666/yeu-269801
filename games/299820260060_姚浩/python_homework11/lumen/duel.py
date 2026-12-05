"""双生潮汐 / Twin Tides — a local two-player race in the same trench.

Player one uses the mouse exactly like the single-player mode.  Player two
uses WASD (or the arrow keys) and E for sonar.  The two fish share the same
star field, hazards, pearls and Listener, but keep separate score, combo,
health and sonar energy.  The mode is intentionally self-contained so it
cannot alter the single-player save or campaign mechanics.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame

from .config import (
    COMBO_MAX,
    COMBO_WINDOW,
    GAME_H,
    GAME_W,
    MAX_HEALTH,
    MAX_SONAR,
    MOTE_COLORS,
    REVEAL_SECONDS,
    ROSE,
    SONAR_RADIUS,
    TEAL,
)
from .entities import (
    PLAY_BOUNDS,
    FloatingText,
    Mote,
    ParticleSystem,
    Pearl,
    PlayerFish,
    Predator,
    SonarPulse,
    Urchin,
)
from .utils import (
    blit_glow,
    blit_ring,
    clamp,
    draw_pill,
    draw_spaced_text,
    draw_text,
    format_score,
    format_time,
    tint,
)

DUEL_SECONDS = 60.0
DUEL_PREDATOR_TIME = 18.0
P1_COLOR = (103, 240, 219)
P2_COLOR = (255, 188, 108)
P1_ACCENT = (197, 255, 243)
P2_ACCENT = (255, 233, 186)


def _panel(
    target: pygame.Surface,
    rect: pygame.Rect,
    *,
    fill: tuple[int, int, int, int] = (2, 12, 18, 218),
    border: tuple[int, int, int, int] = (73, 139, 140, 80),
    radius: int = 16,
) -> None:
    layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(layer, fill, layer.get_rect(), border_radius=radius)
    pygame.draw.rect(layer, border, layer.get_rect(), width=1, border_radius=radius)
    pygame.draw.line(
        layer,
        (138, 226, 219, 25),
        (radius + 8, 1),
        (rect.width - radius - 8, 1),
        1,
    )
    target.blit(layer, rect.topleft)


@dataclass
class DuelPlayer:
    index: int
    name: str
    short_name: str
    color: tuple[int, int, int]
    fish: PlayerFish
    score: int = 0
    combo: int = 0
    combo_timer: float = 0.0
    max_combo: int = 0
    health: int = MAX_HEALTH
    sonar_energy: float = MAX_SONAR
    sonar_cooldown: float = 0.0
    invulnerable: float = 0.8
    bubble_timer: float = 0.0
    collected: int = 0
    pearls: int = 0

    @property
    def alive(self) -> bool:
        return self.health > 0

    @property
    def accent(self) -> tuple[int, int, int]:
        return P1_ACCENT if self.index == 1 else P2_ACCENT


class DuelMode:
    """The complete local two-player mode."""

    def __init__(self, host) -> None:
        self.host = host
        self.world = host.world
        self.fonts = host.fonts
        self.audio = host.audio
        self.rng = random.Random(host.rng.randrange(1_000_000))

        self.players: list[DuelPlayer] = []
        p1_fish = PlayerFish((GAME_W * 0.36, GAME_H * 0.53))
        p1_fish.heading = 0.0
        p2_fish = PlayerFish((GAME_W * 0.64, GAME_H * 0.53), role_color=P2_COLOR)
        p2_fish.heading = math.pi
        self.p1 = DuelPlayer(1, "1P · 灯尾", "P1", P1_COLOR, p1_fish)
        self.p2 = DuelPlayer(2, "2P · 焰尾", "P2", P2_COLOR, p2_fish)
        self.players = [self.p1, self.p2]

        self.phase = "playing"
        self.time_left = DUEL_SECONDS
        self.result_timer = 0.0
        self.winner: int | None = None
        self.reason = ""
        self.damage_flash = 0.0
        self.sonar_flash = 0.0
        self.particles = ParticleSystem()
        self.floating_texts: list[FloatingText] = []
        self.pulses: list[SonarPulse] = []
        self.motes: list[Mote] = []
        self.urchins: list[Urchin] = []
        self.pearls: list[Pearl] = []
        self.mote_timer = 0.65
        self.urchin_timer = 3.8
        self.pearl_timer = 19.0
        self.predator = Predator()
        self.predator_spawned = False
        self.predator_focus = 1
        self.banner_title = ""
        self.banner_detail = ""
        self.banner_color = TEAL
        self.banner_timer = 0.0
        self.banner_max = 1.0
        self.result_reason = ""

        for _ in range(14):
            self._spawn_mote(initial=True)
        for _ in range(3):
            self._spawn_urchin(initial=True)
        self._spawn_pearl()
        self._show_banner(
            "双生潮汐 · 60 秒",
            "共抢星尘 · 1P 鼠标 / 左键·空格 声呐 · 2P WASD / E 声呐",
            TEAL,
            4.6,
        )
        self.audio.set_ambient_level(0.30)
        self.audio.play("bloom", 0.24)
        pygame.mouse.set_visible(False)

    # ------------------------------------------------------------------
    # Input
    # ------------------------------------------------------------------
    def pause(self) -> None:
        if self.phase == "playing":
            self.phase = "paused"
            self.host.shake = 0.0
            self.audio.set_ambient_level(0.15)

    def resume(self) -> None:
        if self.phase == "paused":
            self.phase = "playing"
            self.audio.set_ambient_level(0.30)

    def handle_key(self, key: int) -> None:
        if self.phase == "paused":
            if key == pygame.K_r:
                self.phase = "playing"
                self._finish_by_time(early=True)
            elif key in (pygame.K_p, pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
                self.resume()
            elif key == pygame.K_q:
                self.host._return_to_title()
            return

        if self.phase == "result":
            if self.result_timer < 0.55:
                return
            if key in (pygame.K_r, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.host._start_duel()
            elif key == pygame.K_ESCAPE:
                self.host._return_to_title()
            return

        if key in (pygame.K_p, pygame.K_ESCAPE):
            self.pause()
        elif key == pygame.K_SPACE:
            self._ping(self.p1)
        elif key == pygame.K_e:
            self._ping(self.p2)

    def handle_click(self, button: int) -> None:
        if self.phase == "paused":
            if button == 1:
                self.resume()
            return
        if self.phase == "result":
            if self.result_timer > 0.65 and button == 1:
                self.host._start_duel()
            return
        if self.phase == "playing" and button in (1, 3):
            self._ping(self.p1)

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update(self, dt: float) -> None:
        t = self.host.anim_time
        if self.phase == "paused":
            return
        if self.phase == "result":
            self.result_timer += dt
            self.particles.update(dt)
            for floater in self.floating_texts:
                floater.update(dt)
            self.floating_texts = [f for f in self.floating_texts if not f.dead]
            self.host.shake = max(0.0, self.host.shake - dt * 28)
            return

        self.time_left = max(0.0, self.time_left - dt)
        self.damage_flash = max(0.0, self.damage_flash - dt * 2.8)
        self.sonar_flash = max(0.0, self.sonar_flash - dt * 3.2)
        self.banner_timer = max(0.0, self.banner_timer - dt)
        self.host.shake = max(0.0, self.host.shake - dt * 29)

        for p in self.players:
            p.invulnerable = max(0.0, p.invulnerable - dt)
            p.sonar_cooldown = max(0.0, p.sonar_cooldown - dt)
            p.sonar_energy = min(MAX_SONAR, p.sonar_energy + dt * 0.12)
            p.bubble_timer = max(0.0, p.bubble_timer - dt)
            if p.combo > 0:
                p.combo_timer -= dt
                if p.combo_timer <= 0:
                    p.combo = 0
                    p.combo_timer = 0.0

        if self.time_left <= 0:
            self._finish_by_time()
            return

        # Player 1: the original cursor-driven fish, with no idle orbit in a
        # competitive match so a stationary hand is a deliberate choice.
        self.p1.fish.update(dt, self.host.mouse_pos, t, 0.0)
        # Player 2: keyboard swimming, same creature, different light.
        keys = pygame.key.get_pressed()
        horizontal = float(
            (keys[pygame.K_d] or keys[pygame.K_RIGHT])
        ) - float((keys[pygame.K_a] or keys[pygame.K_LEFT]))
        vertical = float(
            (keys[pygame.K_s] or keys[pygame.K_DOWN])
        ) - float((keys[pygame.K_w] or keys[pygame.K_UP]))
        self.p2.fish.update_keyboard(dt, pygame.Vector2(horizontal, vertical), t, speed=470.0)

        for p in self.players:
            if p.fish.speed > 185 and p.bubble_timer <= 0:
                p.bubble_timer = 0.11
                direction = pygame.Vector2(
                    math.cos(p.fish.heading), math.sin(p.fish.heading)
                )
                self.particles.trail_bubble(p.fish.pos - direction * 32, p.color)

        self._update_motes(dt, t)
        if self.phase != "playing":
            return
        self._update_urchins(dt)
        if self.phase != "playing":
            return
        self._update_pearls(dt, t)
        if self.phase != "playing":
            return
        self._update_predator(dt, t)
        if self.phase != "playing":
            return
        for pulse in self.pulses:
            pulse.update(dt)
        self.pulses = [p for p in self.pulses if p.alive]
        self.particles.update(dt)
        for floater in self.floating_texts:
            floater.update(dt)
        self.floating_texts = [f for f in self.floating_texts if not f.dead]

    # ------------------------------------------------------------------
    # Spawning
    # ------------------------------------------------------------------
    def _avoid_players(self, pos: pygame.Vector2, distance: float) -> bool:
        return all(pos.distance_to(p.fish.pos) >= distance for p in self.players)

    def _spawn_mote(self, initial: bool = False) -> None:
        for _ in range(40):
            pos = pygame.Vector2(
                self.rng.uniform(PLAY_BOUNDS.left + 58, PLAY_BOUNDS.right - 58),
                self.rng.uniform(PLAY_BOUNDS.top + 26, PLAY_BOUNDS.bottom - 24),
            )
            if not self._avoid_players(pos, 170 if initial else 105):
                continue
            if any(pos.distance_to(mote.pos) < 34 for mote in self.motes):
                continue
            self.motes.append(Mote(pos, self.rng.choice(MOTE_COLORS), self.rng.randrange(1_000_000)))
            return

    def _spawn_urchin(self, initial: bool = False) -> None:
        for _ in range(40):
            pos = pygame.Vector2(
                self.rng.uniform(PLAY_BOUNDS.left + 60, PLAY_BOUNDS.right - 60),
                self.rng.uniform(PLAY_BOUNDS.top + 35, PLAY_BOUNDS.bottom - 20),
            )
            if not self._avoid_players(pos, 220 if initial else 170):
                continue
            if any(pos.distance_to(hazard.pos) < 80 for hazard in self.urchins):
                continue
            self.urchins.append(Urchin(pos, self.rng.randrange(1_000_000)))
            return

    def _spawn_pearl(self) -> None:
        for _ in range(40):
            pos = pygame.Vector2(
                self.rng.uniform(PLAY_BOUNDS.left + 120, PLAY_BOUNDS.right - 120),
                self.rng.uniform(PLAY_BOUNDS.top + 60, PLAY_BOUNDS.bottom - 40),
            )
            if not self._avoid_players(pos, 180):
                continue
            self.pearls.append(Pearl(pos))
            return

    # ------------------------------------------------------------------
    # Pickups
    # ------------------------------------------------------------------
    def _update_motes(self, dt: float, t: float) -> None:
        for mote in self.motes:
            target = min(self.players, key=lambda p: mote.pos.distance_to(p.fish.pos))
            magnet = 110.0 + target.combo * 6.0
            mote.update(dt, t, target.fish.pos, magnet)
        for mote in list(self.motes):
            if not mote.alive:
                continue
            candidates = [
                (mote.pos.distance_to(p.fish.pos), p)
                for p in self.players
                if mote.pos.distance_to(p.fish.pos) < 30
            ]
            if candidates:
                _, winner = min(candidates, key=lambda item: item[0])
                self._collect_mote(winner, mote)
        self.motes = [m for m in self.motes if m.alive]

        self.mote_timer -= dt
        if self.mote_timer <= 0 and len(self.motes) < 21:
            self._spawn_mote()
            self.mote_timer = max(0.42, 0.82 - (DUEL_SECONDS - self.time_left) * 0.005)

    def _collect_mote(self, player: DuelPlayer, mote: Mote) -> None:
        if mote in self.motes:
            self.motes.remove(mote)
        player.combo = min(COMBO_MAX, player.combo + 1)
        player.max_combo = max(player.max_combo, player.combo)
        player.combo_timer = COMBO_WINDOW
        points = 10 * player.combo
        player.score += points
        player.collected += 1
        player.sonar_energy = min(MAX_SONAR, player.sonar_energy + 0.11)
        self.particles.burst(mote.pos, mote.color, 11, (25, 135), (1.2, 3.2), (0.28, 0.75))
        self.particles.burst(mote.pos, player.color, 5, (12, 65), (1.0, 2.2), (0.24, 0.55))
        self.particles.ring(mote.pos, player.color, 40)
        self.floating_texts.append(
            FloatingText(
                f"{player.short_name} +{points}",
                mote.pos + pygame.Vector2(0, -22),
                player.color,
                0.9,
                0.9,
                17,
                True,
            )
        )
        self.audio.play_pickup(player.combo, gain=0.62)

        if player.combo in (5, 9):
            self.particles.ring(player.fish.pos, player.color, 145)
            self.pulses.append(
                SonarPulse(player.fish.pos, 0.45, color=player.color, accent=player.accent)
            )
            for hazard in self.urchins:
                if hazard.pos.distance_to(player.fish.pos) <= 390:
                    hazard.reveal_for(1.8)
            for pearl in self.pearls:
                if pearl.pos.distance_to(player.fish.pos) <= 390:
                    pearl.reveal_for(1.8)
            self.floating_texts.append(
                FloatingText(
                    "连光盛放",
                    player.fish.pos + pygame.Vector2(0, -52),
                    player.color,
                    1.1,
                    1.1,
                    17,
                    True,
                )
            )
            self.audio.play("reward", 0.32)

    def _update_pearls(self, dt: float, t: float) -> None:
        for pearl in self.pearls:
            pearl.update(dt, t)

        self.pearl_timer -= dt
        if self.pearl_timer <= 0 and len(self.pearls) < 2:
            self._spawn_pearl()
            self.pearl_timer = 21.0

        for pearl in list(self.pearls):
            if pearl.reveal <= 0:
                continue
            candidates = [
                (pearl.pos.distance_to(p.fish.pos), p)
                for p in self.players
                if pearl.pos.distance_to(p.fish.pos) < 35
            ]
            if candidates:
                _, winner = min(candidates, key=lambda item: item[0])
                self._collect_pearl(winner, pearl)
                if self.phase != "playing":
                    return

    def _collect_pearl(self, player: DuelPlayer, pearl: Pearl) -> None:
        if pearl in self.pearls:
            self.pearls.remove(pearl)
        player.pearls += 1
        player.combo = min(COMBO_MAX, player.combo + 2)
        player.max_combo = max(player.max_combo, player.combo)
        player.combo_timer = COMBO_WINDOW
        points = 180 * max(3, player.combo)
        player.score += points
        if player.health < MAX_HEALTH:
            player.health += 1
            reward = "灯焰 +1"
        else:
            player.sonar_energy = min(MAX_SONAR, player.sonar_energy + 1.5)
            reward = "声呐 +1.5"
        self.particles.burst(pearl.pos, (255, 221, 148), 24, (35, 210), (1.4, 4.2), (0.45, 1.1))
        self.particles.ring(pearl.pos, player.color, 115)
        self.floating_texts.append(
            FloatingText(
                f"{player.short_name} 珍珠 +{points}",
                pearl.pos + pygame.Vector2(0, -25),
                (255, 238, 184),
                1.4,
                1.4,
                18,
                True,
            )
        )
        self.floating_texts.append(
            FloatingText(reward, pearl.pos + pygame.Vector2(0, 2), player.color, 1.2, 1.2, 15)
        )
        self.pearl_timer = 22.0
        self.audio.play("pearl", 0.42)

    # ------------------------------------------------------------------
    # Hazards and sonar
    # ------------------------------------------------------------------
    def _update_urchins(self, dt: float) -> None:
        self.urchin_timer -= dt
        if self.urchin_timer <= 0 and len(self.urchins) < 13:
            self._spawn_urchin()
            self.urchin_timer = max(2.8, 5.0 - (DUEL_SECONDS - self.time_left) * 0.03)

        for hazard in list(self.urchins):
            hazard.update(dt)
            candidates = [
                (hazard.pos.distance_to(p.fish.pos), p)
                for p in self.players
                if p.invulnerable <= 0 and hazard.pos.distance_to(p.fish.pos) < 37
            ]
            if candidates:
                _, victim = min(candidates, key=lambda item: item[0])
                self.urchins.remove(hazard)
                self.particles.burst(hazard.pos, (172, 112, 218), 20, (40, 175), (1.5, 4.0), (0.35, 0.9))
                self.particles.ring(hazard.pos, victim.color, 60)
                self._hurt(victim, hazard.pos, "撞上暗刺")
                if self.phase != "playing":
                    return

    def _ping(self, player: DuelPlayer) -> None:
        if self.phase != "playing" or player.sonar_cooldown > 0:
            return
        if player.sonar_energy < 1.0:
            self.floating_texts.append(
                FloatingText(
                    "声呐蓄能中",
                    player.fish.pos + pygame.Vector2(0, -42),
                    player.color,
                    0.8,
                    0.8,
                    14,
                )
            )
            return
        player.sonar_energy -= 1.0
        player.sonar_cooldown = 0.26
        self.sonar_flash = 0.35
        self.host.shake = max(self.host.shake, 2.1)
        center = player.fish.pos.copy()
        self.pulses.append(
            SonarPulse(center, 0.86, color=player.color, accent=player.accent)
        )
        for hazard in self.urchins:
            if hazard.pos.distance_to(center) <= SONAR_RADIUS:
                hazard.reveal_for(REVEAL_SECONDS)
        for pearl in self.pearls:
            if pearl.pos.distance_to(center) <= SONAR_RADIUS:
                pearl.reveal_for(REVEAL_SECONDS)
        self.particles.burst(center, player.color, 10, (20, 78), (1.0, 2.5), (0.25, 0.65))
        self.audio.play("sonar", 0.40)

        if self.predator.active:
            result = self.predator.ping(self.predator.pos.distance_to(center))
            if result == "stunned":
                self.floating_texts.append(
                    FloatingText(
                        f"{player.short_name} 震慑倾听者",
                        self.predator.pos + pygame.Vector2(0, -65),
                        P1_COLOR,
                        1.2,
                        1.2,
                        16,
                        True,
                    )
                )
                self.audio.play("bloom", 0.20)
            elif result == "alerted":
                self.floating_texts.append(
                    FloatingText(
                        "它听见了你",
                        self.predator.pos + pygame.Vector2(0, -58),
                        ROSE,
                        1.0,
                        1.0,
                        15,
                    )
                )

    # ------------------------------------------------------------------
    # Predator and damage
    # ------------------------------------------------------------------
    def _target_for_predator(self) -> DuelPlayer:
        if self.p1.score != self.p2.score:
            return self.p1 if self.p1.score > self.p2.score else self.p2
        if self.p1.health != self.p2.health:
            return self.p1 if self.p1.health > self.p2.health else self.p2
        return self.p1

    def _update_predator(self, dt: float, t: float) -> None:
        if not self.predator_spawned and self.time_left <= DUEL_SECONDS - DUEL_PREDATOR_TIME:
            focus = self._target_for_predator()
            self.predator.activate(focus.fish.pos)
            self.predator_spawned = True
            self.predator_focus = focus.index
            self._show_banner(
                "倾听者加入",
                "它会优先追击当前比分领先的一方 · 近处声呐可以震慑它",
                ROSE,
                3.6,
            )
            self.audio.play("alert", 0.42)

        if self.predator.active:
            if self.predator.state not in ("telegraph", "dash"):
                focus = self._target_for_predator()
                self.predator_focus = focus.index
            else:
                focus = self.p1 if self.predator_focus == 1 else self.p2
            event = self.predator.update(dt, t, focus.fish.pos, focus.fish.vel)
            if event == "telegraph":
                self.audio.play("alert", 0.20)
            if self.predator.state == "dash" and not self.predator.hit_done:
                candidates = [
                    (self.predator.pos.distance_to(p.fish.pos), p)
                    for p in self.players
                    if p.invulnerable <= 0
                    and self.predator.pos.distance_to(p.fish.pos) < 59
                ]
                if candidates:
                    _, victim = min(candidates, key=lambda item: item[0])
                    self.predator.bite()
                    self.particles.burst(victim.fish.pos, ROSE, 22, (55, 210), (1.8, 4.5), (0.4, 1.0))
                    self._hurt(victim, self.predator.pos, "被倾听者咬住")

    def _hurt(self, player: DuelPlayer, source: pygame.Vector2, reason: str) -> None:
        if self.phase != "playing" or player.invulnerable > 0 or not player.alive:
            return
        player.health -= 1
        player.invulnerable = 1.55
        player.combo = 0
        player.combo_timer = 0.0
        player.sonar_energy = max(0.0, player.sonar_energy - 0.25)
        player.fish.knock_away(source, 580.0)
        self.damage_flash = 0.85
        self.host.shake = max(self.host.shake, 8.5)
        self.particles.burst(player.fish.pos, player.color, 20, (40, 200), (1.3, 3.6), (0.35, 0.9))
        self.particles.burst(player.fish.pos, ROSE, 10, (30, 120), (1.2, 3.0), (0.3, 0.8))
        self.floating_texts.append(
            FloatingText(
                f"{player.short_name} {reason}",
                player.fish.pos + pygame.Vector2(0, -46),
                player.color,
                1.3,
                1.3,
                17,
                True,
            )
        )
        self.audio.play("hurt", 0.42)
        if player.health <= 0:
            other = self.p2 if player is self.p1 else self.p1
            self._finish(
                other.index,
                f"{player.name} 的灯焰熄灭了",
            )

    # ------------------------------------------------------------------
    # Finish / result
    # ------------------------------------------------------------------
    def _finish(self, winner: int | None, reason: str) -> None:
        if self.phase != "playing":
            return
        self.phase = "result"
        self.result_timer = 0.0
        self.winner = winner
        self.reason = reason
        self.time_left = max(0.0, self.time_left)
        self.host.audio.set_ambient_level(0.12)
        self.audio.play("win", 0.50)
        self.audio.play("bloom", 0.20)
        self._hide_banner()

    def _finish_by_time(self, early: bool = False) -> None:
        def ranking(p: DuelPlayer) -> tuple[int, int, int]:
            return (p.score, p.health, p.collected)

        r1, r2 = ranking(self.p1), ranking(self.p2)
        prefix = "提前结算" if early else "潮汐退去"
        if r1 == r2:
            self._finish(None, f"{prefix} · 比分、灯焰、拾光数量全部相同 · 潮汐判平局")
        elif r1 > r2:
            self._finish(1, f"{prefix} · 1P 比分领先")
        else:
            self._finish(2, f"{prefix} · 2P 比分领先")

    def _show_banner(self, title: str, detail: str, color: tuple[int, int, int], seconds: float) -> None:
        self.banner_title = title
        self.banner_detail = detail
        self.banner_color = color
        self.banner_timer = seconds
        self.banner_max = seconds

    def _hide_banner(self) -> None:
        self.banner_timer = 0.0

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------
    def draw(self, surface: pygame.Surface) -> None:
        t = self.host.anim_time
        self.world.draw(surface)
        for pulse in self.pulses:
            pulse.draw(surface, t)
        for hazard in self.urchins:
            hazard.draw(surface, t, self.p1.fish.pos if self.p1.fish.pos.distance_to(hazard.pos) < self.p2.fish.pos.distance_to(hazard.pos) else self.p2.fish.pos)

        for pearl in self.pearls:
            pearl.draw(surface, t)
        for mote in self.motes:
            mote.draw(surface, t)

        for player in self.players:
            player.fish.draw_trail(surface, t, player.combo)
            if player.index == 2:
                blit_glow(surface, player.fish.pos, 104, player.color, 24)
                blit_ring(surface, player.fish.pos, 45, player.color, 92, 2)
                # A little ember crown distinguishes 2P even when both fish
                # are crossing the same patch of light.
                for i in range(3):
                    angle = t * 1.4 + i * math.tau / 3
                    spark = player.fish.pos + pygame.Vector2(
                        math.cos(angle) * 27, -36 + math.sin(angle) * 7
                    )
                    blit_glow(surface, spark, 6, player.color, 80)
            else:
                blit_ring(surface, player.fish.pos, 34, player.color, 55, 1)
        self.predator.draw(surface, t)
        if self.predator.active:
            self._draw_predator_label(surface)

        for player in self.players:
            player.fish.draw(
                surface,
                t,
                player.combo,
                player.invulnerable > 0,
            )
        for player in self.players:
            self._draw_player_tag(surface, player)

        self.particles.draw(surface)
        for floater in self.floating_texts:
            floater.draw(surface, self.fonts)
        self.world.draw_vignette(surface)

        if self.damage_flash > 0:
            self.host.damage_vignette.set_alpha(int(150 * clamp(self.damage_flash, 0, 1)))
            surface.blit(self.host.damage_vignette, (0, 0))
        self._draw_hud(surface)

        if self.banner_timer > 0 and self.phase == "playing":
            self._draw_banner(surface)
        if self.phase == "paused":
            self._draw_pause(surface)
        elif self.phase == "result":
            self._draw_result(surface)

    def _draw_player_tag(self, surface: pygame.Surface, player: DuelPlayer) -> None:
        x = int(player.fish.pos.x)
        y = int(player.fish.pos.y - 58)
        if y < PLAY_BOUNDS.top + 8:
            y = PLAY_BOUNDS.top + 8
        rect = pygame.Rect(x - 18, y, 36, 18)
        _panel(
            surface,
            rect,
            fill=(3, 14, 18, 178),
            border=(*player.color, 105),
            radius=9,
        )
        draw_text(
            surface,
            player.short_name,
            self.fonts.get(9, bold=True),
            player.color,
            rect.center,
            anchor="center",
            shadow=False,
            alpha=235,
        )

    def _draw_predator_label(self, surface: pygame.Surface) -> None:
        if self.predator.state not in ("telegraph", "dash", "stunned"):
            return
        focus = self.p1 if self.predator_focus == 1 else self.p2
        if self.predator.state == "telegraph":
            text = f"倾听者 · 锁定 {focus.short_name}"
            color = focus.color
        elif self.predator.state == "dash":
            text = f"倾听者 · 冲向 {focus.short_name}"
            color = ROSE
        else:
            text = "倾听者 · 被震慑"
            color = P1_COLOR
        font = self.fonts.get(10, bold=True)
        width = font.size(text)[0] + 24
        rect = pygame.Rect(
            int(self.predator.pos.x - width / 2),
            int(self.predator.pos.y - 80),
            width,
            20,
        )
        _panel(surface, rect, fill=(7, 10, 15, 190), border=(*color, 75), radius=10)
        draw_text(
            surface,
            text,
            font,
            color,
            rect.center,
            anchor="center",
            shadow=False,
            alpha=225,
        )

    # -- HUD ------------------------------------------------------------
    def _draw_player_card(self, surface: pygame.Surface, player: DuelPlayer, rect: pygame.Rect) -> None:
        mirrored = player.index == 2
        accent_fill = (*player.color, 13)
        _panel(
            surface,
            rect,
            fill=(2, 12, 18, 198),
            border=(*player.color, 75),
            radius=16,
        )
        # A soft colour wash inside the card.
        wash = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(wash, accent_fill, wash.get_rect(), border_radius=16)
        surface.blit(wash, rect.topleft)

        x = rect.right - 18 if mirrored else rect.left + 18
        anchor = "topright" if mirrored else "topleft"
        draw_text(
            surface,
            player.name,
            self.fonts.get(12, bold=True),
            player.color,
            (x, rect.y + 10),
            anchor=anchor,
        )
        draw_text(
            surface,
            format_score(player.score),
            self.fonts.get(27, bold=True),
            (236, 255, 249),
            (x, rect.y + 29),
            anchor=anchor,
        )

        # Combo lives on the opposite top corner so the score has room.
        if player.combo > 1:
            combo_x = rect.left + 16 if mirrored else rect.right - 16
            combo_anchor = "topleft" if mirrored else "topright"
            draw_text(
                surface,
                f"×{player.combo}",
                self.fonts.get(14, bold=True),
                player.color,
                (combo_x, rect.y + 12),
                anchor=combo_anchor,
            )
            draw_text(
                surface,
                "连光",
                self.fonts.get(9),
                (113, 153, 153),
                (combo_x, rect.y + 29),
                anchor=combo_anchor,
            )

        # Life + sonar row.
        row_y = rect.y + 91
        life_start = rect.right - 26 if mirrored else rect.left + 24
        sonar_start = rect.left + 142 if mirrored else rect.right - 142
        life_label_x = rect.right - 18 if mirrored else rect.left + 18
        sonar_label_x = rect.left + 138 if mirrored else rect.right - 138
        life_anchor = "topright" if mirrored else "topleft"
        sonar_anchor = "topleft" if mirrored else "topright"
        draw_text(surface, "灯焰", self.fonts.get(9), (104, 146, 146), (life_label_x, rect.y + 73), anchor=life_anchor)
        draw_text(surface, "声呐", self.fonts.get(9), (104, 146, 146), (sonar_label_x, rect.y + 73), anchor=sonar_anchor)

        direction = -1 if mirrored else 1
        for i in range(MAX_HEALTH):
            ix = life_start + direction * (i * 22)
            filled = i < player.health
            life_color = (255, 160, 126) if filled else (40, 58, 58)
            if filled:
                blit_glow(surface, (ix, row_y), 17, life_color, 30)
            # A tiny lantern-heart: two lobes and a tapered point, distinct
            # from the round sonar pips even when both use warm colours.
            pygame.draw.circle(surface, life_color, (ix - 3, row_y - 1), 4)
            pygame.draw.circle(surface, life_color, (ix + 3, row_y - 1), 4)
            pygame.draw.polygon(
                surface,
                life_color,
                [(ix - 7, row_y), (ix + 7, row_y), (ix, row_y + 8)],
            )
            if filled:
                pygame.draw.circle(surface, (255, 245, 206), (ix - 2, row_y - 2), 1)

        sonar_direction = 1 if mirrored else -1
        for i in range(3):
            ix = sonar_start + sonar_direction * (i * 21)
            fraction = clamp(player.sonar_energy - i, 0, 1)
            pygame.draw.circle(surface, (30, 55, 58), (ix, row_y), 7, 1)
            if fraction > 0:
                blit_glow(surface, (ix, row_y), 14, player.color, int(16 + 28 * fraction))
                pygame.draw.circle(surface, player.color, (ix, row_y), max(2, int(5.5 * fraction)))
                if fraction > 0.85:
                    pygame.draw.circle(surface, (229, 255, 246), (ix, row_y), 1)

        if player.health == 1:
            pulse = 0.5 + 0.5 * math.sin(self.host.anim_time * 3.6)
            pygame.draw.rect(
                surface,
                tint((255, 103, 121), 0.35 + pulse * 0.25),
                rect,
                1,
                border_radius=16,
            )

    def _draw_hud(self, surface: pygame.Surface) -> None:
        surface.blit(self.host.top_shade, (0, 0))
        left = pygame.Rect(20, 10, 346, 107)
        right = pygame.Rect(GAME_W - 366, 10, 346, 107)
        self._draw_player_card(surface, self.p1, left)
        self._draw_player_card(surface, self.p2, right)

        center_x = GAME_W // 2
        draw_text(
            surface,
            "双生潮汐 / TWIN TIDES",
            self.fonts.get(10, bold=True),
            (93, 154, 151),
            (center_x, 17),
            anchor="midtop",
        )
        time_color = ROSE if self.time_left <= 10 else (232, 255, 246)
        draw_text(
            surface,
            format_time(self.time_left),
            self.fonts.get(28, bold=True),
            time_color,
            (center_x, 31),
            anchor="midtop",
        )
        bar = pygame.Rect(center_x - 102, 70, 204, 3)
        pygame.draw.rect(surface, (18, 46, 48), bar, border_radius=2)
        fill = int(bar.width * clamp(self.time_left / DUEL_SECONDS, 0, 1))
        if fill > 0:
            pygame.draw.rect(surface, (77, 217, 197) if self.time_left > 10 else ROSE, (bar.x, bar.y, fill, 3), border_radius=2)
        draw_text(
            surface,
            "共享星尘 · 比分取胜" if self.time_left > 10 else "最后 10 秒",
            self.fonts.get(9),
            (80, 121, 122) if self.time_left > 10 else ROSE,
            (center_x, 82),
            anchor="midtop",
        )

        controls = "1P 鼠标 / 左键·空格 声呐    ·    2P WASD / E 声呐    ·    P 暂停    ·    F11 全屏"
        if self.audio.muted:
            controls += "    ·    已静音"
        draw_text(
            surface,
            controls,
            self.fonts.get(11),
            (96, 137, 139),
            (GAME_W / 2, GAME_H - 16),
            anchor="midbottom",
            alpha=180,
        )

    def _draw_banner(self, surface: pygame.Surface) -> None:
        fade_in = clamp((self.banner_max - self.banner_timer) / 0.22, 0, 1)
        fade_out = clamp(self.banner_timer / 0.45, 0, 1)
        alpha = min(fade_in, fade_out)
        if alpha <= 0:
            return
        title_font = self.fonts.get(17, bold=True)
        detail_font = self.fonts.get(12)
        width = max(430, title_font.size(self.banner_title)[0] + 66, detail_font.size(self.banner_detail)[0] + 50)
        height = 56
        rect = pygame.Rect((GAME_W - width) // 2, 130, width, height)
        layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(layer, (2, 12, 17, int(205 * alpha)), layer.get_rect(), border_radius=13)
        pygame.draw.rect(layer, (*self.banner_color, int(98 * alpha)), layer.get_rect(), width=1, border_radius=13)
        surface.blit(layer, rect.topleft)
        draw_text(
            surface,
            self.banner_title,
            title_font,
            self.banner_color,
            (rect.centerx, rect.y + 9),
            anchor="midtop",
            alpha=int(245 * alpha),
        )
        draw_text(
            surface,
            self.banner_detail,
            detail_font,
            (162, 197, 190),
            (rect.centerx, rect.y + 33),
            anchor="midtop",
            alpha=int(205 * alpha),
        )

    def _draw_pause(self, surface: pygame.Surface) -> None:
        dim = pygame.Surface((GAME_W, GAME_H), pygame.SRCALPHA)
        dim.fill((0, 5, 9, 184))
        surface.blit(dim, (0, 0))
        rect = pygame.Rect(230, 120, 820, 480)
        _panel(surface, rect, fill=(2, 13, 18, 242), border=(88, 158, 154, 105), radius=24)
        blit_glow(surface, (GAME_W / 2, 146), 260, (35, 120, 115), 20)
        draw_spaced_text(
            surface,
            "THE TIDE HOLDS ITS BREATH",
            self.fonts.get(10, bold=True),
            (96, 154, 151),
            (GAME_W / 2, 153),
            spacing=3,
            anchor="center",
        )
        draw_text(
            surface,
            "潮汐暂停",
            self.fonts.get(40),
            (228, 255, 246),
            (GAME_W / 2, 173),
            anchor="midtop",
        )
        draw_text(
            surface,
            "1P · 灯尾",
            self.fonts.get(15, bold=True),
            P1_COLOR,
            (286, 267),
        )
        draw_text(surface, "鼠标移动 / 左键·右键·空格 声呐", self.fonts.get(14), (168, 203, 197), (286, 292))
        draw_text(surface, "2P · 焰尾", self.fonts.get(15, bold=True), P2_COLOR, (686, 267))
        draw_text(surface, "WASD / 方向键移动 / E 声呐", self.fonts.get(14), (168, 203, 197), (686, 292))
        pygame.draw.line(surface, (39, 80, 81), (286, 332), (994, 332), 1)
        rows = [
            ("P / ESC", "继续对战"),
            ("R", "提前结算本局"),
            ("Q", "离开对战，返回标题"),
            ("M / F11", "静音 / 全屏"),
        ]
        y = 354
        for key, desc in rows:
            key_text = self.fonts.get(12, bold=True).render(key, True, (185, 232, 218))
            box = pygame.Rect(286, y, key_text.get_width() + 18, key_text.get_height() + 7)
            draw_pill(surface, box, (7, 27, 31, 210), (85, 166, 156, 90), radius=6)
            surface.blit(key_text, (box.x + 9, box.y + 4))
            draw_text(surface, desc, self.fonts.get(14), (163, 198, 192), (box.right + 18, box.centery), anchor="midleft")
            y += 38
        draw_text(
            surface,
            f"1P {format_score(self.p1.score)}   :   {format_score(self.p2.score)} 2P",
            self.fonts.get(15, bold=True),
            (205, 229, 215),
            (GAME_W / 2, 540),
            anchor="center",
        )
        draw_text(
            surface,
            "P / ESC / 点击  继续",
            self.fonts.get(13, bold=True),
            (123, 221, 203),
            (GAME_W / 2, 563),
            anchor="midtop",
        )

    def _draw_result(self, surface: pygame.Surface) -> None:
        dim = pygame.Surface((GAME_W, GAME_H), pygame.SRCALPHA)
        dim.fill((0, 5, 9, 198))
        surface.blit(dim, (0, 0))
        rect = pygame.Rect(170, 54, 940, 610)
        _panel(surface, rect, fill=(2, 13, 18, 242), border=(91, 163, 158, 105), radius=25)
        blit_glow(surface, (GAME_W / 2, 86), 280, (35, 123, 117), 22)

        draw_spaced_text(
            surface,
            "TWIN TIDES / ROUND OVER",
            self.fonts.get(10, bold=True),
            (96, 154, 151),
            (GAME_W / 2, 75),
            spacing=3,
            anchor="center",
        )
        if self.winner is None:
            title = "潮汐平分"
            color = (216, 238, 228)
        else:
            winner = self.p1 if self.winner == 1 else self.p2
            title = f"{winner.name} 胜出"
            color = winner.color
        draw_text(
            surface,
            title,
            self.fonts.get(42),
            color,
            (GAME_W / 2, 96),
            anchor="midtop",
            shadow_offset=(0, 3),
        )
        draw_text(
            surface,
            self.reason,
            self.fonts.get(14),
            (139, 179, 173),
            (GAME_W / 2, 151),
            anchor="midtop",
        )

        card_y = 201
        card_h = 256
        for player, x in ((self.p1, 222), (self.p2, 698)):
            winner_card = self.winner == player.index
            draw_color = player.color if winner_card else (91, 130, 128)
            _panel(
                surface,
                pygame.Rect(x, card_y, 360, card_h),
                fill=(2, 12, 17, 215),
                border=(*draw_color, 125 if winner_card else 60),
                radius=18,
            )
            if winner_card:
                blit_glow(surface, (x + 180, card_y), 160, player.color, 18)
            draw_text(surface, player.name, self.fonts.get(14, bold=True), player.color, (x + 24, card_y + 22))
            draw_text(
                surface,
                format_score(player.score),
                self.fonts.get(38, bold=True),
                (240, 255, 247),
                (x + 22, card_y + 50),
            )
            draw_text(surface, "最终得分", self.fonts.get(9), (84, 127, 128), (x + 24, card_y + 104))
            pygame.draw.line(surface, (35, 66, 67), (x + 24, card_y + 123), (x + 336, card_y + 123), 1)

            stats = [
                ("拾光", f"{player.collected}"),
                ("最高连光", f"×{player.max_combo}"),
                ("回声珍珠", f"{player.pearls}"),
                ("灯焰", f"{player.health}/{MAX_HEALTH}"),
            ]
            for i, (label, value) in enumerate(stats):
                sx = x + 24 + (i % 2) * 166
                sy = card_y + 140 + (i // 2) * 49
                draw_text(surface, label, self.fonts.get(10), (84, 127, 128), (sx, sy))
                draw_text(surface, value, self.fonts.get(19, bold=True), (214, 242, 231), (sx, sy + 14))
            if winner_card:
                badge = pygame.Rect(x + 238, card_y + 19, 96, 22)
                draw_pill(surface, badge, (*player.color, 24), (*player.color, 120), radius=11)
                draw_text(
                    surface,
                    "胜者 / WIN",
                    self.fonts.get(9, bold=True),
                    player.color,
                    badge.center,
                    anchor="center",
                    shadow=False,
                )

        draw_text(
            surface,
            "比分相同则依次比较灯焰与拾光数量",
            self.fonts.get(10),
            (76, 117, 118),
            (GAME_W / 2, 474),
            anchor="midtop",
            alpha=150,
        )
        cta = pygame.Rect(GAME_W / 2 - 214, 504, 428, 43)
        draw_pill(surface, cta, (8, 38, 40, 220), (108, 224, 200, 120), radius=21)
        draw_text(
            surface,
            "再战一局",
            self.fonts.get(16, bold=True),
            (227, 255, 240),
            (cta.centerx - 57, cta.centery),
            anchor="center",
        )
        draw_text(
            surface,
            "R / ENTER / 点击",
            self.fonts.get(10),
            (108, 161, 154),
            (cta.centerx + 105, cta.centery),
            anchor="center",
        )
        draw_text(
            surface,
            "ESC  返回标题",
            self.fonts.get(12),
            (110, 151, 147),
            (GAME_W / 2, 563),
            anchor="midtop",
        )
        draw_text(
            surface,
            "双人模式不写入单人珊瑚存档",
            self.fonts.get(9),
            (66, 105, 107),
            (GAME_W / 2, 612),
            anchor="midtop",
        )
