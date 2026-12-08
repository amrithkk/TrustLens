"""Regression checks at the storage and evidence boundaries."""
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from backend.assessment import assess, answer
from backend.ingestion import load
from backend.storage import Store


class TestSecurity(unittest.TestCase):
    def setUp(self):
        txs, sanctions, entities, versions = load()
        self.state = assess(txs, txs[-1], sanctions, entities, versions)

    def test_persistence_authorization(self):
        with TemporaryDirectory() as directory:
            db = Store(Path(directory) / 'test.db')
            with self.assertRaises(PermissionError):
                db.save(self.state, 'rahul', 'ASSESSED', 0)
            db.save(self.state, 'analyst', 'ASSESSED', 0)
            changed = answer(self.state, 1, 'Q1', 'YES')
            with self.assertRaises(PermissionError):
                db.save(changed, 'vijay', 'CLARIFIED', 1)
            with self.assertRaises(PermissionError):
                db.save(changed, 'analyst', 'CLARIFIED', 1)
            tampered = deepcopy(changed)
            tampered['config']['version'] = 'changed'
            with self.assertRaises(ValueError):
                db.save(tampered, 'rahul', 'CLARIFIED', 1)
            db.save(changed, 'rahul', 'CLARIFIED', 1)
            self.assertEqual(db.timeline('auditor', 'T009')[0]['state'], self.state)

    def test_exposure_edge_timestamp(self):
        path = self.state['paths'][0]
        self.assertEqual(len(path['timestamps']), len(path['transaction_ids']))
        self.assertEqual(path['transaction_ids'], ['T006'])
