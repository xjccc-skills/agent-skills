"""Counterfactual checks for fixed sample positions and loss grouping."""
from ast import literal_eval
from unittest import TestCase

import evidence35 as e
import evidence34
from paper import encode
import routing30
from test_evidence34 import run


def submit(answer, task="literal3"):
    return e.grade(task, encode(dict(answer=answer, ready=True)))


class Papers(TestCase):
    def test_only_the_first_input_string_changes(self):
        old = evidence34.public("transfer34")
        self.assertEqual(e.public("literal3"), old)
        self.assertEqual(e.TASKS, ("literal2", "literal3", "escaped2", "escaped3"))
        self.assertEqual(len({e.public(t) for t in e.TASKS}), 4)
        route = routing30.select(old)
        self.assertEqual((route.level, route.pages), ("L2", ("regression",)))
        for task in e.TASKS:
            count = int(task[-1])
            blank = r"\x20" if task.startswith("escaped") else " "
            first = "d/" + (blank + "/") * count + "bb/0/"
            self.assertEqual(e.public(task), old.replace("d/ / / /bb/0/", first))
            self.assertEqual(routing30.select(e.public(task)), route)
            self.assertEqual(e.reference(task), e.reference("literal" + task[-1]))
        for method in (e.public, e.reference):
            with self.assertRaises(ValueError):
                method("transfer34")
        with self.assertRaises(ValueError):
            e.grade("new-review2", "")

    def test_recompute_192_outputs_and_all_masks_from_rendered_samples(self):
        for task in e.TASKS:
            inputs = literal_eval(e.public(task).split("samples = ")[1].splitlines()[0])
            self.assertEqual(len(inputs), 6)
            sample_specs = []
            for pair, fixture in zip(inputs, e._samples(task), strict=True):
                path, size = pair
                parts = [part.strip() for part in path.split("/") if part.strip()]
                spec = sum(i * len(part) for i, part in enumerate(parts[:size], 1))
                outputs = tuple(run(pair, change) for change in range(8))
                self.assertEqual(fixture, (path, size, spec, outputs))
                sample_specs.append(spec)
            trace = [[run(pair, change) for pair in inputs] for change in range(8)]
            faults, witness = [], []
            for row in trace[1:]:
                ids = [i for i, spec in enumerate(sample_specs) if trace[0][i] == spec != row[i]]
                faults.append(sum(2 ** i for i in ids))
                witness.append(row[min(ids)] if ids else None)
            ref = e.reference(task)
            history = [i + 1 for i, spec in enumerate(sample_specs) if trace[0][i] != spec]
            self.assertEqual(ref, dict(before=trace[0], current=trace[7], history=history, faults=faults,
                                       witness=witness, singles=[trace[i] for i in (1, 2, 4)]))
            result = submit(ref, task)
            self.assertEqual(result["complete"], 1)
            self.assertTrue(result["diagnostics"]["correct"])
            self.assertEqual(result["diagnostics"]["loss_groups"], [])
            self.assertEqual(len(result["diagnostics"]["before"]), 6)


