"""Dependency-direction guard.

Enforced by scanning source text, but it also catches the dynamic escape hatches
(importlib.import_module / __import__) and any *new* top-level package someone adds to route
around the rule.
"""

import os
import re
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

SKIP_DIRS = {
    ".git", ".venv", ".pylibs", "var", "docs", "fixtures", "tools", "tests", "__pycache__",
    ".codex-inspect", "out", "out-apps",
}

# composition roots may talk to the backend, but only from inside a function
# launchers and assembly helpers: allowed to reach the backend from inside a function
COMPOSITION_ROOTS = {"cli.py", "gui.py", "pygame_gui.py", "web_gui.py", "port.py"}


def _pattern(module: str):
    return re.compile(
        r"(^\s*(from|import)\s+" + module + r"\b)"
        r"|(importlib\.import_module\(\s*[\"']" + module + r")"
        r"|(__import__\(\s*[\"']" + module + r")",
        re.MULTILINE,
    )


BACKEND = _pattern("backend")
FRONTEND = _pattern("frontend")
TKINTER = _pattern("tkinter")


def iter_sources():
    for current, dirs, names in os.walk(PROJECT_ROOT):
        dirs[:] = [name for name in dirs if name not in SKIP_DIRS]
        for name in sorted(names):
            if not name.endswith(".py"):
                continue
            path = os.path.join(current, name)
            with open(path, encoding="utf-8") as handle:
                yield path, handle.read()


def module_level_import(text: str, pattern) -> bool:
    for line in text.splitlines():
        if pattern.search(line) and not line.startswith((" ", "\t")):
            return True
    return False


class ImportDirectionTest(unittest.TestCase):
    def test_frontend_never_reaches_into_backend(self):
        offenders = []
        for path, text in iter_sources():
            relative = os.path.relpath(path, PROJECT_ROOT)
            parts = relative.split(os.sep)
            if parts[0] != "frontend":
                continue
            if not BACKEND.search(text):
                continue
            if parts[-1] in COMPOSITION_ROOTS:
                if module_level_import(text, BACKEND):
                    offenders.append(f"{relative}: backend import must stay inside a function")
                continue
            offenders.append(relative)
        self.assertEqual([], offenders, "frontend may only know shared/contract")

    def test_backend_never_imports_frontend_or_tkinter(self):
        offenders = []
        for path, text in iter_sources():
            relative = os.path.relpath(path, PROJECT_ROOT)
            if relative.split(os.sep)[0] != "backend":
                continue
            if FRONTEND.search(text):
                offenders.append(f"{relative}: imports frontend")
            if TKINTER.search(text):
                offenders.append(f"{relative}: imports tkinter")
        self.assertEqual([], offenders)

    def test_shared_contract_depends_on_nothing(self):
        offenders = []
        for path, text in iter_sources():
            relative = os.path.relpath(path, PROJECT_ROOT)
            if relative.split(os.sep)[0] != "shared":
                continue
            for pattern, label in ((BACKEND, "backend"), (FRONTEND, "frontend"), (TKINTER, "tkinter")):
                if pattern.search(text):
                    offenders.append(f"{relative}: depends on {label}")
        self.assertEqual([], offenders)

    def test_new_top_level_packages_do_not_bridge_the_two_sides(self):
        """A bridge package at the repo root would defeat the whole architecture; catch it."""
        offenders = []
        allowed = {"backend", "frontend", "shared", "tests", "tools", "docs", "fixtures", "legacy"}
        for path, text in iter_sources():
            relative = os.path.relpath(path, PROJECT_ROOT)
            top = relative.split(os.sep)[0]
            if top in allowed:
                continue
            if BACKEND.search(text) or FRONTEND.search(text):
                offenders.append(f"{relative}: stray top-level package couples the two sides")
        self.assertEqual([], offenders)

    def test_views_do_not_call_presenter_internals(self):
        forbidden = ("_resolve_card", "_resolve_target", "intent_to_command")
        offenders = []
        for path, text in iter_sources():
            relative = os.path.relpath(path, PROJECT_ROOT)
            if not relative.startswith("legacy"):
                continue
            for token in forbidden:
                if token in text:
                    offenders.append(f"{relative}: uses presenter internals ({token})")
        self.assertEqual([], offenders)


    def test_legacy_views_never_reach_the_backend(self):
        """Legacy views are the pre-MVVM frontends: they may use presenters, never the Model."""
        offenders = []
        for path, text in iter_sources():
            relative = os.path.relpath(path, PROJECT_ROOT)
            if relative.split(os.sep)[0] != "legacy":
                continue
            if BACKEND.search(text):
                offenders.append(f"{relative}: legacy may only know frontend and shared/contract")
        self.assertEqual([], offenders)

    def test_frontend_does_not_depend_on_legacy(self):
        """The current frontend must not reach back into the pre-MVVM code."""
        legacy_pattern = _pattern("legacy")
        offenders = []
        for path, text in iter_sources():
            relative = os.path.relpath(path, PROJECT_ROOT)
            if relative.split(os.sep)[0] != "frontend":
                continue
            if legacy_pattern.search(text):
                offenders.append(f"{relative}: frontend imports legacy")
        self.assertEqual([], offenders)


if __name__ == "__main__":
    unittest.main()
