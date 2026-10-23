"""Tiny animation kit: easing, tweens, floating numbers, screen shake."""

import math
import random

import pygame


def ease_out_cubic(t: float) -> float:
    return 1 - pow(1 - t, 3)


def ease_in_out(t: float) -> float:
    return 0.5 - math.cos(math.pi * t) / 2


def lerp(a, b, t):
    return a + (b - a) * t


class Tween:
    def __init__(self, length=0.18, easing=ease_out_cubic):
        self.length = max(0.001, length)
        self.easing = easing
        self.elapsed = self.length

    def start(self):
        self.elapsed = 0.0

    def advance(self, dt) -> bool:
        if self.elapsed < self.length:
            self.elapsed = min(self.length, self.elapsed + dt)
        return self.done

    @property
    def progress(self) -> float:
        return self.easing(min(1.0, self.elapsed / self.length))

    @property
    def done(self) -> bool:
        return self.elapsed >= self.length


class FloatText:
    def __init__(self, text_value, position, colour, size=26, life=0.9, drift=(-6, -46)):
        self.value = str(text_value)
        self.x, self.y = position
        self.colour = colour
        self.size = size
        self.life = life
        self.age = 0.0
        self.drift = drift
        self.vx = random.uniform(-4, 4)

    def update(self, dt) -> bool:
        self.age += dt
        ratio = self.age / self.life
        self.x += self.vx * dt * 12
        self.y += self.drift[1] * dt
        return ratio < 1.0

    @property
    def alpha(self) -> int:
        return max(0, int(255 * (1 - self.age / self.life)))


class Shake:
    def __init__(self):
        self.time = 0.0
        self.magnitude = 0.0

    def kick(self, magnitude=6.0, duration=0.22):
        self.magnitude = max(self.magnitude, magnitude)
        self.time = max(self.time, duration)

    def update(self, dt):
        self.time = max(0.0, self.time - dt)
        if self.time <= 0:
            self.magnitude = 0.0

    def offset(self):
        if self.time <= 0:
            return (0, 0)
        amount = self.magnitude * (self.time / 0.22)
        return (random.uniform(-amount, amount), random.uniform(-amount, amount))


def hit_flash(surface, rect, colour=(255, 90, 90), alpha=50):
    layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    layer.fill((*colour, alpha))
    surface.blit(layer, rect.topleft)
