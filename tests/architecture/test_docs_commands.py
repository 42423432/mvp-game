"""Documentation guard: the commands and paths the docs print must actually exist.

The python views moved to legacy/ in ac93ef6, but seven documents kept telling readers to run
`python -m frontend.gui` (and `.cli`, `.pygame_gui`) — a dead onboarding path that nothing
caught, because tests only ever imported real modules. These tests make the docs part of the
build: every `python -m <module>` must resolve, and every tools/ or fixtures/ path a doc
mentions must be on disk.
"""

import importlib.util
import os
import re
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

# only the project's own packages are enforced here: a doc that names a third-party module
# (`python -m pip`) depends on the host, and would make this test flaky instead of useful
PROJECT_PACKAGES = {"backend", "frontend", "shared", "legacy", "tests"}

COMMAND = re.compile(r"python3?\s+-m\s+([A-Za-z_][\w.]*)")
DOC_PATH = re.compile(r"(?:tools|fixtures|docs/images)/[\w.\-/]+\.(?:py|md|txt|json|gif|png)")
FENCE = re.compile(r"^\s*(\`\`\`|~~~)")


def doc_files():
    paths = [os.path.join(PROJECT_ROOT, "README.md"), os.path.join(PROJECT_ROOT, "legacy", "README.md")]
    docs_dir = os.path.join(PROJECT_ROOT, "docs")
    for name in sorted(os.listdir(docs_dir)):
        if name.endswith(".md"):
            paths.append(os.path.join(docs_dir, name))
    return [path for path in paths if os.path.isfile(path)]


def scan(pattern):
    for path in doc_files():
        doc = os.path.relpath(path, PROJECT_ROOT)
        with open(path, encoding="utf-8") as handle:
            for number, line in enumerate(handle, 1):
                for match in pattern.finditer(line):
                    yield doc, number, match.group(0) if pattern is DOC_PATH else match.group(1)


class DocumentedCommandTest(unittest.TestCase):
    def test_every_documented_module_resolves(self):
        missing = []
        for doc, number, module in scan(COMMAND):
            if module.split(".")[0] not in PROJECT_PACKAGES:
                continue
            try:
                spec = importlib.util.find_spec(module)
            except (ImportError, ValueError):
                spec = None  # a missing parent package is just as dead as a missing module
            if spec is None:
                missing.append(f"{doc}:{number}: python -m {module}")
        self.assertEqual([], missing, "docs point at modules that do not exist:\n" + "\n".join(missing))

    def test_the_scan_actually_reaches_the_documents(self):
        # a broken glob would make the test above pass by finding nothing at all
        documents = {doc for doc, _, _ in scan(COMMAND)}
        self.assertIn("README.md", documents)
        self.assertIn(os.path.join("docs", "DEMO.md"), documents)
        self.assertIn(os.path.join("docs", "VIEWS.md"), documents)

    def test_every_documented_tool_path_exists(self):
        missing = []
        for doc, number, path in scan(DOC_PATH):
            if not os.path.exists(os.path.join(PROJECT_ROOT, path)):
                missing.append(f"{doc}:{number}: {path}")
        self.assertEqual([], missing, "docs point at files that do not exist:\n" + "\n".join(missing))


if __name__ == "__main__":
    unittest.main()
