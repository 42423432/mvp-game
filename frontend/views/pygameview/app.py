"""pygame application loop: events in, intents out, animated frames drawn."""

import os
import random

from frontend.input import intents as intentlib

from . import animate, assets, screens, sfx, theme
from .draw import text


class PygameApp:
    def __init__(self, presenter, headless: bool = False, size=(theme.WIDTH, theme.HEIGHT)):
        if headless:
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        import pygame

        self.pygame = pygame
        theme.reset_caches()
        pygame.init()
        pygame.font.init()
        self.surface = pygame.display.set_mode(size, pygame.RESIZABLE)
        pygame.display.set_caption("Card Depths · MVP 卡牌 Roguelike")
        self.clock = pygame.time.Clock()
        self.canvas = pygame.Surface((theme.WIDTH, theme.HEIGHT)).convert()
        self._scale = 1.0
        self._origin = (0, 0)
        screens.set_pointer(self._pointer)
        self.presenter = presenter
        self.headless = headless
        self.running = True

        self.sfx = sfx.SoundBank(enabled=not headless)

        self.hovered_index = None
        self.dragging = None
        self.layout = None
        self.floats = []
        self.flying = []
        self.particles = []
        self.banner = None
        self.shake = animate.Shake()

        self.flash = {}
        self._card_visuals = {}
        self._hand_rects = {}
        self._enemy_rects = {}
        self.last_hp = None
        self.last_block = None
        self.last_gold = None
        self.last_turn = 0
        self.last_outcome = ""
        self.page = 0
        self.last_screen = ""
        self.last_enemy_hp = {}
        self.fps = 0

    # ---------- state sync ----------
    def _enemy_center(self, eid=None):
        if eid and eid in self._enemy_rects:
            rect = self._enemy_rects[eid]
            return (rect.centerx, rect.centery)
        for rect in self._enemy_rects.values():
            return (rect.centerx, rect.centery)
        return (theme.WIDTH // 2, 250)

    def _spawn_flying(self, hand_card_uid):
        entry = self._card_visuals.get(hand_card_uid)
        if not entry:
            return
        rect, snapshot = entry
        target = self._enemy_center()
        self.flying.append(animate.FlyingCard(snapshot, (rect.x, rect.y), (target[0] - rect.width // 2, target[1] - rect.height // 2)))
        self.sfx.play("play_card")

    def _burst(self, position, colour, count=8, speed=190):
        for _ in range(count):
            self.particles.append(
                animate.Particle(
                    position,
                    colour,
                    (random.uniform(-speed, speed), random.uniform(-speed, speed * 0.2)),
                    life=random.uniform(0.3, 0.6),
                    size=random.randint(3, 6),
                )
            )

    def _sync_feedback(self, view_model):
        if self.last_hp is not None and view_model.hp < self.last_hp:
            self.shake.kick(7)
            self.floats.append(animate.FloatText(f"-{self.last_hp - view_model.hp}", (theme.WIDTH - 330, 56), theme.BAD, 28))
            self.sfx.play("hit")
        if self.last_block is not None and view_model.block > self.last_block:
            self.sfx.play("block")
        if self.last_gold is not None and view_model.gold > self.last_gold:
            self.sfx.play("coin")
        if view_model.turn and view_model.turn != self.last_turn:
            self.banner = animate.Banner(f"第 {view_model.turn} 回合")
            self.last_turn = view_model.turn
        if view_model.outcome and view_model.outcome != self.last_outcome:
            self.sfx.play("victory" if view_model.outcome == "victory" else "defeat")
            self.last_outcome = view_model.outcome

        for enemy in view_model.enemies:
            previous = self.last_enemy_hp.get(enemy.eid)
            rect = self._enemy_rects.get(enemy.eid)
            if previous is not None and enemy.hp < previous:
                self.flash[enemy.eid] = 0.2
                if rect:
                    self._burst((rect.centerx, rect.centery), theme.BAD, 8)
                    self.floats.append(animate.FloatText(f"-{previous - enemy.hp}", (rect.x + 40, rect.y + 20), theme.GOOD, 24))
                self.sfx.play("hit")
            self.last_enemy_hp[enemy.eid] = enemy.hp

        alive_ids = {enemy.eid for enemy in view_model.enemies}
        for eid in list(self.last_enemy_hp):
            if eid not in alive_ids:
                rect = self._enemy_rects.get(eid)
                if rect:
                    self._burst((rect.centerx, rect.centery), theme.ACCENT, 16, 260)
                self.last_enemy_hp.pop(eid, None)
                self.sfx.play("hit")

        self.last_hp = view_model.hp
        self.last_block = view_model.block
        self.last_gold = view_model.gold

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
            pos = self._to_canvas(event.pos)
            if self.layout and not self.dragging:
                for rect, hand_card in reversed(self.layout.cards):
                    if rect.collidepoint(pos):
                        self.hovered_index = hand_card.index
                        break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._on_press(self._to_canvas(event.pos))
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self._on_release(self._to_canvas(event.pos))
        elif event.type == pygame.VIDEORESIZE:
            self.surface = pygame.display.set_mode((event.w, event.h), pygame.RESIZABLE)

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
        if char.isdigit() and char != "0":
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
                elif kind == "potion":
                    view_model = self.presenter.view_model()
                    potion = next((item for item in view_model.potions if item.get("index") == value - 1), None)
                    if potion is not None:
                        self._send(intentlib.use_potion(value, potion_id=potion.get("id")))
                elif kind == "page":
                    self.page = max(0, self.page + value)
                return
        for rect, hand_card in reversed(self.layout.cards):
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
        self.sfx.play("block")
        self.presenter.message = "拖到敌人身上才会出牌"

    # ---------- frame ----------
    def render_once(self, dt: float = 0.016) -> None:
        pygame = self.pygame
        view_model = self.presenter.view_model()

        current_uids = {hand_card.uid for hand_card in view_model.hand}
        for uid in list(self._card_visuals):
            if uid not in current_uids:
                self._spawn_flying(uid)
                self._card_visuals.pop(uid, None)

        self._sync_feedback(view_model)

        shake_map = {eid: min(1.0, remaining / 0.2) for eid, remaining in self.flash.items()}
        if view_model.screen == "combat":
            self.layout = screens.combat(
                self.canvas, view_model, self.hovered_index,
                self.dragging.index if self.dragging else None,
                set(self.flash), shake_map,
            )
        else:
            if view_model.screen != self.last_screen:
                self.page = 0
                self.last_screen = view_model.screen
            self.layout = screens.choices(self.canvas, view_model, self.page)
        screens.hud(self.canvas, view_model, self.fps)

        if self.layout.enemies:
            self._enemy_rects = {eid: rect for rect, eid in self.layout.enemies}

        for entry in list(self.flying):
            if not entry.update(dt):
                self.flying.remove(entry)
                continue
            entry.draw(self.canvas)
        for particle in list(self.particles):
            if not particle.update(dt):
                self.particles.remove(particle)
                continue
            particle.draw(self.canvas)
        for entry in list(self.floats):
            if not entry.update(dt):
                self.floats.remove(entry)
                continue
            surface = theme.font(entry.size, True).render(entry.value, True, entry.colour)
            surface.set_alpha(entry.alpha)
            self.canvas.blit(surface, (entry.x, entry.y))
        if self.banner is not None:
            if not self.banner.update(dt):
                self.banner = None
            else:
                self.banner.draw(self.canvas, (theme.WIDTH // 2, 452))

        for eid in list(self.flash):
            self.flash[eid] -= dt
            if self.flash[eid] <= 0:
                del self.flash[eid]

        self._hand_rects = {hand_card.uid: rect for rect, hand_card in self.layout.cards}
        self._card_visuals = self._snapshot_hand()

        self.shake.update(dt)
        self._present()

    def _to_canvas(self, pos):
        scale = self._scale or 1.0
        origin_x, origin_y = self._origin
        return (int((pos[0] - origin_x) / scale), int((pos[1] - origin_y) / scale))

    def _pointer(self):
        return self._to_canvas(self.pygame.mouse.get_pos())

    def _present(self) -> None:
        """Letterbox the fixed 1280x760 canvas into whatever window size the user picked."""
        pygame = self.pygame
        window_w, window_h = self.surface.get_size()
        scale = min(window_w / theme.WIDTH, window_h / theme.HEIGHT)
        draw_w = max(1, int(theme.WIDTH * scale))
        draw_h = max(1, int(theme.HEIGHT * scale))
        self._scale = scale
        self._origin = ((window_w - draw_w) // 2, (window_h - draw_h) // 2)
        frame = self.canvas
        if (draw_w, draw_h) != (theme.WIDTH, theme.HEIGHT):
            frame = pygame.transform.smoothscale(self.canvas, (draw_w, draw_h))
        shake_x, shake_y = self.shake.offset()
        self.surface.fill((0, 0, 0))
        self.surface.blit(frame, (self._origin[0] + shake_x, self._origin[1] + shake_y))
        pygame.display.flip()

    def _snapshot_hand(self):
        visuals = {}
        for uid, rect in self._hand_rects.items():
            try:
                visuals[uid] = (rect, self.canvas.subsurface(rect).copy())
            except ValueError:
                continue
        return visuals

    def run(self) -> None:
        pygame = self.pygame
        while self.running:
            dt = min(0.05, self.clock.tick(theme.FPS) / 1000.0)
            for event in pygame.event.get():
                self.handle_event(event)
            self.fps = int(self.clock.get_fps())
            self.render_once(dt)
        theme.reset_caches()
        assets.reset()
        pygame.quit()
