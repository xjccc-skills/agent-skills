"""Start from broken files and exercise both direct and typed proposals offline."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from theater12 import OWNERS, ROOT, check, install, path, public, render
from score12 import score
from decisions12 import compile_rule
from trial12 import PINS, host, trial

DIRECT = {
    "seat": dict(center="abs(:seat - 21) <= 3"),
    "stock": dict(available="CASE WHEN :capacity < :sold+:held THEN 0 ELSE :capacity-:sold-:held END"),
    "audit": dict(pit="bad", deck="ok", wing="unknown", balcony="bad", box="unknown", foyer="ok"),
    "restore": dict(condition=":same=1 AND :cursor>=0 AND :cursor<:duration", incoming=":cursor",
                    prior=":saved", fallback=0),
    "send": dict(frame=":seconds*24+120"), "read": dict(seconds="(:frame-120)/24"),
    "locker": dict(blocks="CASE WHEN :minutes<=10 THEN 0 WHEN :minutes>100 THEN 6 ELSE (:minutes+4)/15 END"),
}
TYPED = {
    "seat": dict(origin="21", radius="3", comparison="<="),
    "stock": dict(sold="-", held="-", negative="zero", missing="null"),
    "restore": dict(same="1", lower=">=", upper="<", use=":cursor", keep=":saved", fallback="0"),
    "send": dict(scale="24", bias="120", direction="encode"),
    "read": dict(scale="24", bias="120", direction="decode"),
    "locker": dict(free="10", length="15", rounding="up", cap="6"),
}


def answer(r):
    return dict(model=host.MODEL, done=True, done_reason="stop", prompt_eval_count=10, eval_count=7,
                message={"content": host.encode(r)})


def fixture_docs(args, **kwargs):
    names = ("clean-code", "development-delivery", "development-team")
    name = names[next(pins.index(args[-1]) for pins in PINS.values() if args[-1] in pins)]
    return (ROOT / "evals/development-upgrade/r19/fixtures" / f"{name}.md").read_bytes()


class Project(unittest.TestCase):
    def test_references_and_starters(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "theater"
            install(folder)
            for task, owners in OWNERS.items():
                self.assertNotEqual(score(folder, task), "111")
                self.assertFalse(all(r["passed"] for r in check(folder, public(task))))
                for typed in (False, True):
                    for owner in owners:
                        source = (compile_rule(owner, TYPED[owner]) if typed and owner in TYPED
                                  else render(owner, DIRECT[owner]))
                        path(folder, owner).write_text(source)
                    self.assertTrue(all(r["passed"] for r in check(folder, public(task))), task)
                    self.assertEqual(score(folder, task), "111")

    @patch("trial12.subprocess.check_output", side_effect=fixture_docs)
    def test_tools(self, _mock):
        for task, owners in OWNERS.items():
            for arm in PINS:
                responses = TYPED if task == "R" and arm == "r12" else DIRECT
                with self.subTest(task=task, arm=arm), patch.object(
                        host, "api", side_effect=[answer(responses[owner]) for owner in owners]):
                    self.assertEqual(trial(task, arm)["stopped"], "passed")
