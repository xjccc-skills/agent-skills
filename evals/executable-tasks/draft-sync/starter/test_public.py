import unittest
from domain import Store


class PublicDraftTests(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.session = self.store.activate("alice")

    def test_new_draft_has_zero_revision(self):
        self.assertEqual(
            self.store.read(self.session, "d"),
            {"status": "ok", "draft": {"revision": 0, "title": "", "note": ""}},
        )

    def test_partial_save_preserves_other_field(self):
        self.store.save(self.session, "d", 0, {"title": "first"}, "1")
        result = self.store.save(self.session, "d", 1, {"note": "next"}, "2")
        self.assertEqual(
            result,
            {"status": "ok", "draft": {"revision": 2, "title": "first", "note": "next"}},
        )

    def test_stale_base_does_not_overwrite(self):
        first = self.store.save(self.session, "d", 0, {"title": "first"}, "a")
        second = self.store.save(self.session, "d", 0, {"title": "second"}, "b")
        self.assertEqual(second, {"status": "stale", "draft": first["draft"]})
        self.assertEqual(self.store.read(self.session, "d"), first)


if __name__ == "__main__":
    unittest.main()
