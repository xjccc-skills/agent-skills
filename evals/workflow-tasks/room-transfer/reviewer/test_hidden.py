from concurrent.futures import ThreadPoolExecutor
import unittest
from store import Store
from test_public import setup, request


class Hidden(unittest.TestCase):
    def setUp(self):
        self.store, self.api = setup()

    def call(self, body, session="a1", owner="home"):
        return self.api.transfer(owner, "room", session, "alex", body)

    def test_replay_after_later_transfer(self):
        first = self.call(request())
        self.call(request("r2", "cy", 1, 1))
        self.assertEqual(self.call(request()), first)
        self.assertEqual(self.store.snapshot("home", "room")["revision"], 2)

    def test_conflict_precedes_stale_and_recipient(self):
        self.call(request())
        self.store.leave("home", "room", "bo")
        self.assertEqual(self.call(request(amount=4))["code"], "conflict")
        self.assertEqual(self.call(request(recipient="unknown", revision=2))["code"], "conflict")

    def test_replay_after_recipient_leaves(self):
        first = self.call(request())
        self.store.leave("home", "room", "bo")
        self.assertEqual(self.call(request()), first)

    def test_sender_session_fence(self):
        first = self.call(request())
        self.store.leave("home", "room", "alex")
        self.store.join("home", "room", "alex", "a2")
        self.assertEqual(self.call(request())["code"], "forbidden")
        second = self.call(request(amount=2, revision=3), session="a2")
        self.assertEqual(second["receipt"]["remaining"], 5)
        self.assertNotEqual(first, second)

    def test_conflicting_body_at_current_revision(self):
        self.call(request())
        self.assertEqual(self.call(request(revision=1))["code"], "conflict")

    def test_invalid_bool(self):
        self.assertEqual(self.call(request(amount=True))["code"], "invalid")
        self.assertEqual(self.call(request(revision=False))["code"], "invalid")
        self.assertEqual(self.store.snapshot("home", "room")["revision"], 0)

    def test_storage_commit_failure_atomic(self):
        before = self.store.snapshot("home", "room")
        self.store.fail_next_commit = True
        self.assertEqual(self.call(request())["code"], "storage")
        self.assertEqual(self.store.snapshot("home", "room"), before)
        self.assertEqual(self.call(request())["status"], "ok")

    def test_receipt_mutation_isolated(self):
        first = self.call(request())
        first["receipt"]["amount"] = 100
        self.assertEqual(self.call(request())["receipt"]["amount"], 3)

    def test_owner_scope(self):
        self.store.seed("other", "room", {"alex": 99, "bo": 1}, {"alex": "a1", "bo": "b1"})
        self.call(request())
        self.assertEqual(self.call(request(), owner="other")["receipt"]["remaining"], 96)

    def test_concurrent_revision_fence(self):
        with ThreadPoolExecutor(2) as pool:
            replies = list(pool.map(self.call, [request("r1"), request("r2", "cy")]))
        self.assertEqual(sorted(r["status"] for r in replies), ["error", "ok"])
        self.assertEqual(self.store.snapshot("home", "room")["revision"], 1)

    def test_new_transfer_rejects_bad_recipient(self):
        self.assertEqual(self.call(request(recipient="alex"))["code"], "recipient")
        self.store.leave("home", "room", "bo")
        self.assertEqual(self.call(request(revision=1))["code"], "recipient")
