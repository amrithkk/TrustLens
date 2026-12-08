import unittest
from backend.schemas import Transaction
from backend.security.access import Actor, authorize
from backend.storage.store import Store

class Foundation(unittest.TestCase):
    def test_invalid_amount(self):
        with self.assertRaises(ValueError):
            Transaction("T","2026-11-20T09:00:00+05:30","C","B",0,"INR","INITIATED")
    def test_default_deny(self):
        with self.assertRaises(PermissionError):
            authorize(Actor("x","customer","C2"),"answer","C1")
    def test_snapshot(self):
        s=Store()
        a=Actor("a","analyst")
        s.append(a,"T","C",1,{"revision":1},"evt1")
        self.assertEqual(s.latest(a,"T")["revision"],1)
        with self.assertRaises(ValueError):
            s.append(a,"T","C",1,{},"evt2")
        with self.assertRaises(PermissionError):
            s.latest(Actor("c","customer","D"),"T")
        self.assertEqual(s.timeline(Actor("u","auditor"),"T"),[{"revision":1}])
        s.db.close()
