"""Lumen Drift / 荧渊灯尾 — the complete game and its interface."""

from __future__ import annotations

import asyncio

import math
import random
import time as time_module
from dataclasses import dataclass
import pygame

from .audio import SynthAudio
from .config import (
    CAPTION,
    COMBO_MAX,
    COMBO_WINDOW,
    CORAL,
    CORAL_EVERY,
    FPS,
    GAME_H,
    GAME_W,
    GOLD,
    MAX_HEALTH,
    MAX_SONAR,
    MOTE_COLORS,
    PREDATOR_TIME,
    REVEAL_SECONDS,
    ROSE,
    RUN_SECONDS,
    SONAR_COST,
    SONAR_RADIUS,
    TEAL,
    WHITE,
)
from .duel import DuelMode
from .entities import (
    PLAY_BOUNDS,
    Companion,
    FloatingText,
    Mote,
    ParticleSystem,
    Pearl,
    PlayerFish,
    Predator,
    SonarPulse,
    Urchin,
    combo_accent,
)
from .persistence import SaveStore
from .utils import (
    FontBook,
    blit_glow,
    blit_ring,
    build_top_shade,
    clamp,
    draw_pill,
    draw_spaced_text,
    draw_text,
    ease_out_cubic,
    format_score,
    format_time,
    opaque_surface,
    smoothstep,
    tint,
)
from .world import World, draw_coral_preview

TITLE = "title"
PLAYING = "playing"
PAUSED = "paused"
RESULT = "result"
LESSON = "lesson"
DUEL = "duel"

LESSON_BOUNDS = pygame.Rect(86, 168, GAME_W - 172, 410)
PANEL_FILL = (2, 12, 18, 224)
PANEL_BORDER = (74, 145, 148, 86)
TEXT_MUTED = (123, 158, 167)


@dataclass
class Toast:
    title: str
    detail: str
    color: tuple[int, int, int]
    life: float = 2.8
    max_life: float = 2.8

    def update(self, dt: float) -> None:
        self.life -= dt

    @property
    def dead(self) -> bool:
        return self.life <= 0


def _panel(
    target: pygame.Surface,
    rect: pygame.Rect,
    *,
    fill: tuple[int, int, int, int] = PANEL_FILL,
    border: tuple[int, int, int, int] = PANEL_BORDER,
    radius: int = 18,
) -> None:
    layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(layer, fill, layer.get_rect(), border_radius=radius)
    pygame.draw.rect(layer, border, layer.get_rect(), width=1, border_radius=radius)
    # A breath of reflected light along the top edge.
    pygame.draw.line(
        layer,
        (145, 230, 220, 28),
        (radius + 8, 1),
        (rect.width - radius - 8, 1),
        1,
    )
    target.blit(layer, rect.topleft)


def _keycap(
    target: pygame.Surface,
    text: str,
    font: pygame.font.Font,
    pos: tuple[int, int],
    *,
    accent: tuple[int, int, int] = TEAL,
) -> pygame.Rect:
    rendered = font.render(text, True, (211, 245, 238))
    rect = pygame.Rect(pos[0], pos[1], rendered.get_width() + 18, rendered.get_height() + 8)
    draw_pill(target, rect, (8, 29, 34, 210), (*accent, 95), radius=6)
    target.blit(rendered, (rect.x + 9, rect.y + 4))
    return rect


def _damage_edge(width: int, height: int) -> pygame.Surface:
    """A red rim that never reaches the centre of the play field."""
    sw, sh = 80, 45
    small = pygame.Surface((sw, sh), pygame.SRCALPHA)
    for y in range(sh):
        for x in range(sw):
            edge = min(x, y, sw - 1 - x, sh - 1 - y)
            t = min(1.0, edge / 9.0)
            alpha = int(188 * (1.0 - t) ** 1.7)
            small.set_at((x, y), (151, 27, 45, alpha))
    return pygame.transform.smoothscale(small, (width, height))


