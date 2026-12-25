import unittest
from api import API

class Hidden(unittest.TestCase):
    def ready(self):
        a=API(); a.submit("a","book"); a.claim("a",0); return a
    def test_conflict(self):
        a=self.ready()
        with self.assertRaises(ValueError): a.submit("a","different")
    def test_active_claim_idempotent(self):
        a=self.ready()
        self.assertEqual(a.claim("a",4)["attempt"],1)
        self.assertEqual(a.read("a")["deadline"],5)
    def test_exact_expiry_reclaim(self):
        a=self.ready()
        self.assertEqual(a.claim("a",5)["attempt"],2)
    def test_late_expired_completion(self):
        a=self.ready()
        with self.assertRaises(ValueError): a.finish("a",1,5,{"pages":2})
        self.assertEqual(a.read("a")["state"],"running")
    def test_fenced_old_worker(self):
        a=self.ready(); a.claim("a",5)
        with self.assertRaises(ValueError): a.finish("a",1,6,{"pages":2})
        self.assertEqual(a.read("a")["attempt"],2)
    def test_result_validation(self):
        a=self.ready()
        with self.assertRaises(ValueError): a.finish("a",1,1,{"pages":False})
    def test_attempt_bool(self):
        a=self.ready()
        with self.assertRaises(ValueError): a.finish("a",True,1,{"pages":2})
    def test_duplicate_completion(self):
        a=self.ready(); r=a.finish("a",1,1,{"pages":2})
        self.assertEqual(a.finish("a",1,20,{"pages":2}),r)
    def test_different_duplicate(self):
        a=self.ready(); a.finish("a",1,1,{"pages":2})
        with self.assertRaises(ValueError): a.finish("a",1,20,{"pages":3})
    def test_result_mutation_fence(self):
        a=self.ready(); value={"pages":2}; r=a.finish("a",1,1,value)
        value["pages"]=3; r["result"]["pages"]=4
        self.assertEqual(a.read("a")["result"],{"pages":2})
    def test_failed_reclaim_atomic(self):
        a=self.ready(); a.store.fail_next_commit=True
        with self.assertRaises(OSError): a.claim("a",5)
        self.assertEqual(a.read("a")["attempt"],1)
        self.assertEqual(a.claim("a",5)["attempt"],2)
    def test_failed_publish_atomic(self):
        a=self.ready(); a.store.fail_next_commit=True
        with self.assertRaises(OSError): a.finish("a",1,1,{"pages":2})
        self.assertEqual(a.read("a")["state"],"running")
        self.assertEqual(a.finish("a",1,1,{"pages":2})["state"],"done")
    def test_distinct_jobs(self):
        a=self.ready(); a.submit("b","book")
        self.assertEqual(a.claim("b",0)["attempt"],1)
        self.assertEqual(a.read("a")["attempt"],1)
    def test_read_alias(self):
        a=self.ready(); r=a.read("a"); r["attempt"]=10
        self.assertEqual(a.read("a")["attempt"],1)
    def test_completed_attempt_bool(self):
        a=self.ready(); a.finish("a",1,1,{"pages":2})
        with self.assertRaises(ValueError): a.finish("a",True,1,{"pages":2})
    def test_completed_result_strict_replay(self):
        a=self.ready(); r=a.finish("a",1,1,{"pages":1})
        for pages in (True,1.0):
            with self.assertRaises(ValueError): a.finish("a",1,2,{"pages":pages})
            self.assertEqual(a.read("a"),r)
    def test_normalized_resubmit(self):
        a=API(); first=a.submit("a"," book "); first["request"]="other"
        self.assertEqual(a.submit("a","book")["request"],"book")
    def test_return_snapshot_input_alias(self):
        a=self.ready(); value={"pages":2}; r=a.finish("a",1,1,value)
        value["pages"]=7
        self.assertEqual(r["result"],{"pages":2})
        self.assertEqual(a.read("a")["result"],{"pages":2})
