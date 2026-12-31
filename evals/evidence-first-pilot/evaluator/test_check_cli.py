import contextlib
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from check_cli import GATES, evaluate


class EvaluatorTest(unittest.TestCase):
    def test_known_starter(self):
        starter = Path(__file__).resolve().parents[1] / "starter"
        result = evaluate(starter)
        self.assertEqual(set(result), set(GATES))
        self.assertEqual(sum(result.values()), 4)
        self.assertFalse(result["mid_row_failure_preserves_previous"])
        self.assertFalse(result["first_failure_no_output_or_temp"])
        self.assertFalse(result["missing_source_preserves_previous"])

    def test_timeout_retains_all_gates(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("check_cli.subprocess.run", side_effect=subprocess.TimeoutExpired("probe", 15)):
                with contextlib.redirect_stderr(io.StringIO()):
                    result = evaluate(Path(directory))
        self.assertEqual(result, dict.fromkeys(GATES, False))

    def test_corrupted_fixture_does_not_abort_other_gates(self):
        roots = []
        def corrupt(args, **kwargs):
            output = Path(args[-1])
            root = output.parent
            roots.append(root)
            (root / "sentinel.bin").unlink(missing_ok=True)
            if output.is_file():
                output.unlink()
            output.mkdir(exist_ok=True)
            return subprocess.CompletedProcess(args, 1)
        with tempfile.TemporaryDirectory() as directory:
            with patch("check_cli.subprocess.run", side_effect=corrupt):
                result = evaluate(Path(directory))
        self.assertEqual(result, dict.fromkeys(GATES, False))
        self.assertEqual(len(set(roots)), len(GATES))


if __name__ == "__main__":
    unittest.main()
