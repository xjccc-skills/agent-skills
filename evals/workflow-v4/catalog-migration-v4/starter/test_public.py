import unittest
from api import API
def old():
    return {"schema":1,"items":[{"id":"a","title":"Alpha","legacy":{"color":"red"}},{"id":"b","title":"Beta"}],"order":["b","a"],"meta":{"locale":"zh"}}
class Public(unittest.TestCase):
    def test_convert(self):
        a=API(old()); r=a.migrate()
        self.assertEqual(r["schema"],2)
        self.assertEqual(r["items"]["a"]["name"],"Alpha")
        self.assertEqual(r["order"],["b","a"])
    def test_rename(self):
        a=API(old()); a.migrate()
        self.assertEqual(a.rename("a","New",0)["revision"],1)
    def test_unknown_schema(self):
        with self.assertRaises(ValueError): API({"schema":3}).migrate()
