import unittest
from api import API

class Change(unittest.TestCase):
    def test_cancel_queued(self):
        a=API(); a.submit("a","book")
        r=a.cancel("a")
        self.assertEqual(r,{"request":"book","state":"cancelled","attempt":0,"deadline":None,"result":None})
        a.store.fail_next_commit=True
        self.assertEqual(a.cancel("a"),r)
        self.assertEqual(a.claim("a",0),r)
        self.assertTrue(a.store.fail_next_commit)
    def test_cancel_running(self):
        a=API(); a.submit("a","book"); a.claim("a",0);r=a.cancel("a")
        self.assertEqual(r,{"request":"book","state":"cancelled","attempt":1,"deadline":None,"result":None})
        self.assertEqual(a.claim("a",10),r)
        with self.assertRaises(ValueError): a.finish("a",1,1,{"pages":2})
        self.assertEqual(a.read("a"),r)
    def test_cancel_completed(self):
        a=API(); a.submit("a","book"); a.claim("a",0); r=a.finish("a",1,1,{"pages":2})
        a.store.fail_next_commit=True
        self.assertEqual(a.cancel("a"),r)
        self.assertTrue(a.store.fail_next_commit)
    def test_cancel_atomic(self):
        a=API(); before=a.submit("a","book"); a.store.fail_next_commit=True
        with self.assertRaises(OSError): a.cancel("a")
        self.assertEqual(a.read("a"),before)
    def test_cancel_missing(self):
        with self.assertRaises(KeyError): API().cancel("missing")
