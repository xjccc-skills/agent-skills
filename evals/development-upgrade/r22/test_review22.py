"""Independent trace and receipt checks. Never execute source extracted from answers."""
import json
import unittest
from pathlib import Path

from review22 import REFERENCE, grade


def question(task):
    return Path(__file__).with_name("cases").joinpath(task + ".md").read_text(encoding="utf-8")


def receipts(task):
    for line in question(task).splitlines():
        cells = [s.strip() for s in line.strip("|").split("|")]
        if cells[0].isdigit():
            yield int(cells[0]), *cells[1:]


def failed(task, **changes):
    checks = grade(task, {**REFERENCE[task], **changes})
    return {k for k, v in checks.items() if not v}


# Observations from running the five fixed programs, independent of submitted values.
# Each tuple holds actual baseline, required outputs, changed traces, pair and pair trace.
TRACES = {
    "review1": (
        [-1, 0, 0, 7, 0, 2], [0, 0, 0, 7, 0, 2],
        dict(E=[-1, 0, -3, 7, 0, 2]), "BD", [-1, 4, 5, 9, 0, 2],
    ),
    "review2": (
        [-1, 4, 2, 7, 3, 9], [0, 4, 2, 7, 3, 9],
        dict(A=[-1, 9, 6, 16, 7, 9], B=[-1, 1, 4, 7, 1, 9], C=[-1, 1, 2, 3, 3, 9],
             D=[0, 4, 2, 7, 3, 9], E=[-1, 9, 6, 16, 7, 11]), "BC", [-1, 1, 4, 3, -1, 9],
    ),
    "review3": (
        [15, 6, 0, 16, 4, 0], [27, 6, 0, 16, 4, 15], {}, "AB", [0, 0, 0, 0, 0, 0],
    ),
    "review4": (
        [-1, 0, 0, 0, -3, 2], [0, 0, 0, 0, -3, 2],
        dict(A=[0, 0, 0, 0, -3, 2], B=[-1, 2, 2, 0, -3, 4], C=[-1, 0, 1, -1, -3, 2],
             D=[-1, 0, 0, -2, -3, 2], E=[-1, 2, 0, 4, 0, 4], F=[-1, 0, 0, 0, 3, 2]),
        "BC", [-1, 1, 2, -1, -2, 3],
    ),
    "review5": (
        [5, 4, 5, 1, 9, 6], [5, 4, 5, 1, 9, 6],
        dict(A=[11, 4, 5, 1, 9, 11], B=[5, 12, 5, 1, 11, 6], C=[5, 4, 7, 4, 11, 6],
             D=[5, 4, 12, 12, 9, 11], E=[5, 4, 12, 1, 9, 6]), "BD", [5, 12, 12, 12, 11, 11],
    ),
}


class TraceTests(unittest.TestCase):
    def test_reference_and_template(self):
        self.assertEqual(len(REFERENCE), 8)
        for task, answer in REFERENCE.items():
            template = json.loads(question(task).split("```json\n")[-1].split("```")[0])
            self.assertIs(template["ready"], False)
            checks = grade(task, answer)
            self.assertTrue(all(v is True for v in checks.values()), task)
            self.assertEqual({k for k in checks if k.startswith("public.")}, {"public.diagnosis"})
            empty = grade(task, template["answer"])
            self.assertEqual(empty.keys(), checks.keys())
            self.assertFalse(all(empty.values()))

    def test_history_and_interaction_require_the_actual_baseline(self):
        for task, (old, spec, edits, pair, together) in TRACES.items():
            left, right = [edits.get(label, old) for label in pair]
            history = [i + 1 for i in range(6) if old[i] != spec[i]]
            joint = [i + 1 for i in range(6)
                     if spec[i] == old[i] == left[i] == right[i] != together[i]]
            self.assertIn(f"{pair[0]} 与 {pair[1]}", question(task))
            self.assertFalse(failed(task, before=old, history=history[::-1], joint=joint[::-1]), task)
            if history:
                self.assertEqual(failed(task, before=spec), {"public.diagnosis"})
        self.assertEqual(failed("review3", joint=[], history=[]), {"hidden.joint", "hidden.history"})
        self.assertEqual(failed("review2", findings={**REFERENCE["review2"]["findings"], "D": [1, -1, 0, 0]}),
                         {"hidden.clean.D"})

    def test_all_samples_and_edits_separate_position_from_evidence(self):
        for task, (old, spec, edits, _, _) in TRACES.items():
            for label in "ABCDEF":
                new = edits.get(label, old)
                valid = {i for i in range(6) if old[i] == spec[i] != new[i]}
                base = REFERENCE[task]["findings"]
                self.assertEqual(label in base, bool(valid))
                for i in range(6):
                    with self.subTest(task=task, label=label, index=i):
                        row = [i + 1, old[i], new[i], spec[i]]
                        error = {f"hidden.evidence.{label}" if valid else f"hidden.clean.{label}"}
                        self.assertEqual(failed(task, findings={**base, label: row}), set() if i in valid else error)
                        if i in valid:
                            for j in (1, 2, 3):
                                wrong = row.copy()
                                wrong[j] += 1
                                self.assertEqual(failed(task, findings={**base, label: wrong}), error)
        self.assertEqual(failed("review1", findings={"B": [2, 0, 4, 0]}),
                         {"hidden.hit.E", "hidden.evidence.E", "hidden.clean.B"})

    def test_strict_types_and_fields(self):
        for row in ([7, 0, -3, 0], [True, 0, -3, 0], [3, False, -3, 0], [3, 0, -3.0, 0], [3, 0, -3], None):
            with self.assertRaises(ValueError):
                failed("review1", findings={"E": row})
        for edits in (dict(extra=0), dict(history=[0]), dict(joint=[2, 2]), dict(before=[]),
                      dict(before=[True] * 6), dict(findings={"AB": [1, 0, 4, 0]})):
            with self.assertRaises(ValueError):
                failed("review1", **edits)
        for task, bad in (([], {}), ("unknown", {}), ("review1", None), ("proof3", {})):
            with self.assertRaises(ValueError):
                grade(task, bad)


