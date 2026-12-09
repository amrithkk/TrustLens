"""Policy, case assignment and outcome regression checks."""
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from copy import deepcopy
from backend.ingestion import load
from backend.assessment import assess, answer
from backend.storage import Store, assign, review, record_outcome, view


class TestLifecycle(unittest.TestCase):
    def setUp(self):
        txs, sanctions, entities, versions = load()
        self.state = assess(txs, txs[-1], sanctions, entities, versions)
        self.sanctions_case = assess(txs, {**txs[-1], "receiver_id": "S001",
                                         "status": "COMPLETED"}, sanctions, entities, versions)

    def test_completed_sanctions_referral(self):
        with self.assertRaises(ValueError):
            review("analyst", self.sanctions_case, 1, "REFER_INVESTIGATION", "test")
        self.assertEqual(review("analyst", self.sanctions_case, 1, "REFER_SANCTIONS",
                                "test")["authorized_action"], "REFER_SANCTIONS")

    def test_assignment_override_and_outcome(self):
        with TemporaryDirectory() as directory:
            db = Store(Path(directory) / "test.db")
            db.save(self.state, "analyst", "ASSESSED", 0)
            s = assign("supervisor", self.state, 1, "analyst")
            db.save(s, "supervisor", "ASSIGNED", 1)
            with self.assertRaises(PermissionError):
                view("analyst2", s)
            s = answer(s, 2, "Q1", "YES")
            db.save(s, "rahul", "CLARIFIED", 2)
            s = review("analyst", s, 3, "HOLD_SIMULATED", "Temporary demo hold")
            db.save(s, "analyst", "REVIEW", 3)
            s = review("supervisor", s, 4, "CANCEL_SIMULATED", "Customer cancelled", True)
            db.save(s, "supervisor", "OVERRIDE", 4)
            s = record_outcome("analyst", s, 5, "SIMULATED_SCAM", "Scripted confirmation")
            db.save(s, "analyst", "OUTCOME", 5)
            self.assertEqual(db.latest("T009")["case_status"], "CLOSED")
            self.assertEqual(len(db.timeline("auditor", "T009")), 6)

    def test_snapshot_tamper(self):
        with TemporaryDirectory() as directory:
            db = Store(Path(directory) / "test.db")
            db.save(self.state, "analyst", "ASSESSED", 0)
            changed = answer(self.state, 1, "Q1", "YES")
            changed["recommendation"]["action"] = "ALLOW"
            with self.assertRaises(ValueError):
                db.save(changed, "rahul", "CLARIFIED", 1)
