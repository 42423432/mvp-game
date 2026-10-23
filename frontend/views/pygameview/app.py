"""pygame application loop: events in, intents out, animated frames drawn."""

import os
import time

from frontend.input import intents as intentlib

from . import animate, screens, theme
from .draw import text


class PygameApp:
    def __init__(self, presenter, headless: bool = False, size=(theme.WIDTH, theme.HEIGHT)):
        if headless:
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        import pygame

        self.pygame = pygame
        pygame.init()
        pygame.font.init()
        self.surface = pygame.display.set_mode(size)
        pygame.display.set_caption("Card Depths · MVP 卡牌 Roguelike")
        self.clock = pygame.time.Clock()
        self.canvas = pygame.Surface(size).convert()
        self.presenter = presenter
        self.headless = headless
        self.running = True
        self.hovered_index = None
        self.dragging = None
        self.layout = None
        self.floats = []
        self.shake = animate.Shake()
        self.flash = {}
        self.last_hp = None
        self.last_enemy_hp = {}
        self.fps = 0

    # ---------- state sync ----------
    def _sync_feedback(self, view_model):
        if self.last_hp is not None and view_model.hp < self.last_hp:
            self.shake.kick(7)
            self.floats.append(animate.FloatText(f"-{self.last_hp - view_model.hp}", (theme.WIDTH - 330, 56), theme.BAD, 28))
        self.last_hp = view_model.hp
        for enemy in view_model.enemies:
            previous = self.last_enemy_hp.get(enemy.eid)
            if previous is not None and enemy.hp < previous:
                self.flash[enemy.eid] = 0.2
                self.floats.append(
                    animate.FloatText(f"-{previous - enemy.hp}", (150, 130), theme.GOOD, 24)
                )
            self.last_enemy_hp[enemy.eid] = enemy.hp

    # ---------- intents ----------
    def _send(self, intent):
        result = self.presenter.handle_intent(intent)
        if result.get("quit"):
            self.running = False
        return result

    def _play(self, hand_card, target_id=None):
        self._send(intentlib.play_card(hand_card.uid, target_id))

    # ---------- events ----------
    def handle_event(self, event) -> None:
        pygame = self.pygame
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.KEYDOWN:
            self._on_key(event)
        elif event.type == pygame.MOUSEMOTION:
            self.hovered_index = None
            if self.layout and not self.dragging:
                for rect, hand_card in self.layout.cards:
                    if rect.collidepoint(event.pos):
                        self.hovered_index = hand_card.index
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._on_press(event.pos)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self._on_release(event.pos)

    def _on_key(self, event) -> None:
        pygame = self.pygame
        char = (event.unicode or "").lower()
        if char in ("q",) or event.key == pygame.K_ESCAPE:
            self.running = False
            return
        if char in ("e", " "):
            self._send(intentlib.end_turn())
            return
        if char == "y":
            self._send(intentlib.confirm())
            return
        if char == "c":
            self._send(intentlib.cancel())
            return
        if char == "t":
            self._cycle_target()
            return
        if char.isdigit():
            number = int(char)
            view_model = self.presenter.view_model()
            if view_model.screen == "combat":
                for hand_card in view_model.hand:
                    if hand_card.index == number:
                        self._play(hand_card)
                        return
            else:
                self._send(intentlib.choose_option(number))

    def _cycle_target(self) -> None:
        view_model = self.presenter.view_model()
        alive = [enemy for enemy in view_model.enemies if enemy.alive]
        if not alive:
            return
        current = (view_model.hud or {}).get("target", 1)
        position = next((index for index, enemy in enumerate(alive) if enemy.index == current), 0)
        self._send(intentlib.select_target(alive[(position + 1) % len(alive)].eid))

    def _on_press(self, pos) -> None:
        if self.layout is None:
            return
        for rect, action in reversed(self.layout.buttons):
            if rect.collidepoint(pos):
                kind, value = action
                if kind == "end_turn":
                    self._send(intentlib.end_turn())
                elif kind == "choice":
                    self._send(intentlib.choose_option(value))
                return
        for rect, hand_card in self.layout.cards:
            if rect.collidepoint(pos):
                self.dragging = hand_card
                return
        for rect, eid in self.layout.enemies:
            if rect.collidepoint(pos):
                self._send(intentlib.select_target(eid))
                return

    def _on_release(self, pos) -> None:
        if self.dragging is None:
            return
        hand_card = self.dragging
        self.dragging = None
        if not hand_card.playable:
            return
        if self.layout is not None:
            for rect, eid in self.layout.enemies:
                if rect.collidepoint(pos):
                    self._play(hand_card, eid)
                    return
        self._play(hand_card)

    # ---------- frame ----------
    def render_once(self, dt: float = 0.016) -> None:
        pygame = self.pygame
        view_model = self.presenter.view_model()
        self._sync_feedback(view_model)
        if view_model.screen == "combat":
            self.layout = screens.combat(
                self.canvas, view_model, self.hovered_index,
                self.dragging.index if self.dragging else None,
                set(self.flash),
            )
        else:
            self.layout = screens.choices(self.canvas, view_model)
        screens.hud(self.canvas, view_model, self.fps)

        for entry in list(self.floats):
            if not entry.update(dt):
                self.floats.remove(entry)
                continue
            surface = theme.font(entry.size, True).render(entry.value, True, entry.colour)
            surface.set_alpha(entry.alpha)
            self.canvas.blit(surface, (entry.x, entry.y))

        for eid in list(self.flash):
            self.flash[eid] -= dt
            if self.flash[eid] <= 0:
                del self.flash[eid]

        self.shake.update(dt)
        offset = self.shake.offset()
        self.surface.fill((0, 0, 0))
        self.surface.blit(self.canvas, offset)
        pygame.display.flip()

    def run(self) -> None:
        pygame = self.pygame
        while self.running:
            dt = min(0.05, self.clock.tick(theme.FPS) / 1000.0)
            for event in pygame.event.get():
                self.handle_event(event)
            self.fps = int(self.clock.get_fps())
            self.render_once(dt)
        pygame.quit()
