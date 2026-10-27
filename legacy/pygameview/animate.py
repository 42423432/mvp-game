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

        stage = self.age / self.length
        fade = max(0.0, 1.0 - abs(stage - 0.5) * 2)
        alpha = int(255 * fade)
        label = theme.font(theme.FONT_TITLE, True).render(self.value, True, self.colour)
        pad_x, pad_y = 44, 14
        width, height = label.get_width() + pad_x * 2, label.get_height() + pad_y * 2
        layer = pygame_surface(width, height)
        pygame.draw.rect(layer, (22, 26, 38), layer.get_rect(), border_radius=12)
        pygame.draw.rect(layer, (*self.colour, 200), layer.get_rect(), width=2, border_radius=12)
        for side in (-1, 1):
            tick_x = pad_x - 16 if side < 0 else width - pad_x + 8
            pygame.draw.line(layer, (*self.colour, 220), (tick_x, height // 2), (tick_x + 10 * side, height // 2), 2)
        layer.blit(label, (pad_x, pad_y))
        halo = pygame_surface(width + 56, height + 56)
        for step in range(6, 0, -1):
            pygame.draw.rect(halo, (*self.colour, int(7 * fade)), halo.get_rect().inflate(-step * 5, -step * 5), border_radius=14 + step)
        layer.set_alpha(alpha)
        halo.set_alpha(alpha)
        x = center[0] - width // 2
        y = center[1] - height // 2 - 20 * stage
        surface.blit(halo, (x - 28, y - 28))
        surface.blit(layer, (x, y))


def pygame_surface(width, height):
    import pygame

    return pygame.Surface((width, height), pygame.SRCALPHA)


def hit_flash(surface, rect, colour=(255, 90, 90), alpha=50):
    layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    layer.fill((*colour, alpha))
    surface.blit(layer, rect.topleft)
