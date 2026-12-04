"""Real local HTTP checks for asset containment and ephemeral backend routing."""
import http.client
import json
import os
import queue
import re
import subprocess
import sys
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from frontend.web_gui import WebHandler

ROOT = Path(__file__).resolve().parents[2]


class AssetBoundaryTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        assets = root / 'assets'
        assets.mkdir()
        (assets / 'nested').mkdir()
        (assets / 'nested' / 'image.svg').write_text('<svg/>', encoding='utf-8')
        (root / 'outside.txt').write_text('outside assets', encoding='utf-8')
        patcher = patch('frontend.web_gui.ASSETS_DIR', str(assets))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), WebHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close_server)

    def close_server(self):
        self.server.shutdown()
        self.thread.join(timeout=5)
        self.server.server_close()

    def request(self, path, method='GET'):
        connection = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        try:
            connection.request(method, path)
            response = connection.getresponse()
            return response.status, response.read()
        finally:
            connection.close()

    def test_nested_asset_is_still_available(self):
        self.assertEqual((200, b'<svg/>'), self.request('/assets/nested/image.svg?version=1'))

    def test_asset_parent_paths_are_rejected_for_get_and_head(self):
        for method in ('GET', 'HEAD'):
            for path in ('/assets/../outside.txt', '/assets/%2e%2e/outside.txt',
                         '/assets/..%5coutside.txt', '/assets/%2f../outside.txt',
                         '/assets/../../outside.txt', '/assets/%00outside.txt'):
                with self.subTest(path=path, method=method):
                    self.assertEqual(403, self.request(path, method)[0])

    def test_asset_symlink_cannot_escape_the_root(self):
        root = Path(self.temp.name)
        try:
            (root / 'assets' / 'link.txt').symlink_to(root / 'outside.txt')
        except (OSError, NotImplementedError):
            self.skipTest('Creating symlinks is unavailable for this account')
        self.assertEqual(403, self.request('/assets/link.txt')[0])


class EphemeralLauncherTest(unittest.TestCase):
    def test_both_zero_ports_start_a_working_same_origin_game(self):
        process = subprocess.Popen(
            [sys.executable, '-u', '-m', 'frontend.web_gui', '--port', '0', '--api-port', '0', '--store', 'memory'],
            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            **({'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}),
        )
        lines = queue.Queue()
        def read_output():
            for line in process.stdout:
                lines.put(line)
            lines.put(None)
        thread = threading.Thread(target=read_output, daemon=True)
        thread.start()
        try:
            output = []
            port = None
            for _ in range(10):
                line = lines.get(timeout=15)
                self.assertIsNotNone(line, ''.join(output))
                output.append(line)
                match = re.search(r'Frontend listening on http://127\.0\.0\.1:(\d+)/', line)
                if match:
                    port = int(match[1])
                    break
            self.assertIsNotNone(port, ''.join(output))
            connection = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
            try:
                connection.request('GET', '/api/v1/health')
                response = connection.getresponse()
                self.assertEqual(200, response.status)
                self.assertIsInstance(json.loads(response.read()), dict)
                connection.request('POST', '/api/v1/sessions', json.dumps({'mode': 'classic', 'seed': 21}),
                                   {'Content-Type': 'application/json'})
                response = connection.getresponse()
                self.assertEqual(200, response.status)
                payload = json.loads(response.read())
                self.assertTrue(payload['session_id'])
                self.assertIn('state', payload)
            finally:
                connection.close()
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
            thread.join(timeout=5)
            process.stdout.close()
