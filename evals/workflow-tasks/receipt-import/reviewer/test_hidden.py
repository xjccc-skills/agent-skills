import unittest
from test_public import setup, fields


class Hidden(unittest.TestCase):
    def setUp(self):
        self.store, self.api = setup()

    def proposal(self, shop="Cafe"):
        ticket = self.api.begin("image-a")["ticket"]
        self.api.complete(ticket, fields(shop))
        return ticket

    def test_new_scan_fences_late_reply(self):
        older = self.api.begin("image-a")["ticket"]
        newer = self.proposal("Shop B")
        self.assertEqual(self.api.complete(older, fields("Shop A"))["status"], "stale")
        self.assertEqual(self.api.save(newer, 0)["draft"]["fields"]["shop"], "Shop B")

    def test_account_activation_fences_old_proposal(self):
        old = self.proposal()
        self.api.activate("owner-b", "b")
        self.assertEqual(self.api.save(old, 0)["status"], "stale")
        self.assertIsNone(self.api.view()["draft"]["fields"])
        self.api.activate("owner-a", "two")
        self.assertEqual(self.api.save(old, 0)["status"], "stale")

    def test_same_owner_new_session_invalidates(self):
        old = self.proposal()
        self.api.activate("owner-a", "two")
        self.assertEqual(self.api.complete(old, fields())["status"], "stale")

    def test_proposal_valid_fields_atomic(self):
        ticket = self.proposal()
        self.assertEqual(self.api.complete(ticket, {"shop":"changed"})["status"], "invalid")
        self.assertEqual(self.api.save(ticket, 0)["draft"]["fields"], fields())

    def test_bool_and_impossible_date_rejected(self):
        ticket = self.api.begin("img")["ticket"]
        self.assertEqual(self.api.complete(ticket, fields(cents=True))["status"], "invalid")
        self.assertEqual(self.api.complete(ticket, fields(day="2026-02-31"))["status"], "invalid")
        self.assertEqual(self.api.save(ticket, 0)["status"], "pending")

    def test_returned_proposal_cannot_mutate(self):
        ticket = self.api.begin("image")["ticket"]
        preview = self.api.complete(ticket, fields())
        preview["proposal"]["cents"] = 1
        self.assertEqual(self.api.save(ticket, 0)["draft"]["fields"]["cents"], 800)

    def test_exact_save_replay_after_edit(self):
        ticket = self.proposal()
        receipt = self.api.save(ticket, 0)
        self.api.edit(fields("later"), 1)
        self.assertEqual(self.api.save(ticket, 0), receipt)
        self.assertEqual(self.api.save(ticket, 2)["status"], "conflict")
        self.assertEqual(self.api.view()["draft"]["fields"]["shop"], "later")

    def test_user_edit_requires_new_revision(self):
        ticket = self.proposal("OCR")
        self.api.edit(fields("manual"), 0)
        self.assertEqual(self.api.save(ticket, 0)["status"], "stale")
        self.assertEqual(self.api.view()["draft"]["fields"]["shop"], "manual")

    def test_failed_write_preserves_draft_and_proposal(self):
        self.api.edit(fields("old"), 0)
        ticket = self.proposal("new")
        before = self.api.view()
        self.store.fail_next_write = True
        self.assertEqual(self.api.save(ticket, 1)["status"], "storage")
        self.assertEqual(self.api.view(), before)
        self.assertEqual(self.api.save(ticket, 1)["draft"]["fields"]["shop"], "new")

    def test_owner_data_isolated(self):
        self.api.edit(fields("private"), 0)
        self.api.activate("owner-b", "b")
        self.assertIsNone(self.api.view()["draft"]["fields"])
        self.api.activate("owner-a", "two")
        self.assertEqual(self.api.view()["draft"]["fields"]["shop"], "private")
