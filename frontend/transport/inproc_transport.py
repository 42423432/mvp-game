"""In-process transport: same handlers, no socket.

It receives a dispatch callable from the composition root, so the frontend package still
never imports the backend package.
"""

from shared.contract.errors import ContractError

from .errors import TransportError


class InprocTransport:
    def __init__(self, dispatch, api_path: str = "v1"):
        self.dispatch = dispatch
        self.api_path = api_path
        self.name = f"inproc:{api_path}"

    def _call(self, method: str, path: str, body=None) -> dict:
        try:
            return self.dispatch(method, f"/api/{self.api_path}{path}", body)
        except ContractError:
            raise
        except Exception as exc:  # noqa: BLE001 - inproc must mirror the HTTP error surface
            raise TransportError(f"进程内后端调用失败: {type(exc).__name__}: {exc}") from exc

    def ping(self) -> dict:
        health = self._call("GET", "/health")
        from shared.contract.api_version import compatible
        from shared.contract.errors import ErrorCode

        if not compatible(health.get("api_version")):
            raise ContractError(ErrorCode.VERSION_MISMATCH, f"后端 API 版本 {health.get('api_version')} 不兼容")
        return health

    def new_session(self, mode=None, seed=None) -> dict:
        body = {}
        if mode is not None:
            body["mode"] = mode
        if seed is not None:
            body["seed"] = seed
        return self._call("POST", "/sessions", body)

    def state(self, session_id: str) -> dict:
        return self._call("GET", f"/sessions/{session_id}/state")

    def command(self, session_id: str, command: dict) -> dict:
        return self._call("POST", f"/sessions/{session_id}/commands", command)
