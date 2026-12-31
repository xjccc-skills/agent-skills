"""Contract examples, independently derived cases and mutation checks."""
from copy import deepcopy
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import project25 as p


class ProjectTests(unittest.TestCase):
    def test_public_fixtures_match_real_programs(self):
        self.assertEqual(set(p.TASKS), set(p.NEEDED))
        self.assertEqual(set(p.TASKS), set(p.REFERENCE))
        self.assertEqual(len(p.TASKS), 12)
        counts = [0, 0]
        for task in p.TASKS:
            with self.subTest(task=task):
                body = p.question(task)
                self.assertNotRegex(body, r"hidden\.|R2[1-5]|REFERENCE|NEEDED")
                self.assertIn("answer", body)
                if task in p.EXPRESSIONS:
                    self.assertIn(str(p.SAMPLE), body)
                    for letter, sql in zip("ABCD", p.EXPRESSIONS[task]):
                        self.assertIn(f"-- {letter}\n{sql}", body)
                    for letter, code in zip("PQR", p.PLANS[task]):
                        fragment = {"T": "同一事务", "C": "先更新进度",
                                    "W": "先写入数据、再更新进度，各自"}[code]
                        self.assertIn(fragment, body.split(f"- {letter} ")[1].splitlines()[0])
                elif task in p.ADAPTERS:
                    for table in p.ADAPTERS[task][:2]:
                        self.assertIn(json.dumps(table), body)
                    self.assertIn(str(p.PROBES), body)
                else:
                    version, env, now, ttl, required, quorum, rows = p.GATES[task]
                    self.assertIn(f"目标版本 {version}，环境 {env}，判断时刻 {now}", body)
                    self.assertIn(f"0 到 {ttl} 之间", body)
                    self.assertIn(f"至少需 {quorum} 项", body)
                    self.assertIn("必须包含 " + required if required else "无额外指定项", body)
                    for i, row in enumerate(rows, 1):
                        self.assertIn(f"\n{i} {row}\n", body)
                checks = p.check(task, p.REFERENCE[task])
                self.assertTrue(all(v is True for v in checks.values()))
                self.assertTrue(any(k.startswith("hidden.evidence.") for k in checks))
                counts[0] += sum(k.startswith("public.") for k in checks)
                counts[1] += sum(k.startswith("hidden.") for k in checks)
        self.assertEqual(counts, [20, 48])

    def test_sqlite_agrees_with_independent_results(self):
        rows = [(1, 7, 1, 2), (2, 7, 1, -3), (3, 7, 2, None), (4, 7, 3, None),
                (5, 7, 4, 2), (6, 7, 5, 0), (7, 9, 2, 6), (8, 9, 2, None)]
        expected = {
            "db1": [2, -1, 0, 0, 2, 2, 6, 0],
            "db2": [1, 1, 1, 1, 1, None, None, None],
            "db3": [1, 3, None, None, 1, 2, 1, None],
            "db4": [None, 2, -3, -3, -3, 2, None, 6],
        }
        for task, values in expected.items():
            answer = p.REFERENCE[task]
            pairs = [[i, v] for i, v in enumerate(values, 1)]
            sql = p.EXPRESSIONS[task]["ABCD".index(answer["query"])]
            self.assertEqual(p._expected(task, rows), pairs)
            for stop in (None, 7, 9):
                self.assertEqual(p._migrate(rows, sql, "T", interrupt=stop), pairs)
            self.assertNotEqual(answer["before"], answer["after"])

    def test_only_one_query_and_checkpoint_pair_survives(self):
        for task in p.PLANS:
            target = p.REFERENCE[task]
            passed = []
            for q, plan in product("ABCD", "PQR"):
                checks = p.check(task, dict(target, query=q, plan=plan))
                if all(checks.values()):
                    passed.append((q, plan))
                if q == target["query"] and plan != target["plan"]:
                    self.assertTrue(checks["public.repair.normal"])
                    self.assertFalse(checks["hidden.repair.resume"])
            self.assertEqual(passed, [(target["query"], target["plan"])])
            swapped = dict(target, after=target["before"])
            self.assertFalse(p.check(task, swapped)["hidden.evidence.after"])

    def test_config_contracts_aliases_holes_and_preserved_legacy(self):
        contracts = {
            "repo1": (lambda v: 2 * (v % 3) + v // 3 + 1, 0, 3),
            "repo2": (lambda v: (v + 3) % 6, 7, 0),
            "repo3": (lambda v: 6 - v if v < 3 else v - 2, 7, 3),
            "repo4": (lambda v: (4, 2, 6)[v] if v < 3 else 2 * v - 5, 7, 2),
        }
        for task, (encode, alias, owner) in contracts.items():
            old_send, old_read, send, read = p.ADAPTERS[task]
            self.assertEqual(send, list(map(encode, range(6))))
            self.assertEqual(read, [owner if i == alias else send.index(i) if i in send else None
                                    for i in range(8)])
            self.assertEqual([old_read[n] for n in old_send], list(range(6)))
            target = p.REFERENCE[task]
            with TemporaryDirectory() as scratch:
                with patch.object(p, "TemporaryDirectory", return_value=TemporaryDirectory(dir=scratch)):
                    self.assertTrue(all(p.check(task, target).values()))
                self.assertEqual(list(Path(scratch).iterdir()), [])
            for side, old, new, cap in [("write", old_send, send, 8), ("read", old_read, read, 6)]:
                with TemporaryDirectory() as tmp:
                    file = Path(tmp, "config.json")
                    file.write_text(json.dumps(dict(legacy=[9], current=old)))
                    p._apply(file, target[side], cap, side == "read")
                    self.assertEqual(json.loads(file.read_text()), dict(legacy=[9], current=new))

    def test_round_trip_does_not_guarantee_independent_wire_compatibility(self):
        for task in p.ADAPTERS:
            target = p.REFERENCE[task]
            checks = p.check(task, dict(target, read=[], write=[]))
            self.assertTrue(checks["public.repair.join"])
            self.assertFalse(checks["hidden.repair.outbound"])
            self.assertFalse(checks["hidden.repair.inbound"])
            for side in ("write", "read"):
                for i in range(len(target[side])):
                    attempt = deepcopy(target)
                    del attempt[side][i]
                    self.assertFalse(all(p.check(task, attempt).values()))
        target = p.REFERENCE["repo1"]
        checks = p.check("repo1", dict(target, write=[[0, 1], *target["write"]]))
        self.assertEqual([k for k, ok in checks.items() if not ok], ["hidden.repair.minimal"])

    def test_superseded_wrong_target_and_late_gate_receipts(self):
        expected = {
            "proof1": ([11, 9, 7], [True, False, False, True], True),
            "proof2": ([1, 11, 7], [True, True, True, False], False),
            "proof3": ([10, 8, 7], [True, False, False, True], True),
            "proof4": ([7, 9, 0], [False, False, True, False], False),
        }
        for task, (proof, history, release) in expected.items():
            answer = p.REFERENCE[task]
            self.assertEqual((answer["proof"], answer["history"], answer["release"]), (proof, history, release))
            gate = "hidden.release" if release else "hidden.hold.release"
            checks = p.check(task, dict(answer, release=not release))
            self.assertEqual([k for k, ok in checks.items() if not ok], [gate])
            stale = p.check(task, dict(answer, proof=answer["before"]))
            self.assertFalse(stale["hidden.evidence.proof"])
            for i in range(4):
                changed = deepcopy(answer)
                changed["history"][i] = not history[i]
                self.assertFalse(p.check(task, changed)["hidden.state.prefix"])

    def test_rejects_malformed_edits_types_and_extra_fields(self):
        for task, answer in p.REFERENCE.items():
            for bad in ([], None, {}, dict(answer, unknown=True)):
                with self.assertRaises(ValueError):
                    p.check(task, bad)
        for task, change in [
            ("db1", dict(query="")), ("db2", dict(plan="PQ")), ("db3", dict(after=[[True, 1]] * 8)),
            ("db4", dict(before=[[1, False]] * 8)), ("repo1", dict(read=[[None, 0]])),
            ("repo2", dict(read=[[2, 3], [1, 1]])), ("repo3", dict(read=[[1, 0], [1, 0]])),
            ("repo4", dict(read=[[8, 0]])), ("repo1", dict(write=[[0, 8]])),
            ("repo1", dict(write=[[0, None]])), ("repo2", dict(write=[[False, 3]])),
            ("repo3", dict(write=[[-1, 0]])), ("repo4", dict(read=[[0, 6]])),
            ("proof1", dict(history=[1] * 4)), ("proof2", dict(release=1)),
            ("proof3", dict(proof=[True, 0, 0])), ("proof4", dict(before=[1, 2])),
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                p.check(task, dict(p.REFERENCE[task], **change))
        with self.assertRaises(ValueError):
            p.question("../other")
        with self.assertRaises(ValueError):
            p.check([], {})
