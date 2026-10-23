"""HTTP transport: the frontend's only network knowledge."""

import json
import urllib.error
import urllib.request

from shared.contract import codec
from shared.contract.api_version import compatible
from shared.contract.errors import ContractError, ErrorCode

from .errors import TransportError


class HttpTransport:
    def __init__(self, base_url: str, api_path: str = "v1", timeout: float = 5.0, retries: int = 1):
        self.base_url = base_url.rstrip("/")
        self.api_path = api_path
        self.timeout = timeout
        self.retries = max(0, int(retries))
        self.name = f"http:{self.base_url}/api/{api_path}"

    def _call(self, method: str, path: str, body=None) -> dict:
        url = f"{self.base_url}/api/{self.api_path}{path}"
        payload = codec.dumps(body).encode("utf-8") if body is not None else None
        last_error = None
        for _ in range(self.retries + 1):
            request = urllib.request.Request(url, data=payload, method=method)
            if payload is not None:
                request.add_header("Content-Type", "application/json; charset=utf-8")
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    return codec.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                raw = exc.read().decode("utf-8", "replace")
                try:
                    parsed = codec.loads(raw) if raw.strip() else {}
                except ContractError:
                    parsed = {}
                raise codec.decode_error(parsed) from exc
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_error = exc
        raise TransportError(
            f"无法连接后端 {self.base_url}",
            f"请先启动：python -m backend.server --port {self.base_url.rsplit(':', 1)[-1]} （{last_error}）",
        )

    def ping(self) -> dict:
        health = self._call("GET", "/health")
        version = health.get("api_version")
        if not compatible(version):
            raise ContractError(
                ErrorCode.VERSION_MISMATCH,
                f"后端 API 版本 {version} 与前端不兼容（支持主版本 1）",
            )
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
