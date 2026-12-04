"""Port guard: a second server must not silently share a port someone else owns.

Windows accepts a second bind on a busy port (SO_REUSEADDR) and keeps routing connections to the
older process, so `web_gui` used to look healthy while a stranger answered every request — the
page then showed the other server's errors. These tests pin both halves: the probe sees an
occupied port, and the launchers refuse to start instead of binding anyway.
"""

import os
import socket
import subprocess
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from backend.server import port_in_use  # noqa: E402


def occupied():
    """Return (listener, port) for a socket that is really listening; caller closes it."""
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    return listener, listener.getsockname()[1]


class PortProbeTest(unittest.TestCase):
    def test_a_held_port_reads_as_in_use(self):
        listener, port = occupied()
        try:
            self.assertTrue(port_in_use("127.0.0.1", port))
        finally:
            listener.close()

    def test_a_released_port_reads_as_free(self):
        listener, port = occupied()
        listener.close()
        self.assertFalse(port_in_use("127.0.0.1", port))

    def test_port_zero_is_never_a_conflict(self):
        # --port 0 means "the OS picks one", so probing it would be a permanent false alarm
        self.assertFalse(port_in_use("127.0.0.1", 0))


class LauncherRefusesTakenPortTest(unittest.TestCase):
    def launch(self, module, args):
        return subprocess.run(
            [sys.executable, "-m", module, *args],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=120,
        )

    def test_web_gui_refuses_when_the_page_port_is_taken(self):
        listener, port = occupied()
        try:
            result = self.launch("frontend.web_gui", ["--port", str(port), "--api-port", "0"])
        finally:
            listener.close()
        self.assertEqual(2, result.returncode, result.stderr)
        self.assertIn(str(port), result.stderr)
        self.assertNotIn("listening", result.stdout)

    def test_web_gui_refuses_when_the_api_port_is_taken(self):
        listener, port = occupied()
        try:
            result = self.launch("frontend.web_gui", ["--port", "0", "--api-port", str(port)])
        finally:
            listener.close()
        self.assertEqual(2, result.returncode, result.stderr)
        self.assertIn(str(port), result.stderr)

    def test_backend_refuses_when_its_port_is_taken(self):
        listener, port = occupied()
        try:
            result = self.launch("backend.server", ["--port", str(port), "--store", "memory"])
        finally:
            listener.close()
        self.assertEqual(2, result.returncode, result.stderr)
        self.assertIn(str(port), result.stderr)


if __name__ == "__main__":
    unittest.main()
