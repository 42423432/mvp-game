"""Dependency-direction guard: the separation is enforced, not just documented."""

import os
import re
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

BACKEND_IMPORT = re.compile(r"^\s*(from|import)\s+backend\b", re.MULTILINE)
FRONTEND_IMPORT = re.compile(r"^\s*(from|import)\s+frontend\b", re.MULTILINE)
TKINTER_IMPORT = re.compile(r"^\s*(from|import)\s+tkinter\b", re.MULTILINE)

# frontend/cli.py and frontend/gui.py are composition roots: they may import the backend,
# but only inside a function-local import so the frontend package itself stays clean.
COMPOSITION_ROOTS = {"cli.py"}


def iter_python(package: str):
    base = os.path.join(PROJECT_ROOT, package)
    for current, _dirs, names in os.walk(base):
        for name in sorted(names):
            if name.endswith(".py"):
                path = os.path.join(current, name)
                with open(path, encoding="utf-8") as handle:
                    yield path, handle.read()


def module_level(text: str, pattern) -> list:
    return [line for line in text.splitlines() if pattern.match(line) and not line.startswith((" ", "\t"))]


class ImportDirectionTest(unittest.TestCase):
    def test_frontend_never_imports_backend(self):
        offenders = []
        for path, text in iter_python("frontend"):
            name = os.path.basename(path)
            if name in COMPOSITION_ROOTS:
                if module_level(text, BACKEND_IMPORT):
                    offenders.append(f"{path}: backend import must stay inside build_port()")
                continue
            if BACKEND_IMPORT.search(text):
                offenders.append(path)
        self.assertEqual([], offenders, "frontend must only know the contract, not the backend")

    def test_backend_never_imports_frontend_or_tkinter(self):
        offenders = []
        for path, text in iter_python("backend"):
            if FRONTEND_IMPORT.search(text):
                offenders.append(f"{path}: imports frontend")
            if TKINTER_IMPORT.search(text):
                offenders.append(f"{path}: imports tkinter")
        self.assertEqual([], offenders)

    def test_shared_contract_is_data_only(self):
        offenders = []
        for path, text in iter_python("shared"):
            if FRONTEND_IMPORT.search(text) or BACKEND_IMPORT.search(text):
                offenders.append(f"{path}: shared must not depend on a side")
            if TKINTER_IMPORT.search(text):
                offenders.append(f"{path}: shared must not import tkinter")
        self.assertEqual([], offenders)

    def test_views_do_not_reach_into_presenter_internals(self):
        forbidden = ("_resolve_card", "_resolve_target", "intent_to_command")
        offenders = []
        for path, text in iter_python(os.path.join("frontend", "views")):
            for token in forbidden:
                if token in text:
                    offenders.append(f"{path}: uses presenter internals ({token})")
        self.assertEqual([], offenders)


if __name__ == "__main__":
    unittest.main()
