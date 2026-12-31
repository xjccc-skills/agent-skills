import unittest
from domain import Store


class HiddenDraftTests(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.session = self.store.activate("alice")

    def save(self, revision=0, patch=None, operation="op", draft="d", session=None):
        return self.store.save(
            self.session if session is None else session,
            draft,
            revision,
            {"title": "first"} if patch is None else patch,
            operation,
        )

    def test_retried_operation_returns_original_receipt_after_later_save(self):
        first = self.save()
        self.save(1, {"note": "second"}, "b")
        self.assertEqual(self.save(), first)
        self.assertEqual(self.store.read(self.session, "d")["draft"]["revision"], 2)

    def test_id_conflict_takes_priority_over_base_revision_conflict(self):
        self.save()
        self.assertEqual(
            self.save(0, {"title": "changed"}),
            {"status": "operation_conflict"},
        )

    def test_id_conflict_with_new_base_does_not_write(self):
        first = self.save()
        self.assertEqual(self.save(1), {"status": "operation_conflict"})
        self.assertEqual(self.store.read(self.session, "d"), first)

    def test_operation_ids_are_per_draft(self):
        first = self.save()
        other = self.save(patch={"title": "another"}, draft="other")
        self.assertEqual(other["status"], "ok")
        self.assertEqual(self.store.read(self.session, "d"), first)
        self.assertEqual(self.save(), first)

    def test_contents_and_receipts_do_not_cross_account_activation(self):
        first = self.save()
        bob = self.store.activate("bob")
        self.assertEqual(self.store.read(bob, "d")["draft"]["revision"], 0)
        self.assertEqual(self.save(patch={"title": "bob"}, session=bob)["status"], "ok")
        alice = self.store.activate("alice")
        self.assertEqual(self.store.read(alice, "d"), first)
        self.assertEqual(self.save(session=alice), first)

    def test_old_session_rejected_even_for_original_receipt(self):
        self.save()
        new_session = self.store.activate("alice")
        self.assertEqual(self.save(), {"status": "inactive"})
        self.assertEqual(self.store.read(self.session, "d"), {"status": "inactive"})
        self.assertEqual(self.save(session=new_session)["status"], "ok")

    def test_invalid_patch_does_not_partially_modify_draft(self):
        first = self.save()
        self.assertEqual(
            self.save(1, {"title": "changed", "revision": 100}, "b"), {"status": "invalid"}
        )
        self.assertEqual(self.store.read(self.session, "d"), first)
        self.assertEqual(self.save(1, {"title": "changed"}, "b")["status"], "ok")

    def test_invalid_empty_patch_and_operation_id(self):
        self.assertEqual(self.save(patch={}), {"status": "invalid"})
        self.assertEqual(self.save(operation=""), {"status": "invalid"})
        self.assertEqual(self.store.read(self.session, "d")["draft"]["revision"], 0)

    def test_invalid_revision_bool(self):
        self.assertEqual(self.save(False), {"status": "invalid"})

    def test_rejected_stale_operation_does_not_reserve_id(self):
        self.save()
        self.assertEqual(self.save(0, {"note": "second"}, "b")["status"], "stale")
        result = self.save(1, {"note": "second"}, "b")
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["draft"]["note"], "second")

    def test_patch_mutation_does_not_rewrite_idempotency_identity(self):
        patch = {"title": "first", "note": "kept"}
        first = self.save(patch=patch)
        patch["title"] = "mutated"
        self.assertEqual(self.save(patch=patch), {"status": "operation_conflict"})
        self.assertEqual(self.save(patch={"note": "kept", "title": "first"}), first)

    def test_response_mutation_does_not_rewrite_receipt_or_current_state(self):
        result = self.save()
        expected = {"status": "ok", "draft": result["draft"].copy()}
        result["draft"]["title"] = "tampered"
        self.assertEqual(self.store.read(self.session, "d"), expected)
        self.assertEqual(self.save(), expected)

    def test_inactive_session_precedes_argument_checks(self):
        self.store.activate("bob")
        self.assertEqual(self.save(-1, {}, ""), {"status": "inactive"})
