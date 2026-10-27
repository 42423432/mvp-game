"""pygame application loop: events in, intents out, animated frames drawn."""

import os
import random
import time

from frontend.input import intents as intentlib

from . import animate, assets, menu, saveload, screens, sfx, theme
from .draw import text


class PygameApp:
    def __init__(self, presenter, headless: bool = False, size=(theme.WIDTH, theme.HEIGHT), seed=None, mode=None, base_dir="var"):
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

        self.seed = seed
        self.in_menu = presenter.session_id is None
        valid_modes = {entry[0] for entry in menu.MODES}
        self.menu_mode = mode if mode in valid_modes else menu.MODES[0][0]

        self.base_dir = base_dir
        self.save_slots = saveload.load_slots(base_dir)
        self.saving = False
        self.picker_layout = None
        self.resume_error = ""
        self.menu_screen = "main"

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
            pos = self._to_canvas(event.pos)
            if self.in_menu:
                self._on_menu_press(pos)
            else:
                self._on_press(pos)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self._on_release(self._to_canvas(event.pos))
        elif event.type == pygame.VIDEORESIZE:
            self.surface = pygame.display.set_mode((event.w, event.h), pygame.RESIZABLE)

    def _on_key(self, event) -> None:
        pygame = self.pygame
        char = (event.unicode or "").lower()
        if self.saving:
            if event.key == pygame.K_ESCAPE or char == "s":
                self.saving = False
                return
            if char in ("1", "2", "3"):
                self._save_and_quit(int(char) - 1)
                return
            return
        if char == "q":
            self.running = False
            return
        if self.in_menu:
            if event.key == pygame.K_ESCAPE:
                self._menu_back()
                return
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                if self.menu_screen == "main":
                    self.menu_screen = "select"
                elif self.menu_screen == "newgame":
                    self._start_game()
                return
            if self.menu_screen == "newgame":
                if char in ("1", "2", "3"):
                    self.menu_mode = menu.MODES[int(char) - 1][0]
                    return
                if event.key in (pygame.K_LEFT, pygame.K_UP):
                    self._cycle_mode(False)
                    return
                if event.key in (pygame.K_RIGHT, pygame.K_DOWN):
                    self._cycle_mode(True)
                    return
            elif self.menu_screen == "load":
                if char in ("1", "2", "3"):
                    self._resume(int(char) - 1)
                    return
            elif self.menu_screen == "select":
                if char == "1":
                    self.menu_screen = "newgame"
                    return
                if char == "2":
                    self.menu_screen = "load"
                    return
            return
        if event.key == pygame.K_ESCAPE:
            self.running = False
            return
        if char == "s":
            self.saving = True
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
        if self.saving:
            self._on_save_press(pos)
            return
        if self.layout is None:
            return
        for rect, action in reversed(self.layout.buttons):
            if rect.collidepoint(pos):
                kind, value = action
                if kind == "save_quit":
                    self.saving = True
                elif kind == "end_turn":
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

    # ---------- menu ----------
    def _on_menu_press(self, pos) -> None:
        if self.layout is None:
            return
        for rect, action in reversed(self.layout.buttons):
            if rect.collidepoint(pos):
                kind, value = action
                if kind == "menu":
                    self.menu_screen = value
                elif kind == "mode":
                    self.menu_mode = value
                elif kind == "slot":
                    self._resume(value)
                elif kind == "start":
                    self._start_game()
                elif kind == "quit":
                    self.running = False
                return

    def _start_game(self) -> None:
        self.presenter.start(self.menu_mode, self.seed)
        self.in_menu = False
        self.resume_error = ""
        self._reset_run_feedback()

    def _resume(self, index: int) -> None:
        slot = self.save_slots[index] if 0 <= index < len(self.save_slots) else None
        if not slot:
            return
        try:
            self.presenter.resume(slot["session_id"])
        except Exception:  # noqa: BLE001 - a stale slot should never brick the menu
            saveload.clear_slot(self.base_dir, index)
            self.save_slots[index] = None
            self.resume_error = "存档已失效，无法继续"
            return
        self.in_menu = False
        self.menu_mode = slot.get("mode") or self.menu_mode
        self.resume_error = ""
        self._reset_run_feedback()

    def _save_meta(self) -> dict:
        state = self.presenter.state or {}
        session = state.get("session") or {}
        return {
            "session_id": self.presenter.session_id,
            "mode": session.get("mode", self.menu_mode),
            "floor": session.get("floor", 1),
            "hp": session.get("hp", 0),
            "max_hp": session.get("max_hp", 0),
            "gold": session.get("gold", 0),
            "screen": state.get("screen", "map"),
            "saved_at": int(time.time()),
        }

    def _save_and_quit(self, index: int) -> None:
        saveload.write_slot(self.base_dir, index, self._save_meta())
        self.save_slots = saveload.load_slots(self.base_dir)
        self._return_to_menu()

    def _return_to_menu(self) -> None:
        """Leave the run (it stays saved) and show the title screen again."""
        self.in_menu = True
        self.menu_screen = "main"
        self.saving = False
        self.picker_layout = None
        self.resume_error = ""
        self.floats.clear()
        self.flying.clear()
        self.particles.clear()
        self.banner = None
        self.flash.clear()
        self.shake = animate.Shake()
        self._reset_run_feedback()

    def _save_count(self) -> int:
        return sum(1 for slot in self.save_slots if slot)

    def _menu_back(self) -> None:
        back = {"select": "main", "newgame": "select", "load": "select"}.get(self.menu_screen)
        if back is None:
            self.running = False
        else:
            self.menu_screen = back

    def _on_save_press(self, pos) -> None:
        if self.picker_layout is None:
            return
        for rect, action in reversed(self.picker_layout.buttons):
            if rect.collidepoint(pos):
                kind, value = action
                if kind == "save_slot":
                    self._save_and_quit(value)
                elif kind == "cancel_save":
                    self.saving = False
                return

    def _reset_run_feedback(self) -> None:
        self.page = 0
        self.last_screen = ""
        self.last_hp = None
        self.last_block = None
        self.last_gold = None
        self.last_turn = 0
        self.last_outcome = ""
        self.last_enemy_hp = {}
        self.hovered_index = None
        self.dragging = None

    def _cycle_mode(self, forward: bool) -> None:
        keys = [entry[0] for entry in menu.MODES]
        position = keys.index(self.menu_mode)
        delta = 1 if forward else -1
        self.menu_mode = keys[(position + delta) % len(keys)]

    # ---------- frame ----------
    def render_once(self, dt: float = 0.016) -> None:
        pygame = self.pygame
        if self.in_menu:
            if self.menu_screen == "select":
                self.layout = menu.select(self.canvas, self._save_count())
            elif self.menu_screen == "newgame":
                self.layout = menu.newgame(self.canvas, self.menu_mode)
            elif self.menu_screen == "load":
                self.layout = menu.load(self.canvas, self.save_slots, self.resume_error)
            else:
                self.layout = menu.main(self.canvas)
            self._present()
            return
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
            shadow_surf = theme.font(entry.size, True).render(entry.value, True, (12, 14, 20))
            surface.set_alpha(entry.alpha)
            shadow_surf.set_alpha(entry.alpha)
            self.canvas.blit(shadow_surf, (entry.x + 2, entry.y + 2))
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
        if self.saving:
            self.picker_layout = menu.save_picker(self.canvas, self.save_slots)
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
