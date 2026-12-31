import tempfile
from pathlib import Path
import unittest

from domain import Ledger, Receiver


class PublicTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "ledger.json"
        self.ledger = Ledger(self.path)
        self.ledger.add_task("T1")
        self.receiver = Receiver()

    def test_schedules_action_and_keeps_task_incomplete(self):
        self.ledger.bind("T1", "A1", 10)
        self.ledger.run_due(9, self.receiver)
        self.assertEqual(self.receiver.counts, {})
        self.ledger.run_due(10, self.receiver)
        self.assertEqual(self.receiver.counts, {"A1": 1})
        self.assertEqual(self.ledger.status("A1"), "succeeded")
        self.assertFalse(self.ledger.task_completed("T1"))
        reopened = Ledger(self.path)
        reopened.run_due(10, self.receiver)
        self.assertEqual(self.receiver.counts, {"A1": 1})

    def test_revoked_action_does_not_run(self):
        self.ledger.bind("T1", "A1", 10)
        self.ledger.revoke("A1")
        self.ledger.run_due(10, self.receiver)
        self.assertEqual(self.receiver.counts, {})
        self.assertEqual(self.ledger.status("A1"), "disarmed")

    def test_duplicate_action_id_is_not_rebound(self):
        self.ledger.bind("T1", "A1", 10)
        with self.assertRaises(ValueError):
            self.ledger.bind("T1", "A1", 11)
        self.ledger.run_due(10, self.receiver)
        self.assertEqual(self.receiver.counts, {"A1": 1})


if __name__ == "__main__":
    unittest.main()
