import unittest
from api import API
from test_public import old
class Change(unittest.TestCase):
    def ready(self):
        a=API(old());a.migrate();return a
    def test_add_tag_and_noop(self):
        a=self.ready();r=a.tag("a"," red ",0)
        self.assertEqual(r["items"]["a"]["tags"],["red"])
        self.assertEqual(a.tag("a"," blue ",1)["items"]["a"]["tags"],["red","blue"])
        a.store.fail_next_commit=True
        self.assertEqual(a.tag("a","red",2)["revision"],2)
        self.assertTrue(a.store.fail_next_commit)
        self.assertEqual(a.read()["items"]["a"]["legacy"],{"color":"red"})
        self.assertEqual(a.read()["meta"],{"locale":"zh"})
    def test_stale_tag(self):
        a=self.ready();a.tag("a","red",0)
        with self.assertRaises(ValueError): a.tag("b","blue",0)
    def test_tag_failure(self):
        a=self.ready();before=a.read();a.store.fail_next_commit=True
        with self.assertRaises(OSError): a.tag("a","red",0)
        self.assertEqual(a.read(),before)
    def test_rename_preserves_tag(self):
        a=self.ready();a.tag("a","red",0)
        self.assertEqual(a.rename("a","New",1)["items"]["a"]["tags"],["red"])
    def test_invalid_schema_tag(self):
        a=self.ready();s=a.read();s["schema"]=2.0;b=API(s)
        with self.assertRaises(ValueError): b.tag("a","red",0)
        self.assertEqual(b.read(),s)
    def test_invalid_tag_and_revision(self):
        a=self.ready();before=a.read()
        for tag,revision in (("",0),(False,0),("red",False)):
            with self.assertRaises(ValueError): a.tag("a",tag,revision)
        with self.assertRaises(KeyError): a.tag("missing","red",0)
        self.assertEqual(a.read(),before)
