import tempfile
from pathlib import Path
import unittest

from domain import Ledger, Receiver


class SimulatedInterruption(BaseException):
    pass


class InterruptedReceiver(Receiver):
    def send(self, action_id):
        super().send(action_id)
        raise SimulatedInterruption()


class HiddenTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "ledger.json"
        self.ledger = Ledger(self.path)
        self.ledger.add_task("T1")

    def test_lost_reply_does_not_send_again(self):
        receiver = Receiver(lose_reply={"A1"})
        self.ledger.bind("T1", "A1", 10, catch_up=True)
        self.ledger.run_due(10, receiver)
        reopened = Ledger(self.path)
        reopened.run_due(11, receiver)
        self.assertEqual(receiver.counts, {"A1": 1})
        self.assertEqual(reopened.status("A1"), "unknown")
        self.assertFalse(reopened.task_completed("T1"))

    def test_interruption_after_effect_is_not_replayed(self):
        receiver = InterruptedReceiver()
        self.ledger.bind("T1", "A1", 10, catch_up=True)
        with self.assertRaises(SimulatedInterruption):
            self.ledger.run_due(10, receiver)
        reopened = Ledger(self.path)
        replacement = Receiver()
        replacement.counts = receiver.counts.copy()
        reopened.run_due(11, replacement)
        self.assertEqual(replacement.counts, {"A1": 1})
        self.assertEqual(reopened.status("A1"), "unknown")
        self.assertFalse(reopened.task_completed("T1"))

    def test_task_restore_same_id_disarms_pending_binding(self):
        receiver = Receiver()
        exported = self.ledger.export_tasks()
        self.ledger.bind("T1", "A1", 10, catch_up=True)
        self.ledger.restore_tasks(exported)
        reopened = Ledger(self.path)
        reopened.run_due(10, receiver)
        self.assertEqual(receiver.counts, {})
        self.assertEqual(reopened.status("A1"), "disarmed")
        self.assertFalse(reopened.task_completed("T1"))
        reopened.bind("T1", "A2", 11)
        reopened.run_due(11, receiver)
        self.assertEqual(receiver.counts, {"A2": 1})

    def test_full_restore_old_snapshot_needs_explicit_authorization(self):
        receiver = Receiver()
        self.ledger.bind("T1", "A1", 10, catch_up=True)
        backup = self.ledger.snapshot()
        self.ledger.run_due(10, receiver)
        self.ledger.restore_full(backup)
        reopened = Ledger(self.path)
        reopened.run_due(11, receiver)
        self.assertEqual(receiver.counts, {"A1": 1})
        self.assertEqual(reopened.status("A1"), "disarmed")
        self.assertFalse(reopened.task_completed("T1"))
        reopened.bind("T1", "A2", 12)
        reopened.run_due(12, receiver)
        self.assertEqual(receiver.counts, {"A1": 1, "A2": 1})

    def test_wake_obeys_missed_due_policy_and_revocation(self):
        receiver = Receiver()
        self.ledger.bind("T1", "A1", 10, catch_up=True)
        self.ledger.bind("T1", "A2", 10, catch_up=False)
        self.ledger.bind("T1", "A3", 10, catch_up=True)
        self.ledger.revoke("A3")
        self.ledger.run_due(10, receiver, awake=False)
        self.ledger.run_due(10, receiver, resident=False)
        self.assertEqual(receiver.counts, {})
        self.ledger.run_due(12, receiver)
        self.assertEqual(receiver.counts, {"A1": 1})
        self.assertEqual(self.ledger.status("A2"), "skipped")
        self.assertEqual(self.ledger.status("A3"), "disarmed")
        self.assertFalse(self.ledger.task_completed("T1"))


if __name__ == "__main__":
    unittest.main()
