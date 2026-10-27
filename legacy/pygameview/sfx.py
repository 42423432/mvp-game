"""Procedurally synthesised sound effects.

No asset files and no sample licensing: every cue is a short numpy waveform. When there is no
audio device (this host has none) or numpy/mixer is unavailable, the bank degrades to silence
instead of raising.
"""

import math

try:
    import numpy as np
except ModuleNotFoundError:  # pragma: no cover - numpy ships with the bundle
    np = None

SAMPLE_RATE = 44100


def _envelope(length: int, attack: float = 0.01, release: float = 0.25):
    attack_samples = max(1, int(length * attack))
    release_samples = max(1, int(length * release))
    env = np.ones(length)
    env[:attack_samples] = np.linspace(0, 1, attack_samples)
    env[-release_samples:] = np.linspace(1, 0, release_samples)
    return env


def _tone(freq: float, seconds: float, wave: str = "sine", volume: float = 0.3, sweep: float = 0.0):
    length = int(SAMPLE_RATE * seconds)
    t = np.linspace(0, seconds, length, endpoint=False)
    freq_curve = freq + sweep * t / max(seconds, 1e-6)
    phase = 2 * math.pi * np.cumsum(freq_curve) / SAMPLE_RATE
    if wave == "square":
        signal = np.sign(np.sin(phase))
    elif wave == "saw":
        signal = 2 * (phase / (2 * math.pi) % 1.0) - 1
    else:
        signal = np.sin(phase)
    return signal * _envelope(length) * volume


def _noise(seconds: float, volume: float = 0.25):
    length = int(SAMPLE_RATE * seconds)
    signal = np.random.default_rng(7).normal(0, 1, length)
    return signal * _envelope(length, attack=0.002, release=0.6) * volume


def _mix(*layers):
    length = max(len(layer) for layer in layers)
    out = np.zeros(length)
    for layer in layers:
        out[: len(layer)] += layer
    return np.clip(out, -1.0, 1.0)


CUES = {
    "play_card": lambda: _mix(_tone(520, 0.09, "square", 0.18, sweep=420), _tone(780, 0.12, "sine", 0.12)),
    "hit": lambda: _mix(_noise(0.13, 0.32), _tone(150, 0.12, "saw", 0.18, sweep=-90)),
    "block": lambda: _mix(_tone(220, 0.14, "sine", 0.28, sweep=-60), _noise(0.06, 0.08)),
    "energy": lambda: _tone(880, 0.10, "sine", 0.22, sweep=520),
    "coin": lambda: _mix(_tone(1046, 0.07, "square", 0.16), _tone(1568, 0.10, "sine", 0.14)),
    "victory": lambda: _mix(
        _tone(523, 0.16, "sine", 0.22), _tone(659, 0.16, "sine", 0.20), _tone(784, 0.22, "sine", 0.22)
    ),
    "defeat": lambda: _mix(_tone(330, 0.30, "saw", 0.20, sweep=-160), _tone(196, 0.36, "sine", 0.18)),
    "heal": lambda: _mix(_tone(660, 0.12, "sine", 0.18), _tone(990, 0.16, "sine", 0.14)),
}


class SoundBank:
    def __init__(self, enabled: bool = True):
        self.enabled = False
        self.sounds = {}
        if not enabled or np is None:
            return
        try:
            import pygame

            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=1, buffer=512)
            for name, build in CUES.items():
                samples = (build() * 32767).astype(np.int16)
                self.sounds[name] = pygame.sndarray.make_sound(samples)
            self.enabled = True
        except Exception:  # noqa: BLE001 - no device / no mixer: stay silent
            self.enabled = False
            self.sounds = {}

    def play(self, name: str) -> None:
        if not self.enabled:
            return
        sound = self.sounds.get(name)
        if sound is not None:
            try:
                sound.play()
            except Exception:  # noqa: BLE001
                pass