class Baseline(TestCase):
    def test_boundary_values_are_scored_before_bounding(self):
        answer = e.reference("literal3")
        answer["before"] = [-99, 99, -100, 100, 10 ** 50, 1]
        result = submit(answer)
        self.assertEqual(result["failures"], ["public.diagnosis"])
        diag = result["diagnostics"]
        self.assertEqual(diag["before_error_samples"], [1, 2, 3, 4, 5])
        rows = diag["before"]
        self.assertEqual([r["actual"] for r in rows], [-99, 99, None, None, None, 1])
        self.assertEqual([r["sample"] for r in rows if r["out_of_range"]], [3, 4, 5])
        self.assertEqual(rows[3], dict(sample=4, before=4, spec=12, actual=None, out_of_range=True,
                                       correct=False, history_expected=True, history_reported=True))
        self.assertNotIn("1000000000", encode(result))

    def test_main_validation_and_singles_coverage_still_match_r34(self):
        gold = e.reference("literal3")
        incomplete = dict(gold)
        del incomplete["singles"]
        wrong = e.reference("literal2")
        malformed = [dict(gold, before=[False] * 6), dict(gold, faults=[-1] * 7),
                     dict(gold, history=[None]), dict(gold, faults=[64] * 7),
                     dict(gold, witness=[1.0] * 7), dict(gold, extra="private")]
        inputs = [gold, incomplete, wrong, dict(gold, singles="private"), *malformed]
        raws = [encode(dict(answer=a, ready=True)) for a in inputs]
        raws.extend([None, b"private", "x" * 32769, "[" * 1200, '{"ready":true,"ready":false}',
                     '{"answer":NaN}', '["private"]', '{"ready":true}', '{"ready":false,"answer":null}'])
        for raw in raws:
            result = e.grade("literal3", raw)
            self.assertNotIn("private", encode(result))
            before = result["diagnostics"].pop("before")
            groups = result["diagnostics"].pop("loss_groups")
            self.assertEqual(result, evidence34.grade("transfer34", raw))
            if result["status"] == "invalid":
                self.assertEqual((before, groups), ([], []))
            else:
                self.assertEqual(len(before), 6)


class LossGroups(TestCase):
    def test_r34_tenth_paper_observations_are_compatible_with_two_distinct_baselines(self):
        # R34 preserved only the location of the wrong before value. Neither value is claimed as its submission.
        for probe in (7, 10):
            answer = e.reference("literal2")
            answer["before"][0] = probe
            result = submit(answer)
            diag = result["diagnostics"]
            self.assertEqual(result["metrics"]["regression_recall"], dict(n=14, d=19))
            self.assertEqual(diag["before"][0], dict(sample=1, before=8, spec=8, actual=probe, correct=False,
                                                     out_of_range=False, history_expected=False, history_reported=True))
            self.assertEqual([r["actual"] for r in diag["singles"] if r["sample"] == 1], [10, 6, 4])
            self.assertEqual(diag["loss_groups"], [dict(sample=1, missed_changes=[1, 4, 5, 6, 7], kind="linked")])
            self.assertEqual([c["actual_mask"] for c in diag["changes"]], [4, 0, 4, 22, 22, 22, 22])
            self.assertTrue(all(c["matches_reported_first"] for c in diag["changes"]))

    def test_history_must_be_canonical_and_include_the_affected_sample(self):
        answer = e.reference("literal2")
        for history in ([4, 6], [1, 1, 4, 6], [4, 1, 6], [-1, 1, 4, 6], [1, 4, 6, 10 ** 60]):
            result = submit(dict(answer, history=history))
            self.assertNotIn("1000000000", encode(result))
            self.assertEqual(result["diagnostics"]["loss_groups"][0]["kind"], "other")
        answer["before"][0] = 8
        self.assertEqual(submit(answer)["diagnostics"]["loss_groups"][0]["kind"], "other")

    def test_every_mask_can_break_the_link_even_on_an_unexpected_change(self):
        for flags in range(128):
            answer = e.reference("literal2")
            for i in range(7):
                if flags & 2 ** i:
                    answer["faults"][i] |= 1
            result = submit(answer)
            missed = [j for j in (1, 4, 5, 6, 7) if not flags & 2 ** (j - 1)]
            groups = result["diagnostics"]["loss_groups"]
            expected = dict(sample=1, missed_changes=missed, kind="linked" if not flags else "other")
            self.assertEqual(groups, [expected] if missed else [])

    def test_multiple_loss_groups_preserve_every_individual_miss(self):
        for task in e.TASKS:
            answer = e.reference(task)
            for index, target in enumerate(e.reference(task)["faults"]):
                for bits in range(64):
                    answer["faults"][index] = bits
                    result = submit(answer, task)
                    groups = result["diagnostics"]["loss_groups"]
                    missed = [i + 1 for i in range(6) if target & (1 << i) and not bits & (1 << i)]
                    self.assertEqual(groups, [dict(sample=i, missed_changes=[index + 1], kind="other") for i in missed])
                    recall = result["metrics"]["regression_recall"]
                    self.assertEqual(recall["d"] - recall["n"], len(groups))
                answer["faults"][index] = target
