"""Session service: the only object both transports drive."""

import secrets
import threading

from shared.contract import commands as cmdlib
from shared.contract.errors import ContractError, ErrorCode

from ..domain import game_state, modes
from ..domain.run_state import RunState
from . import projector


class GameSession:
    def __init__(self, run: RunState):
        self.run = run

    @classmethod
    def create(cls, mode: str = modes.DEFAULT_MODE, seed=None, session_id=None, level=1) -> "GameSession":
        sid = session_id or secrets.token_hex(6)
        return cls(game_state.new_run(sid, mode, seed, level=level))

    @classmethod
    def restore(cls, data: dict) -> "GameSession":
        return cls(RunState.from_dict(data))

    @property
    def session_id(self) -> str:
        return self.run.session_id

    def state(self) -> dict:
        return projector.project(self.run)

    def apply(self, command: dict) -> dict:
        command = cmdlib.validate(command)
        if command["type"] == cmdlib.RESTART:
            seed = command["payload"].get("seed")
            self.run = game_state.new_run(self.run.session_id, self.run.mode, seed, level=self.run.meta_level)
            return {"events": [{"kind": "restart"}], "state": self.state()}
        events = game_state.apply_command(self.run, command)
        return {"events": events, "state": self.state()}


class SessionRegistry:
    """In-process registry; the store is the durable mirror written on every command."""

    def __init__(self, store):
        self.store = store
        self.sessions = {}
        self.revs = {}
        self._lock = threading.Lock()

    def rev(self, session_id: str) -> int:
        return self.revs.get(session_id, 0)

    def create(self, mode: str = modes.DEFAULT_MODE, seed=None, level=1) -> GameSession:
        with self._lock:
            session = GameSession.create(mode=mode, seed=seed, level=level)
            self.sessions[session.session_id] = session
            self.revs[session.session_id] = 1
            self._persist(session)
            return session

    def get(self, session_id: str) -> GameSession:
        session = self.sessions.get(session_id)
        if session is not None:
            return session
        if self.store is None:
            raise ContractError(ErrorCode.SESSION_NOT_FOUND, f"unknown session: {session_id}")
        data = self.store.load(session_id)
        if data is None:
            raise ContractError(ErrorCode.SESSION_NOT_FOUND, f"unknown session: {session_id}")
        session = GameSession.restore(data)
        self.sessions[session_id] = session
        return session

    def apply(self, session_id: str, command: dict) -> dict:
        with self._lock:
            session = self.get(session_id)
            result = session.apply(command)
            self.revs[session_id] = self.revs.get(session_id, 0) + 1
            self._persist(session)
            return result

    def _persist(self, session: GameSession) -> None:
        if self.store is not None:
            self.store.save(session.run.to_dict())
