"""Scripted transport for tests: no backend, no network, full control over states."""

from shared.contract.errors import ContractError, ErrorCode


class FakeTransport:
    def __init__(self, states=None, api_version: int = 1):
        self.name = "fake"
        self.api_version = api_version
        self.states = list(states or [])
        self.commands = []
        self.session_id = "fake-session"
        self.fail_next = None

    def _next_state(self) -> dict:
        if self.states:
            return self.states.pop(0)
        return {"api_version": self.api_version, "session": {}, "screen": "map", "choices": [], "combat": None}

    def ping(self) -> dict:
        return {"api_version": self.api_version, "modes": ["classic"], "store": "fake"}

    def new_session(self, mode=None, seed=None) -> dict:
        return {"api_version": self.api_version, "session_id": self.session_id, "state": self._next_state()}

    def state(self, session_id: str) -> dict:
        return {"api_version": self.api_version, "state": self._next_state()}

    def command(self, session_id: str, command: dict) -> dict:
        if self.fail_next is not None:
            error = self.fail_next
            self.fail_next = None
            raise error
        self.commands.append(command)
        return {"api_version": self.api_version, "events": [{"kind": "fake"}], "state": self._next_state()}
