"""Offline audit tests with synthetic calls and no requirement for historical blobs."""
from copy import deepcopy
from io import StringIO
import unittest
from unittest.mock import Mock, patch

from trial import trial
from verify import validate, write


class Audit(unittest.TestCase):
    @patch("trial.guide", return_value="test")
    def test_reconstruct_retry_and_reject_changes(self, _):
        def response(text):
            return dict(choices=[dict(text=text, finish_reason="stop")],
                        usage=dict(prompt_tokens=20, completion_tokens=4, total_tokens=24))

        model = Mock(side_effect=[response("r < 0"), response("r <= 0")])
        row = trial(model, "A", "r7")
        self.assertEqual(model.call_count, 2)
        result = validate(row)
        self.assertEqual((result["tokens"], result["fixed"], result["missed"]), (48, 1, 0))
        for field in ("request", "usage", "versions", "checks"):
            changed = deepcopy(row)
            if field == "request":
                changed["calls"][1]["request"] = "different"
            elif field == "usage":
                changed["calls"][0]["usage"]["total_tokens"] = 0
            else:
                changed[field].pop()
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate(changed)
        with self.assertRaises(ValueError):
            write([row, row], StringIO())
