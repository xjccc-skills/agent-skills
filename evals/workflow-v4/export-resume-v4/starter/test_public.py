import unittest
from api import API

class Public(unittest.TestCase):
    def test_complete(self):
        a=API(); a.submit("a","book"); a.claim("a",0)
        self.assertEqual(a.finish("a",1,1,{"pages":2})["state"],"done")
    def test_failed_attempt_requeues(self):
        a=API(); a.submit("a","book"); a.claim("a",0)
        self.assertEqual(a.finish("a",1,1)["state"],"queued")
        self.assertEqual(a.claim("a",2)["attempt"],2)
    def test_unknown(self):
        with self.assertRaises(KeyError): API().claim("missing",0)
