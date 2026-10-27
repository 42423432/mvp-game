"""Port factory shared by every frontend launcher.

The web launcher assembles its own registry, but the terminal / tk / pygame launchers all need
the same "inproc or http, v1 or v2" decision. Keeping it here means the legacy launchers stay
in legacy/ without duplicating transport wiring, and only this file (a composition helper) is
allowed to reach into the backend.
"""

from frontend.transport.adapters.v2_adapter import V2Adapter
from frontend.transport.http_transport import HttpTransport
from frontend.transport.inproc_transport import InprocTransport

API_PATHS = {"v1": "v1", "v1-on-v2": "v2", "v2": "v2"}


def build_port(target: str, backend_api: str, store: str, base_dir: str):
    """target is "inproc" or an http base url; backend_api picks the path and adapter."""
    api_path = API_PATHS[backend_api]
    if target == "inproc":
        from backend.api.router import make_direct
        from backend.server import build_registry

        registry = build_registry(store, base_dir)
        inner = InprocTransport(make_direct(registry, backend_api), api_path=api_path)
    else:
        inner = HttpTransport(target, api_path=api_path)
    return V2Adapter(inner) if backend_api == "v2" else inner
