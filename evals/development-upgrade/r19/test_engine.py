from collections import Counter
from itertools import permutations, product
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from engine19 import ARMS, MODELS, PINS, VERSION, GUIDES, check_model, host, sequence, trial
from batch_repair import batch_size, behavior, boundary_pair
from check import grade_file
from issue19 import packet
from station import OWNERS
from test_station import FIX
from workspace19 import HERE


def fake(_, body):
    values = {}
    for field in body["format"]["properties"]:
        k, mode = field.split("_")
        values[field] = ("" if mode == "expr" else "return ") + FIX[k]
    return dict(model=body["model"], done=True, done_reason="stop", prompt_eval_count=12, eval_count=15,
                message=dict(content=json.dumps(values)))


class Engine(unittest.TestCase):
    def test_schedule(self):
        orders = Counter(tuple(sequence(t, i, r)) for t, i, r in product(OWNERS, range(3), [1, 2]))
        self.assertEqual(orders, Counter({x: 2 for x in permutations(ARMS)}))

    def test_success_and_replay(self):
        with patch.object(host, "api", side_effect=fake):
            for arm in ARMS:
                args = ("B", arm, MODELS["large"], PINS["large"], VERSION)
                r = trial(*args)
                self.assertEqual(len(r["calls"]), 2 if arm == "r19" else 1)
                self.assertEqual(r["stop"], "passed")
                self.assertEqual(r["turns"], trial(*args, iter(r["calls"]))["turns"])

    def test_identical_failures_and_adaptation(self):
        def miss(*args):
            resp = fake(*args)
            fields = json.loads(resp["message"]["content"])
            if "usage_body" in fields:
                fields["usage_body"] = "return 17" if len(fields) == 2 else "return 16 + 1"
                resp["message"]["content"] = json.dumps(fields)
            return resp
        with patch.object(host, "api", side_effect=miss):
            r = trial("B", "r19", MODELS["large"], PINS["large"], VERSION)
        self.assertEqual([len(x["owners"]) for x in r["turns"][0]["stages"]], [2, 1, 1])
        self.assertEqual(r["suppressed"], ["usage"])
        self.assertEqual(r["stop"], "repeated_behavior")

    def test_changed_snapshot_and_types(self):
        rows = [dict(target="x", sample={"x": n}, result=4, expected=n, passed=False) for n in [0, 2, 1]]
        self.assertNotEqual(behavior("one", rows), behavior("two", rows))
        self.assertEqual(boundary_pair(rows), [rows[0], rows[2]])
        with self.assertRaises(ValueError):
            batch_size([1, 0])

    def test_remote_refused(self):
        with patch.object(host, "api", side_effect=[{"models": [{"name": "a", "digest": "f"*64}]},
                                                    {"remote_model": "a"}]):
            with self.assertRaises(ValueError):
                check_model("a")
        with self.assertRaises(ValueError):
            check_model("m:cloud")

    def test_material_and_answers(self):
        self.assertEqual(packet("r19"), (HERE / "TRY.md").read_text())
        self.assertNotIn(GUIDES["r19"][0], packet("blank"))
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "answer.json"
            answer = {k: "return " + value for k, value in FIX.items()}
            file.write_text(json.dumps(answer))
            self.assertEqual([r["fixed"] for r in grade_file(file)], [1, 1])
            file.write_text('{"target":1,"target":2}')
            with self.assertRaises(ValueError):
                grade_file(file)
