"""Procedural sound design: no .wav/.ogg assets, only maths.

The game is meant to be carried on a USB stick between a Mac and a Windows
demo machine, so every sound is generated at startup with the standard
library.
"""

from __future__ import annotations

import math
from array import array

import pygame

from .utils import clamp


class SynthAudio:
    def __init__(self, enabled: bool = True) -> None:
        self.ok = False
        self.muted = False
        self.rate = 22050
        self.channels = 2
        self.ambient_channel: pygame.mixer.Channel | None = None
        self.pickups: list[pygame.mixer.Sound] = []
        self.sfx: dict[str, pygame.mixer.Sound] = {}
        if not enabled:
            return
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
            init = pygame.mixer.get_init()
            if init is None:
                return
            self.rate, _, self.channels = init
            pygame.mixer.set_num_channels(16)
            pygame.mixer.set_reserved(1)
            self._build_all()
            self.ok = True
        except (pygame.error, OSError, ValueError) as exc:
            print(f"[Lumen] Audio disabled: {exc}")
            self.ok = False

    # ------------------------------------------------------------------
    # Synthesis helpers
    # ------------------------------------------------------------------
    def _sound_from_mono(self, samples: array) -> pygame.mixer.Sound:
        if self.channels == 2:
            stereo = array("h")
            for sample in samples:
                stereo.append(sample)
                stereo.append(sample)
            return pygame.mixer.Sound(buffer=stereo.tobytes())
        return pygame.mixer.Sound(buffer=samples.tobytes())

    def _build(
        self,
        duration: float,
        fn,
        volume: float = 1.0,
        echo: tuple[float, float] | None = None,
    ) -> pygame.mixer.Sound:
        count = max(1, int(self.rate * duration))
        samples = array("h")
        for i in range(count):
            t = i / self.rate
            value = clamp(fn(t, i / max(1, count - 1)), -1.0, 1.0) * volume
            samples.append(int(value * 32767))
        if echo is not None:
            samples = self._add_echo(samples, *echo)
        return self._sound_from_mono(samples)

    def _add_echo(self, samples: array, delay: float, feedback: float) -> array:
        """A small mono echo makes the reward chimes feel rounder."""
        offset = max(1, int(delay * self.rate))
        out = array("h", samples)
        for i in range(offset, len(out)):
            mixed = out[i] + int(out[i - offset] * feedback)
            out[i] = 32767 if mixed > 32767 else -32768 if mixed < -32768 else mixed
        return out

    @staticmethod
    def _env(t: float, attack: float, decay: float) -> float:
        a = min(1.0, t / attack) if attack > 0 else 1.0
        return a * math.exp(-decay * t)

    # ------------------------------------------------------------------
    # The instruments
    # ------------------------------------------------------------------
    def _build_all(self) -> None:
        # A soft, slow aquarium suite rather than a continuous bass drone.
        # Four airy A-major-family chords, a music-box melody and a gentle
        # high shimmer make a 16 second loop.  It is intentionally quiet; the
        # dopamine hits live in the pickup ladder and the combo flourish.
        chords = [
            (110.00, 164.81, 220.00, 277.18),
            (92.50, 138.59, 185.00, 220.00),
            (146.83, 220.00, 277.18, 329.63),
            (82.41, 164.81, 246.94, 329.63),
        ]
        melody = [
            (0.8, 659.25),
            (2.5, 880.00),
            (4.7, 554.37),
            (6.4, 739.99),
            (8.9, 587.33),
            (10.8, 880.00),
            (12.4, 659.25),
            (14.2, 493.88),
        ]

        def ambient(t: float, _progress: float) -> float:
            section = min(3, int(t // 4.0))
            local = t % 4.0
            # Each chord breathes in and out.  No click at section edges.
            env = min(1.0, local / 0.75) * min(1.0, (4.0 - local) / 0.75)
            env = env * env * (3.0 - 2.0 * env)
            pad = 0.0
            for index, freq in enumerate(chords[section]):
                lfo = 0.72 + 0.28 * math.sin(math.tau * 0.055 * t + index * 1.3)
                pad += math.sin(math.tau * freq * t + index * 0.55) * 0.023 * lfo
                pad += math.sin(math.tau * freq * 2.003 * t + index) * 0.0028 * lfo
            # A music-box note every couple of seconds, sparse and high.
            for start_t, freq in melody:
                local_note = t - start_t
                if local_note > 0:
                    note_env = (1.0 - math.exp(-45.0 * local_note)) * math.exp(-2.4 * local_note)
                    pad += math.sin(math.tau * freq * local_note) * note_env * 0.020
                    pad += math.sin(math.tau * freq * 2.003 * local_note) * note_env * 0.0045
            # Air and a slow heartbeat of light.
            air = math.sin(math.tau * 1318.51 * t + math.sin(math.tau * 0.05 * t)) * 0.0028
            breath = 0.8 + 0.2 * math.sin(math.tau * 0.0625 * t)
            seam = min(1.0, t / 0.45) * min(1.0, (16.0 - t) / 0.45)
            return (pad * env * breath + air) * seam

        ambient_sound = self._build(16.0, ambient)
        ambient_sound.set_volume(0.8)
        self.sfx["ambient"] = ambient_sound

        # A-major pentatonic: consonant with the ambient music, bright without
        # becoming shrill.  Each successive combo step climbs one note.
        pentatonic = [440.00, 493.88, 554.37, 659.25, 739.99, 880.00, 987.77, 1108.73, 1318.51]
        for index, freq in enumerate(pentatonic):
            def pluck(t: float, _p: float, f: float = freq, bright: float = index / 8) -> float:
                attack = min(1.0, t / 0.006)
                env = attack * math.exp(-5.4 * t)
                fundamental = math.sin(math.tau * f * t) * 0.060
                warm_octave = math.sin(math.tau * f * 2.0 * t + 0.15) * (0.013 + bright * 0.008)
                shimmer = math.sin(math.tau * f * 4.0 * t) * math.exp(-9.0 * t) * (0.006 + bright * 0.005)
                return (fundamental + warm_octave + shimmer) * env

            self.pickups.append(self._build(0.50, pluck, echo=(0.13, 0.20)))

        # The "dopamine" flourish when the combo reaches x5 / x9.
        def reward(t: float, _p: float) -> float:
            notes = [440.00, 554.37, 659.25, 880.00, 1108.73]
            value = math.sin(math.tau * 110.0 * t) * self._env(t, 0.035, 1.2) * 0.024
            for i, freq in enumerate(notes):
                local = t - i * 0.085
                if local > 0:
                    value += math.sin(math.tau * freq * local) * self._env(local, 0.004, 2.6) * 0.038
                    value += math.sin(math.tau * freq * 2.0 * local) * self._env(local, 0.004, 3.8) * 0.010
            return value

        self.sfx["reward"] = self._build(1.6, reward, echo=(0.16, 0.22))

        def pearl(t: float, _p: float) -> float:
            notes = [880.00, 1108.73, 1318.51, 1760.00]
            value = 0.0
            for i, freq in enumerate(notes):
                local = t - i * 0.075
                if local > 0:
                    value += math.sin(math.tau * freq * local) * self._env(local, 0.005, 3.1) * 0.040
                    value += math.sin(math.tau * freq * 2.0 * local) * self._env(local, 0.005, 4.2) * 0.006
            return value

        self.sfx["pearl"] = self._build(1.15, pearl, echo=(0.14, 0.18))

        def sonar(t: float, _p: float) -> float:
            def ping(local: float) -> float:
                if local <= 0:
                    return 0.0
                env = (1.0 - math.exp(-55.0 * local)) * math.exp(-2.5 * local)
                tone = math.sin(math.tau * 740.0 * local) * 0.040
                body = math.sin(math.tau * 370.0 * local) * 0.024
                return (tone + body) * env

            echo = ping(t) + ping(t - 0.12) * 0.34 + ping(t - 0.26) * 0.16
            return echo

        self.sfx["sonar"] = self._build(1.0, sonar)

        def hurt(t: float, _p: float) -> float:
            env = self._env(t, 0.004, 6.5)
            low = math.sin(math.tau * (120 - 50 * t) * t) * 0.16
            body = math.sin(math.tau * 191 * t + math.sin(t * 28) * 1.5) * 0.045
            return (low + body) * env

        self.sfx["hurt"] = self._build(0.42, hurt)

        def alert(t: float, _p: float) -> float:
            env = self._env(t, 0.025, 2.4)
            return (
                math.sin(math.tau * 110.0 * t) * 0.10
                + math.sin(math.tau * 164.81 * t) * 0.045
                + math.sin(math.tau * 146.83 * t) * (0.5 + 0.5 * math.sin(math.tau * 5.0 * t)) * 0.028
            ) * env

        self.sfx["alert"] = self._build(0.9, alert)

        def bloom(t: float, _p: float) -> float:
            env = (1.0 - math.exp(-22.0 * t)) * math.exp(-2.8 * t)
            chord = (
                math.sin(math.tau * 220.00 * t) * 0.032
                + math.sin(math.tau * 277.18 * t) * 0.024
                + math.sin(math.tau * 329.63 * t) * 0.020
                + math.sin(math.tau * 440.00 * t) * 0.010
            )
            return chord * env

        self.sfx["bloom"] = self._build(1.0, bloom, echo=(0.18, 0.20))

        def win(t: float, _p: float) -> float:
            notes = [440.0, 554.37, 659.25, 880.0, 1108.73]
            value = 0.0
            for i, freq in enumerate(notes):
                local = t - i * 0.17
                if local > 0:
                    value += (
                        math.sin(math.tau * freq * local)
                        + 0.16 * math.sin(math.tau * freq * 2.0 * local)
                    ) * self._env(local, 0.01, 1.4) * 0.038
            return value

        self.sfx["win"] = self._build(2.3, win, echo=(0.17, 0.22))

        def lose(t: float, _p: float) -> float:
            env = self._env(t, 0.02, 1.1)
            freq = 146.83 - t * 22.0
            return (
                math.sin(math.tau * freq * t) * 0.075
                + math.sin(math.tau * (freq * 1.5) * t) * 0.030
                + math.sin(math.tau * 110.0 * t) * 0.035
            ) * env

        self.sfx["lose"] = self._build(2.0, lose, echo=(0.20, 0.18))

    # ------------------------------------------------------------------
    # Playback
    # ------------------------------------------------------------------
    def start_ambient(self) -> None:
        if not self.ok:
            return
        try:
            if self.ambient_channel is None:
                self.ambient_channel = pygame.mixer.Channel(0)
            if not self.ambient_channel.get_busy():
                self.ambient_channel.play(self.sfx["ambient"], loops=-1)
                self.ambient_channel.set_volume(0.20)
        except pygame.error:
            self.ok = False

    def play(self, name: str, gain: float = 1.0) -> None:
        if not self.ok or self.muted:
            return
        sound = self.sfx.get(name)
        if sound is None:
            return
        try:
            channel = pygame.mixer.find_channel(True)
            if channel is not None:
                channel.set_volume(clamp(gain, 0, 1))
                channel.play(sound)
        except pygame.error:
            pass

    def play_pickup(self, combo: int, gain: float = 1.0) -> None:
        if not self.ok or self.muted or not self.pickups:
            return
        index = min(len(self.pickups) - 1, max(0, combo - 1))
        try:
            channel = pygame.mixer.find_channel(True)
            if channel:
                channel.set_volume(clamp(0.44 * gain, 0.0, 1.0))
                channel.play(self.pickups[index])
        except pygame.error:
            pass

    def toggle_mute(self) -> bool:
        if not self.ok:
            return True
        self.muted = not self.muted
        try:
            if self.muted:
                pygame.mixer.pause()
            else:
                pygame.mixer.unpause()
        except pygame.error:
            pass
        return self.muted

    def set_ambient_level(self, level: float) -> None:
        if self.ok and self.ambient_channel is not None:
            try:
                self.ambient_channel.set_volume(clamp(level, 0, 1))
            except pygame.error:
                pass

    def stop(self) -> None:
        if not self.ok:
            return
        try:
            pygame.mixer.stop()
        except pygame.error:
            pass
