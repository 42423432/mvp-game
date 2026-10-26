"""Run presenter: one run, one state DTO, one view model. The only place intents become commands."""

from shared.contract import api_version, codec, commands as cmdlib, dto
from shared.contract.errors import ContractError, ErrorCode

from frontend.input import intents as intentlib
from frontend.transport.errors import TransportError

from . import combat_presenter, map_presenter
from .base import SCREEN_TITLES, BasePresenter, choice_views, render_events, statuses_text
from .view_models import ViewModel


class RunPresenter(BasePresenter):
    def start(self, mode=None, seed=None) -> dict:
        health = self.port.ping()
        if not api_version.compatible(health.get("api_version")):
            raise ContractError(
                ErrorCode.VERSION_MISMATCH,
                f"后端 API 版本 {health.get('api_version')} 与前端不兼容（支持主版本 {api_version.SUPPORTED_MAJOR}）",
            )
        created = self.port.new_session(mode, seed)
        self.session_id = created["session_id"]
        self.state = codec.decode_state(created["state"])
        self.log = render_events((self.state or {}).get("events") or [], limit=self.log_limit * 2)
        return health

    def resume(self, session_id: str) -> dict:
        """Load a previously persisted session through the existing state() port."""
        health = self.port.ping()
        if not api_version.compatible(health.get("api_version")):
            raise ContractError(
                ErrorCode.VERSION_MISMATCH,
                f"后端 API 版本 {health.get('api_version')} 与前端不兼容（支持主版本 {api_version.SUPPORTED_MAJOR}）",
            )
        self.session_id = session_id
        self.state = codec.decode_state(self.port.state(session_id)["state"])
        self.log = render_events((self.state or {}).get("events") or [], limit=self.log_limit * 2)
        return health

    def apply(self, command: dict) -> dict:
        if self.session_id is None:
            return {"ok": False, "message": "尚未开始"}
        try:
            result = self.port.command(self.session_id, command)
        except ContractError as exc:
            self.message = f"后端拒绝：{exc.code} {exc.message}"
            self._append_log(render_events([{"kind": "invalid", "reason": exc.message}], limit=1))
            return {"ok": False, "message": exc.message, "code": exc.code}
        except TransportError as exc:
            self.message = f"连接失败：{exc}"
            return {"ok": False, "message": str(exc), "code": "TRANSPORT"}
        try:
            self.state = codec.decode_state(result["state"])
        except ContractError as exc:
            self.message = f"契约不符：{exc}"
            return {"ok": False, "message": exc.message, "code": exc.code}
        self._append_log(render_events(result.get("events") or [], limit=self.log_limit))
        self.message = ""
        return {"ok": True, "state": self.state}

    def intent_to_command(self, intent) -> dict:
        screen = (self.state or {}).get("screen")
        if intent.kind == intentlib.CHOOSE_OPTION and screen in (dto.SCREEN_VICTORY, dto.SCREEN_DEFEAT):
            return cmdlib.restart()
        return super().intent_to_command(intent)

    def handle_intent(self, intent) -> dict:
        intentlib.validate(intent)
        self.last_intent = intent.describe()
        if intent.kind == intentlib.PAUSE:
            return {"applied": False, "quit": True}
        if intent.kind == intentlib.CANCEL:
            self.pending = None
            self.message = "已取消"
            return {"applied": False}
        if intent.kind == intentlib.CONFIRM:
            if self.pending is None:
                self.message = "没有待确认的操作"
                return {"applied": False}
            held = self.pending
            self.pending = None
            return self.handle_intent(held)
        if intent.kind == intentlib.NAVIGATE:
            self.message = f"查看 {intent.payload.get('direction')}（前端本地操作）"
            return {"applied": False}
        if intent.kind == intentlib.SELECT_TARGET:
            enemies = ((self.state or {}).get("combat") or {}).get("enemies") or []
            alive = [enemy for enemy in enemies if enemy.get("alive", True)]
            ref = intent.payload.get("target")
            for position, enemy in enumerate(alive, start=1):
                if enemy["id"] == ref or str(position) == str(ref):
                    self.target_index = position
                    self.message = f"目标切换为 {enemy['name']}"
                    return {"applied": False}
            self.message = "没有这个目标"
            return {"applied": False}
        if intent.needs_confirmation and self.pending is None:
            self.pending = intent
            self.message = f"识别为「{intent.describe()}」（置信度 {intent.confidence:.2f}），确认吗？"
            return {"applied": False, "needs_confirm": True}
        command = self.intent_to_command(intent)
        if command is None:
            self.message = f"当前界面不支持：{intent.describe()}"
            return {"applied": False}
        return self.apply(command)

    def restart(self) -> dict:
        self.pending = None
        return self.apply(cmdlib.restart())

    def view_model(self) -> ViewModel:
        state = self.state or {}
        session = state.get("session") or {}
        screen = state.get("screen") or "map"
        combat_section = combat_presenter.sections(state) if screen == "combat" else {}
        hand = combat_section.get("hand") or []
        enemies = combat_section.get("enemies") or []
        choices = choice_views(state)
        target_prompt = ""
        if screen == "combat" and hand:
            target_prompt = combat_presenter.target_prompt(state, 1, self.target_index)
        title = SCREEN_TITLES.get(screen, screen)
        subtitle = f"{session.get('mode')} · 第 {session.get('floor')}/{session.get('floors_total')} 层 · 种子 {session.get('seed')}"
        if screen == "combat":
            subtitle += f" · 第 {combat_section.get('turn')} 回合"
        return ViewModel(
            screen=screen,
            title=title,
            subtitle=subtitle,
            hp=session.get("hp", 0),
            max_hp=session.get("max_hp", 0),
            gold=session.get("gold", 0),
            energy_label=combat_section.get("energy_label", ""),
            block=combat_section.get("block", 0),
            statuses=statuses_text(combat_section.get("statuses") or []),
            relics=[(relic.get("name"), relic.get("desc")) for relic in session.get("relics") or []],
            hand=hand,
            enemies=enemies,
            choices=choices,
            log=list(self.log),
            piles=combat_section.get("piles") or {},
            hud=self._hud(),
            deck_size=session.get("deck_size", 0),
            target_prompt=target_prompt,
            outcome=state.get("outcome") or "",
            turn=combat_section.get("turn", 0),
            story=(state or {}).get("story"),
            potions=session.get("potions") or [],
        )
