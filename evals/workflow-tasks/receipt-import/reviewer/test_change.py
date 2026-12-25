import unittest
from test_public import setup, fields


class Change(unittest.TestCase):
    def setUp(self):
        self.store, self.api = setup()

    def test_discard_preserves_manual_and_blocks_late_reply(self):
        self.api.edit(fields("manual"), 0)
        ticket = self.api.begin("image")["ticket"]
        self.api.complete(ticket, fields("OCR"))
        before = self.api.view()
        self.assertEqual(self.api.discard(ticket)["status"], "ok")
        self.assertEqual(self.api.complete(ticket, fields())["status"], "stale")
        self.assertEqual(self.api.save(ticket, 1)["status"], "stale")
        self.assertEqual(self.api.discard(ticket)["status"], "stale")
        self.assertEqual(self.api.view(), before)

    def test_stale_discard_does_not_invalidate_new_job(self):
        old = self.api.begin("previous")["ticket"]
        new = self.api.begin("fresh")["ticket"]
        self.assertEqual(self.api.discard(old)["status"], "stale")
        self.api.complete(new, fields())
        self.assertEqual(self.api.save(new, 0)["status"], "ok")

    def test_cannot_discard_saved_or_other_activation(self):
        ticket = self.api.begin("image")["ticket"]
        self.api.complete(ticket, fields())
        self.api.save(ticket, 0)
        self.assertEqual(self.api.discard(ticket)["status"], "stale")
        self.api.activate("owner-b", "b")
        self.assertEqual(self.api.discard(ticket)["status"], "stale")
