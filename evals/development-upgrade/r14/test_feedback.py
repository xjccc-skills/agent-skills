"""Tool regressions only. Model performance is scored from the archived jobs."""
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cases14 import probes
from project14 import HERE, ROOT, Project, normalize, path
from patch_feedback import contrast, edit_id
from test_editor import FIX
from trial14 import PINS, host, trial
from verify14 import effective, validate, write


class Editing(unittest.TestCase):
    def test_accept_exact_wrapper_or_body(self):
        for name in ("remaining", "seek"):
            code, wrapped = normalize(name, FIX[name])
            self.assertFalse(wrapped)
            self.assertEqual(normalize(name, code), (code, True))
            self.assertEqual(normalize(name, code.removeprefix("export ")), (code, True))
            with self.assertRaises(ValueError):
                normalize(name, code.replace(name+"(", "other("))

    def test_python_extra_definition_and_disallowed_call(self):
        text = (HERE / path("lower")).read_text()
        for bad in (text + "\ndef extra():\n    return 1", "return round(ms)", "import os", ""):
            with self.assertRaises(ValueError):
                normalize("lower", bad)

    def test_typescript_rejected_before_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Project(Path(tmp))
            for body in ("return true;\n}\nfunction extra() { return 1;", "return Boolean(muted);", "return 1;"):
                p.write({"active": normalize("active", body)[0]})
                with self.assertRaises(ValueError):
                    p.check(probes("A"))
                self.assertEqual(p.counts["batches"], 0)

    def test_local_declaration_audit_is_opt_in_and_rejects_assignment(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Project(Path(tmp))
            body = "let value = 1; return value;"
            p.write({"rotate": normalize("rotate", body)[0]})
            with self.assertRaises(ValueError):
                p.check(probes("S"))
        with tempfile.TemporaryDirectory() as tmp:
            p = Project(Path(tmp), allow_local_let=True)
            p.write({"rotate": normalize("rotate", body)[0]})
            self.assertEqual(p.check(probes("S"))[0]["result"], {"selected": 1})
            p.write({"rotate": normalize("rotate", "let value = 1; value = 2; return value;")[0]})
            with self.assertRaises(ValueError):
                p.check(probes("S"))

    def test_nearest_control_and_type_distinction(self):
        def row(x, y, passed):
            return dict(target="demo", sample={"n": x, "other": y}, expected=x, passed=passed)
        rows = [row(2, False, False), row(3, 0, True), row(19, False, True), row(4, False, True)]
        self.assertEqual(contrast(rows), [rows[0], rows[-1]])
        self.assertEqual(contrast(rows[1:]), [])
        self.assertEqual(contrast([rows[0]]), [rows[0]])
        with self.assertRaises(ValueError):
            contrast(rows + [dict(rows[0], target="another")])

    def test_new_scope_reopens_file(self):
        key = edit_id("a", "f", "return 3")
        self.assertEqual(key, edit_id("a", "f", "return 3  "))
        self.assertNotEqual(key, edit_id("b", "f", "return 3"))
        self.assertNotEqual(key, edit_id("a", "g", "return 3"))

    def test_effectiveness_forbids_regression(self):
        self.assertTrue(effective("010", "110"))
        self.assertFalse(effective("100", "011"))
        self.assertFalse(effective("011", "011"))


def docs(args, **kwargs):
    # A shallow CI checkout has no prior blobs. The mock tests need both headings.
    roles = ("clean-code", "development-delivery", "development-team")
    name = roles[next(pins.index(args[-1]) for pins in PINS.values() if args[-1] in pins)]
    return (ROOT / "evals/development-upgrade/r19/fixtures" / f"{name}.md").read_bytes()


class Archive(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("trial14.subprocess.check_output", side_effect=docs))

    def fake(self, task, arm, edits):
        def api(_, request):
            answer = {k: edits[k] for k in request["format"]["required"]}
            return dict(model=host.MODEL, done=True, done_reason="stop", prompt_eval_count=17,
                        eval_count=11, message={"content": host.encode(answer)})
        with patch.object(host, "api", side_effect=api):
            return dict(trial(task, arm), job=7)

    def test_duplicate_has_cost_but_no_extra_probe(self):
        edits = dict(remaining="return {'total': total, 'left': 0}")
        old, new = [validate(self.fake("B", a, edits)) for a in PINS]
        for row in (old, new):
            self.assertEqual((row["tokens"], row["retries"], row["effective"]), (56, 1, 0))
            self.assertEqual(row["fixed"], 0)
        self.assertEqual((old["skipped"], new["skipped"]), (0, 1))
        self.assertGreater(old["test_inputs"], new["test_inputs"])

    def test_hidden_failure_is_never_a_complete_fix(self):
        code = "if total == 23:\n    return {}\n" + FIX["remaining"]
        result = validate(self.fake("B", "r14", dict(remaining=code)))
        self.assertEqual((result["false_pass"], result["fixed"], result["missed"]), (1, 0, 1))

    def test_both_arms_accept_wrapped_sources(self):
        edits = {k: normalize(k, FIX[k])[0] for k in ("lower", "upper")}
        for arm in PINS:
            row = validate(self.fake("R", arm, edits))
            self.assertEqual((row["fixed"], row["wrapped"], row["effective"]), (1, 2, 1))

    def test_fresh_sender_wire_and_integrated_score(self):
        record = self.fake("T", "r14", FIX)
        self.assertEqual(record["turns"][0]["stages"][1]["wire"], {"seconds": 1})
        self.assertEqual(len(record["calls"]), 2)
        self.assertEqual(record["stop"], "passed")

    def test_unchanged_control_blocks_boundary_regression(self):
        # One more success on the lower edge cannot compensate for losing the upper edge.
        edits = iter(["return tick > start && tick < end && !muted;",
                      "return tick >= start && tick <= end && !muted;"])
        def api(_, request):
            return dict(model=host.MODEL, done=True, done_reason="stop", prompt_eval_count=24,
                        eval_count=12, message={"content": host.encode({"active": next(edits)})})
        with patch.object(host, "api", side_effect=api):
            row = trial("A", "r14")
        self.assertIsNone(row["turns"][1]["stages"][0]["chosen"])
        self.assertEqual(row["turns"][0]["files"], row["turns"][1]["files"])

    def test_archive_integrity(self):
        row = self.fake("C", "r14", FIX)
        with self.assertRaises(ValueError):
            write([row, row], io.StringIO())
        for invalid in ([], row["calls"]*2, [dict(row["calls"][0], request="wrong")]):
            with self.assertRaises(ValueError):
                validate(dict(row, calls=invalid))
        row["turns"][0]["files"]["verdict"] = "altered"
        with self.assertRaises(ValueError):
            validate(row)