class LumenGame:
    def __init__(
        self,
        *,
        audio_enabled: bool = True,
        save_enabled: bool = True,
        seed: int | None = None,
        fullscreen: bool = False,
        capture_mode: bool = False,
    ) -> None:
        pygame.mixer.pre_init(22050, -16, 2, 512)
        pygame.init()
        self.capture_mode = capture_mode
        self.seed = seed
        self.rng = random.Random(seed if seed is not None else time_module.time_ns())
        self.fullscreen = False
        self._windowed_size = self._choose_window_size()
        self.window = self._make_window(fullscreen)
        self.fullscreen = fullscreen
        pygame.display.set_caption(CAPTION)
        try:
            pygame.display.set_icon(self._make_icon())
        except pygame.error:
            pass

        # Use an explicit XRGB target with NO alpha mask.  Do NOT call
        # convert() here: on Cocoa the display format has an alpha mask, a
        # converted canvas can end up with alpha=0 after the background blit,
        # and every later alpha blend turns into colour garbage on the real
        # screen even though the dummy video backend looks perfect.
        self.canvas = opaque_surface(GAME_W, GAME_H)
        self.canvas.fill((2, 6, 12))
        self._last_frame: pygame.Surface | None = None
        self.clock = pygame.time.Clock()
        self.running = True
        self.state = TITLE
        self.anim_time = 0.0
        self.result_time = 0.0
        self.fonts = FontBook()
        self.audio = SynthAudio(enabled=audio_enabled)
        self.save = SaveStore(enabled=save_enabled)
        self.reef_specs = self.save.reef()
        self.world = World(self.reef_specs, seed=4)

        self.mouse_pos = pygame.Vector2(GAME_W * 0.72, GAME_H * 0.48)
        self._last_pointer = self.mouse_pos.copy()
        self.mouse_idle = 0.0
        self._manual_mouse = capture_mode
        self.view_rect = pygame.Rect(0, 0, 1, 1)
        self.view_scale = 1.0
        self._update_viewport()

        self.top_shade = build_top_shade(GAME_W, 120)
        self.title_scrim = self._make_title_scrim()
        # Damage is communicated with a coral-red edge vignette.  The HUD is
        # rendered afterwards, so a hit can never cover the interface with a
        # solid red slab.
        self.damage_vignette = _damage_edge(GAME_W, GAME_H)
        self.teal_flash_surface = pygame.Surface((GAME_W, GAME_H), pygame.SRCALPHA)
        self.teal_flash_surface.fill((87, 234, 214, 255))
        self.black_surface = opaque_surface(GAME_W, GAME_H)
        self.black_surface.fill((0, 2, 6))
        self.result_blur: pygame.Surface | None = None

        # Runtime state (also initialised for the title's living wallpaper).
        self.player = PlayerFish((GAME_W * 0.67, GAME_H * 0.48))
        self.companions = [
            Companion(i, self.player.pos + pygame.Vector2(-20 - i * 8, (i - 2) * 12)) for i in range(5)
        ]
        self.motes: list[Mote] = []
        self.urchins: list[Urchin] = []
        self.pearls: list[Pearl] = []
        self.predator = Predator()
        self.pulses: list[SonarPulse] = []
        self.particles = ParticleSystem()
        self.floating_texts: list[FloatingText] = []
        self.toasts: list[Toast] = []

        self.score = 0
        self.final_score = 0
        self.end_bonus = 0
        self.collected = 0
        self.pearls_collected = 0
        self.combo = 0
        self.max_combo = 0
        self.combo_timer = 0.0
        self.health = MAX_HEALTH
        self.sonar_energy = MAX_SONAR
        self.sonar_cooldown = 0.0
        self.used_sonar = False
        self.invulnerable = 0.0
        self.time_left = RUN_SECONDS
        self.game_time = 0.0
        self.mote_timer = 0.65
        self.urchin_timer = 4.0
        self.pearl_timer = 23.0
        self.bubble_timer = 0.0
        self.echo_pull = 0.0
        self.damage_flash = 0.0
        self.sonar_flash = 0.0
        self.shake = 0.0
        self.fade_alpha = 1.0
        self.predator_spawned = False
        self.predator_first_hint = False
        self.new_corals = 0
        self.collected_since_coral = 0
        self.best_score = self.save.best_score
        self.won = False
        self.is_new_best = False
        self._saved_result = False
        self.title_pulse_timer = 1.0
        self.title_mote_timer = 0.0
        self.menu_time = 0.0
        self._lesson_button_rect: pygame.Rect | None = None
        self._duel_button_rect: pygame.Rect | None = None
        self.duel: DuelMode | None = None

        # Lesson 11 recreation: relative mouse steering, not the main game's
        # absolute "cursor lure".  It is a tiny playable homage to the source
        # article, kept separate so the main game's controls stay intact.
        self.lesson_time = 0.0
        self.lesson_heading_deg = -18.0
        self.lesson_dx = 0.0
        self.lesson_dx_smooth = 0.0
        self.lesson_speed = 0
        self.lesson_move = 0
        self.lesson_last_pressed: tuple[bool, bool, bool] = (False, False, False)
        self.lesson_bubble_timer = 0.0
        self.lesson_edge_hit = False
        self.lesson_fish = PlayerFish((GAME_W * 0.5, GAME_H * 0.48))
        self.lesson_companions = [
            Companion(i, self.lesson_fish.pos + pygame.Vector2(-20 - i * 8, (i - 2) * 12))
            for i in range(5)
        ]

        self._populate_title()
        pygame.mouse.set_visible(False)
        self.audio.start_ambient()
        self.audio.set_ambient_level(0.20)

    # ------------------------------------------------------------------
    # Boot / display
    # ------------------------------------------------------------------
    @staticmethod
    def _choose_window_size() -> tuple[int, int]:
        info = pygame.display.Info()
        width = info.current_w if info.current_w > 0 else GAME_W
        height = info.current_h if info.current_h > 0 else GAME_H
        scale = min(1.0, max(0.55, width * 0.90 / GAME_W), max(0.55, height * 0.86 / GAME_H))
        return max(840, int(GAME_W * scale)), max(472, int(GAME_H * scale))

    def _make_window(self, fullscreen: bool) -> pygame.Surface:
        if fullscreen:
            return pygame.display.set_mode((0, 0), pygame.FULLSCREEN | pygame.DOUBLEBUF)
        return pygame.display.set_mode(self._windowed_size, pygame.RESIZABLE | pygame.DOUBLEBUF)

    @staticmethod
    def _make_icon() -> pygame.Surface:
        icon = pygame.Surface((64, 64), pygame.SRCALPHA)
        blit_glow(icon, (32, 32), 29, (42, 179, 157), 80)
        pygame.draw.ellipse(icon, (8, 32, 38), (7, 24, 50, 26))
        pygame.draw.polygon(icon, (8, 32, 38), [(12, 34), (1, 22), (2, 47)])
        pygame.draw.polygon(icon, (138, 255, 229), [(48, 36), (28, 29), (20, 36), (28, 43)])
        pygame.draw.circle(icon, (232, 255, 247), (43, 34), 2)
        return icon

    def _make_title_scrim(self) -> pygame.Surface:
        surf = pygame.Surface((GAME_W, GAME_H), pygame.SRCALPHA)
        width = 850
        for x in range(width):
            a = int(224 * (1.0 - x / width) ** 1.45)
            pygame.draw.line(surf, (1, 7, 12, a), (x, 0), (x, GAME_H))
        for y in range(GAME_H):
            a = int(150 * smoothstep(560, 720, y))
            if a:
                pygame.draw.line(surf, (0, 4, 8, a), (0, y), (width, y))
        return surf

    def _update_viewport(self) -> None:
        win_w, win_h = self.window.get_size()
        scale = min(win_w / GAME_W, win_h / GAME_H)
        width = max(1, int(GAME_W * scale))
        height = max(1, int(GAME_H * scale))
        self.view_rect = pygame.Rect(
            (win_w - width) // 2, (win_h - height) // 2, width, height
        )
        self.view_scale = scale

    def _window_to_canvas(self, pos: tuple[int, int]) -> pygame.Vector2:
        x = (pos[0] - self.view_rect.left) / max(0.001, self.view_scale)
        y = (pos[1] - self.view_rect.top) / max(0.001, self.view_scale)
        return pygame.Vector2(clamp(x, 0, GAME_W), clamp(y, 0, GAME_H))

    def _poll_pointer(self, dt: float = 1.0 / FPS) -> None:
        if self._manual_mouse:
            return
        if not pygame.display.get_init():
            return
        try:
            pos = self._window_to_canvas(pygame.mouse.get_pos())
        except pygame.error:
            return
        if pos.distance_to(self._last_pointer) > 0.7:
            self.mouse_pos = pos
            self._last_pointer = pos.copy()
            self.mouse_idle = 0.0
        else:
            self.mouse_idle += dt

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------
    async def run(self) -> None:
        while self.running:
            raw_dt = self.clock.tick(FPS) / 1000.0
            dt = min(1.0 / 30.0, max(1.0 / 240.0, raw_dt))
            self._poll_pointer(dt)
            self._handle_events()
            self.update(dt)
            self.draw()
            self._present()
        try:
            pygame.event.set_grab(False)
        except pygame.error:
            pass
        self.audio.stop()
        pygame.quit()

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.VIDEORESIZE and not self.fullscreen:
                width = max(840, event.w)
                height = max(472, event.h)
                self._windowed_size = (width, height)
                self.window = pygame.display.set_mode((width, height), pygame.RESIZABLE | pygame.DOUBLEBUF)
                self._update_viewport()
                if self.state == LESSON:
                    self._grab_lesson_mouse(center=True)
            elif event.type == getattr(pygame, "WINDOWFOCUSLOST", -1):
                if self.state == PLAYING:
                    self.state = PAUSED
                elif self.state == LESSON:
                    self._leave_lesson()
                elif self.state == DUEL and self.duel is not None:
                    self.duel.pause()
            elif event.type == pygame.KEYDOWN:
                self._handle_key(event.key)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.pos:
                    self.mouse_pos = self._window_to_canvas(event.pos)
                    self._last_pointer = self.mouse_pos.copy()
                if event.button in (1, 2, 3):
                    self._handle_click(event.button)

    def _handle_key(self, key: int) -> None:
        if key == pygame.K_F11:
            self._toggle_fullscreen()
            return
        if key == pygame.K_m:
            muted = self.audio.toggle_mute()
            if muted:
                self.toasts = [t for t in self.toasts if t.title != "已静音"]
                self._notify("声音已关闭", "M 重新开启", TEXT_MUTED, 1.8)
            return
        if self.state == TITLE:
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self._start_run()
            elif key == pygame.K_t:
                self._enter_lesson()
            elif key in (pygame.K_2, pygame.K_KP2):
                self._start_duel()
            elif key == pygame.K_ESCAPE:
                self.running = False
        elif self.state == LESSON:
            if key == pygame.K_ESCAPE:
                self._leave_lesson()
        elif self.state == DUEL:
            if self.duel is not None:
                self.duel.handle_key(key)
        elif self.state == PLAYING:
            if key in (pygame.K_ESCAPE, pygame.K_p):
                self.state = PAUSED
            elif key == pygame.K_SPACE:
                self._emit_sonar()
        elif self.state == PAUSED:
            if key in (pygame.K_ESCAPE, pygame.K_p, pygame.K_RETURN, pygame.K_SPACE):
                self.state = PLAYING
            elif key == pygame.K_r:
                self.state = PLAYING
                self._finish_run(won=True)
        elif self.state == RESULT:
            if self.result_time < 0.35:
                return
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_r, pygame.K_SPACE):
                self._start_run()
            elif key == pygame.K_ESCAPE:
                self._return_to_title()

    def _handle_click(self, button: int) -> None:
        if self.state == TITLE:
            if button == 1:
                if self._duel_button_rect and self._duel_button_rect.collidepoint(self.mouse_pos):
                    self._start_duel()
                elif self._lesson_button_rect and self._lesson_button_rect.collidepoint(self.mouse_pos):
                    self._enter_lesson()
                else:
                    self._start_run()
        elif self.state == DUEL:
            if self.duel is not None:
                self.duel.handle_click(button)
        elif self.state == PLAYING:
            if button in (1, 3):
                self._emit_sonar()
        elif self.state == PAUSED:
            if button == 1:
                self.state = PLAYING
        elif self.state == RESULT:
            if self.result_time > 0.75 and button == 1:
                self._start_run()

    def _toggle_fullscreen(self) -> None:
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self._windowed_size = self.window.get_size()
            self.window = self._make_window(True)
        else:
            self.window = pygame.display.set_mode(self._windowed_size, pygame.RESIZABLE | pygame.DOUBLEBUF)
        self._update_viewport()
        pygame.mouse.set_visible(False)
        if self.state == LESSON:
            self._grab_lesson_mouse(center=True)

    def _present(self) -> None:
        win = self.window
        win.fill((1, 4, 8))
        target_rect = self.view_rect.copy()
        if self.shake > 0.2 and self.state in (PLAYING, DUEL):
            # A camera hit-shake must never expose the black letterbox under
            # the enlarged canvas.  Overscan a tiny bit and let the clipping
            # window crop the extra pixels; the viewport stays fully covered.
            offset_x = int(math.sin(self.anim_time * 78.0) * self.shake * self.view_scale)
            offset_y = int(math.cos(self.anim_time * 63.0) * self.shake * 0.7 * self.view_scale)
            margin = int(math.ceil(max(abs(offset_x), abs(offset_y)) + 2))
            render_size = (target_rect.w + margin * 2, target_rect.h + margin * 2)
            scaled = pygame.transform.smoothscale(self.canvas, render_size)
            dest = scaled.get_rect(
                center=(target_rect.centerx + offset_x, target_rect.centery + offset_y)
            )
            win.blit(scaled, dest)
        elif target_rect.size == (GAME_W, GAME_H):
            win.blit(self.canvas, target_rect.topleft)
        else:
            scaled = pygame.transform.smoothscale(self.canvas, target_rect.size)
            win.blit(scaled, target_rect.topleft)
        pygame.display.flip()

    # ------------------------------------------------------------------
    # Scene setup
    # ------------------------------------------------------------------
    def _populate_title(self) -> None:
        self.state = TITLE
        self.menu_time = 0.0
        self._lesson_button_rect = None
        self._duel_button_rect = None
        self.motes = []
        self.urchins = []
        self.pearls = []
        self.predator = Predator()
        self.pulses = []
        self.floating_texts = []
        self.particles.clear()
        self.toasts = []
        self.player = PlayerFish((GAME_W * 0.67, GAME_H * 0.48))
        self.companions = [
            Companion(i, self.player.pos + pygame.Vector2(-20 - i * 8, (i - 2) * 12)) for i in range(5)
        ]
        self.player.trail.clear()
        for i in range(14):
            x = self.rng.uniform(GAME_W * 0.43, GAME_W - 80)
            y = self.rng.uniform(160, 560)
            self.motes.append(Mote(pygame.Vector2(x, y), self.rng.choice(MOTE_COLORS), i))
        self.title_pulse_timer = 1.2
        self.title_mote_timer = 1.0

    # -- original tutorial 11 playground --------------------------------
    def _grab_lesson_mouse(self, *, center: bool = True) -> None:
        """Reproduce the article's mouse capture, but keep an ESC escape."""
        try:
            pygame.event.set_grab(True)
            pygame.mouse.set_visible(False)
            if center:
                pygame.mouse.set_pos(self.view_rect.center)
            pygame.mouse.get_rel()  # discard accumulated movement from the menu
        except pygame.error:
            pass

    def _enter_lesson(self) -> None:
        if self.state != TITLE:
            return
        self.state = LESSON
        self.fade_alpha = 0.0
        self.lesson_time = 0.0
        self.lesson_heading_deg = -18.0
        self.lesson_dx = 0.0
        self.lesson_dx_smooth = 0.0
        self.lesson_speed = 0
        self.lesson_move = 0
        self.lesson_last_pressed = (False, False, False)
        self.lesson_bubble_timer = 0.0
        self.lesson_edge_hit = False
        self.lesson_fish = PlayerFish((GAME_W * 0.50, GAME_H * 0.46))
        self.lesson_fish.heading = math.radians(self.lesson_heading_deg)
        self.lesson_fish.vel.update(0, 0)
        self.lesson_fish.trail.clear()
        self.lesson_companions = [
            Companion(i, self.lesson_fish.pos + pygame.Vector2(-20 - i * 9, (i - 2) * 13))
            for i in range(5)
        ]
        self.motes = []
        for i in range(15):
            self.motes.append(
                Mote(
                    pygame.Vector2(
                        self.rng.uniform(LESSON_BOUNDS.left + 50, LESSON_BOUNDS.right - 50),
                        self.rng.uniform(LESSON_BOUNDS.top + 70, LESSON_BOUNDS.bottom - 35),
                    ),
                    self.rng.choice(MOTE_COLORS),
                    self.rng.randrange(100000),
                )
            )
        self.urchins = []
        self.pearls = []
        self.pulses = []
        self.floating_texts = []
        self.particles.clear()
        self.predator = Predator()
        self._grab_lesson_mouse(center=True)
        self.audio.play("bloom", 0.24)

    def _leave_lesson(self) -> None:
        if self.state != LESSON:
            return
        try:
            pygame.event.set_grab(False)
        except pygame.error:
            pass
        self._populate_title()
        self.menu_time = 1.0
        pygame.mouse.set_visible(False)
        if not self._manual_mouse:
            try:
                self.mouse_pos = self._window_to_canvas(pygame.mouse.get_pos())
                self._last_pointer = self.mouse_pos.copy()
            except pygame.error:
                pass

    def _apply_lesson_input(
        self,
        dt: float,
        mouse_dx: float,
        pressed: tuple[bool, ...] | list[bool],
    ) -> None:
        """Literal mechanics of article 11, with the numbers tuned for 60 fps.

        Horizontal relative mouse motion rotates the sprite.  Holding the left
        button moves forward along its nose, the right button moves backward.
        """
        self.lesson_dx = float(mouse_dx)
        self.lesson_dx_smooth += (clamp(self.lesson_dx, -30, 30) - self.lesson_dx_smooth) * min(1.0, dt * 13.0)

        # The article's "rotation_direction = mouse.get_rel()[0] / 5.0".
        self.lesson_heading_deg = (
            self.lesson_heading_deg + (self.lesson_dx / 5.0) * 360.0 * dt
        ) % 360.0
        heading = math.radians(self.lesson_heading_deg)
        direction = pygame.Vector2(math.cos(heading), math.sin(heading))

        left = bool(pressed[0]) if len(pressed) > 0 else False
        right = bool(pressed[2]) if len(pressed) > 2 else False
        move = 1 if left else 0
        if right:
            move = -1
        self.lesson_move = move
        self.lesson_speed = 300 * move
        self.lesson_last_pressed = (left, bool(pressed[1]) if len(pressed) > 1 else False, right)

        new_pos = self.lesson_fish.pos + direction * (300.0 * move * dt)
        self.lesson_edge_hit = False
        if new_pos.x < LESSON_BOUNDS.left:
            new_pos.x = LESSON_BOUNDS.left
            self.lesson_edge_hit = True
        elif new_pos.x > LESSON_BOUNDS.right:
            new_pos.x = LESSON_BOUNDS.right
            self.lesson_edge_hit = True
        if new_pos.y < LESSON_BOUNDS.top:
            new_pos.y = LESSON_BOUNDS.top
            self.lesson_edge_hit = True
        elif new_pos.y > LESSON_BOUNDS.bottom:
            new_pos.y = LESSON_BOUNDS.bottom
            self.lesson_edge_hit = True
        self.lesson_fish.pos = new_pos
        self.lesson_fish.heading = heading
        self.lesson_fish.vel = direction * self.lesson_speed
        self.lesson_fish.tail_phase += dt * (7.0 + abs(move) * 16.0)

        self.lesson_fish.trail_clock += dt
        if self.lesson_fish.trail_clock >= 0.032:
            self.lesson_fish.trail_clock = 0.0
            self.lesson_fish.trail.append((self.lesson_fish.pos.copy(), self.anim_time))

        if move:
            self.lesson_bubble_timer -= dt
            if self.lesson_bubble_timer <= 0:
                self.lesson_bubble_timer = 0.11
                back = -direction * (26 + abs(move) * 10)
                self.particles.trail_bubble(self.lesson_fish.pos + back, (109, 224, 208))

    def _update_lesson(self, dt: float) -> None:
        self.lesson_time += dt
        try:
            mouse_dx = pygame.mouse.get_rel()[0]
            pressed = pygame.mouse.get_pressed()
        except pygame.error:
            mouse_dx = 0
            pressed = (False, False, False)
        self._apply_lesson_input(dt, mouse_dx, pressed)

        for mote in self.motes:
            mote.update(dt, self.anim_time, self.lesson_fish.pos, 55.0)
        self.motes = [m for m in self.motes if m.alive]
        while len(self.motes) < 12:
            self.motes.append(
                Mote(
                    pygame.Vector2(
                        self.rng.uniform(LESSON_BOUNDS.left + 50, LESSON_BOUNDS.right - 50),
                        self.rng.uniform(LESSON_BOUNDS.top + 60, LESSON_BOUNDS.bottom - 30),
                    ),
                    self.rng.choice(MOTE_COLORS),
                    self.rng.randrange(100000),
                )
            )
        for companion in self.lesson_companions:
            companion.update(dt, self.lesson_fish, self.anim_time)
        self.particles.update(dt)

    def _start_run(self) -> None:
        self.state = PLAYING
        self.anim_time = 0.0
        self.menu_time = 0.0
        self.game_time = 0.0
        self.time_left = RUN_SECONDS
        self.score = 0
        self.final_score = 0
        self.end_bonus = 0
        self.collected = 0
        self.pearls_collected = 0
        self.combo = 0
        self.max_combo = 0
        self.combo_timer = 0.0
        self.health = MAX_HEALTH
        self.sonar_energy = MAX_SONAR
        self.sonar_cooldown = 0.0
        self.used_sonar = False
        self.invulnerable = 0.8
        self.mote_timer = 0.8
        self.urchin_timer = 5.0
        self.pearl_timer = 23.0
        self.bubble_timer = 0.0
        self.echo_pull = 0.0
        self.damage_flash = 0.0
        self.sonar_flash = 0.0
        self.shake = 0.0
        self.fade_alpha = 1.0
        self.predator_spawned = False
        self.predator_first_hint = False
        self.new_corals = 0
        self.collected_since_coral = 0
        self.won = False
        self.is_new_best = False
        self._saved_result = False
        self.result_time = 0.0
        self.result_blur = None
        self.mouse_idle = 0.0
        self.particles.clear()
        self.pulses.clear()
        self.floating_texts.clear()
        self.toasts.clear()
        self.reef_specs = self.save.reef()
        self.world.set_reef(self.reef_specs)
        self.predator = Predator()
        self.urchins = []
        self.pearls = []

        start = pygame.Vector2(GAME_W * 0.51, GAME_H * 0.52)
        self.player = PlayerFish(start)
        self.player.vel = pygame.Vector2(45, -10)
        self.companions = [
            Companion(i, self.player.pos + pygame.Vector2(-20 - i * 10, (i - 2) * 14)) for i in range(5)
        ]
        self.motes = []
        for _ in range(10):
            self._spawn_mote(initial=True)
        for _ in range(2):
            self._spawn_urchin(initial=True)
        self._spawn_pearl()
        self.audio.set_ambient_level(0.28)
        self.audio.play("bloom", 0.28)
        pygame.mouse.set_visible(False)

    def _start_duel(self) -> None:
        self.state = DUEL
        self.anim_time = 0.0
        self.fade_alpha = 1.0
        self.mouse_idle = 0.0
        self.shake = 0.0
        self.duel = DuelMode(self)
        self.audio.set_ambient_level(0.30)
        pygame.mouse.set_visible(False)

    def _return_to_title(self) -> None:
        self.state = TITLE
        self.duel = None
        self.reef_specs = self.save.reef()
        self.world.set_reef(self.reef_specs)
        self._populate_title()
        self.audio.set_ambient_level(0.20)
        self._update_viewport()

    def _finish_run(self, won: bool) -> None:
        if self.state != PLAYING or self._saved_result:
            return
        self._saved_result = True
        self.state = RESULT
        self.won = won
        self.result_time = 0.0
        self.end_bonus = (self.health * 150 if won else 0)
        self.final_score = self.score + self.end_bonus
        self.is_new_best = self.save.record_run(self.final_score, self.max_combo, self.collected)
        self.best_score = self.save.best_score
        self.result_blur = self._make_result_blur()
        self.audio.set_ambient_level(0.10)
        self.audio.play("win" if won else "lose", 0.65)
        self.toasts.clear()
        self.pulses.clear()

    def _make_result_blur(self) -> pygame.Surface | None:
        if self._last_frame is None:
            return None
        small = pygame.transform.smoothscale(self._last_frame, (320, 180))
        blurred = pygame.transform.smoothscale(small, (GAME_W, GAME_H))
        shade = pygame.Surface((GAME_W, GAME_H), pygame.SRCALPHA)
        shade.fill((1, 8, 12, 148))
        blurred.blit(shade, (0, 0))
        return blurred

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update(self, dt: float) -> None:
        self.fade_alpha = max(0.0, self.fade_alpha - dt * 1.9)
        if self.state == PAUSED:
            return
        self.anim_time += dt
        if self.state == RESULT:
            self.result_time += dt
            if self.toasts:
                self.toasts[0].update(dt)
                if self.toasts[0].dead:
                    self.toasts.pop(0)
            self.shake = max(0.0, self.shake - dt * 24)
            return
        self.world.update(dt)
        if self.state == TITLE:
            self.menu_time += dt
            self._update_title(dt)
        elif self.state == PLAYING:
            self._update_play(dt)
        elif self.state == LESSON:
            self._update_lesson(dt)
        elif self.state == DUEL:
            if self.duel is not None:
                self.duel.update(dt)

    def _update_title(self, dt: float) -> None:
        self.player.update(dt, self.mouse_pos, self.anim_time, self.mouse_idle)
        for companion in self.companions:
            companion.update(dt, self.player, self.anim_time)
        magnet = 100 + 16 * math.sin(self.anim_time * 0.7)
        for mote in self.motes:
            mote.update(dt, self.anim_time, self.player.pos, magnet)
        for pulse in self.pulses:
            pulse.update(dt)
        self.pulses = [p for p in self.pulses if p.alive]
        self.particles.update(dt)
        if self.player.speed > 180:
            self.bubble_timer -= dt
            if self.bubble_timer <= 0:
                self.bubble_timer = 0.09
                accent = combo_accent(1)
                self.particles.trail_bubble(
                    self.player.pos - pygame.Vector2(24, 0).rotate(-math.degrees(self.player.heading)),
                    accent,
                )
        self.title_pulse_timer -= dt
        if self.title_pulse_timer <= 0:
            self.title_pulse_timer = 5.9
            self.pulses.append(SonarPulse(self.player.pos, 0.7))
        self.title_mote_timer -= dt
        if self.title_mote_timer <= 0 and len(self.motes) < 18:
            self.title_mote_timer = 1.8
            x = self.rng.uniform(GAME_W * 0.42, GAME_W - 70)
            y = self.rng.uniform(150, 580)
            self.motes.append(Mote(pygame.Vector2(x, y), self.rng.choice(MOTE_COLORS), self.rng.randrange(10000)))
        self.motes = [m for m in self.motes if m.alive][:20]

    def _update_play(self, dt: float) -> None:
        self.game_time += dt
        self.time_left = max(0.0, self.time_left - dt)
        self.sonar_cooldown = max(0.0, self.sonar_cooldown - dt)
        self.invulnerable = max(0.0, self.invulnerable - dt)
        self.damage_flash = max(0.0, self.damage_flash - dt * 2.6)
        self.sonar_flash = max(0.0, self.sonar_flash - dt * 3.2)
        self.shake = max(0.0, self.shake - dt * 29)
        self.sonar_energy = min(MAX_SONAR, self.sonar_energy + dt * 0.115)
        self.echo_pull = max(0.0, self.echo_pull - dt * 1.4)
        if self.combo > 0:
            self.combo_timer -= dt
            if self.combo_timer <= 0:
                self.combo = 0
                self.combo_timer = 0.0

        if self.time_left <= 0:
            self._finish_run(True)
            return

        self.player.update(dt, self.mouse_pos, self.anim_time, self.mouse_idle)
        for companion in self.companions:
            companion.update(dt, self.player, self.anim_time)

        if self.player.speed > 195:
            self.bubble_timer -= dt
            if self.bubble_timer <= 0:
                self.bubble_timer = 0.1
                accent = combo_accent(self.combo)
                back = pygame.Vector2(-24, 0).rotate(-math.degrees(self.player.heading))
                self.particles.trail_bubble(self.player.pos + back, accent)

        magnet = 108.0 + self.combo * 6.0 + 92.0 * self.echo_pull
        for mote in self.motes:
            mote.update(dt, self.anim_time, self.player.pos, magnet)
        for mote in list(self.motes):
            if mote.alive and mote.pos.distance_to(self.player.pos) < 29:
                self._collect_mote(mote)
                if self.state != PLAYING:
                    return
        self.motes = [m for m in self.motes if m.alive]

        self.mote_timer -= dt
        cap = 15 + int(self.game_time // 28)
        if self.mote_timer <= 0 and len(self.motes) < cap:
            self._spawn_mote()
            self.mote_timer = max(0.38, 0.78 - self.game_time * 0.004)

        self.urchin_timer -= dt
        if self.urchin_timer <= 0 and len(self.urchins) < 15:
            self._spawn_urchin()
            self.urchin_timer = max(2.6, 5.2 - self.game_time * 0.026)
        for urchin in self.urchins:
            urchin.update(dt)
            if (
                self.invulnerable <= 0
                and self.state == PLAYING
                and urchin.pos.distance_to(self.player.pos) < 37
            ):
                self.urchins.remove(urchin)
                self.particles.burst(urchin.pos, (172, 112, 218), 22, (40, 180), (1.5, 4.0), (0.4, 1.0))
                self.particles.ring(urchin.pos, (200, 154, 255), 60)
                self._damage(urchin.pos, "撞上暗刺")
                if self.state != PLAYING:
                    return

        self.pearl_timer -= dt
        if self.pearl_timer <= 0 and not self.pearls:
            self._spawn_pearl()
            self.pearl_timer = 25.0
        for pearl in list(self.pearls):
            pearl.update(dt, self.anim_time)
            if pearl.pos.distance_to(self.player.pos) < 35 and pearl.reveal > 0:
                self._collect_pearl(pearl)
                if self.state != PLAYING:
                    return

        # Predator lifecycle.
        if not self.predator_spawned and self.game_time >= PREDATOR_TIME:
            self.predator.activate(self.player.pos)
            self.predator_spawned = True
            self._notify(
                "倾听者苏醒了",
                "红色准星是它的预判；近距离声呐可以震慑它",
                (255, 139, 137),
                4.2,
            )
            self.audio.play("alert", 0.55)
            self.shake = max(self.shake, 2.5)
        if self.predator.active:
            event = self.predator.update(
                dt, self.anim_time, self.player.pos, self.player.vel
            )
            if event == "telegraph":
                self.audio.play("alert", 0.24)
                if not self.predator_first_hint:
                    self.predator_first_hint = True
            if (
                self.predator.state == "dash"
                and not self.predator.hit_done
                and self.invulnerable <= 0
                and self.predator.pos.distance_to(self.player.pos) < 59
            ):
                self.predator.bite()
                self.particles.burst(self.player.pos, (255, 103, 123), 26, (55, 230), (2, 5), (0.45, 1.1))
                self._damage(self.predator.pos, "被倾听者咬住")
                if self.state != PLAYING:
                    return

        for pulse in self.pulses:
            pulse.update(dt)
        self.pulses = [p for p in self.pulses if p.alive]
        self.particles.update(dt)
        for floater in self.floating_texts:
            floater.update(dt)
        self.floating_texts = [f for f in self.floating_texts if not f.dead]
        if self.toasts:
            self.toasts[0].update(dt)
            if self.toasts[0].dead:
                self.toasts.pop(0)


    def _collect_mote(self, mote: Mote) -> None:
        self.motes.remove(mote)
        self.combo = min(COMBO_MAX, self.combo + 1)
        self.max_combo = max(self.max_combo, self.combo)
        self.combo_timer = COMBO_WINDOW
        points = 10 * self.combo
        self.score += points
        self.collected += 1
        self.collected_since_coral += 1
        self.sonar_energy = min(MAX_SONAR, self.sonar_energy + 0.12)
        self.echo_pull = max(self.echo_pull, 0.22)
        accent = combo_accent(self.combo)
        self.particles.burst(mote.pos, mote.color, 12, (25, 130), (1.2, 3.2), (0.3, 0.75))
        self.particles.burst(mote.pos, accent, 6, (12, 70), (1.0, 2.4), (0.25, 0.6))
        self.particles.ring(mote.pos, mote.color, 44)
        self.floating_texts.append(
            FloatingText(f"+{points}", mote.pos + pygame.Vector2(0, -20), mote.color, 0.9, 0.9, 22, self.combo >= 5)
        )
        self.audio.play_pickup(self.combo)
        if self.combo in (5, 9):
            radius = 430 if self.combo == 5 else 560
            self._notify(
                "灯尾盛放" if self.combo == 5 else "满潮之光",
                "附近的暗处被你的连光短暂照亮" if self.combo == 5 else "满潮之光会照穿更远的水域",
                accent,
                2.4,
            )
            self.particles.ring(self.player.pos, accent, 150)
            self.pulses.append(SonarPulse(self.player.pos, 0.58 if self.combo == 5 else 0.8))
            for urchin in self.urchins:
                if urchin.pos.distance_to(self.player.pos) <= radius:
                    urchin.reveal_for(2.2)
            for pearl in self.pearls:
                if pearl.pos.distance_to(self.player.pos) <= radius:
                    pearl.reveal_for(2.2)
            self.shake = max(self.shake, 1.8)
            self.audio.play("reward", 0.64 if self.combo == 5 else 0.72)

        if self.collected_since_coral >= CORAL_EVERY:
            self.collected_since_coral = 0
            self._grow_coral(mote.pos)

    def _collect_pearl(self, pearl: Pearl) -> None:
        if pearl not in self.pearls:
            return
        self.pearls.remove(pearl)
        self.pearls_collected += 1
        self.combo = min(COMBO_MAX, self.combo + 2)
        self.max_combo = max(self.max_combo, self.combo)
        self.combo_timer = COMBO_WINDOW
        points = 180 * max(3, self.combo)
        self.score += points
        if self.health < MAX_HEALTH:
            self.health += 1
            reward = "灯焰 +1"
        else:
            self.sonar_energy = min(MAX_SONAR, self.sonar_energy + 1.5)
            reward = "声呐 +1.5"
        self.particles.burst(pearl.pos, (255, 221, 148), 28, (35, 210), (1.4, 4.5), (0.5, 1.25))
        self.particles.ring(pearl.pos, (255, 231, 176), 120)
        self.floating_texts.append(
            FloatingText(f"回声珍珠  +{points}", pearl.pos + pygame.Vector2(0, -24), (255, 238, 184), 1.5, 1.5, 22, True)
        )
        self.floating_texts.append(
            FloatingText(reward, pearl.pos + pygame.Vector2(0, 3), (255, 211, 157), 1.4, 1.4, 17)
        )
        self.audio.play("pearl", 0.58)
        self.echo_pull = 1.0
        self.sonar_flash = max(self.sonar_flash, 0.24)
        self.pearl_timer = 23.0

    def _grow_coral(self, at: pygame.Vector2) -> None:
        previous = [s.get("x", 0.5) for s in self.reef_specs[-4:]]
        x = self.rng.random()
        for _ in range(8):
            if all(abs(x - old) > 0.035 for old in previous):
                break
            x = self.rng.random()
        spec = {
            "kind": self.rng.choice(["fan", "fan", "tubes", "kelp", "anemone"]),
            "seed": self.rng.randrange(1, 1_000_000),
            "x": round(x, 4),
            "hue": self.rng.randrange(5),
        }
        self.save.add_coral(spec, save_now=True)
        self.reef_specs = self.save.reef()
        self.world.set_reef(self.reef_specs)
        self.new_corals += 1
        accent = self.rng.choice(MOTE_COLORS)
        for i in range(3):
            self.particles.burst(
                pygame.Vector2(60 + x * (GAME_W - 120), 650 - i * 18),
                accent,
                7,
                (10, 50),
                (1.2, 2.6),
                (0.5, 1.2),
            )
        self.floating_texts.append(
            FloatingText(
                "礁盘 +1",
                pygame.Vector2(60 + x * (GAME_W - 120), 608),
                accent,
                1.7,
                1.7,
                18,
            )
        )
        if self.new_corals == 1:
            self._notify("珊瑚礁记住了你", "本局结束时，这束光会留在海底", TEAL, 3.2)
        self.audio.play("bloom", 0.30)

    def _damage(self, source: pygame.Vector2, reason: str) -> None:
        if self.state != PLAYING or self.invulnerable > 0:
            return
        self.health -= 1
        self.invulnerable = 1.7
        self.combo = 0
        self.combo_timer = 0.0
        self.sonar_energy = max(0.0, self.sonar_energy - 0.28)
        self.damage_flash = 0.9
        self.shake = 8.5
        self.player.knock_away(source, 620)
        self.particles.burst(self.player.pos, (255, 111, 137), 25, (50, 220), (1.5, 4.2), (0.35, 0.95))
        self.floating_texts.append(
            FloatingText(reason, self.player.pos + pygame.Vector2(0, -36), (255, 143, 160), 1.4, 1.4, 19)
        )
        self.audio.play("hurt", 0.55)
        if self.health <= 0:
            self._finish_run(False)

    def _emit_sonar(self) -> None:
        if self.state != PLAYING or self.sonar_cooldown > 0:
            return
        if self.sonar_energy < SONAR_COST:
            self.floating_texts.append(
                FloatingText("声呐正在蓄能", self.player.pos + pygame.Vector2(0, -38), (130, 190, 192), 0.9, 0.9, 16)
            )
            return
        self.sonar_energy -= SONAR_COST
        self.sonar_cooldown = 0.3
        self.used_sonar = True
        self.echo_pull = 1.0
        self.sonar_flash = 0.55
        self.shake = max(self.shake, 2.5)
        center = self.player.pos.copy()
        self.pulses.append(SonarPulse(center))
        for companion in self.companions:
            companion.scare()
        for urchin in self.urchins:
            if urchin.pos.distance_to(center) <= SONAR_RADIUS:
                urchin.reveal_for(REVEAL_SECONDS)
        for pearl in self.pearls:
            if pearl.pos.distance_to(center) <= SONAR_RADIUS:
                pearl.reveal_for(REVEAL_SECONDS)
        self.particles.burst(center, (137, 255, 236), 12, (20, 80), (1.0, 2.8), (0.25, 0.7))
        self.audio.play("sonar", 0.55)
        if self.predator.active:
            result = self.predator.ping(self.predator.pos.distance_to(center))
            if result == "stunned":
                self.floating_texts.append(
                    FloatingText("震慑倾听者", self.predator.pos + pygame.Vector2(0, -64), (173, 240, 255), 1.3, 1.3, 19, True)
                )
                self.audio.play("bloom", 0.26)
            elif result == "alerted":
                self.floating_texts.append(
                    FloatingText("它听见了你", self.predator.pos + pygame.Vector2(0, -60), (255, 127, 128), 1.2, 1.2, 17)
                )

    def _quest_hint(self) -> str:
        if self.game_time < 4.8:
            return "移动鼠标 · 灯尾会追随你，停住时会绕着你游动"
        if not self.used_sonar:
            return "左键 / 右键 / 空格 · 回声声呐能照见暗刺与珍珠"
        if self.predator.active and self.predator.state in ("telegraph", "dash"):
            return "红色准星是它的预判 · 转向就能骗过它"
        if 0 < self.time_left < 12:
            return "潮水快退了 · 活着比拾光更重要"
        return ""

    def _notify(self, title: str, detail: str, color: tuple[int, int, int], duration: float = 2.9) -> None:
        if self.toasts and self.toasts[-1].title == title:
            return
        self.toasts.append(Toast(title, detail, color, duration, duration))
        if len(self.toasts) > 3:
            del self.toasts[0]

    # ------------------------------------------------------------------
    # Spawning helpers
    # ------------------------------------------------------------------
    def _spawn_mote(self, initial: bool = False) -> None:
        for _ in range(30):
            pos = pygame.Vector2(
                self.rng.uniform(72, GAME_W - 72),
                self.rng.uniform(PLAY_BOUNDS.top + 20, 575),
            )
            if pos.distance_to(self.player.pos) < (160 if initial else 95):
                continue
            if any(pos.distance_to(other.pos) < 34 for other in self.motes):
                continue
            self.motes.append(
                Mote(pos, self.rng.choice(MOTE_COLORS), self.rng.randrange(1_000_000))
            )
            return

    def _spawn_urchin(self, initial: bool = False) -> None:
        for _ in range(30):
            pos = pygame.Vector2(
                self.rng.uniform(90, GAME_W - 90),
                self.rng.uniform(PLAY_BOUNDS.top + 30, 585),
            )
            if pos.distance_to(self.player.pos) < (210 if initial else 170):
                continue
            if any(pos.distance_to(other.pos) < 78 for other in self.urchins):
                continue
            self.urchins.append(Urchin(pos, self.rng.randrange(1_000_000)))
            return

    def _spawn_pearl(self) -> None:
        for _ in range(30):
            pos = pygame.Vector2(
                self.rng.uniform(150, GAME_W - 150),
                self.rng.uniform(PLAY_BOUNDS.top + 60, 540),
            )
            if pos.distance_to(self.player.pos) < 190:
                continue
            self.pearls.append(Pearl(pos))
            return

    # ------------------------------------------------------------------
    # Draw
    # ------------------------------------------------------------------
    def draw(self) -> None:
        if self.state == RESULT:
            self._draw_result()
            self._draw_cursor()
            self._last_frame = self.canvas.copy()
            return
        if self.state == LESSON:
            self._draw_lesson()
            self._draw_fade()
            self._last_frame = self.canvas.copy()
            return
        if self.state == DUEL and self.duel is not None:
            self.duel.draw(self.canvas)
            self._draw_fade()
            self._draw_cursor()
            self._last_frame = self.canvas.copy()
            return
        self._draw_live_scene()
        if self.state == TITLE:
            self._draw_title()
        elif self.state == PLAYING:
            self._draw_screen_effects()
            self._draw_hud()
            self._draw_toast()
            self._draw_hint()
        elif self.state == PAUSED:
            self._draw_hud()
            self._draw_pause()
        self._draw_fade()
        self._draw_cursor()
        self._last_frame = self.canvas.copy()

    def _draw_live_scene(self) -> None:
        self.world.draw(self.canvas)
        for pulse in self.pulses:
            pulse.draw(self.canvas, self.anim_time)
        if self.state in (PLAYING, PAUSED):
            for urchin in self.urchins:
                urchin.draw(self.canvas, self.anim_time, self.player.pos)
            for pearl in self.pearls:
                pearl.draw(self.canvas, self.anim_time)
            for mote in self.motes:
                mote.draw(self.canvas, self.anim_time)
            self.player.draw_trail(self.canvas, self.anim_time, self.combo)
            for companion in self.companions:
                companion.draw(self.canvas, self.anim_time)
            self.predator.draw(self.canvas, self.anim_time)
            if self.predator.active and self.predator.state in {"telegraph", "dash", "stunned"}:
                if self.predator.state == "telegraph":
                    label, label_color = "倾听者 · 正在预判", (255, 143, 142)
                elif self.predator.state == "dash":
                    label, label_color = "倾听者 · 冲撞", (255, 97, 111)
                else:
                    label, label_color = "倾听者 · 被震慑", (169, 239, 255)
                font = self.fonts.get(11, bold=True)
                label_w = font.size(label)[0] + 24
                label_rect = pygame.Rect(
                    int(self.predator.pos.x - label_w / 2),
                    int(self.predator.pos.y - 78),
                    label_w,
                    21,
                )
                draw_pill(
                    self.canvas,
                    label_rect,
                    (7, 11, 16, 168),
                    (*label_color, 58),
                    radius=10,
                )
                draw_text(
                    self.canvas,
                    label,
                    font,
                    label_color,
                    label_rect.center,
                    anchor="center",
                    alpha=205,
                    shadow=False,
                )
            self.player.draw(self.canvas, self.anim_time, self.combo, self.invulnerable > 0)
        else:
            for mote in self.motes:
                mote.draw(self.canvas, self.anim_time)
            self.player.draw_trail(self.canvas, self.anim_time, 1)
            for companion in self.companions:
                companion.draw(self.canvas, self.anim_time)
            self.player.draw(self.canvas, self.anim_time, 1, False)
        self.particles.draw(self.canvas)
        for floater in self.floating_texts:
            floater.draw(self.canvas, self.fonts)
        self.world.draw_vignette(self.canvas)

    # -- lesson 11 playground ------------------------------------------
    def _draw_lesson(self) -> None:
        self.world.draw(self.canvas)
        bounds = LESSON_BOUNDS
        pygame.draw.rect(self.canvas, (23, 58, 60), bounds, width=1, border_radius=18)
        # Quiet survey marks along the practice pool.
        for x in range(bounds.left + 28, bounds.right - 16, 54):
            pygame.draw.line(self.canvas, (19, 49, 51), (x, bounds.top), (x + 10, bounds.top), 1)
            pygame.draw.line(self.canvas, (19, 49, 51), (x, bounds.bottom), (x + 10, bounds.bottom), 1)
        for y in range(bounds.top + 32, bounds.bottom - 16, 54):
            pygame.draw.line(self.canvas, (19, 49, 51), (bounds.left, y), (bounds.left, y + 10), 1)
            pygame.draw.line(self.canvas, (19, 49, 51), (bounds.right, y), (bounds.right, y + 10), 1)
        for mote in self.motes:
            mote.draw(self.canvas, self.anim_time)

        # A faint compass around the fish visualises relative steering.
        direction = pygame.Vector2(math.cos(self.lesson_fish.heading), math.sin(self.lesson_fish.heading))
        center = self.lesson_fish.pos
        blit_ring(self.canvas, center, 62, (59, 142, 133), 28, 1)
        nose = center + direction * 46
        guide_end = center + direction * 97
        pygame.draw.line(self.canvas, (35, 89, 88), nose, guide_end, 1)
        left = pygame.Vector2(-direction.y, direction.x)
        tip = guide_end
        pygame.draw.lines(
            self.canvas,
            (52, 125, 118),
            False,
            [
                tip - direction * 10 + left * 5,
                tip,
                tip - direction * 10 - left * 5,
            ],
            1,
        )

        self.lesson_fish.draw_trail(self.canvas, self.anim_time, 1)
        for companion in self.lesson_companions:
            companion.draw(self.canvas, self.anim_time)
        self.lesson_fish.draw(self.canvas, self.anim_time, 1, False)
        self.particles.draw(self.canvas)
        self.world.draw_vignette(self.canvas)
        self._draw_lesson_ui()

    def _draw_lesson_ui(self) -> None:
        self.canvas.blit(self.top_shade, (0, 0))
        draw_text(
            self.canvas,
            "LAB 11 / ORIGINAL MECHANICS",
            self.fonts.get(11, bold=True),
            (92, 157, 156),
            (54, 18),
        )
        draw_text(
            self.canvas,
            "鼠标控制精灵",
            self.fonts.get(32),
            (231, 255, 246),
            (50, 36),
        )
        draw_text(
            self.canvas,
            "第 11 课原版机制：横向相对移动转向，左右键沿鱼头游动",
            self.fonts.get(13),
            (125, 166, 162),
            (53, 83),
            alpha=215,
        )
        draw_text(
            self.canvas,
            "系统鼠标已隐藏并锁定 · ESC 释放",
            self.fonts.get(11),
            (87, 128, 128),
            (53, 106),
            alpha=170,
        )

        # Live telemetry from the actual pygame.mouse calls.
        panel = pygame.Rect(GAME_W - 432, 20, 398, 91)
        _panel(self.canvas, panel, fill=(2, 12, 18, 202), border=(62, 120, 123, 70), radius=14)
        col_x = [panel.x + 22, panel.x + 154, panel.x + 276]
        labels = ("get_rel().x", "HEADING", "MOVE")
        for x, label in zip(col_x, labels):
            draw_text(self.canvas, label, self.fonts.get(10, bold=True), (83, 128, 129), (x, panel.y + 14))
        dx_value = f"{int(round(self.lesson_dx)):+05d}" if self.lesson_dx else " 0000"
        dx_color = TEAL if self.lesson_dx >= 0 else ROSE
        draw_text(self.canvas, dx_value, self.fonts.get(20, bold=True), dx_color, (col_x[0], panel.y + 34))
        angle = int(round(self.lesson_heading_deg)) % 360
        draw_text(self.canvas, f"{angle:03d}°", self.fonts.get(20, bold=True), (211, 244, 232), (col_x[1], panel.y + 34))
        if self.lesson_move > 0:
            move_text, move_color = "前进", GOLD
        elif self.lesson_move < 0:
            move_text, move_color = "后退", ROSE
        else:
            move_text, move_color = "待机", (128, 159, 158)
        draw_text(self.canvas, move_text, self.fonts.get(20, bold=True), move_color, (col_x[2], panel.y + 34))
        draw_text(
            self.canvas,
            "MOUSE GRAB  ON  /  SYSTEM CURSOR  OFF",
            self.fonts.get(9),
            (71, 110, 112),
            (panel.x + 22, panel.y + 68),
            alpha=165,
        )
        # Small direction strip shows the smoothed relative input.
        strip = pygame.Rect(panel.right - 130, panel.y + 70, 108, 3)
        pygame.draw.rect(self.canvas, (18, 40, 42), strip, border_radius=2)
        mid = strip.centerx
        pygame.draw.line(self.canvas, (43, 73, 72), (mid, strip.y - 3), (mid, strip.bottom + 3), 1)
        if abs(self.lesson_dx_smooth) > 0.2:
            end_x = int(mid + clamp(self.lesson_dx_smooth / 30.0, -1, 1) * strip.width / 2)
            pygame.draw.line(self.canvas, dx_color, (mid, strip.centery), (end_x, strip.centery), 2)
        for x in (col_x[1] - 17, col_x[2] - 17):
            pygame.draw.line(self.canvas, (29, 58, 58), (x, panel.y + 15), (x, panel.y + 60), 1)

        # The "textbook control strip".
        strip_rect = pygame.Rect(64, 598, 1152, 104)
        _panel(self.canvas, strip_rect, fill=(2, 12, 18, 218), border=(65, 128, 128, 76), radius=16)
        draw_text(
            self.canvas,
            "原版输入 / ARTICLE 11 INPUT",
            self.fonts.get(10, bold=True),
            (83, 128, 129),
            (88, 606),
        )
        key_font = self.fonts.get(13, bold=True)
        controls = [
            ("鼠标横向", "转动鱼头", TEAL, 88),
            ("按住左键", "沿鱼头前进", GOLD, 348),
            ("按住右键", "沿鱼头后退", ROSE, 624),
            ("ESC", "返回标题", TEXT_MUTED, 900),
        ]
        active_flags = [
            abs(self.lesson_dx_smooth) > 0.4,
            self.lesson_last_pressed[0],
            self.lesson_last_pressed[2],
            False,
        ]
        for (key_text, desc, color, x), active in zip(controls, active_flags):
            key_rect = _keycap(self.canvas, key_text, key_font, (x, 625), accent=color)
            if active:
                blit_glow(self.canvas, (key_rect.centerx, key_rect.centery), 42, color, 24)
                pygame.draw.line(
                    self.canvas,
                    color,
                    (key_rect.x + 7, key_rect.bottom - 3),
                    (key_rect.right - 7, key_rect.bottom - 3),
                    1,
                )
            draw_text(
                self.canvas,
                desc,
                self.fonts.get(14, bold=True),
                (178, 213, 205),
                (key_rect.right + 14, key_rect.centery),
                anchor="midleft",
            )
        draw_text(
            self.canvas,
            "相对位移 / 5 -> 鱼头旋转   ·   get_pressed() 左/右键 -> 沿鱼头前进/后退",
            self.fonts.get(12),
            (107, 150, 148),
            (88, 663),
        )
        muted = " · 静音中" if self.audio.muted else ""
        draw_text(
            self.canvas,
            f"鼠标已锁定{muted}  ·  F11 全屏  ·  ESC 释放鼠标并返回",
            self.fonts.get(10),
            (70, 111, 112),
            (1168, 682),
            anchor="bottomright",
            alpha=165,
        )

        # A soft opening instruction above the pool, then it gets out of the
        # way so the demonstration can breathe.
        if self.lesson_time < 8.0:
            fade = 1.0 - smoothstep(5.5, 8.0, self.lesson_time)
            draw_text(
                self.canvas,
                "先横向移动鼠标 · 再按住左键让灯尾前进",
                self.fonts.get(14),
                (178, 227, 215),
                (GAME_W / 2, 143),
                anchor="center",
                alpha=int(180 * fade),
            )

    # -- title ----------------------------------------------------------
    def _draw_title(self) -> None:
        self.canvas.blit(self.title_scrim, (0, 0))
        intro = ease_out_cubic(clamp(self.menu_time * 1.6, 0, 1))
        glow_y = 223
        blit_glow(self.canvas, (280, glow_y), 310, (35, 137, 138), int(22 * intro))

        draw_text(
            self.canvas,
            "PYGAME STUDY  ·  NO. 11",
            self.fonts.get(13, bold=True),
            (109, 164, 167),
            (94, 112 + (1 - intro) * 10),
            alpha=int(210 * intro),
        )
        title_x = 88
        # One consistent CJK family (Hiragino/Microsoft YaHei/Noto) for both
        # the title and the body avoids the Mac-Songti / Windows-Simsun
        # mismatch and the unusually tall line-height of Songti TTC faces.
        title_top = 146
        title_font = self.fonts.get(86)
        title_bottom = title_top + title_font.get_height()
        draw_text(
            self.canvas,
            "荧渊灯尾",
            title_font,
            (234, 255, 248),
            (title_x, title_top + (1 - intro) * 12),
            alpha=int(255 * intro),
            shadow_offset=(0, 4),
        )
        # Keep the rule clear of the glyphs on Windows, where Microsoft YaHei
        # can report a taller line box than Hiragino on macOS.
        line_y = clamp(title_bottom + 30, 262, 282)
        shift = line_y - 262
        pygame.draw.line(self.canvas, (76, 155, 150), (title_x + 2, line_y), (title_x + 148, line_y), 1)
        pygame.draw.line(self.canvas, (231, 201, 137), (title_x + 148, line_y), (title_x + 224, line_y), 1)

        draw_spaced_text(
            self.canvas,
            "LUMEN DRIFT",
            self.fonts.get(20, bold=True),
            (167, 240, 223),
            (title_x + 2, 287 + shift),
            spacing=5,
            alpha=int(235 * intro),
        )
        draw_text(
            self.canvas,
            "拖着一尾光，穿过会倾听的深海。",
            self.fonts.get(23),
            (211, 236, 228),
            (title_x + 2, 326 + shift),
            alpha=int(240 * intro),
        )
        draw_text(
            self.canvas,
            "拾起星尘，别让灯焰熄灭。90 秒后，潮水会带走这一局。",
            self.fonts.get(16),
            (143, 177, 181),
            (title_x + 2, 367 + shift),
            alpha=int(225 * intro),
        )

        features = [
            ("01", "回声声呐", "照亮看不见的暗刺与珍珠；也会惊动暗处的猎手。", TEAL),
            ("02", "连光盛放", "3.8 秒内接续拾光，倍率与灯尾一起层层绽放。", GOLD),
            ("03", "记忆礁盘", "每 7 枚星尘，为海底永久生长一株珊瑚。", ROSE),
        ]
        start_y = 420 + shift
        for index, (number, heading, body, color) in enumerate(features):
            y = start_y + index * 52
            draw_text(
                self.canvas,
                number,
                self.fonts.get(12, bold=True),
                color,
                (title_x + 2, y + 3),
                alpha=int(210 * intro),
            )
            draw_text(
                self.canvas,
                heading,
                self.fonts.get(18, bold=True),
                (215, 247, 238),
                (title_x + 42, y - 3),
                alpha=int(245 * intro),
            )
            draw_text(
                self.canvas,
                body,
                self.fonts.get(15),
                (143, 177, 181),
                (title_x + 139, y),
                alpha=int(225 * intro),
            )
            pygame.draw.line(
                self.canvas,
                (39, 82, 84),
                (title_x + 2, y + 32),
                (title_x + 565, y + 32),
                1,
            )

        pulse = 0.5 + 0.5 * math.sin(self.anim_time * 2.2)
        cta_rect = pygame.Rect(title_x + 2, 604, 272, 48)
        draw_pill(
            self.canvas,
            cta_rect,
            (8, 38, 42, 205),
            (115 + int(pulse * 50), 230, 205, 150),
            radius=24,
        )
        blit_glow(self.canvas, (cta_rect.centerx + 3, cta_rect.centery), 76, (79, 221, 192), int(20 + pulse * 16))
        draw_text(
            self.canvas,
            "单人下潜",
            self.fonts.get(20, bold=True),
            (221, 255, 240),
            (cta_rect.x + 30, cta_rect.centery),
            anchor="midleft",
            alpha=int(245 * intro),
        )
        draw_text(
            self.canvas,
            "CLICK  /  ENTER",
            self.fonts.get(11, bold=True),
            (120, 183, 177),
            (cta_rect.right - 22, cta_rect.centery),
            anchor="midright",
            alpha=int(185 * intro),
        )
        # An animated fish-tail chevron in the CTA.
        tip = cta_rect.x + 18
        pygame.draw.lines(
            self.canvas,
            (143, 247, 222),
            False,
            [(tip, cta_rect.centery - 4), (tip + 5, cta_rect.centery), (tip, cta_rect.centery + 4)],
            1,
        )

        duel_color = (255, 190, 108)
        duel_button = pygame.Rect(cta_rect.right + 16, cta_rect.y + 8, 138, 32)
        self._duel_button_rect = duel_button
        draw_pill(
            self.canvas,
            duel_button,
            (5, 27, 31, 200),
            (*duel_color, int(95 * intro)),
            radius=16,
        )
        duel_key = _keycap(
            self.canvas,
            "2",
            self.fonts.get(11, bold=True),
            (duel_button.x + 8, duel_button.y + 5),
            accent=duel_color,
        )
        draw_text(
            self.canvas,
            "双人潮汐",
            self.fonts.get(12),
            (235, 205, 163),
            (duel_key.right + 8, duel_key.centery),
            anchor="midleft",
            alpha=int(215 * intro),
        )

        lesson_button = pygame.Rect(duel_button.right + 10, cta_rect.y + 8, 126, 32)
        self._lesson_button_rect = lesson_button
        draw_pill(
            self.canvas,
            lesson_button,
            (5, 27, 31, 200),
            (79, 151, 146, int(92 * intro)),
            radius=16,
        )
        t_key = _keycap(
            self.canvas,
            "T",
            self.fonts.get(11, bold=True),
            (lesson_button.x + 8, lesson_button.y + 5),
            accent=(91, 190, 177),
        )
        draw_text(
            self.canvas,
            "第11课原版",
            self.fonts.get(12),
            (153, 202, 193),
            (t_key.right + 7, t_key.centery),
            anchor="midleft",
            alpha=int(205 * intro),
        )

        draw_text(
            self.canvas,
            "移动鼠标 · 左键/空格 声呐 · P 暂停 · M 静音 · F11 全屏",
            self.fonts.get(14),
            (123, 160, 164),
            (title_x + 2, 673),
            alpha=int(215 * intro),
        )
        draw_text(
            self.canvas,
            "声音与画面均由代码实时生成 · 无需任何外部素材",
            self.fonts.get(13),
            (95, 133, 138),
            (title_x + 2, 697),
            alpha=int(195 * intro),
        )

        # Best record, top right, with a quiet oceanographic label.
        best_x = GAME_W - 58
        draw_text(
            self.canvas,
            "最佳拾光 / BEST",
            self.fonts.get(12, bold=True),
            (116, 160, 163),
            (best_x, 38),
            anchor="topright",
            alpha=int(205 * intro),
        )
        draw_text(
            self.canvas,
            format_score(self.save.best_score),
            self.fonts.get(32, bold=True),
            (237, 216, 164),
            (best_x, 54),
            anchor="topright",
            alpha=int(245 * intro),
        )
        draw_text(
            self.canvas,
            f"礁盘 {len(self.reef_specs)} 株珊瑚",
            self.fonts.get(13),
            (124, 162, 163),
            (best_x, 96),
            anchor="topright",
            alpha=int(200 * intro),
        )
        if self.audio.muted:
            draw_text(
                self.canvas,
                "静音中 · M 开启声音",
                self.fonts.get(12),
                (128, 156, 157),
                (best_x, 121),
                anchor="topright",
                alpha=int(170 * intro),
            )

        # A few tiny drifting light specks around the title.
        for i in range(5):
            a = self.anim_time * 0.3 + i * 1.6
            x = 790 + math.cos(a) * (105 + i * 27)
            y = 230 + math.sin(a * 1.3) * (80 + i * 12)
            blit_glow(self.canvas, (x, y), 4, (133, 235, 217), 22)

    # -- HUD ------------------------------------------------------------
    def _draw_hud(self) -> None:
        self.canvas.blit(self.top_shade, (0, 0))
        # Score.
        draw_text(
            self.canvas,
            "拾光 / SCORE",
            self.fonts.get(11, bold=True),
            (101, 148, 149),
            (33, 21),
        )
        draw_text(
            self.canvas,
            format_score(self.score),
            self.fonts.get(34, bold=True),
            (229, 255, 246),
            (30, 35),
            shadow_offset=(0, 2),
        )
        if self.combo > 1:
            combo_color = combo_accent(self.combo)
            pill = pygame.Rect(32, 82, 158, 28)
            draw_pill(self.canvas, pill, (3, 22, 25, 190), (*combo_color, 95), radius=14)
            blit_glow(self.canvas, (pill.x + 15, pill.centery), 25, combo_color, 28)
            draw_text(
                self.canvas,
                f"连光  ×{self.combo}",
                self.fonts.get(14, bold=True),
                combo_color,
                (pill.x + 13, pill.centery),
                anchor="midleft",
            )
            bar_rect = pygame.Rect(pill.right - 55, pill.centery - 2, 42, 3)
            pygame.draw.rect(self.canvas, (15, 42, 44), bar_rect, border_radius=2)
            fill_w = int(bar_rect.width * clamp(self.combo_timer / COMBO_WINDOW, 0, 1))
            if fill_w > 0:
                pygame.draw.rect(self.canvas, combo_color, (bar_rect.x, bar_rect.y, fill_w, 3), border_radius=2)

        # Tide clock.
        time_color = WHITE
        if self.time_left <= 15:
            time_color = GOLD if int(self.anim_time * 3) % 2 == 0 else (255, 182, 159)
        draw_text(
            self.canvas,
            "潮汐 / TIDE",
            self.fonts.get(11, bold=True),
            (101, 148, 149),
            (GAME_W / 2, 21),
            anchor="midtop",
        )
        draw_text(
            self.canvas,
            format_time(self.time_left),
            self.fonts.get(28, bold=True),
            time_color,
            (GAME_W / 2, 35),
            anchor="midtop",
        )
        bar = pygame.Rect(GAME_W // 2 - 130, 73, 260, 3)
        pygame.draw.rect(self.canvas, (20, 47, 49), bar, border_radius=2)
        ratio = clamp(self.time_left / RUN_SECONDS, 0, 1)
        if ratio > 0:
            fill = bar.width * ratio
            pygame.draw.rect(self.canvas, (73, 196, 173) if self.time_left > 15 else GOLD, (bar.x, bar.y, int(fill), 3), border_radius=2)
            blit_glow(self.canvas, (bar.x + fill, bar.centery), 15, (88, 237, 203), 42)
        draw_text(
            self.canvas,
            f"最佳 {format_score(self.best_score)}",
            self.fonts.get(11),
            (85, 126, 127),
            (GAME_W / 2, 87),
            anchor="midtop",
        )

        # Lantern lives.
        health_left = GAME_W - 326
        draw_text(
            self.canvas,
            "灯焰 / LIVES",
            self.fonts.get(11, bold=True),
            (101, 148, 149),
            (health_left, 21),
        )
        for i in range(MAX_HEALTH):
            x = health_left + 13 + i * 31
            y = 62
            filled = i < self.health
            if filled:
                if self.health == 1:
                    pulse = 0.5 + 0.5 * math.sin(self.anim_time * 3.8)
                    blit_glow(self.canvas, (x, y), 27 + pulse * 10, CORAL, int(25 + pulse * 30))
                blit_glow(self.canvas, (x, y), 22, (255, 166, 105), 42)
                color = (255, 210, 139)
            else:
                color = (45, 67, 67)
            pygame.draw.circle(self.canvas, color, (x, y), 8, 2 if not filled else 0)
            if filled:
                pygame.draw.circle(self.canvas, (255, 239, 185), (x - 2, y - 2), 2)
                pygame.draw.polygon(
                    self.canvas,
                    (255, 192, 118),
                    [(x + 1, y - 15), (x + 6, y - 6), (x - 4, y - 7)],
                )

        # Sonar bubbles.
        sonar_left = GAME_W - 172
        draw_text(
            self.canvas,
            "声呐 / ECHO",
            self.fonts.get(11, bold=True),
            (101, 148, 149),
            (sonar_left, 21),
        )
        for i in range(3):
            x = sonar_left + 13 + i * 31
            y = 62
            fraction = clamp(self.sonar_energy - i, 0, 1)
            pygame.draw.circle(self.canvas, (34, 66, 70), (x, y), 9, 1)
            if fraction > 0:
                radius = max(2, int(8 * fraction))
                blit_glow(self.canvas, (x, y), 18, (80, 231, 213), int(25 + 40 * fraction))
                pygame.draw.circle(self.canvas, (116, 242, 222), (x, y), radius)
                pygame.draw.circle(self.canvas, (224, 255, 246), (x - 2, y - 2), 1)
        draw_text(
            self.canvas,
            "SPACE / 左键",
            self.fonts.get(9),
            (72, 111, 113),
            (sonar_left + 111, 88),
            anchor="topright",
        )

        # Controls, always available in the lower corner.
        mute_label = "M 恢复声音" if self.audio.muted else "M 静音"
        draw_text(
            self.canvas,
            f"鼠标移动  ·  左键 / 空格 声呐  ·  P 暂停  ·  {mute_label}  ·  F11 全屏",
            self.fonts.get(11),
            (82, 124, 126),
            (GAME_W - 28, GAME_H - 21),
            anchor="bottomright",
            alpha=150,
        )

    def _draw_hint(self) -> None:
        hint = self._quest_hint()
        if not hint:
            return
        font = self.fonts.get(15)
        width = font.size(hint)[0] + 44
        rect = pygame.Rect((GAME_W - width) // 2, GAME_H - 85, width, 34)
        fade = smoothstep(0, 0.6, self.game_time) * (0.7 + 0.3 * math.sin(self.anim_time * 2.0))
        layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(layer, (2, 13, 18, int(168 * min(1, fade + 0.4))), layer.get_rect(), border_radius=17)
        pygame.draw.rect(layer, (56, 116, 118, int(90 * min(1, fade + 0.3))), layer.get_rect(), width=1, border_radius=17)
        self.canvas.blit(layer, rect.topleft)
        draw_text(
            self.canvas,
            hint,
            font,
            (184, 224, 216),
            rect.center,
            anchor="center",
            alpha=205,
        )

    def _draw_toast(self) -> None:
        if not self.toasts:
            return
        toast = self.toasts[0]
        fade_in = clamp((toast.max_life - toast.life) / 0.22, 0, 1)
        fade_out = clamp(toast.life / 0.45, 0, 1)
        alpha = min(fade_in, fade_out)
        if alpha <= 0:
            return
        title_font = self.fonts.get(18, bold=True)
        detail_font = self.fonts.get(13)
        detail_w = detail_font.size(toast.detail)[0] if toast.detail else 0
        width = max(title_font.size(toast.title)[0] + 66, detail_w + 66, 280)
        height = 60 if toast.detail else 44
        rect = pygame.Rect((GAME_W - width) // 2, 148, width, height)
        layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(layer, (3, 13, 18, int(204 * alpha)), layer.get_rect(), border_radius=14)
        pygame.draw.rect(layer, (*toast.color, int(88 * alpha)), layer.get_rect(), width=1, border_radius=14)
        pygame.draw.rect(layer, (*toast.color, int(170 * alpha)), (0, 0, 2, height), border_radius=2)
        self.canvas.blit(layer, rect.topleft)
        blit_glow(self.canvas, (rect.x + 21, rect.centery), 20, toast.color, int(40 * alpha))
        draw_text(
            self.canvas,
            toast.title,
            title_font,
            toast.color,
            (rect.x + 38, rect.y + (13 if toast.detail else 12)),
            alpha=int(245 * alpha),
        )
        if toast.detail:
            draw_text(
                self.canvas,
                toast.detail,
                detail_font,
                (161, 197, 191),
                (rect.x + 38, rect.y + 35),
                alpha=int(200 * alpha),
            )

    def _draw_screen_effects(self) -> None:
        # Only the frame edges react to damage.  The centre and the HUD stay
        # crisp so the player never loses the interface during a collision.
        if self.damage_flash > 0:
            self.damage_vignette.set_alpha(int(190 * clamp(self.damage_flash, 0, 1)))
            self.canvas.blit(self.damage_vignette, (0, 0))
        if self.sonar_flash > 0:
            self.teal_flash_surface.set_alpha(int(10 * clamp(self.sonar_flash / 0.55, 0, 1)))
            self.canvas.blit(self.teal_flash_surface, (0, 0))

    def _draw_fade(self) -> None:
        if self.fade_alpha > 0.01:
            self.black_surface.set_alpha(int(255 * self.fade_alpha))
            self.canvas.blit(self.black_surface, (0, 0))

    # -- paused ---------------------------------------------------------
    def _draw_pause(self) -> None:
        dim = pygame.Surface((GAME_W, GAME_H), pygame.SRCALPHA)
        dim.fill((0, 5, 9, 174))
        self.canvas.blit(dim, (0, 0))
        rect = pygame.Rect(270, 138, 740, 470)
        _panel(self.canvas, rect, fill=(2, 13, 18, 240), border=(87, 161, 157, 100), radius=22)
        blit_glow(self.canvas, (GAME_W / 2, 174), 210, (31, 121, 118), 24)
        draw_spaced_text(
            self.canvas,
            "THE TIDE HOLDS ITS BREATH",
            self.fonts.get(11, bold=True),
            (98, 158, 155),
            (GAME_W / 2, 189),
            spacing=3,
            anchor="center",
        )
        draw_text(
            self.canvas,
            "暂停",
            self.fonts.get(46),
            (229, 255, 246),
            (GAME_W / 2, 210),
            anchor="midtop",
        )
        draw_text(
            self.canvas,
            "深渊也在等你。",
            self.fonts.get(17),
            (135, 178, 175),
            (GAME_W / 2, 273),
            anchor="midtop",
        )
        pygame.draw.line(self.canvas, (45, 89, 89), (325, 311), (955, 311), 1)

        rows = [
            ("鼠标移动", "让灯尾追随；静止时会绕指巡游"),
            ("左键 / 右键 / SPACE", "回声声呐：显形暗刺与珍珠，或震慑倾听者"),
            ("P / ESC", "继续下潜"),
            ("M", "静音 / 恢复声音"),
            ("F11", "全屏演示"),
        ]
        y = 335
        for keys, desc in rows:
            key_font = self.fonts.get(13, bold=True)
            keycap = _keycap(self.canvas, keys, key_font, (342, y), accent=(93, 205, 187))
            draw_text(
                self.canvas,
                desc,
                self.fonts.get(15),
                (168, 204, 197),
                (keycap.right + 20, y + keycap.height / 2),
                anchor="midleft",
            )
            y += 42
        draw_text(
            self.canvas,
            f"拾光 {format_score(self.score)}     潮汐 {format_time(self.time_left)}     连光 ×{max(1, self.combo)}",
            self.fonts.get(15, bold=True),
            (204, 224, 209),
            (GAME_W / 2, 534),
            anchor="center",
        )
        draw_text(
            self.canvas,
            "P / ESC / 点击  继续",
            self.fonts.get(14, bold=True),
            (121, 217, 199),
            (GAME_W / 2 - 78, 565),
            anchor="midtop",
        )
        draw_text(
            self.canvas,
            "R  提前返航并结算",
            self.fonts.get(12),
            (121, 166, 160),
            (GAME_W / 2 + 126, 568),
            anchor="midtop",
        )

    # -- result ---------------------------------------------------------
    def _draw_result(self) -> None:
        if self.result_blur is not None:
            self.canvas.blit(self.result_blur, (0, 0))
        else:
            self.world.draw(self.canvas)
            self.world.draw_vignette(self.canvas)
            overlay = pygame.Surface((GAME_W, GAME_H), pygame.SRCALPHA)
            overlay.fill((0, 5, 9, 185))
            self.canvas.blit(overlay, (0, 0))

        rect = pygame.Rect(210, 58, 860, 600)
        _panel(self.canvas, rect, fill=(2, 13, 18, 236), border=(91, 165, 160, 102), radius=26)
        blit_glow(self.canvas, (GAME_W / 2, 90), 280, (32, 127, 120), 26)
        won = self.won
        title = "潮汐已退" if won else "灯尾沉入深渊"
        subtitle = "你在黑暗里留下了一整片会发光的花园。" if won else "深渊记住了你的光。再来一次，把灯尾带回去。"
        draw_spaced_text(
            self.canvas,
            "EXPEDITION COMPLETE" if won else "THE DARK KEPT ITS SECRET",
            self.fonts.get(11, bold=True),
            (98, 158, 155),
            (GAME_W / 2, 103),
            spacing=3,
            anchor="center",
        )
        draw_text(
            self.canvas,
            title,
            self.fonts.get(44),
            (231, 255, 245),
            (GAME_W / 2, 124),
            anchor="midtop",
        )
        draw_text(
            self.canvas,
            subtitle,
            self.fonts.get(16),
            (143, 181, 176),
            (GAME_W / 2, 187),
            anchor="midtop",
        )

        # Main score and best.
        score_label = "本次拾光" if won else "最终拾光"
        draw_text(
            self.canvas,
            score_label,
            self.fonts.get(12, bold=True),
            (102, 155, 152),
            (390, 227),
            anchor="topright",
        )
        draw_text(
            self.canvas,
            format_score(self.final_score),
            self.fonts.get(40, bold=True),
            (240, 220, 166),
            (390, 246),
            anchor="topright",
        )
        if self.end_bonus:
            draw_text(
                self.canvas,
                f"含灯焰守护奖励 +{self.end_bonus}",
                self.fonts.get(12),
                (131, 171, 159),
                (390, 302),
                anchor="topright",
                alpha=185,
            )
        draw_text(
            self.canvas,
            "最佳拾光",
            self.fonts.get(12, bold=True),
            (102, 155, 152),
            (950, 232),
            anchor="topleft",
        )
        draw_text(
            self.canvas,
            format_score(self.best_score),
            self.fonts.get(27, bold=True),
            (204, 232, 218),
            (950, 252),
            anchor="topleft",
        )
        if self.is_new_best:
            badge = pygame.Rect(950, 290, 102, 24)
            draw_pill(self.canvas, badge, (*GOLD, 24), (*GOLD, 100), radius=12)
            draw_text(
                self.canvas,
                "新纪录 / NEW",
                self.fonts.get(10, bold=True),
                GOLD,
                badge.center,
                anchor="center",
            )

        pygame.draw.line(self.canvas, (42, 82, 82), (270, 335), (1010, 335), 1)

        stats = [
            ("星尘", f"{self.collected}"),
            ("最高连光", f"×{max(1, self.max_combo)}"),
            ("回声珍珠", f"{self.pearls_collected}"),
            ("新珊瑚", f"+{self.new_corals}"),
        ]
        for i, (label, value) in enumerate(stats):
            x = 300 + i * 228
            draw_text(self.canvas, label, self.fonts.get(11, bold=True), (96, 146, 144), (x, 353))
            draw_text(self.canvas, value, self.fonts.get(20, bold=True), (214, 245, 231), (x, 371))

        garden = self.reef_specs
        draw_text(
            self.canvas,
            f"你的礁盘 · {len(garden)} 株珊瑚",
            self.fonts.get(14, bold=True),
            (195, 229, 218),
            (280, 421),
        )
        draw_text(
            self.canvas,
            "跨局保存 / 下次打开仍在生长",
            self.fonts.get(11),
            (91, 134, 135),
            (1000, 423),
            anchor="topright",
        )
        preview_rect = pygame.Rect(280, 445, 720, 96)
        draw_coral_preview(self.canvas, garden, preview_rect)
        if not garden:
            draw_text(
                self.canvas,
                "收集 7 枚星尘，第一株珊瑚就会在这里醒来。",
                self.fonts.get(13),
                (87, 127, 126),
                preview_rect.center,
                anchor="center",
            )

        cta = pygame.Rect(GAME_W / 2 - 198, 567, 396, 42)
        draw_pill(self.canvas, cta, (8, 38, 41, 208), (109, 228, 203, 122), radius=21)
        draw_text(
            self.canvas,
            "再潜一次",
            self.fonts.get(17, bold=True),
            (219, 255, 239),
            (cta.centerx - 44, cta.centery),
            anchor="center",
        )
        draw_text(
            self.canvas,
            "R / ENTER / 点击",
            self.fonts.get(11),
            (107, 159, 153),
            (cta.centerx + 93, cta.centery),
            anchor="center",
        )
        draw_text(
            self.canvas,
            "ESC  回到海面",
            self.fonts.get(13),
            (111, 155, 151),
            (GAME_W / 2, 621),
            anchor="midtop",
        )
        draw_text(
            self.canvas,
            f"第 {self.save.runs} 次下潜  ·  累计拾光 {format_score(self.save.total_lumens)}",
            self.fonts.get(11),
            (71, 113, 113),
            (GAME_W / 2, 641),
            anchor="midtop",
        )

    # -- cursor ---------------------------------------------------------
    def _draw_cursor(self) -> None:
        x, y = self.mouse_pos
        pulse = 0.5 + 0.5 * math.sin(self.anim_time * 3.2)
        color = combo_accent(self.combo) if self.state == PLAYING else (144, 247, 226)
        blit_glow(self.canvas, (x, y), 17 + pulse * 3, color, 46)
        pygame.draw.circle(self.canvas, (219, 255, 245), (int(x), int(y)), 2)
        radius = 9 + pulse * 1.5
        blit_ring(self.canvas, (x, y), radius, color, 105, 1)
        for i in range(4):
            a = math.pi / 2 * i + self.anim_time * 0.22
            inner = pygame.Vector2(math.cos(a), math.sin(a)) * (radius + 3)
            outer = pygame.Vector2(math.cos(a), math.sin(a)) * (radius + 6)
            pygame.draw.line(
                self.canvas,
                tint(color, 0.72),
                (x + inner.x, y + inner.y),
                (x + outer.x, y + outer.y),
                1,
            )
