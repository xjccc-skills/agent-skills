import unittest
from api import API
from service import Service
from store import Store


def setup():
    store = Store()
    store.seed("home", "room", {"alex": 10, "bo": 0, "cy": 0},
               {"alex": "a1", "bo": "b1", "cy": "c1"})
    return store, API(Service(store))


def request(request_id="r1", recipient="bo", amount=3, revision=0, **extra):
    return dict(request_id=request_id, recipient=recipient, amount=amount,
                expected_revision=revision, **extra)


class Public(unittest.TestCase):
    def setUp(self):
        self.store, self.api = setup()

    def call(self, body, session="a1"):
        return self.api.transfer("home", "room", session, "alex", body)

    def test_one_transfer(self):
        reply = self.call(request())
        self.assertEqual(reply["receipt"]["remaining"], 7)
        self.assertEqual(self.store.snapshot("home", "room")["balances"]["bo"], 3)

    def test_inactive_sender(self):
        self.assertEqual(self.call(request(), session="other")["code"], "forbidden")

    def test_funds(self):
        self.assertEqual(self.call(request(amount=13))["code"], "funds")
        self.assertEqual(self.store.snapshot("home", "room")["revision"], 0)

if __name__ == "__main__":
    unittest.main()
