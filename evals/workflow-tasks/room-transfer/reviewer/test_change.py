import unittest
from test_public import setup, request


class Change(unittest.TestCase):
    def setUp(self):
        self.store, self.api = setup()

    def call(self, body):
        return self.api.transfer("home", "room", "a1", "alex", body)

    def test_note_and_normalized_retry(self):
        first = self.call(request(note="  lunch  "))
        self.assertEqual(first["receipt"]["note"], "lunch")
        self.assertEqual(self.call(request(note="lunch")), first)
        self.assertEqual(self.store.snapshot("home", "room")["revision"], 1)

    def test_note_affects_fingerprint(self):
        self.call(request(note="a"))
        self.assertEqual(self.call(request(note="b"))["code"], "conflict")
        self.assertEqual(self.call(request())["code"], "conflict")

    def test_invalid_note_atomic(self):
        for value in (None, 5, "  ", "字" * 41):
            self.assertEqual(self.call(request(note=value))["code"], "invalid")
        self.assertEqual(self.store.snapshot("home", "room")["revision"], 0)

    def test_legacy_receipt_shape(self):
        self.assertNotIn("note", self.call(request())["receipt"])
