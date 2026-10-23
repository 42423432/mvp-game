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


class FlyingCard:
    """A snapshot of a played card, flying from the hand toward its target."""

    def __init__(self, surface, start, end, length=0.26):
        self.surface = surface
        self.x0, self.y0 = start
        self.x1, self.y1 = end
        self.length = max(0.05, length)
        self.age = 0.0

    def update(self, dt) -> bool:
        self.age += dt
        return self.age < self.length

    def draw(self, target) -> None:
        import pygame

        progress = ease_out_cubic(min(1.0, self.age / self.length))
        x = lerp(self.x0, self.x1, progress)
        y = lerp(self.y0, self.y1, progress)
        scale = 1.0 - 0.42 * progress
        width = max(1, int(self.surface.get_width() * scale))
        height = max(1, int(self.surface.get_height() * scale))
        zoomed = pygame.transform.smoothscale(self.surface, (width, height))
        alpha = 255 if progress < 0.65 else int(255 * max(0.0, 1 - (progress - 0.65) / 0.35))
        zoomed.set_alpha(alpha)
        target.blit(zoomed, (x + (self.surface.get_width() - width) / 2, y + (self.surface.get_height() - height) / 2))


class Particle:
    def __init__(self, position, colour, velocity, life=0.55, size=5):
        self.x, self.y = position
        self.vx, self.vy = velocity
        self.colour = colour
        self.life = life
        self.age = 0.0
        self.size = size

    def update(self, dt) -> bool:
        self.age += dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 620 * dt
        return self.age < self.life

    def draw(self, surface) -> None:
        import pygame

        ratio = 1 - self.age / self.life
        size = max(1, int(self.size * ratio))
        pygame.draw.rect(surface, self.colour, pygame.Rect(int(self.x), int(self.y), size, size), border_radius=1)


class Banner:
    def __init__(self, value, length=1.0, colour=(245, 181, 61)):
        self.value = value
        self.length = max(0.2, length)
        self.age = 0.0
        self.colour = colour

    def update(self, dt) -> bool:
        self.age += dt
        return self.age < self.length

    def draw(self, surface, center) -> None:
        from . import theme
        from .draw import text

        stage = self.age / self.length
        alpha = int(255 * (1 - abs(stage - 0.5) * 2))
        layer_text = theme.font(theme.FONT_TITLE, True).render(self.value, True, self.colour)
        layer = pygame_surface(layer_text.get_width() + 48, layer_text.get_height() + 20)
        layer.blit(layer_text, (24, 10))
        layer.set_alpha(max(0, alpha))
        surface.blit(layer, (center[0] - layer.get_width() // 2, center[1] - layer.get_height() // 2 - 18 * stage))


def pygame_surface(width, height):
    import pygame

    return pygame.Surface((width, height), pygame.SRCALPHA)


def hit_flash(surface, rect, colour=(255, 90, 90), alpha=50):
    layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    layer.fill((*colour, alpha))
    surface.blit(layer, rect.topleft)
