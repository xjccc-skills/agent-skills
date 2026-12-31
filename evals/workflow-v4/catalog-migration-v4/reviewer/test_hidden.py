import unittest
from api import API
from test_public import old
class Hidden(unittest.TestCase):
    def ready(self):
        a=API(old()); a.migrate(); return a
    def test_legacy_and_meta(self):
        a=self.ready();r=a.read()
        self.assertEqual(r["items"]["a"]["legacy"],{"color":"red"})
        self.assertEqual(r["meta"],{"locale":"zh"})
    def test_duplicate_ids(self):
        s=old();s["items"].append(s["items"][0]);a=API(s)
        with self.assertRaises(ValueError): a.migrate()
        self.assertEqual(a.read(),s)
    def test_dangling_order(self):
        s=old();s["order"]=["b","x"];a=API(s)
        with self.assertRaises(ValueError): a.migrate()
    def test_duplicate_order(self):
        s=old();s["order"]=["a","b","a"];a=API(s)
        with self.assertRaises(ValueError): a.migrate()
    def test_late_commit_failure(self):
        s=old();a=API(s);a.store.fail_next_commit=True
        with self.assertRaises(OSError): a.migrate()
        self.assertEqual(a.read(),s)
        self.assertEqual(a.migrate()["schema"],2)
    def test_idempotent_no_write(self):
        a=self.ready();a.store.fail_next_commit=True
        self.assertEqual(a.migrate(),a.read())
        with self.assertRaises(OSError): a.rename("a","New",0)
    def test_rename_stale(self):
        a=self.ready();a.rename("a","New",0)
        with self.assertRaises(ValueError): a.rename("b","Other",0)
        self.assertEqual(a.read()["revision"],1)
    def test_bool_revision(self):
        a=self.ready()
        with self.assertRaises(ValueError): a.rename("a","New",False)
    def test_noop_preserves_revision(self):
        a=self.ready()
        a.store.fail_next_commit=True
        try:
            r=a.rename("a","Alpha",0)
        except OSError:
            self.fail("no-op attempted a write")
        self.assertEqual(r["revision"],0)
        self.assertTrue(a.store.fail_next_commit)
    def test_rename_failure_preserves(self):
        a=self.ready();before=a.read();a.store.fail_next_commit=True
        with self.assertRaises(OSError): a.rename("a","New",0)
        self.assertEqual(a.read(),before)
    def test_snapshot_alias(self):
        a=self.ready();r=a.read();r["items"]["a"]["name"]="Other"
        self.assertEqual(a.read()["items"]["a"]["name"],"Alpha")
    def test_existing_v2_compat(self):
        a=self.ready();a.rename("a","New",0);r=a.read();r["items"]["b"]["legacy"]["x"]=1
        b=API(r);self.assertEqual(b.migrate(),r)
        self.assertEqual(b.rename("a","Next",1)["items"]["b"]["legacy"],{"x":1})
    def test_invalid_schema_edit(self):
        a=self.ready();s=a.read();s["schema"]=2.0;b=API(s)
        with self.assertRaises(ValueError): b.rename("a","New",0)
        self.assertEqual(b.read(),s)
    def test_input_alias(self):
        s=old();a=API(s);s["items"][0]["title"]="Other"
        self.assertEqual(a.migrate()["items"]["a"]["name"],"Alpha")
