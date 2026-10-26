"""Run the tempfile-dependent tests when the sandbox blocks mkdtemp subdirectories.

Some hosts refuse `os.makedirs()` inside a `tempfile.mkdtemp()` directory (WinError 5), which makes
every test built on `TemporaryDirectory` fail for environmental reasons. This runner swaps in a
plain directory under `var/tmpshim/`, so those tests still execute and prove the code, not the host.

    python tools/run_shimmed_tests.py
"""


import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, ".pylibs"))

import shutil

SHIM = os.path.join(ROOT, "var", "tmpshim")
shutil.rmtree(SHIM, ignore_errors=True)
os.makedirs(SHIM, exist_ok=True)
counter = [0]


class ShimTempDir:
    def __enter__(self):
        counter[0] += 1
        path = os.path.join(SHIM, f"t{counter[0]}")
        os.makedirs(path, exist_ok=True)
        self.path = path
        return path

    def __exit__(self, *exc):
        return False


tempfile.TemporaryDirectory = ShimTempDir
tempfile.mkdtemp = lambda *a, **k: ShimTempDir().__enter__()


loader = unittest.TestLoader()
suite = unittest.TestSuite()
for module in (
    "tests.architecture.test_saveload",
    "tests.architecture.test_pygame_saveload",
    "tests.presenter.test_resume",
    "tests.architecture.test_pygame_menu",
):
    suite.addTests(loader.loadTestsFromName(module))

result = unittest.TextTestRunner(verbosity=1).run(suite)
print("failures:", len(result.failures), "errors:", len(result.errors), "run:", result.testsRun)
