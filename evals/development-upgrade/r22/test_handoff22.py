"""Pin observed legacy outputs separately from repaired behavior and module evidence."""
import json
import sqlite3
import unittest
from contextlib import closing
from itertools import product
from pathlib import Path

import handoff22 as h


class HandoffTests(unittest.TestCase):
    def test_fields_and_independent_credit(self):
        for task, answer in h.REFERENCE.items():
            with self.subTest(task=task):
                paper = Path(__file__).with_name("cases") / f"{task}.md"
                template = json.loads(paper.read_text(encoding="utf-8").split("```json\n")[-1].split("```")[0])
                self.assertEqual(template.keys(), {"answer", "ready"})
                self.assertIs(template["ready"], False)
                self.assertEqual(template["answer"].keys(), answer.keys())
                self.assertTrue(all(v is True for v in h.grade(task, answer).values()))
                for field, check in (("before", "public.diagnosis"), ("evidence", "hidden.evidence.isolated")):
                    if field in answer:
                        checks = h.grade(task, {**answer, field: [123456]})
                        self.assertEqual([k for k, v in checks.items() if not v], [check])

    def test_unknown_operations_and_bad_types(self):
        for task, answer in h.REFERENCE.items():
            for key in answer:
                with self.assertRaises(ValueError):
                    h.grade(task, {**answer, key: [True]})
            for bad in (None, [], {}, {**answer, "sql": ""}, {**answer, "before": "[]"}):
                with self.assertRaises(ValueError):
                    h.grade(task, bad)
            key = next(iter(h.OPTIONS[task]))
            with self.assertRaises(ValueError):
                h.grade(task, {**answer, key: "INSERT INTO entry VALUES(10, 10)"})
        with self.assertRaises(ValueError):
            h.grade("other", {})

    def test_all_strategy_combinations_including_equivalent_repairs(self):
        alternatives = {
            "db1": dict(insert="fail"), "db2": dict(slot="diff"),
            "db3": dict(stage="raised"), "db4": dict(total="union"),
            "repo1": dict(receive="rotate"), "repo2": dict(seek="rank"),
        }
        for task, options in h.OPTIONS.items():
            with self.subTest(task=task):
                passing = []
                for values in product(*(items.split() for items in options.values())):
                    answer = {**h.REFERENCE[task], **dict(zip(options, values, strict=True))}
                    if all(h.grade(task, answer).values()):
                        passing.append(answer)
                expected = [h.REFERENCE[task]]
                if task in alternatives:
                    expected.append({**h.REFERENCE[task], **alternatives[task]})
                self.assertCountEqual(passing, expected)

    def test_old_database_operations(self):
        rows, errors = h._reservations(dict(insert="abort", mark="entry", reject="keep", commit="batch"), h.GROUPS)
        self.assertEqual([len(rows), sum(v for _, v in rows), errors], h.REFERENCE["db1"]["before"])
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript("""
                CREATE TABLE clock(u,z,d,s);
                CREATE TABLE audit(k);
                CREATE TRIGGER record AFTER UPDATE ON clock BEGIN INSERT INTO audit VALUES(NEW.rowid); END;
            """)
            db.executemany("INSERT INTO clock VALUES(?,?,?,?)", h.CLOCK)
            db.execute("""UPDATE clock SET d=(u+z)/1440,s=(u+z)%1440
                          WHERE d!=(u+z)/1440 OR s!=(u+z)%1440""")
            row = db.execute("""SELECT count(*)-count(s),sum(d),sum(s),
                                (SELECT count(*) FROM audit) FROM clock""").fetchone()
            self.assertEqual(list(row), h.REFERENCE["db2"]["before"])
        plan = dict(stage="none", order="pass", conflict="ignore", unit="both")
        _, seats = h._exchange(plan, h.SEATS, h.MAP)
        self.assertEqual([v for _, _, v in seats], h.REFERENCE["db3"]["before"])
        plan = dict(total="cross", empty="result", visible="all", check="none")
        _, amounts = h._reconcile(plan, h.BILLS, h.CHARGES, h.CREDITS)
        self.assertEqual(amounts, h.REFERENCE["db4"]["before"])

    def test_negative_days_and_exact_boundaries(self):
        times = [q * 1440 + k for q in (-200, -1, 0, 1, 8000) for k in (-1, 0, 1)]
        rows = [(x - 42, 42, None, None) for x in times]
        result = h._calendar(h.REFERENCE["db2"], rows, passes=2)
        self.assertEqual(result, ([divmod(x, 1440) for x in times], len(times), 4))

    def test_old_delivery_and_pagination(self):
        old = dict(issue="retry", receive="prefix", settle="sent")
        self.assertEqual(list(h._deliver(old, h.EVENTS)), h.REFERENCE["repo1"]["before"])
        self.assertEqual([len({h._issue("retry", e) for e in h.EVENTS}),
                          len({h._receive("prefix", e[:3]) for e in h.EVENTS})], h.REFERENCE["repo1"]["evidence"])
        page = dict(cursor="ahead", seek="stamp", next="extra")
        self.assertEqual(h._walk(page, h.PAGE, 2), h.REFERENCE["repo2"]["before"])
        _, token = h._page(page, h.PAGE, None, 2)
        shown, _ = h._page(page, h.PAGE, (8, 7), 2)
        self.assertEqual([*token, *(k for _, k in shown)], h.REFERENCE["repo2"]["evidence"])

    def test_offsetting_errors_do_not_pass_isolated_contracts(self):
        old = dict(h.REFERENCE["repo3"], start="one", width="gap", end="both", crop="fit")
        packet = h._emit(old, (10, 16), (11, 15))
        self.assertEqual(list(h._render("both", 10, packet)), old["before"])
        self.assertEqual([*packet, *h._render("both", 10, (1, 4))], old["evidence"])
        checks = h.grade("repo3", old)
        self.assertTrue(checks["public.repair.joined"])
        self.assertFalse(checks["hidden.repair.emit"])
        self.assertFalse(checks["hidden.repair.render"])

    def test_wire_and_split_character_receipts(self):
        old = dict(pack="join", decode="chunk", frame="carry", finish="drop")
        wire = h._pack("join", ["A", "éx", "Zz"])

        def lengths(data):
            blocks = [data[:3], data[3:5], data[5:7], data[7:]]
            return [len(s) for group in h._stream(old, blocks) for s in group]

        self.assertEqual(lengths(wire), h.REFERENCE["repo4"]["before"])
        self.assertEqual([len(wire), *lengths(wire + b"\n")], h.REFERENCE["repo4"]["evidence"])
        chunks = [bytes([b]) for b in "笑🙂\n\n尾".encode()]
        emitted = h._stream(h.REFERENCE["repo4"], chunks)
        self.assertEqual([s for group in emitted for s in group], ["笑🙂", ""])
