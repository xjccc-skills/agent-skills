import unittest
from api import API
from service import Service
from store import Store


def fields(shop="Cafe", cents=800, day="2026-12-24"):
    return {"shop": shop, "cents": cents, "day": day}


def setup():
    store = Store()
    api = API(Service(store))
    api.activate("owner-a", "one")
    return store, api


class Public(unittest.TestCase):
    def setUp(self):
        self.store, self.api = setup()

    def test_review_then_save(self):
        ticket = self.api.begin("image-a")["ticket"]
        self.assertEqual(self.api.complete(ticket, fields())["status"], "ready")
        self.assertEqual(self.api.view()["draft"]["fields"], None)
        self.assertEqual(self.api.save(ticket, 0)["draft"]["revision"], 1)
        self.assertEqual(self.api.view()["draft"]["fields"], fields())

    def test_invalid_manual_draft(self):
        self.assertEqual(self.api.edit(fields(cents=-1), 0)["status"], "invalid")

    def test_revision_mismatch(self):
        self.api.edit(fields(), 0)
        self.assertEqual(self.api.edit(fields(shop="Other"), 0)["status"], "stale")

if __name__ == "__main__":
    unittest.main()