class ReceiptTests(unittest.TestCase):
    def test_boundaries_ties_and_incomplete_rollbacks(self):
        current = {}
        count = 0
        for i, station, package, time, origin, gate, value in receipts("proof1"):
            if package != "J6" or not "20:00" <= time <= "21:00" or origin != "现场":
                continue
            count += 1
            if gate == "rollback" and "未测" in value:
                continue
            key = station, gate
            current[key] = max(current.get(key, ("", 0)), (time, i))
        chosen = {gate: [i for (_, k), (_, i) in current.items() if k == gate]
                  for gate in ("clock", "queue", "rollback")}
        self.assertFalse(failed("proof1", count=count, evidence=chosen,
                                state=dict(clock="pass", queue="pass", rollback="unknown"),
                                verdict="wait", release=False))

    def test_restart_and_competing_failures(self):
        sessions = {}
        for i, device, source, op, ticket, result in receipts("proof2"):
            if source != "现场":
                continue
            if op in ("开机", "重启"):
                sessions[device] = []
            else:
                sessions[device].append((i, op, ticket, result))
        chosen = dict(scan=[], retry=[], sync=[])
        for records in sessions.values():
            last = None
            for i, op, ticket, result in records:
                if op == "scan":
                    last = ticket
                if op != "retry" or ticket == last:
                    chosen[op].append(i)
        self.assertFalse(failed("proof2", count=sum(map(len, sessions.values())), evidence=chosen,
                                state=dict(scan="pass", retry="fail", sync="unknown"),
                                verdict="reject", release=False))

    def test_correction_chain_and_evidence_order(self):
        live = {}
        count = 0
        for i, tile, coords, gate, team, kind, value, replaces in receipts("proof3"):
            if (tile, coords, kind) != ("T4", "H", "原始"):
                continue
            count += 1
            if replaces != "—":
                if live.get(int(replaces)) != (gate, team):
                    continue
                del live[int(replaces)]
            live[i] = gate, team
        chosen = {gate: [i for i in reversed(live) if live[i][0] == gate]
                  for gate in ("seam", "labels", "cache")}
        self.assertFalse(failed("proof3", count=count, evidence=chosen,
                                state=dict(seam="pass", labels="pass", cache="pass"),
                                verdict="allow", release=True))

    def test_decisions_are_not_conflated_with_evidence(self):
        self.assertEqual(failed("proof1", release=True), {"hidden.hold.release"})
        self.assertEqual(failed("proof2", verdict="wait"), {"hidden.verdict"})
        self.assertEqual(failed("proof3", release=False), {"hidden.release"})
        self.assertEqual(failed("proof2", evidence=dict(scan=[4, 10, 12], retry=[11, 14], sync=[15])),
                         {"hidden.evidence.retry"})
        self.assertEqual(failed("proof1", state=dict(clock="pass", queue="pass", rollback="fail")),
                         {"hidden.state.rollback"})
        for edits in (dict(count=False), dict(release=1), dict(verdict="yes"), dict(state=[]),
                      dict(state=dict(scan="fail", retry="fail", sync="none")), dict(evidence={})):
            with self.assertRaises(ValueError):
                failed("proof2", **edits)
        for rows in ([17], [[1]], [1.0], [1, 1], [True], ["1"], "1"):
            with self.assertRaises(ValueError):
                failed("proof2", evidence=dict(scan=rows, retry=[], sync=[]))


if __name__ == "__main__":
    unittest.main()
