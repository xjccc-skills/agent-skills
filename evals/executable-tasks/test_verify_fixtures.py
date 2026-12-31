"""Small synthetic regressions for the curated fixture verifier."""

from pathlib import Path
import tempfile
import unittest

from verify_fixtures import VerificationError, verify_case


PUBLIC = """import unittest
from domain import value

class Public(unittest.TestCase):
    def test_returns_integer(self):
        self.assertIsInstance(value(), int)
"""
HIDDEN = """import unittest
from domain import value

class Hidden(unittest.TestCase):
    def test_expected_value(self):
        self.assertEqual(value(), 2)

    def test_positive(self):
        self.assertGreater(value(), 1)
"""


class VerifyFixtureTests(unittest.TestCase):
    def case(self, *, hidden=HIDDEN, starter="def value(): return 0\n"):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name) / "case"
        (root / "starter").mkdir(parents=True)
        (root / "reviewer").mkdir()
        files = {
            "starter/README.md": "Synthetic contract\n",
            "starter/domain.py": starter,
            "starter/test_public.py": PUBLIC,
            "reviewer/reference.py": "def value(): return 2\n",
            "reviewer/test_hidden.py": hidden,
        }
        for name, content in files.items():
            (root / name).write_text(content, encoding="utf-8")
        return root

    def test_intentional_failures_and_reference_pass(self):
        checks = verify_case(self.case())
        self.assertEqual(checks["starter/public"].count, 1)
        self.assertEqual(len(checks["starter/hidden"].failed), 2)
        self.assertFalse(checks["reference/hidden"].failed)

    def test_hidden_can_reuse_public_fixture_setup(self):
        hidden = HIDDEN.replace("from domain import value", "from test_public import value")
        checks = verify_case(self.case(hidden=hidden))
        self.assertEqual(checks["starter/hidden"].count, 2)
        self.assertEqual(len(checks["starter/hidden"].failed), 2)
        self.assertFalse(checks["reference/hidden"].failed)

    def test_rejects_already_passing_starter(self):
        with self.assertRaisesRegex(VerificationError, "at least two distinct"):
            verify_case(self.case(starter="def value(): return 2\n"))

    def test_rejects_import_error_instead_of_regression(self):
        with self.assertRaisesRegex(VerificationError, "errors"):
            verify_case(self.case(hidden="import nonexistent_fixture_module\n"))

    def test_rejects_missing_file(self):
        root = self.case()
        (root / "reviewer/reference.py").unlink()
        with self.assertRaisesRegex(VerificationError, "missing or non-local"):
            verify_case(root)

    def test_rejects_no_tests(self):
        with self.assertRaisesRegex(VerificationError, "nonempty"):
            verify_case(self.case(hidden="# no tests\n"))

    def test_rejects_skipped_test(self):
        hidden = HIDDEN + """
    @unittest.skip("skip is not evidence")
    def test_skipped(self):
        pass
"""
        with self.assertRaisesRegex(VerificationError, "skipped"):
            verify_case(self.case(hidden=hidden))


if __name__ == "__main__":
    unittest.main()
