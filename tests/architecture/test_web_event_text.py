"""The web view must not drift from the presenter's battle-log translation.

render_event() in frontend/presenter/base.py is the authority. The browser cannot call Python,
so it carries the same table; these tests pin the two together for every kind the backend can
actually emit, and pin the (pre-existing) kinds that neither side renders yet.
"""

import os
import re
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PRESENTER = os.path.join(PROJECT_ROOT, "frontend", "presenter", "base.py")
WEB_TABLE = os.path.join(PROJECT_ROOT, "frontend", "webview", "eventtext.js")
EVENT_CONSTANTS = os.path.join(PROJECT_ROOT, "backend", "domain", "events.py")
BACKEND_DIR = os.path.join(PROJECT_ROOT, "backend")

# Emitted by the backend, rendered by neither the presenter nor the web view. Locked here so
# that fixing one side forces a matching change on the other instead of silent drift.
UNRENDERED = {"block", "card_removed", "detonate", "energy_next", "intent", "skip_relic", "stunned"}


def _read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def presenter_kinds():
    return set(re.findall(r'if kind == "([a-z_]+)":', _read(PRESENTER)))


def web_kinds():
    text = _read(WEB_TABLE)
    body = text[text.index("const RULES = {"):]
    return set(re.findall(r"^  ([a-z_]+):\s*\(", body, flags=re.MULTILINE))


def emitted_kinds():
    """Union of the named constants and the ev("<kind>", ...) literals."""
    kinds = set(re.findall(r'^[A-Z_]+ = "([a-z_]+)"', _read(EVENT_CONSTANTS), flags=re.MULTILINE))
    for folder, _dirs, names in os.walk(BACKEND_DIR):
        for name in names:
            if not name.endswith(".py"):
                continue
            with open(os.path.join(folder, name), encoding="utf-8") as handle:
                kinds.update(re.findall(r'ev\(\s*"([a-z_]+)"', handle.read()))
    return kinds


class WebEventTextTest(unittest.TestCase):
    def test_web_and_presenter_agree_on_every_emittable_kind(self):
        mismatched = sorted(
            kind for kind in emitted_kinds()
            if (kind in presenter_kinds()) != (kind in web_kinds())
        )
        self.assertEqual([], mismatched, "eventtext.js and presenter/base.py disagree on these kinds")

    def test_web_does_not_invent_kinds(self):
        stray = sorted(web_kinds() - emitted_kinds())
        self.assertEqual([], stray, "eventtext.js names kinds the backend cannot emit: %s" % stray)

    def test_the_unrendered_gap_is_unchanged(self):
        unrendered = {kind for kind in emitted_kinds() if kind not in presenter_kinds()}
        self.assertEqual(
            sorted(UNRENDERED),
            sorted(unrendered),
            "the set of events no view renders changed: update eventtext.js and this list together",
        )


if __name__ == "__main__":
    unittest.main()
